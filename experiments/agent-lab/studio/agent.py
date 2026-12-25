"""Local video agent experiment. python agent.py NAME "brief" [--resume]"""
import argparse, base64, json, re, subprocess, time, uuid
from pathlib import Path
from dotenv import dotenv_values
import requests

ROOT = Path(__file__).resolve().parent
SYSTEM = """你是独立动画导演。把用户的一句话做成有独特美术设计的8秒无声短片。可自主尝试不同做法，仔细检查实际图像与叙事、运动和质感，发现问题主动修改再验证，直到你满意才交付。不要询问。
环境是无网络的 Python 3.12、Pillow 13、NumPy 2.5，无外部素材。编写函数 frame(t) 返回960x540 PIL.Image，t是秒[0,8)，24fps，支持随机访问，固定随机种子。避免逐像素Python循环。画面内容与镜头由你决定。
每轮第一行只写以下一个动作，紧跟正文，不要Markdown围栏：
WRITE
完整Python程序（自动运行并返回按时间排序的九帧预览）
PATCH
用精确替换修改当前源码，每段如下，可多段，自动预览：
<<<<<<< SEARCH
原文
=======
新文
>>>>>>> REPLACE
READ
返回当前程序
SEE
第二行可填9个递增的帧号用空格分开，0至191。不填用默认九帧。
RESTORE
第二行写历史版本号，恢复并预览。
FINISH
第二行起简述交付内容与仍有的不足，自动渲染。仅当前版本已成功预览才能交付。
仅空项目先WRITE。已有预览则按独立审片意见决定FINISH或PATCH。已完成多次尝试时优先交付，禁止反复整稿重写。"""
DEFAULT = [0,24,48,72,96,120,144,168,191]

def render(source, frames=DEFAULT, export=False):
    name = 'vt-'+uuid.uuid4().hex
    cmd = ['docker','run','--name',name,'--rm','-i','--network=none','--read-only',
           '--user=65534','--cap-drop=ALL','--security-opt=no-new-privileges',
           '--pids-limit=64','--cpus=3','--memory=1536m','--tmpfs=/tmp:rw,noexec,size=256m',
           '-e','OPENBLAS_NUM_THREADS=1','videotrace-lab:local','python','-B','-c',
           (ROOT/'worker.py').read_text(encoding='utf8')]
    try:
        result = subprocess.run(cmd,input=json.dumps(dict(source=source,frames=frames,export=export)).encode(),
                                capture_output=True,timeout=360 if export else 70)
    except subprocess.TimeoutExpired:
        subprocess.run(['docker','rm','-f',name],capture_output=True)
        raise ValueError('Render timeout. Optimize.')
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace')[-1600:])
    raw=result.stdout
    if not (raw[4:8]==b'ftyp' if export else raw.startswith(b'\xff\xd8')):
        raise ValueError('Bad output')
    return raw

def patch(src, body):
    edits=re.findall(r'^<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE *$',body,re.M|re.S)
    if not edits or len(edits)!=body.count('<<<<<<< SEARCH'):
        raise ValueError('Invalid PATCH syntax')
    for old,new in edits:
        if not old or src.count(old)!=1:
            raise ValueError('Need unique exact match: '+old[:160])
        src=src.replace(old,new,1)
    return src

def stream_glm(cfg, body):
    """Keep only public answer text, never persist reasoning deltas."""
    chunks, usage = [], {}
    finish = None
    count = 0
    with requests.post(cfg['CREATOR_LLM_BASE_URL']+'/chat/completions',
                       headers={'Authorization':'Bearer '+cfg['CREATOR_LLM_API_KEY']},
                       json={**body,'stream':True,'stream_options':{'include_usage':True}},
                       stream=True, timeout=(15,120)) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith(b'data:') or line[5:].strip()==b'[DONE]':
                continue
            item=json.loads(line[5:])
            usage=item.get('usage') or usage
            for choice in item.get('choices', []):
                delta=choice.get('delta') or {}
                finish=choice.get('finish_reason') or finish
                if delta.get('content'):
                    chunks.append(delta['content'])
                count+=1
                if count==1 or count%1000==0:
                    print('stream events',count,'answer chars',sum(map(len,chunks)),flush=True)
    if finish!='stop' or not chunks:
        raise RuntimeError(f'Incomplete model answer ({finish}); resume from last checkpoint')
    return dict(model=body['model'],usage=usage,
                choices=[dict(message=dict(content=''.join(chunks)))])


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('name')
    cli.add_argument('brief')
    cli.add_argument('--resume',action='store_true')
    cli.add_argument('--glm',action='store_true')
    cli.add_argument('--glm-review',action='store_true')
    args=cli.parse_args()
    if not re.fullmatch('[a-z][a-z0-9_-]{0,40}',args.name):
        cli.error('invalid project name')
    cfg=dotenv_values(ROOT.parents[2]/'.env')
    options={'thinking':{'type':'disabled'}}
    if args.glm:
        model='zai-org/GLM-5.3-Flash'
        cfg.update(CREATOR_LLM_BASE_URL='https://api.siliconflow.cn/v1',
                   CREATOR_LLM_API_KEY=cfg['SILICONFLOW_API_KEY'],
                   CREATOR_LLM_MODEL=model, CREATOR_VISION_MODEL=model)
        options={'enable_thinking':False}
    reviewer=cfg.copy()
    if args.glm_review:
        reviewer.update(CREATOR_LLM_BASE_URL='https://api.siliconflow.cn/v1',
                        CREATOR_LLM_API_KEY=cfg['SILICONFLOW_API_KEY'],
                        CREATOR_VISION_MODEL='zai-org/GLM-5.3-Flash')
    work=ROOT/'runs'/args.name
    work.mkdir(parents=True,exist_ok=args.resume)
    log=work/'events.jsonl'
    history=[json.loads(x) for x in log.read_text(encoding='utf8').splitlines()] if log.exists() else []
    version=max([h['version'] for h in history]+[0])
    def path(v):
        return work/f'v{v}.py.txt'
    source=path(version).read_text(encoding='utf8') if version else ''
    preview=next((h for h in reversed(history) if h.get('image') and h['version']==version),None)
    for step in range(len(history)+1,len(history)+31):
        start=time.monotonic()
        context=args.brief+'\n历史动作与结果：'+str([(h['action'],h['version'],h['result']) for h in history[-12:]])
        if source:
            context+=f'\n当前v{version}，优先PATCH。当前源码：\n'+source
        content=[dict(type='text',text=context)]
        if preview:
            data=base64.b64encode((work/preview['image']).read_bytes()).decode()
            content.extend([dict(type='text',text='实际帧 '+str(preview['frames'])),
                            dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+data))])
        review=None
        if preview and history[-1].get('image'):
            critique=[dict(type='text',text=args.brief+' 你是独立审片人。判断最新九帧叙事、构图和伪影。若达标只答PASS；否则指出最大可见缺陷与一个具体改法，限120字。')]
            first=next(h for h in history if h.get('image'))
            if first!=preview:
                old=base64.b64encode((work/first['image']).read_bytes()).decode()
                critique.extend([dict(type='text',text='首版，检查是否有质量退步'),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+old))])
            critique.extend(content[-2:])
            request=dict(model=reviewer['CREATOR_VISION_MODEL'],max_tokens=2400,
                         messages=[dict(role='user',content=critique)])
            if args.glm or args.glm_review:
                result=stream_glm(reviewer,request)
            else:
                response=requests.post(reviewer['CREATOR_LLM_BASE_URL'].rstrip('/')+'/chat/completions',
                    json={**request,**options},
                    headers={'Authorization':'Bearer '+reviewer['CREATOR_LLM_API_KEY']},timeout=120)
                response.raise_for_status()
                result=response.json()
            review=dict(text=result['choices'][0]['message']['content'],usage=result['usage'],model=result['model'])
            print(review['text'],flush=True)
            content.append(dict(type='text',text='独立审片：'+review['text']+'。只允许PATCH局部改进或FINISH交付。已尝试多次且收益有限就FINISH。'))
        body=dict(model=cfg['CREATOR_LLM_MODEL'],**options,max_tokens=16000,
                  messages=[dict(role='system',content=SYSTEM),dict(role='user',content=content)])
        if args.glm:
            data=stream_glm(cfg,body)
        else:
            r=requests.post(cfg['CREATOR_LLM_BASE_URL'].rstrip('/')+'/chat/completions',json=body,
               headers={'Authorization':'Bearer '+cfg['CREATOR_LLM_API_KEY']},timeout=600)
            r.raise_for_status()
            data=r.json()
        reply=data['choices'][0]['message']['content'].strip()
        action,_,arg=reply.partition('\n')
        action=action.strip()
        arg=re.sub(r'^\x60{3}\w*\n|\n\x60{3}$','',arg.strip())
        event=dict(step=step,brief=args.brief,model=data['model'],action=action,reply=reply,usage=data['usage'],review=review)
        print(step,action[:30],data['usage'].get('total_tokens'),flush=True)
        try:
            frames=DEFAULT
            if action in ('WRITE','PATCH','RESTORE'):
                if action=='RESTORE':
                    if not 1<=int(arg)<=version:
                        raise ValueError('Unknown version')
                    source=path(int(arg)).read_text(encoding='utf8')
                else:
                    source=arg if action=='WRITE' else patch(source,arg)
                version+=1
                preview=None
                path(version).write_text(source,encoding='utf8')
            elif action=='SEE':
                if arg:
                    frames=list(map(int,arg.split()))
                    if len(frames)!=9 or not 0<=min(frames)<=max(frames)<192:
                        raise ValueError('Need 9 frames in 0..191')
            elif action=='FINISH':
                if not preview or version<2:
                    raise ValueError('Preview and improve before export')
                raw=render(source,export=True)
                (work/f'v{version}.mp4').write_bytes(raw)
                event['result']='exported'
            elif action=='READ':
                event['result']='source in context'
            else:
                raise ValueError('First line must be a valid action')
            if action in ('WRITE','PATCH','RESTORE','SEE'):
                raw=render(source,frames)
                image=f's{step}-v{version}.jpg'
                (work/image).write_bytes(raw)
                event.update(image=image,frames=frames,result='preview ok')
                preview=event
        except ValueError as exc:
            event['result']=str(exc)
        event.update(version=version,seconds=round(time.monotonic()-start,2))
        history.append(event)
        with log.open('a',encoding='utf8') as f:
            print(json.dumps(event,ensure_ascii=False),file=f)
        print(event['result'][-350:],event['seconds'],flush=True)
        if event['result']=='exported':
            return
    raise SystemExit('Checkpoint saved; use --resume')

if __name__=='__main__':
    main()
