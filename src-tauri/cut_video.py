import sys
import os
import json
import subprocess
import tempfile
import shutil
from tools import find_tool

def cut_video(video_path, keep_segments, output_path):
    if not keep_segments:
      return {
        'status': 'error',
        'message': 'Nothing to keep — all content is flagged for removal. Remove some flagged segments before applying the filter.'
    }

    temp_dir = tempfile.mkdtemp(prefix='filterframe_cut_')
    segment_files = []

    try:
        # Step 1 - extract each keep segment as a separate file
        for i, segment in enumerate(keep_segments):
            start = segment[0]
            end = segment[1]
            segment_path = os.path.join(temp_dir, f'segment_{i:04d}.mp4')

            command = [
                find_tool('ffmpeg'),
                '-ss', str(start),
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
        with open(concat_list, 'w') as f:
            for seg in segment_files:
                f.write(f"file '{seg}'\n")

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
            'output': output_path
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