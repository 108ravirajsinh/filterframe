r"""Convert the whole-frame classifier to ONNX and check it still agrees.

Run once from src-tauri\ in the environment that has torch and transformers:
    pip install onnx onnxscript
    python convert_classifier.py .\test-videos\nude2.mp4 .\test-videos\beach2.mp4

Writes to src-tauri\models\ :
    nsfw_classifier_full.onnx   full size
    nsfw_classifier.onnx        half the size, the one the app ships
Then scores every frame of the given videos with all three versions and
compares them. Only numbers are printed.
"""
import argparse
import os
import shutil
import sys
import time

import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

from classifier import FrameClassifier, load_image, MODEL_FILE, SIZE

CUTOFF = 0.9
HERE = os.path.dirname(os.path.abspath(__file__))


class LogitsOnly(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, pixel_values):
        return self.model(pixel_values=pixel_values).logits


def check_expected(model, processor):
    """classifier.py hard-codes these, so stop if the model is different."""
    labels = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
    size = processor.size
    height = size['height'] if 'height' in size else size.height
    ok = (labels == {0: 'normal', 1: 'nsfw'} and height == SIZE
          and list(processor.image_mean) == [0.5] * 3 and list(processor.image_std) == [0.5] * 3
          and int(processor.resample) == 2 and abs(processor.rescale_factor * 255 - 1) < 1e-6)
    if not ok:
        raise SystemExit(f'Unexpected model settings, send this to Claude:\n{labels}\n{processor}')


def make_half(full_path, small_path):
    """Store the weights in 16 bits. They are turned back into 32 bits when the
    model loads, so the file is half the size at the same speed and scores."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper
    m = onnx.load(full_path)
    casts = []
    for t in m.graph.initializer:
        if t.data_type != TensorProto.FLOAT:
            continue
        weights = numpy_helper.to_array(t)
        if weights.size < 1000:
            continue
        name = t.name
        t.CopyFrom(numpy_helper.from_array(weights.astype(np.float16), name + '_half'))
        casts.append(helper.make_node('Cast', [name + '_half'], [name], to=TensorProto.FLOAT,
                                      name=name + '_cast'))
    nodes = casts + list(m.graph.node)
    del m.graph.node[:]
    m.graph.node.extend(nodes)
    # The exporter leaves shape notes that no longer match. They are optional.
    del m.graph.value_info[:]
    onnx.checker.check_model(m)
    onnx.save(m, small_path)


def convert(model, full_path, small_path):
    print('converting ...')
    torch.onnx.export(LogitsOnly(model).eval(), (torch.zeros(1, 3, SIZE, SIZE),), full_path,
                      input_names=['pixel_values'], output_names=['logits'],
                      dynamo=True, external_data=False, verbose=False)
    print('making the half-size version ...')
    make_half(full_path, small_path)
    for p in (full_path, small_path):
        print(f'  {os.path.basename(p)}: {os.path.getsize(p) / 1e6:.0f} MB')


def compare(video, model, processor, full, small):
    from extract_frames import extract_frames
    extraction = extract_frames(video, 1)
    if extraction['status'] == 'error':
        print(f'\n{video}: {extraction["message"]}')
        return
    rows, spent = [], [0.0, 0.0, 0.0]
    try:
        for path in extraction['frames']:
            t0 = time.perf_counter()
            inputs = processor(images=Image.open(path).convert('RGB'), return_tensors='pt')
            with torch.no_grad():
                a = torch.softmax(model(**inputs).logits, -1)[0, 1].item()
            t1 = time.perf_counter()
            b = full.score(load_image(path))
            t2 = time.perf_counter()
            c = small.score(load_image(path))
            t3 = time.perf_counter()
            rows.append((a, b, c))
            for i, d in enumerate((t1 - t0, t2 - t1, t3 - t2)):
                spent[i] += d
    finally:
        shutil.rmtree(extraction['temp_dir'], ignore_errors=True)
    s = np.array(rows)
    print(f'\n{os.path.basename(video)}: {len(s)} frames, cutoff {CUTOFF}')
    print(f'  {"version":<10}{"flagged":>8}{"missed":>8}{"extra":>7}{"avg diff":>10}{"max diff":>10}{"ms/frame":>10}')
    base = s[:, 0] >= CUTOFF
    for i, name in enumerate(('original', 'full', 'half')):
        hit, diff = s[:, i] >= CUTOFF, np.abs(s[:, i] - s[:, 0])
        print(f'  {name:<10}{hit.sum():>8}{(base & ~hit).sum():>8}{(hit & ~base).sum():>7}'
              f'{diff.mean():>10.3f}{diff.max():>10.3f}{spent[i] / len(s) * 1000:>10.0f}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('videos', nargs='*')
    ap.add_argument('--model', default='Falconsai/nsfw_image_detection')
    ap.add_argument('--compare-only', action='store_true', help='skip the conversion')
    args = ap.parse_args()
    processor = AutoImageProcessor.from_pretrained(args.model)
    model = AutoModelForImageClassification.from_pretrained(args.model).eval()
    check_expected(model, processor)
    out = os.path.join(HERE, 'models')
    os.makedirs(out, exist_ok=True)
    full_path = os.path.join(out, 'nsfw_classifier_full.onnx')
    small_path = os.path.join(out, MODEL_FILE)
    if not args.compare_only:
        convert(model, full_path, small_path)
    full, small = FrameClassifier(full_path), FrameClassifier(small_path)
    for video in args.videos:
        compare(video, model, processor, full, small)
    print('\nDone. Send the tables above to Claude.')


if __name__ == '__main__':
    sys.exit(main())
