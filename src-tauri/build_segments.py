import sys
import json

def group_timestamps(flagged_timestamps, gap_seconds=8.0, padding=0.5):
    if not flagged_timestamps:
        return []

    times = sorted([t['timestamp'] for t in flagged_timestamps])

    segments = []
    start = times[0]
    end = times[0]

    for t in times[1:]:
        if t - end <= gap_seconds:
            end = t
        else:
            segments.append([start, end])
            start = t
            end = t
    segments.append([start, end])

    padded = [
        [max(0, s[0] - padding), s[1] + padding]
        for s in segments
    ]

    return padded

def filter_keep_segments(keep_segments, min_duration=3.0):
    return [
        s for s in keep_segments
        if s[1] - s[0] >= min_duration
    ]

def invert_segments(flagged_segments, video_duration):
    keep = []
    cursor = 0.0

    for seg in flagged_segments:
        if cursor < seg[0]:
            keep.append([round(cursor, 2), round(seg[0], 2)])
        cursor = seg[1]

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
    info = json.loads(result.stdout)
    return float(info['format']['duration'])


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