"""Rebuild the local report and selected movie without model access."""
from html import escape as esc
import shutil

from .job import check, load, sha


def publish(run, state):
    job = load(run/"job.json")
    cards = []
    for entry in state["versions"]:
        name = entry["id"]
        check(name.startswith("v") and name[1:].isdigit(), "Invalid version")
        folder = run/name
        title = f'<h2>{name} · {esc(entry["decision"])}</h2>'
        if "error" in entry:
            cards.append(title+"<pre>"+esc(entry["error"])+"</pre>")
            continue
        check(sha(folder/"movie.mp4") == entry["movie"], "Movie hash mismatch")
        if name == state["selected"]:
            tmp = run/"selected.tmp"
            shutil.copyfile(folder/"movie.mp4", tmp)
            tmp.replace(run/"selected.mp4")
        info = load(folder/"measurements.json")
        links = "　".join(f'<a href="{name}/{esc(pic)}">{esc(pic)}</a>' for pic in entry["evidence"])
        checks = "　".join(f"{esc(k)} {'✓' if ok else '×'}" for k, ok in entry["checks"].items())
        cuts = "".join(f'<p>原片 {s["start"]:.2f}–{s["end"]:.2f}s · {s["speed"]}× · '
                       f'{s["unique"]} 个不同源帧</p>' for s in info.get("source", []))
        issues = "".join(f'<details><summary><button data-t="{i["time"][0]}">{i["time"][0]}s</button> '
                         f'{esc(i["severity"])} · {esc(i["observation"])}</summary><p>修改　'
                         f'{esc(i["edit"])}</p><p>复验　{esc(i["verify"])}</p></details>'
                         for i in entry["review"]["issues"])
        cards.append(f'<article>{title}<video controls preload="metadata" src="{name}/movie.mp4"></video>'
                     f'<p>{checks}　审核分 {entry["review"]["score"]}</p>{cuts}{issues}<p>{links}</p></article>')
    stats = state["usage"]
    page = """<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Agent Lab · 审片记录</title>
<style>body{max-width:960px;margin:4% auto;padding:20px;background:#101923;color:#eff3f7;font:16px/1.65 system-ui}
article{background:#192636;padding:24px;margin:24px 0;border-radius:14px}
h2,a,b{color:#76dfca}video{width:100%}pre{white-space:pre-wrap}button,summary{cursor:pointer}
button{color:white;background:#395479;border:0;padding:6px 10px;border-radius:6px}</style>"""
    page += (f'<h1>Agent Lab · {esc(state["mode"])}</h1><p>{esc(job["brief"])}</p>'
             f'<p>{esc(job.get("credit",""))}</p><b>{esc(state["status"])} · '
             f'{esc(state["selected"] or "暂无可播放版本")}</b><p>{stats["calls"]} 次调用 · '
             f'{stats["tokens"]:,} tokens · 模型耗时 {stats["seconds"]:.1f} 秒</p>'
             '<p>选择结果按技术检查与模型意见排序。通过仅表示本轮未检出问题。</p>')
    page += "".join(reversed(cards))+"""<script>for (const b of document.querySelectorAll('button'))
b.onclick=e=>{e.preventDefault();let v=b.closest('article').querySelector('video');
v.pause();v.currentTime=+b.dataset.t;v.scrollIntoView({block:'center'})}</script></html>"""
    (run/"index.html").write_text(page, encoding="utf8")
