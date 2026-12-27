"""Small DeepSeek transport with per-run receipts and request identity checks."""
import base64
import hashlib
import json
import os
import re
import time

import requests
from dotenv import dotenv_values

from .job import ROOT, check, load, save


class Budget(Exception):
    pass


def parse(raw):
    value = re.sub(r"^```(?:json|python)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    return json.loads(value, strict=False)


def clean(code):
    return re.sub(r"^(?:```)?(?:python|py)?[ \t]*\r?\n|\s*```$", "",
                  code.strip(), flags=re.I).strip()


def usage(run):
    receipts = [load(p) for p in sorted((run/"calls").glob("*.json"))]
    return {"calls": len(receipts),
            "tokens": sum(r["usage"]["total_tokens"] for r in receipts),
            "seconds": round(sum(r["seconds"] for r in receipts), 2)}


class Client:
    def __init__(self, run, budget):
        self.run = run
        self.folder = run/"calls"
        self.folder.mkdir(exist_ok=True)
        self.budget = budget
        cfg = {**dotenv_values(ROOT/".env"), **os.environ}
        self.url = cfg.get("CREATOR_LLM_BASE_URL", "").rstrip("/")
        self.key = cfg.get("CREATOR_LLM_API_KEY")
        self.model = cfg.get("CREATOR_LLM_MODEL", "deepseek-flash")
        check(self.model.startswith("deepseek-"), "Expected a DeepSeek model")

    def ask(self, tag, prompt, pictures=(), limit=3500):
        check(re.fullmatch(r"[a-z0-9_-]+", tag), "Unsafe call tag")
        parts = [dict(type="text", text=prompt)]
        for path in pictures:
            data = base64.b64encode(path.read_bytes()).decode()
            parts.append(dict(type="image_url", image_url={"url": "data:image/jpeg;base64,"+data}))
        payload = dict(model=self.model, messages=[dict(role="user", content=parts)],
                       max_tokens=limit, thinking={"type": "disabled"})
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        receipt = self.folder/f"{tag}.json"
        pending = receipt.with_suffix(".pending")
        if receipt.exists():
            result = load(receipt)
            check(result["input"] == digest, "Call inputs changed; start a new run")
        else:
            if pending.exists():
                raise RuntimeError(f"Unconfirmed request {tag}. Do not automatically repeat it.")
            spent = usage(self.run)
            if spent["calls"] >= self.budget["calls"] or spent["tokens"] >= self.budget["tokens"]:
                raise Budget("call/token budget reached")
            check(self.key and self.url.startswith("https://"), "Configure HTTPS DeepSeek endpoint and key")
            with pending.open("x", encoding="utf8") as f:
                f.write(digest)
            start = time.monotonic()
            print(f"DeepSeek {tag} ({len(pictures)} images)", flush=True)
            with requests.post(self.url+"/chat/completions", json=payload, allow_redirects=False,
                               headers={"Authorization": "Bearer "+self.key}, timeout=(20, 420)) as resp:
                if resp.status_code != 200:
                    raise RuntimeError(f"DeepSeek HTTP {resp.status_code} on {tag}")
                data = resp.json()
            choice = data["choices"][0]
            result = dict(model=data["model"], input=digest, seconds=round(time.monotonic()-start, 2),
                          usage=data["usage"], finish=choice["finish_reason"],
                          text=choice["message"]["content"])
            save(receipt, result)
            pending.unlink()
        check(result["finish"] == "stop", f"Incomplete answer: {tag}")
        return result["text"]

    def structured(self, tag, prompt, pictures=(), validate=lambda obj: obj, limit=3500):
        raw = self.ask(tag, prompt, pictures, limit)
        try:
            return validate(parse(raw))
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
            retry = ("仅修复下列回答的 JSON 格式或字段错误，不改变决定。错误："+str(error)[:300]
                     +"\n任务："+prompt+"\n原回答："+raw)
            return validate(parse(self.ask(tag+"-format", retry, limit=limit)))
