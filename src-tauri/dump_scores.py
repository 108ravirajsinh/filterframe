r"""Save both detectors' scores for every second of the test videos.

Run from src-tauri\ with the venv active:
    python dump_scores.py

Writes one small .csv per video to src-tauri\scores\ . Only numbers and
detector labels are saved, no pictures.
"""
import csv
import glob
import os
import shutil
import sys
import time

import extract_frames as ef
from analyze_frames import FLAGGED_CLASSES
from classifier import FrameClassifier, load_image
from nudenet import NudeDetector

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEOS = ['nude2.mp4', 'fullnude.mkv', 'beach2.mp4', 'swimsuit1.mp4', 'fullcloth.mp4']
FIELDS = ['second', 'body_part', 'body_part_score', 'covered', 'covered_score', 'whole_frame_score']


def best(results, wanted):
    hits = [r for r in results if wanted(r['class'])]
    if not hits:
        return '', 0.0
    top = max(hits, key=lambda r: r['score'])
    return top['class'], round(float(top['score']), 3)


def dump(video, label, detector, classifier):
    extraction = ef.extract_frames(video, 1)
    if extraction['status'] == 'error':
        print(f'  skipped: {extraction["message"]}')
        return
    name = os.path.splitext(os.path.basename(video))[0]
    out = os.path.join(HERE, 'scores', f'{name}_{label}.csv')
    frames, start = extraction['frames'], time.time()
    try:
        with open(out + '.part', 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            for i, path in enumerate(frames):
                image = load_image(path)
                results = detector.detect(image)
                exposed = best(results, lambda c: c in FLAGGED_CLASSES)
                other = best(results, lambda c: c not in FLAGGED_CLASSES and not c.startswith('FACE'))
                writer.writerow([i, *exposed, *other, round(classifier.score(image), 4)])
                if i % 25 == 0 or i == len(frames) - 1:
                    print(f'\r  {i + 1} of {len(frames)}', end='', flush=True)
        os.replace(out + '.part', out)
        print(f'  done in {time.time() - start:.0f} s')
    finally:
        shutil.rmtree(extraction['temp_dir'], ignore_errors=True)


def main():
    os.makedirs(os.path.join(HERE, 'scores'), exist_ok=True)
    bundled = glob.glob(os.path.join(HERE, 'binaries', 'ffmpeg-*'))
    if not bundled:
        print('No ffmpeg in src-tauri\\binaries. Run build_sidecar.ps1 first.')
        return 1
    system = shutil.which('ffmpeg')
    detector, classifier = NudeDetector(), FrameClassifier()
    jobs = [(v, 'app', bundled[0]) for v in VIDEOS]
    if system:
        jobs.insert(1, ('nude2.mp4', 'system', system))   # shows how much the FFmpeg version matters
    for video, label, ffmpeg in jobs:
        path = os.path.join(HERE, 'test-videos', video)
        print(f'{video} ({label} ffmpeg)')
        if not os.path.isfile(path):
            print('  not found, skipped')
            continue
        ef.find_tool = lambda name, tool=ffmpeg: tool
        dump(path, label, detector, classifier)
    print('Finished. The files are in src-tauri\\scores.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
