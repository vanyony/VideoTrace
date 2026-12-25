"""Try a single replaceable foreground layer after motion validation."""
import ast
from regression import ROOT, render, dotenv_values, requests, json, motion, inspect

work = ROOT/'runs'/'regression'
source = (work/'candidate3.py.txt').read_text(encoding='utf8')
node = next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='draw_pines')
task = """用不超过100行的简洁代码，只输出一个独立 Python 函数 def draw_pines(d): 替换动画最后的前景层，参数为Pillow ImageDraw.Draw，画布960x540。这是透明叠加层，已绘制好天空、月亮、星星和列车。绝对禁止画背景和月亮！禁止在x<720且y<490的区域画任何东西。列车轨道 y=470，车窗 y=430..462，从左向右。画出精美的手绘版画风格雪夜前景，务必解决以下空间问题：
1.右侧旧的巨型门框在 x=726..959 y=240..500，先用从右侧x=960 y=130倾斜到x=725 y=235的整块雪岩峭壁完全覆盖旧框，岩壁右侧延伸至画外，左下边界 x>=725，做不规则陡峭折面、层叠冷蓝灰岩石、亮蓝积雪、暗部裂隙、顶部细小松林。不可遮挡x=0..720的列车。
2.在山脚绘出侧视略有透视感的隧道入口，约x=733..822 y=372..475，内侧深黑，精细砖石弧形拱门，轨道贴齐底部，左侧一个细小暗红色信号灯。列车在x=733处被遮挡，门口不要画横向门槛。注意画面不能出现旧的拱门残留。拱门用整圆叠加下半矩形，避免拼接裂缝。
3.下沿y=505..539是有月光积雪起伏的雪坡，树根扎入雪坡，少量疏密错落的精细针叶松，仅左右边缘可略高，x=20..720的所有松树尖端必须在y=475以下，不能挡住列车。只用RGB不透明颜色，函数内import math,random，固定局部随机种子，不得依赖外部变量。"""
cfg=dotenv_values(ROOT.parents[2]/'.env')
r=requests.post(cfg['CREATOR_LLM_BASE_URL'].rstrip('/')+'/chat/completions',headers={'Authorization':'Bearer '+cfg['CREATOR_LLM_API_KEY']},json=dict(model=cfg['CREATOR_LLM_MODEL'],thinking={'type':'disabled'},max_tokens=9000,messages=[dict(role='user',content=task)]),timeout=180)
r.raise_for_status()
data=r.json()
code=data['choices'][0]['message']['content'].strip()
if code.startswith('```'):
    code=code.split('\n',1)[1].rsplit('```',1)[0]
ast.parse(code)
parts=source.splitlines()
parts[node.lineno-1:node.end_lineno]=[code]
new='\n'.join(parts)
new=new.replace('    draw_pines(d3)', '''    fg = Image.new("RGBA", img.size)
    draw_pines(ImageDraw.Draw(fg))
    ImageDraw.Draw(fg).rectangle((0,0,719,486), fill=(0,0,0,0))
    img = Image.alpha_composite(img,fg)''')
path=work/'final.mp4'
path.with_suffix('.py.txt').write_text(new,encoding='utf8')
path.with_suffix('.jpg').write_bytes(render(new))
path.write_bytes(render(new,export=True))
print(inspect(path))
issues=motion(path)
print(issues)
path.with_suffix('.json').write_text(json.dumps(dict(model=data['model'],task=task,usage=data['usage'],issues=issues),ensure_ascii=False),encoding='utf8')


