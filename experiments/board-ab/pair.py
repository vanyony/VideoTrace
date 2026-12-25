from pathlib import Path
import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import json

root=Path(__file__).resolve().parent
streams=[ff.read_frames(str(root/group/'final.mp4')) for group in ('deepseek','gpt')]
for s in streams:
    meta=next(s)
    assert meta['size']==(720,1280) and meta['fps']==24
    print(meta['duration'],meta['size'],meta['fps'])
writer=ff.write_frames(str(root/'paired.mp4'),(1456,1352),fps=24,macro_block_size=1,codec='libx264',output_params=['-crf','17','-threads','3'])
writer.send(None)
font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',32)
canvas=Image.new('RGB',(1456,1352),'#122431')
draw=ImageDraw.Draw(canvas)
draw.text((30,16),'DeepSeek Flash',font=font,fill='#ffc980')
draw.text((766,16),'GPT  /  Codex',font=font,fill='#92e9e1')
thumb=Image.new('RGB',(1080,1352),'#122431')
for n in range(360):
    for j,s in enumerate(streams):
        frame=Image.frombytes('RGB',(720,1280),next(s))
        canvas.paste(frame,(j*736,72))
        if n in (60,180,312):
            thumb.paste(frame.resize((360,640),Image.Resampling.LANCZOS),((n//120)*360,j*676+36))
            thumb.paste(canvas.crop((736*j,0,736*j+720,72)).resize((360,36)),((n//120)*360,j*676))
    writer.send(canvas.tobytes())
writer.close()
assert all(next(s,None) is None for s in streams)
assert ff.count_frames_and_secs(str(root/'paired.mp4'))[0]==360
thumb.save(root/'paired.jpg',quality=95)
