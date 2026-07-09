import sys
import json

def group_timestamps(flagged_timestamps, gap_seconds=8.0, padding=2.0):
    if not flagged_timestamps:
        return []

    sorted_timestamps = sorted(flagged_timestamps, key=lambda x: x['timestamp'])
    segments = []
    current_group = [sorted_timestamps[0]]

    for ts in sorted_timestamps[1:]:
        if ts['timestamp'] - current_group[-1]['timestamp'] <= gap_seconds:
            current_group.append(ts)
        else:
            segments.append(current_group)
            current_group = [ts]
    segments.append(current_group)

    result = []
    for group in segments:
        start = max(0, group[0]['timestamp'] - padding)
        end = group[-1]['timestamp'] + padding
        classes = list(set(
            d['class']
            for ts in group
            for d in ts['detections']
        ))
        result.append({
            'start': round(start, 2),
            'end': round(end, 2),
            'classes': classes
        })

    return result

def filter_keep_segments(keep_segments, min_duration=3.0):
    return [
        s for s in keep_segments
        if s[1] - s[0] >= min_duration
    ]

def invert_segments(flagged_segments, video_duration):
    keep = []
    cursor = 0.0

    for seg in flagged_segments:
        if cursor < seg['start']:
            keep.append([round(cursor, 2), round(seg['start'], 2)])
        cursor = seg['end']

    if cursor < video_duration:
        keep.append([round(cursor, 2), round(video_duration, 2)])

    return keep

def get_video_duration(video_path):
    import subprocess
    result = subprocess.run(
        [
            'ffprobe', '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'json',
            video_path
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    if result.returncode != 0:
        raise ValueError('Could not read video — file may be missing or corrupted')

    try:
        info = json.loads(result.stdout)
        return float(info['format']['duration'])
    except (KeyError, ValueError, json.JSONDecodeError):
        raise ValueError('Could not read video duration — file may be missing or corrupted')


if __name__ == '__main__':
    video_path = sys.argv[1]
    timestamps_file = sys.argv[2]

    with open(timestamps_file, 'r') as f:
        flagged_timestamps = json.load(f)

    duration = get_video_duration(video_path)
    flagged_segments = group_timestamps(flagged_timestamps)
    keep_segments = invert_segments(flagged_segments, duration)
    keep_segments = filter_keep_segments(keep_segments)

    print(json.dumps({
        'status': 'ok',
        'video_duration': round(duration, 2),
        'flagged_segments': flagged_segments,
        'flagged_segment_count': len(flagged_segments),
        'keep_segments': keep_segments,
        'keep_segment_count': len(keep_segments)
    }, indent=2))