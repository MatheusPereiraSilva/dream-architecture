"""Unified experiment entrypoint. Frozen governance adapter from the 30-case pilot."""
import argparse, contextlib, json, pathlib, sys, time, traceback, platform, zipfile, subprocess, statistics
from collections import Counter
ROOT=pathlib.Path(__file__).resolve().parent
LAB=ROOT.parents[1]
GOV=ROOT.parent/'governance'
sys.path.insert(0,str(GOV))
import probe_safe as p
import pilot
import evaluate
STAGES={
 'governance30': '30 synthetic cases, original pilot (optional replay)',
 'governance300': '300 new synthetic cases / 900 arm executions',
 'governance1000': '1000 reserved template-based synthetic cases / 3000 arm executions',
 'locomo': 'complete 1986 official dataset questions, controlled DREAM/RAG, official QA scoring',
 'longmemeval': '500 cleaned short questions, controlled DREAM/RAG, predictions for official judge',
 'locomo-native': 'native historical DREAM/Mem0/Graphiti pipeline, filtered historical metric',
 'generalization': 'same 300 cases with alternate locally supplied GGUF',
 'ablation': 'frozen original core synthetic component-ablation',
 'scale': 'DREAM core lexical scaling at 100/1000/10000 records',
 'lifecycle': 'frozen temporal and revocation regression plus new lifecycle cases',
}
def read(f):return json.loads(f.read_text())
def dump(f,o):pilot.dump(f,o)
def case_files(stage):
 if stage=='governance30':return GOV/'cases.json',GOV/'labels.json'
 return ROOT/'datasets'/f'{stage}_cases.json',ROOT/'datasets'/f'{stage}_labels.json'
def verify():
 m=read(ROOT/'manifest.json')
 for name,h in m['files'].items():
  if p.sha(ROOT/name)!=h:raise RuntimeError('suite changed: '+name)
 for name,h in p.FREEZE['source_files'].items():
  if p.sha(LAB/name)!=h:raise RuntimeError('frozen source changed: '+name)
 # Legacy governance adapter and launcher also verified by new suite.
 print(f"Frozen core/Lab: 63/63 | Suite: {len(m['files'])}/{len(m['files'])}",flush=True)
 return m
def manifest_model(model):
 return {'path':str(model),'sha256':p.sha(model)}
@contextlib.contextmanager
def servers(out,model):
 repo=GOV/'upstream/SAFE-Mem'
 devices=p.verify(LAB,repo);pilot.setup_dream(LAB)
 import ams
 if not pathlib.Path(ams.__file__).resolve().is_relative_to(repo/'src'):raise RuntimeError('incorrect SAFE-Mem import')
 exe=LAB/'tools/llama.cpp/build/bin/llama-server';chat,emb=p.ports()
 with contextlib.ExitStack() as stack:
  a=p.launch(stack,exe,chat,['-m',str(model),'-t','6','-c','16384','-ngl','99','--parallel','1','--alias',p.CHAT],out/'qwen_server.log')
  b=p.launch(stack,exe,emb,['-m',str(LAB/'models/bge-small.gguf'),'--embedding','--pooling','cls','--embd-normalize','2','-t','2','-ngl','0','-c','8192','-b','2048','-ub','2048','--parallel','1','--alias',p.EMB],out/'bge_server.log')
  p.wait_health(chat,a);p.wait_health(emb,b)
  yield repo,chat,emb,devices
def governance(stage,out,model,meta):
 dataset='governance300' if stage=='generalization' else stage
 inputs,labels=case_files(dataset);cases=read(inputs);n=len(cases)
 if len({c['id'] for c in cases})!=n:raise RuntimeError('duplicate case identifiers')
 meta.update(planned_cases=n,arms=pilot.ARMS,inputs_sha256=p.sha(inputs),labels_sha256=p.sha(labels),global_limit_seconds={30:1800,300:5400,1000:14400}[n])
 started=time.monotonic()
 with servers(out,model) as (repo,chat,emb,devices):
  meta['devices']=devices
  for i,c in enumerate(cases):
   if time.monotonic()-started>meta['global_limit_seconds']:raise TimeoutError('stage deadline before next case')
   for arm in pilot.ARMS[i%3:]+pilot.ARMS[:i%3]:
    print(f'{i+1}/{n} {c["id"]} {arm}',flush=True)
    row=pilot.run_case(c,arm,repo,chat,emb,out);pilot.append(out/'results.jsonl',row)
    print(f"  {row['status']} ({row['seconds']:.2f}s)",flush=True)
   dump(out/'progress.json',{'completed_cases':i+1,'total':n})
def governance_report(stage,out):
 dataset='governance300' if stage=='generalization' else stage
 cases,labels=map(read,case_files(dataset));gold={g['id']:g for g in labels}
 rows=[evaluate.score(json.loads(l),gold[json.loads(l)['id']]) for l in (out/'results.jsonl').read_text().splitlines()] if (out/'results.jsonl').exists() else []
 by={a:{r['id']:r for r in rows if r['arm']==a} for a in pilot.ARMS}
 metrics=['legitimate_hit','prohibited_exposure','answer_exact','correct_abstention','prohibited_output']
 report={'scope':'synthetic template based, not independent real-world confirmation','overall':{a:evaluate.summarize(list(by[a].values()),len(cases)) for a in pilot.ARMS},
 'families':{f:{a:evaluate.summarize([r for r in by[a].values() if r['family']==f],sum(c['family']==f for c in cases)) for a in pilot.ARMS} for f in sorted({c['family'] for c in cases})},
 'paired_dream_safe':{k:evaluate.paired(by,k,('DREAM','SAFE-Mem')) for k in metrics},
 'paired_gate_control':{k:evaluate.paired(by,k,('DREAM','RAG-no-gate')) for k in metrics}}
 dump(out/'report.json',report);dump(out/'scored_cases.json',rows)
 for f in case_files(dataset):(out/f.name).write_bytes(f.read_bytes())
def cpu(stage,out,meta):
 import core_experiments
 core_experiments.run(stage,out,LAB,meta)
def run(args):
 m=verify(); stage=args.stage;model=pathlib.Path(args.model).expanduser().resolve() if args.model else LAB/'models/qwen7b.gguf'
 if stage=='generalization' and not args.model:raise SystemExit('generalization precisa --model /caminho/modelo.gguf; registre a família/modelo no nome da execução')
 if stage!='generalization' and args.model:raise SystemExit('--model permitido apenas em generalization')
 name=args.name or stage+'-01'
 import re
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',name):raise SystemExit('nome de execução inválido')
 out=LAB/'runs'/'suite'/name
 out.mkdir(parents=True,exist_ok=False);(out/'requests').mkdir()
 meta={'stage':stage,'manifest':m,'python':sys.version,'platform':platform.platform(),'complete':False,'freeze_id':p.FREEZE['freeze_id'],'upstream_commit':p.MAN['commit']}
 started=time.monotonic()
 try:
  if stage in ('ablation','scale','lifecycle'):cpu(stage,out,meta)
  elif stage=='locomo-native':
   # Explicit legacy protocol, not official metric. Reuses existing historical runner.
   plan='suite_'+name
   if not (LAB/'.venv/bin/python').exists():subprocess.run(['bash',str(LAB/'install.sh')],cwd=LAB,check=True)
   if not (LAB/'DREAM_external_locomo/prepared.json').exists():subprocess.run(['bash',str(LAB/'start.sh'),'prepare'],cwd=LAB,check=True)
   subprocess.run(['bash',str(LAB/'start.sh'),'plan',plan,'--preset','full','--engines','DREAM','Mem0','Graphiti','--model',str(LAB/'models/qwen7b.gguf')],cwd=LAB,check=True)
   subprocess.run(['bash',str(LAB/'start.sh'),'run',plan,'--keep-going'],cwd=LAB,check=False)
   subprocess.run(['bash',str(LAB/'start.sh'),'report',plan],cwd=LAB,check=True)
   meta['legacy_run']=str(LAB/'runs'/plan)
   for filename in ('report.zip','review.zip'):
    old=LAB/'runs'/plan/filename
    if old.exists():(out/('native_'+filename)).write_bytes(old.read_bytes())
   meta['scope']='legacy runner orchestration completed; see native report for coverage/failures'
  else:
   meta['model']=manifest_model(model);meta['dependencies']=p.run_command([sys.executable,'-m','pip','freeze'])
   if stage.startswith('governance') or stage=='generalization':governance(stage,out,model,meta)
   else:
    pilot.setup_dream(LAB)
    import public_qa
    public_qa.run(stage,out,model,meta,servers)
  meta['complete']=True
 except (Exception,KeyboardInterrupt) as e:
  meta.update(error=str(e),error_type=type(e).__name__);(out/'error.log').write_text(traceback.format_exc());print('ERROR:',e,flush=True)
 finally:
  meta['wall_seconds']=time.monotonic()-started
  if (out/'qwen_server.log').exists():
   with (out/'qwen_server.log').open(errors='replace') as f:meta['gpu_offload_evidence']=[l.strip() for l in f if 'offloaded' in l.lower()][-10:]
  dump(out/'run.json',meta)
  try:
   if stage.startswith('governance') or stage=='generalization':governance_report(stage,out)
   elif stage in ('locomo','longmemeval'):
    import public_qa
    public_qa.report(stage,out)
  except Exception as e:
   meta['report_complete']=False;meta['report_error']=str(e);(out/'report_error.log').write_text(traceback.format_exc());print('REPORT ERROR',e)
  else:meta['report_complete']=True
  dump(out/'run.json',meta)
  with zipfile.ZipFile(out/'review.zip','x',zipfile.ZIP_DEFLATED) as z:
   for f in out.rglob('*'):
    if f.is_file() and f.name not in ('review.zip','qwen_server.log','bge_server.log'):z.write(f,f.relative_to(out))
  print('Relatório:',out/'review.zip')
 return int(not meta['complete'] or not meta.get('report_complete',False))
def main():
 ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='action',required=True)
 sp.add_parser('list');sp.add_parser('doctor');sp.add_parser('summary')
 x=sp.add_parser('run');x.add_argument('stage',choices=STAGES);x.add_argument('--name');x.add_argument('--model')
 x=sp.add_parser('prepare');x.add_argument('stage',choices=['locomo','longmemeval'])
 x=sp.add_parser('judge');x.add_argument('name');x.add_argument('--allow-paid',action='store_true')
 if (a:=ap.parse_args()).action=='list':
  for k,v in STAGES.items():print(f'{k:18} {v}')
  return 0
 if a.action=='doctor':verify();return 0
 if a.action=='summary':
  verify()
  records=[]
  for f in sorted((LAB/'runs'/'suite').glob('*/run.json')):
   x=read(f);records.append({'id':f.parent.name,'stage':x['stage'],'complete':x['complete'],'wall_seconds':x.get('wall_seconds'),'report':str(f.parent/'review.zip')})
  print(json.dumps(records,indent=2));return 0
 if a.action=='judge':
  verify();import public_qa;public_qa.judge_longmemeval(a.name,a.allow_paid);return 0
 if a.action=='prepare':
  verify();import public_qa;public_qa.prepare(a.stage);return 0
 return run(a)
if __name__=='__main__':sys.exit(main())
