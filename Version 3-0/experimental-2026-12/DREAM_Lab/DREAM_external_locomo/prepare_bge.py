"""Public LoCoMo corpus; no gold evidence used to build embeddings."""
import os,json,re,hashlib
from pathlib import Path
import numpy as np
import subprocess,time,urllib.request
ROOT=Path(__file__).parent
SERVER=Path(os.getenv("LLAMA_SERVER","/tmp/llama-bin/llama-b13435/llama-server"))
MODEL=Path(os.getenv("BGE_MODEL","/tmp/bge-small.gguf"))
data=json.loads((ROOT/"locomo10.json").read_text())
corpus=[]; questions=[]; texts=[]
for conv in data:
 owner=conv["sample_id"]; c=conv["conversation"]; turns=[]
 for key in sorted((k for k,v in c.items() if re.fullmatch(r"session_\d+",k) and isinstance(v,list)),key=lambda k:int(k.split("_")[-1])):
  date=c.get(key+"_date_time","")
  for d in c[key]:
   # Captions are text supplied by the dataset, no image bytes.
   caption=d.get("blip_caption") or ""
   body=f"{date} | {d['speaker']}: {d['text']}"+(f" [Image caption: {caption}]" if caption else "")
   rid=d["dia_id"]; stored=f"[{rid}] {body}"
   turns.append(dict(id=rid,stored=stored,text=body,session=key))
   texts.append(body)
 corpus.append(dict(owner=owner,turns=turns))
 ids={r["id"] for r in turns}
 for i,q in enumerate(conv["qa"]):
  ev=q.get("evidence") or []; valid=[v for v in ev if v in ids]
  primary=q["category"]!=5 and bool(ev) and len(valid)==len(ev)
  questions.append(dict(id=f"{owner}_{i:03d}",owner=owner,question=q["question"],category=q["category"],
    answer=q.get("answer"),evidence=ev,eligible=primary))
  texts.append(q["question"])
# deterministic list of unique input strings
texts=list(dict.fromkeys(texts))
(ROOT/"manifest.json").write_text(json.dumps({"corpus":corpus,"questions":questions},ensure_ascii=False))
# Local-only HTTP, no proxies, no cloud endpoints. Bind loopback.
port=8124;key="locomo-local-only"
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(path, payload=None):
    req=urllib.request.Request("http://127.0.0.1:"+str(port)+path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
    with opener.open(req,timeout=120) as r:return json.load(r)
with (ROOT/"bge_server.log").open("w") as log:
    proc=subprocess.Popen([str(SERVER),"-m",str(MODEL),"--embedding","-ngl","0","--pooling","cls","--embd-normalize","2","-c","8192","-b","2048","-ub","2048","-t","4","--host","127.0.0.1","--port",str(port),"--api-key",key,"--parallel","1"],stdout=log,stderr=log)
    try:
        for _ in range(100):
            try:
                if call("/health").get("status")=="ok":break
            except Exception:
                if proc.poll() is not None:raise RuntimeError("embedding server exited")
                time.sleep(.2)
        else:raise RuntimeError("embedding server unavailable")
        out=[]
        for p in range(0,len(texts),32):
            r=call("/v1/embeddings",{"input":texts[p:p+32],"model":"bge-small-en-v1.5"})
            arr=np.array([e["embedding"] for e in sorted(r["data"],key=lambda e:e["index"])],dtype=np.float32)
            assert arr.shape==(len(texts[p:p+32]),384),arr.shape
            arr/=np.maximum(np.linalg.norm(arr,axis=1,keepdims=True),1e-12);out.append(arr)
            if p%320==0:print("embedded",p,len(texts),flush=True)
        np.save(ROOT/"vectors.npy",np.concatenate(out))
        (ROOT/"embedding_texts.json").write_text(json.dumps(texts,ensure_ascii=False))
        print("done",len(texts),len(questions),sum(q["eligible"] for q in questions))
    finally:
        proc.terminate()
        proc.wait(timeout=10)
