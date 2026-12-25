import sys, json, hashlib, shutil
from pathlib import Path
from PIL import Image, ImageDraw
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from creator.models import Storyboard
from creator.renderer import validate_layout, font, render
from creator.remotion_renderer import preview_frames, renderer_identity
from creator.canvas import resolved_scenes
from creator.preview_reviewer import sample_times

def load(path):
    board=Storyboard.model_validate_json(path.read_text(encoding='utf-8-sig'))
    validate_layout(board)
    assert len(board.scenes)==3
    for s in board.scenes:
        assert s.durationMs==5000 and s.canvas.layout=='full'
    return board

def main():
    dest=HERE/'gpt'
    src=dest/'storyboard.json'
    board=load(src)
    scenes=resolved_scenes(board)
    digest=hashlib.sha256(board.model_dump_json().encode()).hexdigest()
    cache=ROOT/'creator/data/board-ab'/digest
    if sys.argv[1]=='preview':
        directory=dest/('review-'+digest[:8])
        if not directory.exists() and len(list(dest.glob('review-*')))>=2:
            raise ValueError('Review limit reached')
        shots=preview_frames(board,scenes,cache/'frames',180)
        directory.mkdir(exist_ok=True)
        for i,s in enumerate(scenes):
            sheet=Image.new('RGB',(720,1360),'#111c2d')
            for j,t in enumerate(sample_times(s)):
                with Image.open(shots[s.sceneId,t]) as im:
                    x,y=(j%2)*360,(j//2)*680
                    sheet.paste(im.resize((360,640),Image.Resampling.LANCZOS),(x,y+40))
                    ImageDraw.Draw(sheet).text((x+10,y+8),f'{s.sceneId} / {t}ms',font=font(16),fill='white')
            sheet.save(directory/f'{i+1}.jpg',quality=86)
        shutil.copyfile(src,directory/'storyboard.json')
        print(directory)
    else:
        assert (dest/('review-'+digest[:8])/'storyboard.json').read_bytes()==src.read_bytes()
        result=render(board,cache/'render')
        shutil.copyfile(result['path'],dest/'final.mp4')
        print(result)
if __name__=='__main__':main()
