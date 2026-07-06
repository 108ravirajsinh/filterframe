import { useState } from 'react';
import { Command } from '@tauri-apps/plugin-shell';

interface Detection {
  class: string;
  confidence: number;
}

interface FlaggedSegment {
  timestamp: number;
  detections: Detection[];
}

interface AnalysisResult {
  status: string;
  video: string;
  video_duration: number;
  frames_analyzed: number;
  flagged_count: number;
  flagged_segments: number[][];
  keep_segments: number[][];
}

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

function App() {
  const [videoPath, setVideoPath] = useState('');
  const [status, setStatus] = useState<'idle' | 'analyzing' | 'reviewed' | 'cutting' | 'done'>('idle');
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [error, setError] = useState('');
  const [outputPath, setOutputPath] = useState('');

  const runAnalyze = async () => {
    if (!videoPath.trim()) {
      setError('Enter a video path first');
      return;
    }
    setError('');
    setStatus('analyzing');
    setAnalysis(null);

    try {
      const command = Command.create('python', ['sidecar.py', 'analyze', videoPath]);
      const output = await command.execute();
      const result: AnalysisResult = JSON.parse(output.stdout);

      if (result.status === 'error') {
        setError(result.status);
        setStatus('idle');
        return;
      }

      setAnalysis(result);
      setStatus('reviewed');
    } catch (e) {
      setError(`Error: ${e}`);
      setStatus('idle');
    }
  };

  const runCut = async () => {
    if (!analysis) return;
    setStatus('cutting');
    setError('');

    try {
      const segments = JSON.stringify(analysis.keep_segments);
      const command = Command.create('python', ['sidecar.py', 'cut', videoPath, segments]);
      const output = await command.execute();
      const result = JSON.parse(output.stdout);

      if (result.status === 'error') {
        setError(result.message);
        setStatus('reviewed');
        return;
      }

      setOutputPath(result.output);
      setStatus('done');
    } catch (e) {
      setError(`Error: ${e}`);
      setStatus('reviewed');
    }
  };

  return (
    <div style={{ padding: '2rem', fontFamily: 'sans-serif' }}>
      <h1>FilterFrame</h1>

      {/* Video path input */}
      <div style={{ marginBottom: '1rem' }}>
        <input
          type="text"
          value={videoPath}
          onChange={e => setVideoPath(e.target.value)}
          placeholder="Full path to video file"
          style={{ width: '500px', padding: '0.5rem' }}
          disabled={status === 'analyzing' || status === 'cutting'}
        />
      </div>

      {/* Analyze button */}
      {(status === 'idle' || status === 'reviewed' || status === 'done') && (
        <button onClick={runAnalyze} style={{ marginRight: '1rem' }}>
          Start Analysis
        </button>
      )}

      {/* Status messages */}
      {status === 'analyzing' && <p>Analyzing video... this may take several minutes.</p>}
      {status === 'cutting' && <p>Applying filter...</p>}

      {/* Error */}
      {error && <p style={{ color: 'red' }}>{error}</p>}

      {/* Analysis results */}
      {analysis && (
        <div style={{ marginTop: '1.5rem' }}>
          <p>Duration: {formatTime(analysis.video_duration)} | Frames analyzed: {analysis.frames_analyzed} | Flagged: {analysis.flagged_count}</p>

          {analysis.flagged_segments.length === 0 ? (
            <p>No content found to filter. Video is clean.</p>
          ) : (
            <>
              <h3>Flagged Segments</h3>
              <table>
                <thead>
                  <tr><th>Start</th><th>End</th></tr>
                </thead>
                <tbody>
                  {analysis.flagged_segments.map((seg, i) => (
                    <tr key={i}>
                      <td>{formatTime(seg[0])}</td>
                      <td>{formatTime(seg[1])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {(status === 'reviewed') && (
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
        <p style={{ marginTop: '1rem', color: 'green' }}>
          Done. Saved as: {outputPath}
        </p>
      )}
    </div>
  );
}

export default App;