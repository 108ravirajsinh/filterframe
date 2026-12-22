import sys
import os
import subprocess
import json
import tempfile
from tools import find_tool

def extract_frames(video_path, fps=1):
    # Create unique temp folder for this run
    temp_dir = tempfile.mkdtemp(prefix='filterframe_')
    
    command = [
        find_tool('ffmpeg'),
        '-i', video_path,
        '-vf', f'fps={fps}',
        '-q:v', '2',
        os.path.join(temp_dir, 'frame_%04d.jpg'),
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
    
    if result.returncode != 0:
            stderr = result.stderr.decode('utf-8', errors='ignore')
            error_lines = [
                l.strip() for l in stderr.split('\n')
                if any(word in l for word in ['Error', 'Invalid', 'No such', 'Failed']) and 'configuration' not in l
                ]
            error_msg = error_lines[-1] if error_lines else 'FFmpeg failed to process this file'
            return {
        'status': 'error',
        'message': error_msg
    }
    
    frames = sorted([
        os.path.join(temp_dir, f)
        for f in os.listdir(temp_dir)
        if f.endswith('.jpg')
    ])
    
    return {
        'status': 'ok',
        'temp_dir': temp_dir,
        'frame_count': len(frames),
        'frames': frames
    }

if __name__ == '__main__':
    video_path = sys.argv[1]
    result = extract_frames(video_path)