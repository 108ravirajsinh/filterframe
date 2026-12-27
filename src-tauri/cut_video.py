import sys
import os
import json
import subprocess
from bisect import bisect_left
from temp_folders import delete_temp_folder, make_temp_folder
from tools import find_tool

EPS = 0.001
MIN_PIECE_SECONDS = 0.5

# How far past the keyframe to ask FFmpeg to start. For anything but MP4 and MOV
# it quietly looks 0.13 s earlier when the video uses B-frames. That lands on the
# keyframe before, and brings back footage that must be cut. Every piece is
# checked afterwards, and the next value is tried if the piece is too long.
SEEK_OFFSETS = (0.15, 0.3, 0.6)
MAX_EXTRA_SECONDS = 0.3


def run_ffprobe(args):
    result = subprocess.run(
        [find_tool('ffprobe'), '-v', 'error', *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    if result.returncode != 0:
        raise ValueError('Could not read keyframes from the video')
    return result.stdout.decode('utf-8', errors='ignore')


def get_start_time(video_path):
    """Time stamp at which the video begins. Usually 0, but not always."""
    out = run_ffprobe(['-show_entries', 'format=start_time', '-of', 'csv=p=0', video_path])
    try:
        return float(out.strip())
    except ValueError:
        return 0.0


def get_picture_times(video_path):
    """(time, is_keyframe) of every picture, as written in the file."""
    out = run_ffprobe([
        '-select_streams', 'v:0',
        '-show_entries', 'packet=pts_time,dts_time,flags',
        '-of', 'compact=p=0',
        video_path
    ])
    pictures = []
    for line in out.splitlines():
        fields = dict(part.split('=', 1) for part in line.split('|') if '=' in part)
        t = fields.get('pts_time', 'N/A')
        if t == 'N/A':
            t = fields.get('dts_time', 'N/A')
        if t != 'N/A':
            pictures.append((float(t), 'K' in fields.get('flags', '')))
    return pictures


def get_keyframe_times(video_path):
    """Sorted times of every keyframe, in seconds from the start of the video.

    The flagged times and FFmpeg's -ss also count from the start of the video."""
    start_time = get_start_time(video_path)
    times = [t - start_time for t, is_key in get_picture_times(video_path) if is_key]
    if not times:
        raise ValueError('Could not find any keyframes in the video')
    return sorted(times)


def copy_piece(video_path, start, end, piece_path):
    """Copy start..end, where start is 0 or a keyframe. Returns an error or None."""
    if start <= EPS:
        offsets = (None,)
    elif os.path.splitext(video_path)[1].lower() in ('.mp4', '.mov'):
        offsets = (EPS, *SEEK_OFFSETS)
    else:
        offsets = SEEK_OFFSETS

    for offset in offsets:
        seek = [] if offset is None else ['-ss', str(round(start + offset, 3))]
        result = subprocess.run(
            [
                find_tool('ffmpeg'),
                *seek,
                '-to', str(end),
                '-i', video_path,
                '-c', 'copy',
                '-avoid_negative_ts', '1',
                piece_path,
                '-y'
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        if result.returncode != 0:
            return result.stderr.decode('utf-8', errors='ignore')

        # A piece that began too early is longer than it should be.
        times = [t for t, _ in get_picture_times(piece_path)]
        if not times or max(times) - min(times) <= end - start + MAX_EXTRA_SECONDS:
            return None

    return ('This video could not be cut safely: a flagged scene would have stayed in. '
            'No filtered copy was saved.')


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

    temp_dir = make_temp_folder('cut_')
    segment_files = []

    try:
        # Step 1 - extract each keep segment as a separate file
        for i, (start, end) in enumerate(snapped):
            segment_path = os.path.join(temp_dir, f'segment_{i:04d}.mp4')

            error = copy_piece(video_path, start, end, segment_path)
            if error:
                return {
                    'status': 'error',
                    'message': f'Segment {i} extraction failed: {error}'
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
        delete_temp_folder(temp_dir)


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