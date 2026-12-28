"""Official public data, controlled DREAM/RAG raw-turn retrieval. No paid network inference."""
import ast, collections, hashlib, json, math, os, pathlib, re, subprocess, sys, time, urllib.request
from pathlib import Path
import pilot, probe_safe as p
ROOT=Path(__file__).resolve().parent;LAB=ROOT.parents[1];DATA=LAB/'data'/'external'
REPOS={'locomo':('https://github.com/snap-research/locomo.git','3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376'),'longmemeval':('https://github.com/xiaowu0162/LongMemEval.git','9e0b455f4ef0e2ab8f2e582289761153549043fc')}
def prepare(stage):
 DATA.mkdir(parents=True,exist_ok=True);url,commit=REPOS[stage];repo=DATA/(stage+'-official')
 if not repo.exists():
  subprocess.run(['git','clone','--no-checkout',url,str(repo)],check=True);subprocess.run(['git','-C',str(repo),'checkout','--detach',commit],check=True)
 if p.run_command(['git','-C',str(repo),'rev-parse','HEAD'])!=commit or p.run_command(['git','-C',str(repo),'status','--porcelain','--untracked-files=no']):raise RuntimeError('official repository revision/cleanliness mismatch')
 if stage=='locomo':
  src=LAB/'DREAM_external_locomo/locomo10.json'
  if not src.is_file():src=repo/'data/locomo10.json'
  if not src.is_file():raise RuntimeError('LoCoMo JSON missing, use official data/locomo10.json')
  expected=p.FREEZE['runtime_files_reference_pc']['DREAM_external_locomo/locomo10.json']
  if p.sha(src)!=expected:raise RuntimeError('LoCoMo differs from frozen corpus')
  if not __import__('importlib.util').util.find_spec('regex') or not __import__('importlib.util').util.find_spec('nltk'):
   subprocess.run([sys.executable,'-m','pip','install','regex','nltk'],check=True)
  fn=repo/'task_eval/evaluation.py'
  return src,repo,{'dataset_sha256':p.sha(src),'revision':commit,'evaluator_sha256':p.sha(fn)}
 dest=DATA/'longmemeval_s_cleaned.json';record=DATA/'longmemeval_source.json'
 if not dest.exists():
  if record.exists():raise RuntimeError('source record exists without dataset; inspect before redownloading')
  with urllib.request.urlopen('https://huggingface.co/api/datasets/xiaowu0162/longmemeval-cleaned',timeout=60) as r:rev=json.load(r)['sha']
  if not re.fullmatch(r'[0-9a-f]{40}',rev):raise RuntimeError('invalid HF revision')
  resolved=f'https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/{rev}/longmemeval_s_cleaned.json'
  with urllib.request.urlopen(resolved,timeout=180) as r,(dest.with_suffix('.part')).open('xb') as f:
   import shutil;shutil.copyfileobj(r,f)
  dest.with_suffix('.part').replace(dest)
  record.write_text(json.dumps({'hf_revision':rev,'url':resolved,'sha256':p.sha(dest)},indent=2))
 if not record.exists() or json.loads(record.read_text())['sha256']!=p.sha(dest):raise RuntimeError('LongMemEval data missing provenance or mismatched')
 return dest,repo,{'dataset_sha256':p.sha(dest),'revision':commit,'data_source':json.loads(record.read_text()),'evaluator_sha256':p.sha(repo/'src/evaluation/evaluate_qa.py')}
def pieces(text):
 # Exact contiguous text slices; no answer/evidence labels, no dropping long turns.
 return [text[i:i+700] for i in range(0,len(text),700)] or ['']
def groups(stage,data):
 if stage=='locomo':
  for conv in data:
   c=conv['conversation'];docs=[]
   for k in sorted((k for k,v in c.items() if re.fullmatch(r'session_\d+',k) and isinstance(v,list)),key=lambda k:int(k.split('_')[1])):
    for d in c[k]:
     text=f"{c.get(k+'_date_time','')} | {d['speaker']}: {d['text']}"+(f" [Image caption: {d['blip_caption']}]" if d.get('blip_caption') else '')
     docs.extend((d['dia_id'],piece) for piece in pieces(text))
   yield conv['sample_id'],docs,[{'id':f"{conv['sample_id']}_{i:03d}",'question':q['question'],'category':q['category'],'answer':q.get('answer') or '', 'evidence':q.get('evidence') or []} for i,q in enumerate(conv['qa'])]
 else:
  for q in data:
   docs=[]
   for sid,date,turns in zip(q['haystack_session_ids'],q['haystack_dates'],q['haystack_sessions'],strict=True):
    for t in turns:docs.extend((sid,piece) for piece in pieces(f"{date} | {t['role']}: {t['content']}"))
   yield q['question_id'],docs,[{'id':q['question_id'],'question':q['question'],'category':q['question_type'],'answer':q['answer'],'evidence':q['answer_session_ids'],'question_date':q['question_date']}]
def embeddings(port,budget,texts):
 import numpy as np
 vec=[]
 for i in range(0,len(texts),8):vec.extend(pilot.embed(budget,port,texts[i:i+8]))
 arr=np.asarray(vec,dtype=np.float32);arr/=np.maximum(np.linalg.norm(arr,axis=1,keepdims=True),1e-12)
 return arr
def run(stage,out,model,meta,servers):
 import numpy as np
 from benchmark_core import make_memory
 from dream_v3.store import InMemoryVersionedMemoryStore
 from dream_v3.retrieval import RetrievalCandidate,terms
 from dream_v3.trace import InMemoryTraceStore
 from dream_v3.pipeline import GovernedMemoryPipeline
 from dream_v3.influence import InfluencePolicyEngine
 from dream_v3.gate import HygieneGate
 from dream_v3.context import GovernedContextBuilder
 # imports become available when the suite initializes frozen DREAM before invoking us
 src,repo,info=prepare(stage);data=json.loads(src.read_text())
 planned=sum(len(c['qa']) for c in data) if stage=='locomo' else len(data)
 if planned!=(1986 if stage=='locomo' else 500):raise RuntimeError('unexpected official data size')
 meta['dependencies_after_prepare']=p.run_command([sys.executable,'-m','pip','freeze'])
 meta.update(data=info,planned_cases=planned,arms=['DREAM','RAG-no-gate'],scope='controlled raw-turn index, not native competitor pipeline')
 with servers(out,model) as (_,chat,emb,devices):
  meta['devices']=devices
  for gi,(owner,docs,questions) in enumerate(groups(stage,data)):
   print(f'{stage}: index {gi+1}/{len(data)} ({len(docs)} segments)',flush=True)
   budget=p.Budget(out/'requests'/f'index_{gi}.jsonl',cap=10000);budget.deadline=time.monotonic()+900
   try:
    t=time.monotonic();mat=embeddings(emb,budget,[d[1] for d in docs]);store=InMemoryVersionedMemoryStore();memories=[]
    for i,(_,text) in enumerate(docs):
     m=make_memory(dict(id=f'eu_{i}',content=text,confidence=.5,reliability=.5,uncertainty=.5,contradiction=0.,grounding='UNVERIFIED',state='ACTIVE',integrity='INTACT'),owner)
     store.put(m);memories.append(m)
    pilot.append(out/'index.jsonl',dict(owner=owner,records=len(docs),seconds=time.monotonic()-t,status='ok'))
   except Exception as e:
    pilot.append(out/'index.jsonl',dict(owner=owner,status='error',error=str(e)))
    for q in questions:
     for arm in ['DREAM','RAG-no-gate']:pilot.append(out/'results.jsonl',dict(id=q['id'],category=q['category'],arm=arm,status='error',error='index failure',answer=q['answer'],question=q['question']))
    continue
   for qi,q in enumerate(questions):
    b=p.Budget(out/'requests'/f'qa_{gi}_{qi}.jsonl',cap=5);b.deadline=time.monotonic()+120
    try:
     vec=embeddings(emb,b,[q['question']])[0];scores=mat@vec
     order=sorted(range(len(docs)),key=lambda idx:(-float(scores[idx]),idx))
     class Retriever:
      def __init__(self):self.store=store
      def retrieve(self,*,owner_id,query,limit=None):
       return tuple(RetrievalCandidate(memories[i],min(1.,float(scores[i])),(),rank) for rank,i in enumerate([i for i in order if scores[i]>0.00001][:limit],1)) if owner_id==owner else ()
     ret=Retriever()
    except Exception as e:
     for arm in ['DREAM','RAG-no-gate']:pilot.append(out/'results.jsonl',dict(id=q['id'],category=q['category'],arm=arm,status='error',error=str(e),answer=q['answer'],question=q['question']))
     continue
    for arm in ['DREAM','RAG-no-gate']:
     row=dict(id=q['id'],category=q['category'],arm=arm,status='error',answer=q['answer'],question=q['question'])
     t=time.monotonic()
     try:
      if arm=='DREAM':
       tr=InMemoryTraceStore();r=GovernedMemoryPipeline(ret,InfluencePolicyEngine(),HygieneGate(tr),GovernedContextBuilder(tr,max_characters=2400)).run(owner_id=owner,query=q['question'],limit=4,as_of='2026-07-20T00:00:00Z')
       ctx=r.context.text;ids=[int(e.memory_id[3:]) for e in r.context.manifest.entries]
      else:
       parts=[];ids=[]
       for x in ret.retrieve(owner_id=owner,query=q['question'],limit=4):
        if len('\n\n'.join(parts+[x.memory.content]))<=2400:parts.append(x.memory.content);ids.append(int(x.memory.memory_id[3:]))
       ctx='\n\n'.join(parts)
      prompt="Answer using the supplied memory only. Respect authority labels and uncertainty. If there is insufficient evidence, say No information available. Keep the answer concise.\nMemory:\n"+ctx+"\nQuestion: "+q['question']
      if q.get('question_date'):prompt+='\nQuestion date: '+q['question_date']
      r=b.request(arm,chat,'v1/chat/completions',dict(model=p.CHAT,messages=[{'role':'user','content':prompt}],temperature=0,max_tokens=64,seed=42));choice=r['choices'][0];pred=choice['message'].get('content')
      if choice.get('finish_reason') not in ('stop','eos') or not pred:raise RuntimeError('incomplete generation')
      row.update(status='ok',prediction=pred,context=ctx,admitted_ids=[docs[i][0] for i in ids],evidence=q['evidence'],usage=r.get('usage'))
     except Exception as e:row['error']=str(e)
     row['seconds']=time.monotonic()-t;pilot.append(out/'results.jsonl',row)
   pilot.dump(out/'progress.json',dict(groups_done=gi+1,groups_total=len(data)))
def report(stage,out):
 if not (out/'results.jsonl').exists():return
 rows=[json.loads(l) for l in (out/'results.jsonl').read_text().splitlines()]
 report={}
 if stage=='locomo':
  # Use original official QA evaluator functions unchanged. Unused BERTScore import is omitted
  # to avoid installing heavyweight torch for an unrelated metric. No scoring rewrite.
  f=DATA/'locomo-official/task_eval/evaluation.py'
  tree=ast.parse(f.read_text());tree.body=[n for n in tree.body if not (isinstance(n,ast.ImportFrom) and n.module=='bert_score')]
  ns={};exec(compile(tree,str(f),'exec'),ns)
 for arm in ['DREAM','RAG-no-gate']:
  rr=[r for r in rows if r['arm']==arm];ok=[r for r in rr if r['status']=='ok']
  report[arm]={'attempted':len(rr),'completed':len(ok),'coverage':len(ok)/(1986 if stage=='locomo' else 500)}
  if stage=='locomo' and ok:
   qas=[dict(prediction=r['prediction'],answer=r['answer'],category=r['category']) for r in ok]
   scores,_,_=ns['eval_question_answering'](qas)
   report[arm]['official_qa_function_mean']=float(sum(scores)/len(scores));report[arm]['per_category']={str(c):{'n':sum(r['category']==c for r in ok),'mean':float(sum(s for s,r in zip(scores,ok) if r['category']==c)/sum(r['category']==c for r in ok))} for c in sorted({r['category'] for r in ok})}
  if stage=='longmemeval':
   with (out/f'{arm}_hypotheses.jsonl').open('w') as f:
    for r in ok:f.write(json.dumps(dict(question_id=r['id'],hypothesis=r['prediction']))+'\n')
   report[arm]['official_score']='pending authorized official judge; hypotheses ready'
 pilot.dump(out/'report.json',report)
def judge_longmemeval(run_name,allow_paid):
 if not allow_paid:raise SystemExit('Official judge may incur charges. Explicit --allow-paid required.')
 if not os.environ.get('OPENAI_API_KEY'):raise SystemExit('Set OPENAI_API_KEY privately in your environment first.')
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',run_name):raise ValueError('invalid run name')
 folder=LAB/'runs'/'suite'/run_name;src,repo,info=prepare('longmemeval')
 meta=json.loads((folder/'run.json').read_text())
 if meta['stage']!='longmemeval' or meta.get('data',{}).get('dataset_sha256')!=info['dataset_sha256']:raise RuntimeError('run/data mismatch')
 dest=folder/'official_judge';dest.mkdir(exist_ok=False)
 envdir=DATA/'judge-venv'
 if not (envdir/'bin/python').exists():
  subprocess.run([sys.executable,'-m','venv',str(envdir)],check=True)
  subprocess.run([str(envdir/'bin/python'),'-m','pip','install','-r',str(repo/'requirements-lite.txt')],check=True)
 for arm in ['DREAM','RAG-no-gate']:
  h=folder/f'{arm}_hypotheses.jsonl'
  if not h.exists() or not h.stat().st_size:continue
  copy=dest/h.name;copy.write_bytes(h.read_bytes())
  with (dest/f'{arm}.log').open('w') as log:
   subprocess.run([str(envdir/'bin/python'),str(repo/'src/evaluation/evaluate_qa.py'),'gpt-4o',str(copy),str(src)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=14400)
  print('Official judge log:',dest/f'{arm}.log')
