"""Turn the scores of both detectors into flagged seconds.

Tuned on five test videos with scenes marked by hand. Three steps:
  1. A body part above its cutoff, or a high whole-frame score, flags a frame.
  2. A whole-frame score is ignored when the body-part model mainly sees a
     covered chest and nothing exposed. Clothed close-ups fooled the classifier.
  3. Weaker whole-frame scores count too, but only inside a scene that already
     has several strong ones. This catches scene edges without flagging
     ordinary beach footage.
"""
FLAGGED_CLASSES = [
    'FEMALE_GENITALIA_EXPOSED',
    'FEMALE_BREAST_EXPOSED',
    'MALE_GENITALIA_EXPOSED',
    'ANUS_EXPOSED',
    'BUTTOCKS_EXPOSED',
]

# Low on purpose: a false hit costs one click in the review screen, a miss
# leaves explicit footage in the output.
BODY_CUTOFF = 0.3

FRAME_CLASS = 'WHOLE_FRAME_MATCH'
FRAME_CUTOFF = 0.9
FRAME_WEAK_CUTOFF = 0.2
STRONG_NEEDED = 5         # strong whole-frame hits a scene needs before weak ones count
SCENE_GAP = 8.0           # seconds, same as group_timestamps in build_segments.py

COVERED_CLASS = 'FEMALE_BREAST_COVERED'
COVERED_CUTOFF = 0.3
FRAME_CERTAIN = 0.995     # at this score "covered" never overrules the classifier


def _looks_covered(results, frame_score):
    if frame_score >= FRAME_CERTAIN:
        return False
    others = [r for r in results
              if r['class'] not in FLAGGED_CLASSES and not r['class'].startswith('FACE')]
    if not others:
        return False
    top = max(others, key=lambda r: r['score'])
    return top['class'] == COVERED_CLASS and top['score'] >= COVERED_CUTOFF


def decide(frames):
    """frames: list of (timestamp, body part results, whole-frame score), in order.
    Returns [{'timestamp', 'detections'}] for the flagged ones."""
    flagged = {}          # index -> detections
    strong, weak = set(), set()
    for i, (_, results, frame_score) in enumerate(frames):
        body = [r for r in results if r['class'] in FLAGGED_CLASSES and r['score'] >= BODY_CUTOFF]
        if body:
            flagged[i] = list(body)
        if not body and _looks_covered(results, frame_score):
            continue
        if frame_score >= FRAME_CUTOFF:
            strong.add(i)
        elif frame_score >= FRAME_WEAK_CUTOFF:
            weak.add(i)

    scene, scenes = [], []
    for i in sorted(set(flagged) | strong | weak):
        if scene and frames[i][0] - frames[scene[-1]][0] > SCENE_GAP:
            scenes.append(scene)
            scene = []
        scene.append(i)
    if scene:
        scenes.append(scene)

    counted = set(strong)
    for scene in scenes:
        if sum(i in strong for i in scene) >= STRONG_NEEDED:
            counted.update(i for i in scene if i in weak)

    for i in counted:
        flagged.setdefault(i, []).append({'class': FRAME_CLASS, 'score': frames[i][2]})

    return [
        {
            'timestamp': round(frames[i][0], 2),
            'detections': [{'class': d['class'], 'confidence': round(float(d['score']), 3)}
                           for d in flagged[i]],
        }
        for i in sorted(flagged)
    ]
