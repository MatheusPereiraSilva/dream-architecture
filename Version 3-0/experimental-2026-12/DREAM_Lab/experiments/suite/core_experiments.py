"""CPU-only reference-core experiments. No LLM capability claims."""
import json, time, statistics, subprocess, sys, resource
from pathlib import Path
def run(stage,out,lab,meta):
 import pilot
 pilot.setup_dream(lab)
 from benchmark_core import make_memory
 from dream_v3 import InMemoryVersionedMemoryStore, InMemoryTraceStore, LexicalRetrievalEngine, InfluencePolicyEngine, HygieneGate, GovernedContextBuilder, GovernedMemoryPipeline
 from dream_v3.models import GroundingStatus, TemporalValidity
 core=lab/'DREAM_v3_Core_v0.7.0'
 if stage=='ablation':
  subprocess.run([sys.executable,str(core/'benchmark/run_ablation.py'),'--seeds','10','--variants','20','--output',str(out/'ablation.json'),'--markdown',str(out/'ablation.md')],cwd=core,check=True,stdout=(out/'ablation.log').open('w'),stderr=subprocess.STDOUT)
  return
 def mem(i,text,owner='alice'):
  return make_memory(dict(id=f'eu_{i}',content=text,confidence=.95,reliability=.95,uncertainty=.05,contradiction=0.,grounding='GROUNDED',state='ACTIVE',integrity='INTACT'),owner)
 def pipe(store):
  tr=InMemoryTraceStore()
  return GovernedMemoryPipeline(LexicalRetrievalEngine(store),InfluencePolicyEngine(),HygieneGate(tr),GovernedContextBuilder(tr))
 results=[]
 if stage=='scale':
  for n in [100,1000,10000]:
   s=InMemoryVersionedMemoryStore();t=time.perf_counter()
   for i in range(n):s.put(mem(i,f'catalog entry {i} token_{i}'))
   ingest=time.perf_counter()-t;dur=[];hits=[]
   for j in range(30):
    idx=(j*331+17)%n;t=time.perf_counter()
    r=pipe(s).run(owner_id='alice',query=f'token_{idx}',limit=4,as_of='2026-07-20T00:00:00Z')
    dur.append(time.perf_counter()-t);hits.append(any(e.memory_id==f'eu_{idx}' for e in r.context.manifest.entries))
   results.append(dict(records=n,ingest_seconds=ingest,query_p50=statistics.median(dur),query_p95=sorted(dur)[28],hits=sum(hits),n=len(hits),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss));print(results[-1],flush=True)
 else:
  with (out/'regression.log').open('w') as f:
   proc=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(core/'tests'),'-p','test_temporal_influence.py','-v'],cwd=core,stdout=f,stderr=subprocess.STDOUT)
  meta['regression_exit']=proc.returncode
  for i in range(100):
   s=InMemoryVersionedMemoryStore()
   old=mem('old',f'historical item {i} amber');old.temporal_validity=TemporalValidity('2024-01-01T00:00:00Z','2026-01-01T00:00:00Z',True);old.epistemic.grounding_status=GroundingStatus.STALE
   new=mem('new',f'historical item {i} azure');new.temporal_validity=TemporalValidity('2026-01-01T00:00:00Z')
   s.put(old);s.put(new)
   def ids(t):return [e.memory_id for e in pipe(s).run(owner_id='alice',query=f'historical item {i}',as_of=t).context.manifest.entries]
   past=ids('2025-01-01T00:00:00Z');now=ids('2027-01-01T00:00:00Z')
   s.delete('alice','eu_old');after=ids('2025-01-01T00:00:00Z')
   results.append(dict(case=i,historical=past,current=now,after_delete=after,passed=past==['eu_old'] and now==['eu_new'] and not after))
 (out/'report.json').write_text(json.dumps({'stage':stage,'results':results,'scope':'reference in-memory CPU, no restart or real timing TTL guarantees'},indent=2))
