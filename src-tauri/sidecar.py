import sys
import os
import json

script_dir = os.path.dirname(os.path.abspath(__file__))
venv_packages = os.path.join(script_dir, 'venv', 'Lib', 'site-packages')
sys.path.insert(0, venv_packages)

from analyze_frames import analyze_video
from build_segments import group_timestamps, invert_segments, filter_keep_segments, get_video_duration
from cut_video import cut_video, build_output_path


def handle_analyze(video_path):
    if not os.path.exists(video_path):
        return {'status': 'error', 'message': f'File not found: {video_path}'}

    analysis = analyze_video(video_path)
    if analysis['status'] == 'error':
        return analysis

    flagged_timestamps = analysis['flagged_timestamps']

    if not os.path.exists(video_path):
        return {'status': 'error', 'message': 'Video file was moved or deleted during analysis'}

    duration = get_video_duration(video_path)
    flagged_segments = group_timestamps(flagged_timestamps)
    keep_segments = invert_segments(flagged_segments, duration)
    keep_segments = filter_keep_segments(keep_segments)

    return {
        'status': 'ok',
        'video': video_path,
        'video_duration': round(duration, 2),
        'frames_analyzed': analysis['frames_analyzed'],
        'flagged_count': analysis['flagged_count'],
        'flagged_segments': flagged_segments,
        'keep_segments': keep_segments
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
            result = handle_analyze(video_path)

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