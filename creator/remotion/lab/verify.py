"""Check the local 30-second proof and export a contact sheet from the encoded MP4."""
from pathlib import Path
import subprocess, sys
import imageio_ffmpeg as ff
from PIL import Image

def verify(video):
    frames, seconds = ff.count_frames_and_secs(str(video))
    assert frames == 720 and abs(seconds - 30) < 0.05, (frames, seconds)
    audio = subprocess.check_output([
        ff.get_ffmpeg_exe(), '-v', 'error', '-i', str(video),
        '-map', '0:a:0', '-ar', '8000', '-ac', '1', '-f', 's16le', '-'
    ])
    assert abs(len(audio) / 16000 - 30) < .1 and any(audio), 'Missing or truncated audio'
    reader = ff.read_frames(str(video), output_params=['-vf', 'scale=480:270'])
    try:
        meta = next(reader)
        assert meta['source_size'] == (1280, 720) and meta['fps'] == 24
        sheet = Image.new('RGB', (960, 810))
        samples = [48, 172, 336, 477, 596, 696] if video.stem == 'sine' else [48, 156, 258, 413, 504, 696]
        for frame, raw in enumerate(reader):
            if frame not in samples:
                continue
            i = samples.index(frame)
            image = Image.frombytes('RGB', (480, 270), raw)
            assert max(image.convert('L').getextrema()) > 170, frame
            sheet.paste(image, (480*(i%2), 270*(i//2)))
        sheet.save(video.with_name('preview.jpg'), quality=94)
    finally:
        reader.close()
    print(f'{frames} frames, {seconds}s, {len(audio)/16000:.2f}s audio')

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2] / 'data/animation-first'
    verify(root / ('sine/sine.mp4' if '--sine' in sys.argv else 'atmosphere.mp4'))
