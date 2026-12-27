import sys

from nudenet import NudeDetector
from classifier import FrameClassifier, load_image
from decide import FLAGGED_CLASSES, decide  # FLAGGED_CLASSES is used by the test scripts
from extract_frames import extract_frames
from temp_folders import delete_temp_folder


def analyze_video(video_path, fps=1, on_progress=None):
    """on_progress(stage, done, total) is called as the work moves along."""
    report = on_progress or (lambda stage, done, total: None)

    # Step 1 - extract frames
    report('reading', 0, 0)
    extraction = extract_frames(video_path, fps)
    if extraction['status'] == 'error':
        return extraction

    temp_dir = extraction['temp_dir']
    frames = extraction['frames']

    try:
        # Step 2 - run both detectors on each frame
        detector = NudeDetector()
        classifier = FrameClassifier()
        scored = []
        report('checking', 0, len(frames))
        for i, frame_path in enumerate(frames):
            image = load_image(frame_path)
            scored.append((i / fps, detector.detect(image), classifier.score(image)))
            report('checking', i + 1, len(frames))

        # Step 3 - decide which seconds to flag
        flagged_timestamps = decide(scored)

        return {
            'status': 'ok',
            'video': video_path,
            'frames_analyzed': len(frames),
            'flagged_count': len(flagged_timestamps),
            'flagged_timestamps': flagged_timestamps,
            'unread_seconds': extraction['unread_seconds']
        }

    finally:
        # Always clean up temp frames
        delete_temp_folder(temp_dir)


if __name__ == '__main__':
    print(analyze_video(sys.argv[1]))
