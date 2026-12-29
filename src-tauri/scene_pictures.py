"""Small pictures for rows that rest on only one reason.

Those rows are often wrong, so the user has to look before choosing. The pictures
are returned as text inside the result and never saved as files.
"""
import base64

import cv2

from classifier import load_image

LONGEST_SIDE = 320
JPEG_QUALITY = 70


def pick_moments(flagged):
    """The first, the highest-scoring and the last flagged second of a row.
    Fewer than three when these are the same second."""
    best = max(flagged, key=lambda f: max(d['confidence'] for d in f['detections']))
    return sorted({flagged[0]['timestamp'], best['timestamp'], flagged[-1]['timestamp']})


def small_picture(frame_path):
    """The frame as a small JPEG in text form, or None if it cannot be made."""
    try:
        image = load_image(frame_path)
        height, width = image.shape[:2]
        scale = min(1.0, LONGEST_SIDE / max(height, width))
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        ok, jpeg = cv2.imencode('.jpg', cv2.resize(image, size, interpolation=cv2.INTER_AREA),
                                [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    except (OSError, ValueError, cv2.error):
        return None  # a missing picture must not cost the user the whole analysis
    return base64.b64encode(jpeg.tobytes()).decode('ascii') if ok else None


def mark_rows_to_check(segments, flagged_timestamps, frames, fps):
    """Add 'please_check' to every row, and 'pictures' to the rows that need a look.
    Nothing else about a row changes."""
    for seg in segments:
        seg['please_check'] = len(seg['classes']) == 1
        if not seg['please_check']:
            continue
        # Rows never overlap, so the times alone tell which seconds belong here.
        flagged = [f for f in flagged_timestamps if seg['start'] <= f['timestamp'] <= seg['end']]
        seg['pictures'] = []
        for time in pick_moments(flagged):
            image = small_picture(frames[round(time * fps)])
            if image:
                seg['pictures'].append({'time': time, 'image': image})
