import sys
import os
import subprocess
import json
import tempfile

def extract_frames(video_path, fps=1):
    # Create unique temp folder for this run
    temp_dir = tempfile.mkdtemp(prefix='filterframe_')
    
    command = [
        'ffmpeg',
        '-i', video_path,
        '-vf', f'fps={fps}',
        '-q:v', '2',
        os.path.join(temp_dir, 'frame_%04d.jpg'),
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
            'message': result.stderr.decode('utf-8', errors='ignore')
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
    print(json.dumps(result, indent=2))