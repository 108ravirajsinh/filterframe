import sys
import os
import json

from build_segments import group_timestamps, invert_segments, filter_keep_segments, get_video_duration
from cut_video import cut_video, build_output_path


def print_progress(stage, done, total):
    # One JSON line per step. The app reads these while the analysis runs.
    print(json.dumps({'status': 'progress', 'stage': stage, 'done': done, 'total': total}), flush=True)


def clock(seconds):
    return f'{int(seconds) // 60}:{int(seconds) % 60:02d}'


def unread_warning(checked_seconds, duration):
    """FFmpeg can give up partway through a damaged file without failing. Say so,
    or the app would call a video clean after seeing only part of it."""
    missing = duration - checked_seconds
    if missing <= max(3, duration * 0.02):
        return None
    return (f'Only {clock(checked_seconds)} of {clock(duration)} could be checked. '
            'The rest may be damaged, or have sound but no picture. '
            'Do not treat this video as clean.')


def handle_analyze(video_path, on_progress=None):
    if not os.path.exists(video_path):
        return {'status': 'error', 'message': f'File not found: {video_path}'}

    # Loaded only here. The detectors are slow to load, and the quick length
    # check before an analysis does not need them.
    from analyze_frames import analyze_video

    analysis = analyze_video(video_path, on_progress=on_progress)
    if analysis['status'] == 'error':
        return analysis

    flagged_timestamps = analysis['flagged_timestamps']

    if not os.path.exists(video_path):
        return {'status': 'error', 'message': 'Video file was moved or deleted during analysis'}

    duration = get_video_duration(video_path)
    flagged_segments = group_timestamps(flagged_timestamps)
    # The padding can push the last segment past the end of the video.
    for seg in flagged_segments:
        seg['end'] = min(seg['end'], round(duration, 2))
    keep_segments = invert_segments(flagged_segments, duration)
    keep_segments = filter_keep_segments(keep_segments)

    return {
        'status': 'ok',
        'video': video_path,
        'video_duration': round(duration, 2),
        'frames_analyzed': analysis['frames_analyzed'],
        'flagged_count': analysis['flagged_count'],
        'flagged_segments': flagged_segments,
        'keep_segments': keep_segments,
        'warning': unread_warning(analysis['frames_analyzed'], duration)
    }


def handle_cut(video_path, keep_segments):
    if not os.path.exists(video_path):
        return {'status': 'error', 'message': f'File not found: {video_path}'}

    if not keep_segments:
        return {'status': 'error', 'message': 'No keep segments provided'}

    output_path = build_output_path(video_path)
    return cut_video(video_path, keep_segments, output_path)


if __name__ == '__main__':
    try:
        if len(sys.argv) < 3:
            sys.exit(1)

        command = sys.argv[1]
        video_path = sys.argv[2]

        if command == 'duration':
            if not os.path.exists(video_path):
                result = {'status': 'error', 'message': f'File not found: {video_path}'}
            else:
                try:
                    duration = get_video_duration(video_path)
                    result = {'status': 'ok', 'duration': round(duration, 2)}
                except ValueError as e:
                    result = {'status': 'error', 'message': str(e)}

        elif command == 'analyze':
            # Without --progress the only output is the final result.
            show = '--progress' in sys.argv[3:]
            result = handle_analyze(video_path, print_progress if show else None)

        elif command == 'cut':
            if len(sys.argv) < 4:
                result = {'status': 'error', 'message': 'cut command requires segments JSON'}
            else:
                keep_segments = json.loads(sys.argv[3])
                result = handle_cut(video_path, keep_segments)
        else:
            result = {'status': 'error', 'message': f'Unknown command: {command}'}

        print(json.dumps(result))
        sys.stdout.flush()

    except Exception as e:
        print(json.dumps({'status': 'error', 'message': f'Unexpected error: {str(e)}'}))
        sys.stdout.flush()
        sys.exit(1)
