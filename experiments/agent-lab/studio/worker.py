"""Runs only in a disposable container, with program data on stdin."""
import json, sys, io, contextlib, hashlib
from PIL import Image
import imageio_ffmpeg as ff
from pathlib import Path

job = json.load(sys.stdin)
with contextlib.redirect_stdout(sys.stderr):
    ns = {}
    exec(compile(job['source'], 'scene.py', 'exec'), ns)
    def frame(i):
        im = ns['frame'](i/24)
        assert im.size == (960,540), 'return PIL.Image size 960x540'
        return im.convert('RGB')
    if job['export']:
        writer = ff.write_frames('out.mp4',(960,540),fps=24,macro_block_size=1,codec='libx264',
                                 output_params=['-crf','17','-threads','2'])
        writer.send(None)
        checks = {}
        try:
            for i in range(192):
                pixels = frame(i).tobytes()
                if i in (0, 79, 151):
                    checks[i] = hashlib.sha256(pixels).digest()
                writer.send(pixels)
        finally:
            writer.close()
        assert ff.count_frames_and_secs('out.mp4')[0] == 192
        for i, expected in checks.items():
            if hashlib.sha256(frame(i).tobytes()).digest() != expected:
                raise ValueError(f'Frame {i} changed on replay. Fix random seeds or mutable state.')
        reader = ff.read_frames('out.mp4', input_params=['-threads','1','-filter_threads','1'], output_params=['-threads','1'])
        try:
            assert next(reader)['size'] == (960,540)
        finally:
            reader.close()
        raw = Path('out.mp4').read_bytes()
    else:
        sheet = Image.new('RGB',(1152,648))
        for j,i in enumerate(job['frames']):
            sheet.paste(frame(i).resize((384,216),Image.Resampling.LANCZOS),(384*(j%3),216*(j//3)))
        buf = io.BytesIO()
        sheet.save(buf,'JPEG',quality=92)
        raw = buf.getvalue()
sys.stdout.buffer.write(raw)
