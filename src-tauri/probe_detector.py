r"""Show how detection changes with the confidence threshold.

Run from src-tauri\ with your venv active:
    python probe_window.py .\test-videos\some_video.mkv
    python probe_window.py .\test-videos\some_video.mkv --fps 2
    python probe_window.py .\test-videos\some_video.mkv --model C:\path\640m.onnx --res 640
    python probe_window.py .\test-videos\some_video.mkv --window 7:00-7:20
        (also lists EVERY class the model sees, with scores, for each second in that window)

Detection runs once per frame, then each threshold is applied afterwards,
so this costs the same as one normal analysis.
"""
import argparse
import shutil
import sys

from nudenet import NudeDetector
from analyze_frames import FLAGGED_CLASSES
from extract_frames import extract_frames

THRESHOLDS = [0.6, 0.5, 0.4, 0.3, 0.2]
MAX_RANGES_SHOWN = 40


def fmt(seconds):
    m, s = divmod(int(seconds), 60)
    return f'{m}:{s:02d}'


def parse_time(text):
    """'7:04' -> 424.0, '90' -> 90.0"""
    if ':' in text:
        m, sec = text.split(':', 1)
        return int(m) * 60 + float(sec)
    return float(text)


def merge_ranges(times, step):
    """Join timestamps that are one sampling step apart into [start, end] ranges."""
    ranges = []
    for t in sorted(times):
        if ranges and t - ranges[-1][1] <= step * 1.5:
            ranges[-1][1] = t
        else:
            ranges.append([t, t])
    return ranges


def best_scores(frames, fps, detector, window=None, window_hits=None):
    """For each frame: highest score among the flagged classes (0 if none).

    If `window` is (start, end) seconds, every detection of ANY class seen in
    that window is also stored in `window_hits` (timestamp -> list of results).
    """
    scores = {}
    for i, frame_path in enumerate(frames):
        t = i / fps
        best = 0.0
        results = detector.detect(frame_path)
        for r in results:
            if r['class'] in FLAGGED_CLASSES and r['score'] > best:
                best = r['score']
        scores[t] = best
        if window is not None and window[0] <= t <= window[1]:
            window_hits[t] = results
    return scores


def report_window(window_hits, min_score):
    print('\nEvery class the model sees in the window (score >= %.2f):' % min_score)
    for t in sorted(window_hits):
        seen = sorted((r for r in window_hits[t] if r['score'] >= min_score),
                      key=lambda r: -r['score'])[:5]
        text = ', '.join(f"{r['class']}:{r['score']:.2f}" for r in seen) or '(nothing above %.2f)' % min_score
        print(f'  {fmt(t)}  {text}')
    print('  (a class listed first that is not one of the flagged classes is why it did not trigger)')


def report(scores, fps):
    step = 1.0 / fps
    base = {t for t, s in scores.items() if s >= THRESHOLDS[0]}
    for th in THRESHOLDS:
        hit = {t for t, s in scores.items() if s >= th}
        ranges = merge_ranges(hit, step)
        extra = len(hit - base)
        print(f'\nthreshold {th}: {len(hit)} flagged frames in {len(ranges)} range(s)'
              + (f'  (+{extra} vs {THRESHOLDS[0]})' if th != THRESHOLDS[0] else ''))
        shown = ranges[:MAX_RANGES_SHOWN]
        print('  ' + ', '.join(f'{fmt(a)}-{fmt(b + step)}' for a, b in shown)
              + (f'  ... +{len(ranges) - MAX_RANGES_SHOWN} more' if len(ranges) > MAX_RANGES_SHOWN else ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--fps', type=float, default=1)
    ap.add_argument('--model', default=None, help='path to an .onnx model (e.g. 640m.onnx)')
    ap.add_argument('--res', type=int, default=320, help='inference resolution of that model')
    ap.add_argument('--window', default=None, help='e.g. 7:00-7:20 : list all classes seen in that time range')
    ap.add_argument('--min', type=float, default=0.05, help='lowest score shown in the window listing')
    args = ap.parse_args()

    extraction = extract_frames(args.video, args.fps)
    if extraction['status'] == 'error':
        print('error:', extraction['message'])
        return 1
    try:
        detector = NudeDetector(model_path=args.model, inference_resolution=args.res) if args.model \
            else NudeDetector()
        print(f"{len(extraction['frames'])} frames at {args.fps} fps "
              f"({'custom model' if args.model else 'bundled 320n model'}) ...")
        window = None
        window_hits = {}
        if args.window:
            a, b = args.window.split('-', 1)
            window = (parse_time(a), parse_time(b))
        scores = best_scores(extraction['frames'], args.fps, detector, window, window_hits)
        report(scores, args.fps)
        if window:
            report_window(window_hits, args.min)
    finally:
        shutil.rmtree(extraction['temp_dir'], ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())