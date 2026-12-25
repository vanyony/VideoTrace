"""Flag suspicious ranges for human review. Frames are zero based."""
import argparse
import json
from itertools import groupby
from pathlib import Path

import cv2
import numpy as np


def ranges(indices, minimum=1):
    out = []
    for _, group in groupby(enumerate(indices), lambda x: x[1] - x[0]):
        items = [int(i) for _, i in group]
        if len(items) >= minimum:
            out.append([items[0], items[-1]])
    return out


def inspect(path):
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[:2] not in [(540,960),(544,960)]:
                raise ValueError('unexpected dimensions')
            height = frame.shape[0]; frames.append(cv2.resize(frame, (288, 162), interpolation=cv2.INTER_AREA))
    finally:
        cap.release()
    if len(frames) != 192 or abs(fps-24) > .01:
        raise ValueError(f'incomplete decode: {len(frames)} frames at {fps} fps')
    small = np.stack(frames).astype(np.int16)
    delta = np.abs(np.diff(small, axis=0)).mean(axis=(1,2,3))
    spikes = []
    for i, change in enumerate(delta):
        local = np.median(delta[max(0,i-5):i+6])
        if change > max(1.5, local * 4):
            spikes.append(i+1)
    dark = np.percentile(small,99.9,axis=(1,2,3)) < 8
    stats = dict(height=height,frames=len(frames), fps=fps, dark=ranges(np.flatnonzero(dark)),
                 still=ranges(np.flatnonzero(delta < .07)+1, 8), jumps=spikes,
                 peak_change_frame=int(delta.argmax()+1))
    path.with_suffix('.qc.json').write_text(json.dumps(stats,indent=2))
    samples = sorted(set(list(range(0,192,8))+[191]+spikes))
    tiles = []
    for i in samples:
        tile = frames[i].copy()
        cv2.putText(tile,str(i),(5,15),cv2.FONT_HERSHEY_SIMPLEX,.42,(255,255,255),1,cv2.LINE_AA)
        tiles.append(tile)
    tiles.extend([np.zeros_like(tile)]*((-len(tiles))%5))
    if not cv2.imwrite(str(path.with_suffix('.qc.jpg')),np.vstack([np.hstack(tiles[i:i+5]) for i in range(0,len(tiles),5)])):
        raise IOError('contact sheet failed')
    return stats


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    print(inspect(parser.parse_args().path))
