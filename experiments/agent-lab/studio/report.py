"""Build an offline run viewer using local media and escaped event summaries."""
import json, sys
from html import escape
from pathlib import Path

folder = Path(__file__).resolve().parent/'runs'/sys.argv[1]
events = [json.loads(line) for line in (folder/'events.jsonl').read_text(encoding='utf8').splitlines()]
tokens = sum(e['usage'].get('total_tokens',0)+((e.get('review') or {}).get('usage',{}).get('total_tokens',0)) for e in events)
print(len(events), tokens, sum(e['seconds'] for e in events))
html = """<!doctype html><html lang="zh"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VideoTrace · 创作回放</title>
<style>body{background:#0d1423;color:#e3e8f2;font:16px/1.7 system-ui;margin:4vh auto;padding:0 4%;max-width:960px}video,img{display:block;width:100%;border-radius:10px;margin:1em 0}a,small{color:#fbc886}h1{font-size:clamp(20px,3vw,32px)}details{border-top:1px solid #354051;padding:14px 0}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#a5b2c6}p{color:#bfd0e1}</style>
<small>VIDEOTRACE　 /　 创作回放</small>"""
html+=f"<h1>{escape(events[-1]['brief'])}</h1><p>{escape(events[-1]['model'])}　·　{len(events)} 轮　·　已记录 {tokens:,} tokens</p>"
for e in reversed(events):
    if e['result']=='exported':
        html+=f"""<video controls playsinline src="v{e['version']}.mp4"></video><p>{escape(e['reply'].partition(chr(10))[2])}</p>"""
        break
html+='<h2>版本与审片记录</h2>'
for e in events:
    v=e['version']
    html+=f"""<details {'open' if e.get('image') else ''}><summary>第 {e['step']} 轮　{escape(e['action'])}　·　v{v}　·　{e['seconds']} s</summary>"""
    if e.get('review'):
        html+='<p>修改前的审片意见　'+escape(e['review']['text'])+'</p>'
    if e.get('image'):
        html+=f"""<img loading="lazy" src="{escape(e['image'])}" alt="v{v} 预览">"""
    else:
        html+='<pre>'+escape(e['result'])+'</pre>'
    html+=f'<a href="v{v}.py.txt">查看本版源码</a></details>'
(folder/'index.html').write_text(html+'</html>',encoding='utf8')
