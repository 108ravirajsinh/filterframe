import sys
import os
import json
import shutil

script_dir = os.path.dirname(os.path.abspath(__file__))
venv_packages = os.path.join(script_dir, 'venv', 'Lib', 'site-packages')
sys.path.insert(0, venv_packages)

from nudenet import NudeDetector
from classifier import FrameClassifier, load_image
from extract_frames import extract_frames

FLAGGED_CLASSES = [
    'FEMALE_GENITALIA_EXPOSED',
    'FEMALE_BREAST_EXPOSED',
    'MALE_GENITALIA_EXPOSED',
    'ANUS_EXPOSED',
    'BUTTOCKS_EXPOSED',
]

# Low on purpose: a false hit costs one click in the review screen, a miss
# leaves explicit footage in the output.
CONFIDENCE_THRESHOLD = 0.3

# The whole-frame classifier catches scenes where no body part is clearly
# visible. Its scores are nearly all-or-nothing, so a high cutoff costs little.
CLASSIFIER_THRESHOLD = 0.9
CLASSIFIER_CLASS = 'WHOLE_FRAME_MATCH'

def analyze_video(video_path, fps=1):
    # Step 1 - extract frames
    extraction = extract_frames(video_path, fps)
    if extraction['status'] == 'error':
        return extraction

    temp_dir = extraction['temp_dir']
    frames = extraction['frames']
    
    try:
        detector = NudeDetector()
        classifier = FrameClassifier()
        flagged_timestamps = []

        # Step 2 - run both detectors on each frame
        for i, frame_path in enumerate(frames):
            timestamp = i / fps  # frame index to seconds
            image = load_image(frame_path)
            results = detector.detect(image)

            hits = [
                r for r in results
                if r['class'] in FLAGGED_CLASSES
                and r['score'] >= CONFIDENCE_THRESHOLD
            ]

            frame_score = classifier.score(image)
            if frame_score >= CLASSIFIER_THRESHOLD:
                hits.append({'class': CLASSIFIER_CLASS, 'score': frame_score})

            if hits:
                flagged_timestamps.append({
                    'timestamp': round(timestamp, 2),
                    'detections': [
                        {
                            'class': h['class'],
                            'confidence': round(h['score'], 3)
                        }
                        for h in hits
                    ]
                })

        return {
            'status': 'ok',
            'video': video_path,
            'frames_analyzed': len(frames),
            'flagged_count': len(flagged_timestamps),
            'flagged_timestamps': flagged_timestamps
        }

    finally:
        # Always clean up temp frames
        shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == '__main__':
    video_path = sys.argv[1]
    result = analyze_video(video_path)