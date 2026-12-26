"""Whole-frame classifier: scores a frame from 0 (normal) to 1 (nsfw).

Runs Falconsai/nsfw_image_detection (Apache-2.0), converted to ONNX by
convert_classifier.py. Needs only numpy, opencv and onnxruntime, which the
sidecar already ships. No PyTorch.
"""
import os

import cv2
import numpy as np
import onnxruntime

MODEL_FILE = 'nsfw_classifier.onnx'
SIZE = 224


def load_image(path):
    """Read an image as BGR. cv2.imread fails on Windows when the path has
    non-English letters (for example in the user name), this does not."""
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f'Could not read frame: {path}')
    return image


_weights = {}


def _resize_weights(source, target):
    """Weights of a bilinear resize with smoothing, the way Pillow does it.
    The model was trained on images resized like this, and cv2.resize is
    different enough to change scores."""
    key = (source, target)
    if key not in _weights:
        scale = source / target
        support = max(scale, 1.0)
        centers = (np.arange(target) + 0.5) * scale
        distance = np.abs(np.arange(source)[None, :] + 0.5 - centers[:, None])
        w = np.maximum(0.0, 1.0 - distance / support)
        _weights[key] = (w / w.sum(axis=1, keepdims=True)).astype(np.float32)
    return _weights[key]


def preprocess(image):
    """BGR uint8 image -> 1x3x224x224 float input."""
    rgb = image[:, :, ::-1].astype(np.float32)
    height, width = rgb.shape[:2]
    rgb = np.tensordot(rgb, _resize_weights(width, SIZE), axes=(1, 1))      # h, 3, 224
    rgb = np.tensordot(_resize_weights(height, SIZE), rgb, axes=(1, 0))     # 224, 3, 224
    rgb = np.clip(np.rint(rgb), 0, 255) / 127.5 - 1.0
    return rgb.transpose(1, 0, 2)[None].astype(np.float32)


class FrameClassifier:
    def __init__(self, model_path=None):
        if model_path is None:
            here = os.path.dirname(os.path.abspath(__file__))
            model_path = os.path.join(here, 'models', MODEL_FILE)
        if not os.path.isfile(model_path):
            raise FileNotFoundError(f'Classifier model is missing: {model_path}')
        self.session = onnxruntime.InferenceSession(
            model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name

    def score(self, image):
        logits = self.session.run(None, {self.input_name: preprocess(image)})[0][0]
        e = np.exp(logits - logits.max())
        return float(e[1] / e.sum())
