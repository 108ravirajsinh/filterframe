import sys
import os
import json
import subprocess
import tempfile
import shutil
from bisect import bisect_left
from tools import find_tool

EPS = 0.001
MIN_PIECE_SECONDS = 0.5


def get_keyframe_times(video_path):
    """Return sorted presentation times (seconds) of every video keyframe."""
    result = subprocess.run(
        [
            find_tool('ffprobe'), '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'packet=pts_time,dts_time,flags',
            '-of', 'compact=p=0',
            video_path
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    if result.returncode != 0:
        raise ValueError('Could not read keyframes from the video')

    times = []
    for line in result.stdout.decode('utf-8', errors='ignore').splitlines():
        fields = dict(part.split('=', 1) for part in line.split('|') if '=' in part)
        if 'K' not in fields.get('flags', ''):
            continue
        t = fields.get('pts_time', 'N/A')
        if t == 'N/A':
            t = fields.get('dts_time', 'N/A')
        if t == 'N/A':
            continue
        times.append(float(t))

    if not times:
        raise ValueError('Could not find any keyframes in the video')
    return sorted(times)


def snap_start_forward(start, keyframes):
    """First keyframe at or after `start`, or None if there is none.

    Stream copy can only begin at a keyframe. Snapping BACKWARD (what ffmpeg
    does by default) pulls in frames from before `start`, which may be the
    flagged content we are trying to remove. Snapping FORWARD only ever drops
    a little extra good footage, never keeps flagged footage.
    """
    if start <= EPS:
        return start
    i = bisect_left(keyframes, start - EPS)
    return keyframes[i] if i < len(keyframes) else None

def cut_video(video_path, keep_segments, output_path):
    if not keep_segments:
      return {
        'status': 'error',
        'message': 'Nothing to keep — all content is flagged for removal. Remove some flagged segments before applying the filter.'
    }

    keyframes = get_keyframe_times(video_path)
    snapped = []
    extra_removed = 0.0
    for start, end in keep_segments:
        new_start = snap_start_forward(start, keyframes)
        if new_start is None or end - new_start < MIN_PIECE_SECONDS:
            extra_removed += max(0.0, end - start)
            continue
        extra_removed += new_start - start
        snapped.append((new_start, end))

    if not snapped:
        return {
            'status': 'error',
            'message': 'Nothing to keep after aligning cuts to keyframes. Remove some flagged segments before applying the filter.'
        }

    temp_dir = tempfile.mkdtemp(prefix='filterframe_cut_')
    segment_files = []

    try:
        # Step 1 - extract each keep segment as a separate file
        for i, (start, end) in enumerate(snapped):
            segment_path = os.path.join(temp_dir, f'segment_{i:04d}.mp4')

            command = [
                find_tool('ffmpeg'),
                '-ss', str(round(start + EPS, 3)),
                '-to', str(end),
                '-i', video_path,
                '-c', 'copy',
                '-avoid_negative_ts', '1',
                segment_path,
                '-y'
            ]

            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            if result.returncode != 0:
                return {
                    'status': 'error',
                    'message': f'Segment {i} extraction failed: {result.stderr.decode("utf-8", errors="ignore")}'
                }

            segment_files.append(segment_path)

        # Step 2 - write concat list
        concat_list = os.path.join(temp_dir, 'concat_list.txt')
        # UTF-8 and escaped quotes, so user names like O'Brien or non-English
        # names in the temp folder path do not break the merge step.
        with open(concat_list, 'w', encoding='utf-8') as f:
            for seg in segment_files:
                escaped = seg.replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")

        # Step 3 - merge all segments into output file
        command = [
            find_tool('ffmpeg'),
            '-f', 'concat',
            '-safe', '0',
            '-i', concat_list,
            '-c', 'copy',
            output_path,
            '-y'
        ]

        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if result.returncode != 0:
            return {
                'status': 'error',
                'message': f'Concat failed: {result.stderr.decode("utf-8", errors="ignore")}'
            }

        return {
            'status': 'ok',
            'output': output_path,
            'extra_removed_seconds': round(extra_removed, 2)
        }

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def build_output_path(video_path):
    base, ext = os.path.splitext(video_path)
    # Strip existing _filtered suffix before adding new one
    if base.endswith('_filtered'):
        base = base[:-9]
    return f"{base}_filtered{ext}"


if __name__ == '__main__':
    video_path = sys.argv[1]
    keep_segments_file = sys.argv[2]

    with open(keep_segments_file, 'r') as f:
        data = json.load(f)

    keep_segments = data if isinstance(data, list) else data.get('keep_segments', [])
    output_path = build_output_path(video_path)

    result = cut_video(video_path, keep_segments, output_path)