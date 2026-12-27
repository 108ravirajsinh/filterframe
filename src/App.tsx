import { open } from '@tauri-apps/plugin-dialog';
import { useEffect, useRef, useState } from 'react';
import { Child, Command } from '@tauri-apps/plugin-shell';
import { openUrl } from '@tauri-apps/plugin-opener';

const SOURCE_URL = 'https://github.com/108ravirajsinh/filterframe';

interface FlaggedSegment {
  start: number;
  end: number;
  classes: string[];
}

interface AnalysisResult {
  status: string;
  message?: string;
  video: string;
  video_duration: number;
  frames_analyzed: number;
  flagged_count: number;
  flagged_segments: FlaggedSegment[];
  keep_segments: number[][];
  warning?: string | null;
}

interface Progress {
  stage: string;
  done: number;
  total: number;
  secondsLeft: number | null;
}

// Run the analysis and report progress as it goes. Resolves with the last line,
// which is the result.
function runAnalysis(
  videoPath: string,
  onProgress: (stage: string, done: number, total: number) => void,
  onStart: (child: Child) => void
): Promise<string> {
  return new Promise((resolve, reject) => {
    const command = Command.sidecar('binaries/sidecar', ['analyze', videoPath, '--progress']);
    let result = '';
    let errors = '';

    command.stdout.on('data', line => {
      const text = line.trim();
      if (!text) return;
      try {
        const message = JSON.parse(text);
        if (message.status === 'progress') {
          onProgress(message.stage, message.done, message.total);
          return;
        }
      } catch {
        // Not JSON. Keep it, so the caller can show it as an error.
      }
      result = text;
    });
    command.stderr.on('data', line => { errors += line; });
    command.on('close', () => resolve(result || errors.trim()));
    command.on('error', message => reject(message));
    command.spawn().then(onStart).catch(reject);
  });
}

function formatLeft(seconds: number): string {
  if (seconds < 10) return 'Almost done.';
  if (seconds < 90) return `About ${Math.ceil(seconds / 10) * 10} seconds left.`;
  return `About ${Math.round(seconds / 60)} minutes left.`;
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return '?';
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

function formatClasses(classes: string[]): string {
  return classes
    .map(c => c.replace(/_/g, ' ').toLowerCase())
    .join(', ');
}

function invertSegments(flagged: FlaggedSegment[], duration: number): number[][] {
  const sorted = [...flagged].sort((a, b) => a.start - b.start);
  const keep: number[][] = [];
  let cursor = 0;

  for (const seg of sorted) {
    if (cursor < seg.start) {
      keep.push([Math.round(cursor * 100) / 100, Math.round(seg.start * 100) / 100]);
    }
    // Never move backward: overlapping segments must not bring flagged footage back.
    cursor = Math.max(cursor, seg.end);
  }

  if (cursor < duration) {
    keep.push([Math.round(cursor * 100) / 100, Math.round(duration * 100) / 100]);
  }

  return keep.filter(seg => seg[1] - seg[0] >= 3.0);
}

function App() {
  const [videoPath, setVideoPath] = useState('');
  const [status, setStatus] = useState<'idle' | 'analyzing' | 'reviewed' | 'cutting' | 'done'>('idle');
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [editableSegments, setEditableSegments] = useState<FlaggedSegment[]>([]);
  const [error, setError] = useState('');
  const [outputPath, setOutputPath] = useState('');
  const [extraRemoved, setExtraRemoved] = useState(0);
  const [showWarning, setShowWarning] = useState(false);
  const [warningMinutes, setWarningMinutes] = useState(0);
  const [progress, setProgress] = useState<Progress | null>(null);

  const [cancelled, setCancelled] = useState(false);
  // Set while an analysis runs. The refs are read by code that started earlier.
  const analysisChild = useRef<Child | null>(null);
  const cancelRequested = useRef(false);

  // Pictures from a video stay on disk if an analysis was stopped halfway.
  const deleteLeftovers = () => {
    Command.sidecar('binaries/sidecar', ['cleanup']).execute().catch(() => {});
  };

  useEffect(deleteLeftovers, []);

  const cancelAnalysis = () => {
    cancelRequested.current = true;
    // Not started yet: startAnalysis or onStart sees the request instead.
    analysisChild.current?.kill().catch(e => setError(`Could not cancel: ${e}`));
  };

  const finishCancel = () => {
    setProgress(null);
    setAnalysis(null);
    setEditableSegments([]);
    setCancelled(true);
    setStatus('idle');
    deleteLeftovers();
  };

  const pickFile = async () => {
    const selected = await open({
      multiple: false,
      filters: [{ name: 'Video', extensions: ['mp4', 'mkv', 'avi', 'mov'] }]
    });
    if (selected && typeof selected === 'string') {
      setVideoPath(selected);
      setStatus('idle');
      setAnalysis(null);
      setEditableSegments([]);
      setError('');
      setOutputPath('');
      setShowWarning(false);
      setCancelled(false);
    }
  };

  const startAnalysis = async () => {
    cancelRequested.current = false;
    setCancelled(false);
    setShowWarning(false);
    setStatus('analyzing');
    setAnalysis(null);
    setEditableSegments([]);
    setProgress(null);

    try {
      let firstFrameAt = 0;
      const raw = await runAnalysis(videoPath, (stage, done, total) => {
        const now = Date.now();
        if (done === 1) firstFrameAt = now;
        // The first frames are not a fair sample, so wait before estimating.
        const secondsLeft = done >= 10
          ? (now - firstFrameAt) / 1000 / (done - 1) * (total - done)
          : null;
        setProgress({ stage, done, total, secondsLeft });
      }, child => {
        analysisChild.current = child;
        if (cancelRequested.current) cancelAnalysis();
      });
      analysisChild.current = null;

      if (cancelRequested.current) {
        finishCancel();
        return;
      }

      if (!raw) {
        setError('Analysis failed: Python returned no response. The process may have crashed.');
        setStatus('idle');
        return;
      }

      let result: AnalysisResult;
      try {
        result = JSON.parse(raw);
      } catch {
        setError(`Analysis failed: invalid response from Python. Details: ${raw.slice(0, 200)}`);
        setStatus('idle');
        return;
      }

      if (result.status === 'error') {
        setError(result.message || 'Analysis failed');
        setStatus('idle');
        return;
      }

      if (!result.flagged_segments || !Array.isArray(result.flagged_segments)) {
        setError('Analysis returned invalid data. Please try again.');
        setStatus('idle');
        return;
      }

      setEditableSegments(result.flagged_segments.map(seg => ({ ...seg })));
      setAnalysis(result);
      setStatus('reviewed');
    } catch (e) {
      analysisChild.current = null;
      setError(`Error: ${e}`);
      setStatus('idle');
    }
  };

  const runAnalyze = async () => {
    if (!videoPath.trim()) {
      setError('Select a video file first');
      return;
    }
    setError('');
    setShowWarning(false);
    setProgress(null);
    setCancelled(false);
    cancelRequested.current = false;
    // Show the progress bar right away. The length check below takes a moment.
    const previousStatus = status;
    setStatus('analyzing');

    try {
      const durationCmd = Command.sidecar('binaries/sidecar', ['duration', videoPath]);
      const durationOut = await durationCmd.execute();
      const durationRaw = (durationOut.stdout || '').trim();
      if (durationRaw && !cancelRequested.current) {
        const durationResult = JSON.parse(durationRaw);
        if (durationResult.status === 'ok' && durationResult.duration > 2700) {
          setWarningMinutes(Math.round(durationResult.duration / 60));
          setShowWarning(true);
          setStatus(previousStatus);
          return;
        }
      }
    } catch {
      // Duration check failed — proceed anyway
    }

    if (cancelRequested.current) {
      finishCancel();
      return;
    }

    await startAnalysis();
  };

  const updateSegment = (index: number, field: 'start' | 'end', value: number) => {
    setEditableSegments(prev => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: value };
      return updated;
    });
  };

  const deleteSegment = (index: number) => {
    setEditableSegments(prev => prev.filter((_, i) => i !== index));
  };

  const addSegment = () => {
    const duration = analysis?.video_duration ?? 0;
    setEditableSegments(prev => [
      ...prev,
      { start: 0, end: Math.min(10, duration), classes: ['manual'] }
    ]);
  };

  const runCut = async () => {
    if (!analysis) return;

    // An empty box is NaN, which would silently drop the rest of the video.
    const badRow = editableSegments.findIndex(
      seg => !Number.isFinite(seg.start) || !Number.isFinite(seg.end) || seg.end <= seg.start
    );
    if (badRow !== -1) {
      setError(`Row ${badRow + 1} needs a start and an end time, and the end must be after the start.`);
      return;
    }

    const keepSegments = invertSegments(editableSegments, analysis.video_duration);
    if (keepSegments.length === 0) {
      setError('Nothing to keep — all content is flagged for removal. Remove some flagged segments before applying the filter.');
      return;
    }

    setStatus('cutting');
    setError('');

    try {
      const segments = JSON.stringify(keepSegments);
      const command = Command.sidecar('binaries/sidecar', ['cut', videoPath, segments]);
      const output = await command.execute();
      const raw = (output.stdout || output.stderr || '').trim();

      if (!raw) {
        setError('Cut failed: Python returned no response.');
        setStatus('reviewed');
        return;
      }

      let result: any;
      try {
        result = JSON.parse(raw);
      } catch {
        setError(`Cut failed: invalid response from Python. Details: ${raw.slice(0, 200)}`);
        setStatus('reviewed');
        return;
      }

      if (result.status === 'error') {
        setError(result.message || 'Cut failed');
        setStatus('reviewed');
        return;
      }

      setOutputPath(result.output);
      setExtraRemoved(result.extra_removed_seconds ?? 0);
      setStatus('done');
    } catch (e) {
      setError(`Error: ${e}`);
      setStatus('reviewed');
    }
  };

  const tdStyle = { paddingRight: '1rem', paddingBottom: '0.5rem', verticalAlign: 'middle' };
  const inputStyle = { width: '60px', padding: '0.25rem', textAlign: 'center' as const };

  return (
    <div style={{ padding: '2rem', fontFamily: 'sans-serif' }}>
      <h1>FilterFrame</h1>

      {/* File picker */}
      <div style={{ marginBottom: '1rem' }}>
        <button
          onClick={pickFile}
          disabled={status === 'analyzing' || status === 'cutting'}
        >
          Choose Video File
        </button>
        {videoPath && (
          <p style={{ marginTop: '0.5rem', fontSize: '0.85rem', color: '#aaa' }}>
            {videoPath}
          </p>
        )}
      </div>

      {/* Long video warning */}
      {showWarning && (
        <div style={{ margin: '1rem 0', padding: '1rem', border: '1px solid orange', borderRadius: '4px' }}>
          <p style={{ margin: '0 0 0.75rem 0', color: 'orange' }}>
            ⚠️ This video is {warningMinutes} minutes long. Analysis usually takes about half the length of the video, and longer on an older computer. You will see the progress and the time left. Do you want to continue?
          </p>
          <button onClick={startAnalysis} style={{ marginRight: '0.5rem' }}>
            Yes, continue
          </button>
          <button onClick={() => setShowWarning(false)}>
            Cancel
          </button>
        </div>
      )}

      {/* Analyze button */}
      {(status === 'idle' || status === 'reviewed' || status === 'done') && !showWarning && (
        <button onClick={runAnalyze} style={{ marginRight: '1rem' }}>
          Start Analysis
        </button>
      )}

      {/* Status messages */}
      {status === 'analyzing' && (
        <div style={{ marginTop: '1rem', maxWidth: '480px' }}>
          <progress
            aria-label="Analysis progress"
            style={{ width: '100%', height: '1rem' }}
            {...(progress && progress.total > 0 ? { value: progress.done, max: progress.total } : {})}
          />
          <p style={{ margin: '0.5rem 0 0 0' }}>
            {progress && progress.total > 0
              ? `Checking frame ${progress.done} of ${progress.total} (${Math.floor(progress.done / progress.total * 100)}%). ${progress.secondsLeft === null ? 'Working out the time left...' : formatLeft(progress.secondsLeft)}`
              : 'Reading the video...'}
          </p>
          <p style={{ margin: '0.25rem 0 0 0', fontSize: '0.85rem', color: '#888' }}>Do not close the app.</p>
          <button onClick={cancelAnalysis} style={{ marginTop: '0.75rem' }}>
            Cancel
          </button>
        </div>
      )}
      {cancelled && <p>Analysis cancelled. Nothing was saved.</p>}
      {status === 'cutting' && <p>Applying filter...</p>}

      {/* Error */}
      {error && <p style={{ color: 'red' }}>{error}</p>}

      {/* Analysis results */}
      {analysis && (
        <div style={{ marginTop: '1.5rem' }}>
          <p>
            Duration: {formatTime(analysis.video_duration)} |{' '}
            Frames analyzed: {analysis.frames_analyzed} |{' '}
            Flagged: {analysis.flagged_count}
          </p>

          {analysis.warning && (
            <p role="alert" style={{ color: 'orange', fontWeight: 'bold' }}>{analysis.warning}</p>
          )}

          {editableSegments.length === 0 ? (
            <p>{analysis.warning
              ? 'Nothing was found in the part that could be checked.'
              : 'No content found to filter. Video is clean.'}</p>
          ) : (
            <>
              <h3>Flagged Segments <span style={{ fontSize: '0.8rem', fontWeight: 'normal', color: '#aaa' }}>(edit start/end in seconds)</span></h3>
              <table>
                <thead>
                  <tr>
                    <th style={tdStyle}>Start (s)</th>
                    <th style={tdStyle}>End (s)</th>
                    <th style={tdStyle}>Time</th>
                    <th style={tdStyle}>Detected</th>
                    <th style={tdStyle}></th>
                  </tr>
                </thead>
                <tbody>
                  {editableSegments.map((seg, i) => (
                    <tr key={i}>
                      <td style={tdStyle}>
                        <input
                          type="number"
                          value={Number.isFinite(seg.start) ? seg.start : ''}
                          min={0}
                          max={analysis.video_duration}
                          step={0.5}
                          style={inputStyle}
                          onChange={e => updateSegment(i, 'start', parseFloat(e.target.value))}
                        />
                      </td>
                      <td style={tdStyle}>
                        <input
                          type="number"
                          value={Number.isFinite(seg.end) ? seg.end : ''}
                          min={0}
                          max={analysis.video_duration}
                          step={0.5}
                          style={inputStyle}
                          onChange={e => updateSegment(i, 'end', parseFloat(e.target.value))}
                        />
                      </td>
                      <td style={tdStyle}>
                        {formatTime(seg.start)} → {formatTime(seg.end)}
                      </td>
                      <td style={{ ...tdStyle, color: '#f87171', fontSize: '0.85rem' }}>
                        {formatClasses(seg.classes)}
                      </td>
                      <td style={tdStyle}>
                        <button
                          onClick={() => deleteSegment(i)}
                          style={{ color: 'red', background: 'none', border: '1px solid red', cursor: 'pointer', padding: '0.2rem 0.5rem' }}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <button
                onClick={addSegment}
                style={{ marginTop: '0.5rem', marginRight: '1rem' }}
              >
                + Add Segment
              </button>

              {status === 'reviewed' && (
                <button onClick={runCut} style={{ marginTop: '1rem' }}>
                  Apply Filter
                </button>
              )}
            </>
          )}
        </div>
      )}

      {/* Done state */}
      {status === 'done' && (
        <div style={{ marginTop: '1rem' }}>
          <p style={{ color: 'green' }}>Done. Saved as: {outputPath}</p>
          {extraRemoved >= 1 && (
            <p style={{ color: 'orange' }}>
              {Math.round(extraRemoved)} extra seconds of clean footage were also removed, because this video can only be cut at certain points.
            </p>
          )}
          <button
            onClick={() => setStatus('reviewed')}
            style={{ marginTop: '0.5rem' }}
          >
            Refine Segments
          </button>
        </div>
      )}

      {/* Licence notice, required by the AGPL */}
      <details style={{ marginTop: '3rem', fontSize: '0.8rem', color: '#777' }}>
        <summary style={{ cursor: 'pointer' }}>About and licences</summary>
        <p>
          FilterFrame is Copyright © 2026 Ravirajsinh Rathod. It is free software under the GNU Affero
          General Public License, version 3. You may share and change it under that licence. It comes with
          no warranty.
        </p>
        <p>
          It uses NudeNet (AGPL-3.0), the Falconsai image model (Apache-2.0), FFmpeg (LGPL-3.0) and other
          libraries. All licence texts are in the "licenses" folder where FilterFrame is installed.
        </p>
        <button onClick={() => openUrl(SOURCE_URL)}>Get the source code</button>
      </details>
    </div>
  );
}

export default App;
