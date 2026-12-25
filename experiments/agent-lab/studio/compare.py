"""Build synchronized comparison media without changing either source."""
from pathlib import Path
import subprocess

import cv2
import numpy as np
from inspect_video import inspect

root = Path(__file__).resolve().parent
out = root / 'runs' / 'comparison'
inputs = [root/'runs'/name/'final.mp4' for name in ('regression','gpt')]
labels = ['01    DeepSeek Flash  +  GLM review  /  assisted', '02    GPT  /  Codex agent']


def pairs():
    videos = [cv2.VideoCapture(str(p)) for p in inputs]
    try:
        for i in range(192):
            frames = [v.read()[1] for v in videos]
            if any(f is None or f.shape != (540,960,3) for f in frames):
                raise ValueError(f'Bad source frame {i}')
            yield i, frames
    finally:
        for v in videos:
            v.release()


def label(im, text, x, y, scale=.75, color=(233,233,233)):
    cv2.putText(im,text,(x,y),cv2.FONT_HERSHEY_SIMPLEX,scale,color,1,cv2.LINE_AA)


def main():
    for src in inputs:
        if src.parent.name=='gpt':
            print(inspect(src))
    out.mkdir(exist_ok=True)
    movie = out/'paired.mp4'
    cmd = ['docker','run','--rm','-i','--network=none','--read-only','--cap-drop=ALL',
           '--memory=1024m','--cpus=3','videotrace-lab:local','python','-c',
           'import imageio_ffmpeg as ff, os, sys; os.execv(ff.get_ffmpeg_exe(), ["ffmpeg"]+sys.argv[1:])','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24',
           '-s','1920x600','-r','24','-i','pipe:0','-an','-c:v','libx264','-crf','16',
           '-pix_fmt','yuv420p','-threads','3','-movflags','frag_keyframe+empty_moov','-f','mp4','pipe:1']
    canvas = np.full((600,1920,3),(25,20,16),np.uint8)
    for i, title in enumerate(labels):
        label(canvas,title,i*960+22,38)
    samples = [canvas[:60].copy()]
    with movie.open('wb') as stream, subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=stream) as encoder:
        for i, frames in pairs():
            canvas[60:]=np.hstack(frames)
            canvas[:60,1740:]=(25,20,16)
            label(canvas,f'{i/24:.2f} s',1780,38,color=(145,200,255))
            encoder.stdin.write(canvas.tobytes())
            if i in (72,126,159):
                row=canvas[60:].copy()
                cv2.rectangle(row,(0,0),(112,40),(25,20,16),-1)
                label(row,f'{i/24:.2f}s',12,28,color=(145,200,255))
                samples.append(row)
    if encoder.returncode:
        raise RuntimeError('Encoder failed')
    sheet=cv2.resize(np.vstack(samples),(1280,1120),interpolation=cv2.INTER_AREA)
    assert cv2.imwrite(str(out/'paired.jpg'),sheet,[cv2.IMWRITE_JPEG_QUALITY,95])
    check=cv2.VideoCapture(str(movie))
    assert check.get(cv2.CAP_PROP_FPS)==24
    n=0
    while check.grab():
        n+=1
    check.release()
    assert n==192
    print(movie,n)

if __name__=='__main__':
    main()
