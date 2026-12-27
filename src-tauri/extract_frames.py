import os
import re
import subprocess
import sys

from temp_folders import delete_temp_folder, make_temp_folder
from tools import find_tool

# A longer time without a new picture counts as a hole.
MAX_GAP_SECONDS = 1.5


def read_frame_times(path):
    """Times, in seconds, of every picture FFmpeg could really read."""
    times = []
    try:
        with open(path, encoding='utf-8', errors='ignore') as f:
            for line in f:
                try:
                    times.append(float(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return times


def find_unread_seconds(times):
    """Total length of the holes between pictures."""
    previous = 0.0
    unread = 0.0
    for t in times:
        if t - previous > MAX_GAP_SECONDS:
            unread += t - previous
        previous = max(previous, t)
    return unread


def extract_frames(video_path, fps=1):
    # Unique temp folder for this run
    temp_dir = make_temp_folder()
    try:
        result = _extract(video_path, fps, temp_dir)
    except BaseException:
        delete_temp_folder(temp_dir)
        raise
    if result['status'] == 'error':
        delete_temp_folder(temp_dir)
    return result


def _extract(video_path, fps, temp_dir):
    times_path = os.path.join(temp_dir, 'times.txt')

    # The first output is the pictures to check. The second only writes down the
    # time of every picture in the video: the fps filter fills holes by repeating
    # the last good picture, so the number of pictures does not show damage.
    command = [
        find_tool('ffmpeg'),
        '-loglevel', 'level+info',
        '-i', video_path,
        '-filter_complex', f'[0:v:0]split[a][b];[a]fps={fps}[frames]',
        '-map', '[frames]',
        '-q:v', '2',
        os.path.join(temp_dir, 'frame_%06d.jpg'),
        '-map', '[b]',
        '-fps_mode', 'passthrough',
        '-stats_enc_pre', times_path,
        '-stats_enc_pre_fmt', '{t}',
        '-f', 'null', '-',
        '-y'
    ]

    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=600
        )
    except subprocess.TimeoutExpired:
        return {
            'status': 'error',
            'message': 'Frame extraction timed out. Video may be too long or corrupted.'
        }

    stderr = result.stderr.decode('utf-8', errors='ignore')

    if result.returncode != 0:
        error_lines = [
            l.strip() for l in stderr.split('\n')
            if any(word in l for word in ['Error', 'Invalid', 'No such', 'Failed']) and 'configuration' not in l
        ]
        error_msg = error_lines[-1] if error_lines else 'FFmpeg failed to process this file'
        return {
            'status': 'error',
            'message': re.sub(r'\[(error|fatal|warning|info)\] ', '', error_msg)
        }

    frames = sorted([
        os.path.join(temp_dir, f)
        for f in os.listdir(temp_dir)
        if f.endswith('.jpg')
    ])

    times = read_frame_times(times_path)
    # A hole without any error is normal: some screen recordings and slide shows
    # store no new picture while nothing moves.
    has_errors = '[error]' in stderr or '[fatal]' in stderr
    unread = find_unread_seconds(times) if has_errors else 0.0

    return {
        'status': 'ok',
        'temp_dir': temp_dir,
        'frame_count': len(frames),
        'frames': frames,
        'unread_seconds': unread
    }


if __name__ == '__main__':
    print(extract_frames(sys.argv[1]))
