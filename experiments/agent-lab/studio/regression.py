"""Regression experiment on the cross run. No scene source is edited by the host."""
from agent import ROOT, render, dotenv_values, requests, json
from inspect_video import inspect
import sys
import cv2
import numpy as np


def motion(path):
    cap = cv2.VideoCapture(str(path))
    track = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        b,g,r = cv2.split(im[390:490].astype(np.int16))
        x = np.where((r>165)&(r-b>55)&(g>100))[1]
        track.append([len(x),int(x.min()),int(x.max())] if len(x)>30 else [0,-1,-1])
    cap.release()
    path.with_suffix('.track.json').write_text(json.dumps(track))
    counts,left,right = np.array(track).T
    issues = []
    if not (np.any(right[:25]>0) and right.max()>700 and counts.max()>600):
        issues.append('缺少清晰车窗或车头没有到达右侧洞口')
    if np.any(right>905):
        issues.append('列车穿出隧道右边')
    if not (np.any(left[110:]>645) and np.all(counts[-10:]==0)):
        issues.append('最后车尾尚未到达洞口或最后10帧仍有亮窗')
    if np.any(np.diff(right[right>=0]) < -55):
        issues.append('车头明显回跳')
    visible = np.flatnonzero(counts)
    if not len(visible) or np.any(np.diff(visible)>1):
        issues.append('列车中途消失')
    return issues

if __name__=='__main__':
    work=ROOT/'runs'/'regression'
    work.mkdir(exist_ok=True)
    config=dotenv_values(ROOT.parents[2]/'.env')
    src=(ROOT/'runs/cross/v6.py.txt').read_text(encoding='utf8')
    task="""你修复一段雪山列车动画。只返回完整Python代码，不用代码围栏。保留背景绘画、月光和飞雪。修复：列车必须从左匀速入画，1秒内可见，车厢不能重叠，加铁轨、桥和前景松树改善质感。车鼻与车尾间的总长度要算清，7.3秒前车尾完全驶过x=742并消失，保持明亮空景直到结束。不能靠全屏淡黑或缩短车体。遮挡要用从洞口向右一直覆盖到画面右端的前景：先画无车背景并保存，叠加列车和柔和的灯光，再从背景恢复右侧遮挡区，洞口内部可见小段渐暗车窗。不可把洞外列车也遮掉。隧道嵌入山体。固定种子，返回960x540 PIL图像。"""
    polish='--polish' in sys.argv
    if polish:
        src=(work/'candidate1.py.txt').read_text(encoding='utf8')
        task+=' 上版车头初始位置错误！起点x=-45，不要减去车长，t=7.2终点为洞口+车身总长+20。让车窗1秒内清晰可见。前景松树不能挡车窗，树根伸出画面下边界。暗金色的弧光不能穿过隧道墙脚，车尾进洞后不可残留。洞口巨大且像悬空门框，改成从侧面看到的雪岩山坡，山体遮住右边部分，拱顶高度匹配列车。改善月光照射下雪面层次与材质，避免生硬三角形。不能改车窗颜色。'
    for i in (range(2,5) if polish else range(1,2)):
        r=requests.post(config['CREATOR_LLM_BASE_URL'].rstrip('/')+'/chat/completions',
            headers={'Authorization':'Bearer '+config['CREATOR_LLM_API_KEY']},
            json=dict(model=config['CREATOR_LLM_MODEL'],thinking={'type':'disabled'},max_tokens=12000,
                      messages=[dict(role='user',content=task+'\n'+src)]), timeout=240)
        r.raise_for_status()
        data=r.json()
        code=data['choices'][0]['message']['content'].strip()
        if code.startswith('```'):
            code=code.split('\n',1)[1].rsplit('```',1)[0]
        file=work/f'candidate{i}.mp4'
        file.with_suffix('.py.txt').write_text(code,encoding='utf8')
        print(i,data['usage']['total_tokens'],flush=True)
        try:
            file.with_suffix('.jpg').write_bytes(render(code))
            file.write_bytes(render(code,export=True))
            print(inspect(file),flush=True)
            issues=motion(file)
        except ValueError as ex:
            issues=[str(ex)]
        file.with_suffix('.json').write_text(json.dumps(dict(model=data['model'],usage=data['usage'],task=task,issues=issues),ensure_ascii=False),encoding='utf8')
        print(issues,flush=True)
        if not issues:
            break
        task+='\n上次未通过：'+str(issues)
        src=code

