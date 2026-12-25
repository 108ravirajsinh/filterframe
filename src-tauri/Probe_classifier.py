r"""Test a whole-frame image classifier (default: Falconsai/nsfw_image_detection)
on a video, the same way probe_window.py tests NudeNet.

Run from src-tauri\ inside a SEPARATE venv (it needs torch, which must never
go into the sidecar venv or the PyInstaller build):

    python probe_classifier.py .\test-videos\some_video.mkv
    python probe_classifier.py .\test-videos\some_video.mkv --window 7:00-7:40

First run downloads the model from Hugging Face (needs internet).
Each frame gets one score: the model's probability for its "nsfw" label.
"""
import argparse
import shutil
import sys
import time

THRESHOLDS = [0.9, 0.7, 0.5, 0.3, 0.1]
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


def score_frames(frames, fps, scorer, batch_size):
    """scorer(list_of_paths) -> list of probabilities. Returns {timestamp: probability}."""
    scores = {}
    for start in range(0, len(frames), batch_size):
        chunk = frames[start:start + batch_size]
        for offset, p in enumerate(scorer(chunk)):
            scores[(start + offset) / fps] = p
    return scores


def report(scores, fps):
    step = 1.0 / fps
    for th in THRESHOLDS:
        hit = {t for t, s in scores.items() if s >= th}
        ranges = merge_ranges(hit, step)
        print(f'\nscore >= {th}: {len(hit)} of {len(scores)} frames in {len(ranges)} range(s)')
        shown = ranges[:MAX_RANGES_SHOWN]
        print('  ' + ', '.join(f'{fmt(a)}-{fmt(b + step)}' for a, b in shown)
              + (f'  ... +{len(ranges) - MAX_RANGES_SHOWN} more' if len(ranges) > MAX_RANGES_SHOWN else ''))


def report_window(scores, window):
    print('\nScore for every second in the window:')
    for t in sorted(scores):
        if window[0] <= t <= window[1]:
            bar = '#' * int(round(scores[t] * 20))
            print(f'  {fmt(t)}  {scores[t]:.2f}  {bar}')


def load_scorer(model_name):
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor, AutoModelForImageClassification

    processor = AutoImageProcessor.from_pretrained(model_name)
    model = AutoModelForImageClassification.from_pretrained(model_name)
    model.eval()
    labels = model.config.id2label
    print('model labels:', labels)
    nsfw_ids = [i for i, name in labels.items() if 'nsfw' in str(name).lower()]
    if len(nsfw_ids) != 1:
        raise SystemExit('Could not pick the "nsfw" label from the list above. '
                         'Tell me what the labels are and I will adjust the script.')
    nsfw_id = int(nsfw_ids[0])

    def scorer(paths):
        images = [Image.open(p).convert('RGB') for p in paths]
        inputs = processor(images=images, return_tensors='pt')
        with torch.no_grad():
            logits = model(**inputs).logits
        return torch.softmax(logits, dim=-1)[:, nsfw_id].tolist()

    return scorer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--fps', type=float, default=1)
    ap.add_argument('--model', default='Falconsai/nsfw_image_detection',
                    help='Hugging Face model name or a local folder')
    ap.add_argument('--batch', type=int, default=8)
    ap.add_argument('--window', default=None, help='e.g. 7:00-7:40 : list the score of every second')
    args = ap.parse_args()

    from extract_frames import extract_frames
    extraction = extract_frames(args.video, args.fps)
    if extraction['status'] == 'error':
        print('error:', extraction['message'])
        return 1
    try:
        scorer = load_scorer(args.model)
        frames = extraction['frames']
        print(f'{len(frames)} frames at {args.fps} fps ...')
        t0 = time.time()
        scores = score_frames(frames, args.fps, scorer, args.batch)
        elapsed = time.time() - t0
        print(f'classifier time: {elapsed:.1f} s total, {elapsed / max(1, len(frames)) * 1000:.0f} ms per frame')
        report(scores, args.fps)
        if args.window:
            a, b = args.window.split('-', 1)
            report_window(scores, (parse_time(a), parse_time(b)))
    finally:
        shutil.rmtree(extraction['temp_dir'], ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())