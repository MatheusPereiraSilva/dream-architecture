"""Native ingestion feasibility pilot; real local models, unchanged DREAM core."""
import os,sys,json,re,time,asyncio,subprocess,tempfile,collections,string,statistics,logging
from pathlib import Path
from datetime import datetime,timezone
import urllib.request
ROOT=Path(os.environ['LAB_UNIT_DIR']).resolve()
ROOT.mkdir(parents=True,exist_ok=True)
DATA=Path(os.environ['LOCOMO_PREPARED']).resolve()
sys.path.insert(0,str(DATA))
LLM_PORT=int(os.getenv('LLM_PORT','8125'));EMB_PORT=int(os.getenv('EMB_PORT','8126'))
os.environ.update(MEM0_TELEMETRY='false',GRAPHITI_TELEMETRY_ENABLED='false',OTEL_SDK_DISABLED='true',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost',OPENAI_API_KEY='local-only',OPENAI_BASE_URL=f'http://127.0.0.1:{LLM_PORT}/v1')
os.environ.pop('OPENROUTER_API_KEY',None)
# Both endpoints are loopback only. Do not send local requests through ambient proxy.
for key in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy'):os.environ.pop(key,None)
os.environ['MEM0_DIR']=str(ROOT/'mem0_state')
from graphiti_guard import GraphitiGuard
from mem0_guard import Mem0ExtractionGuard,guarded_add,probe_schema
from experimental import FEATURES, PRESENTATION, ExpandedRetriever, temporal_context, evidence_metrics
from retrieve import SemanticRetriever,make_memory,GovernedMemoryPipeline,InfluencePolicyEngine,HygieneGate,GovernedContextBuilder,InMemoryVersionedMemoryStore,InMemoryTraceStore
from openai import OpenAI,AsyncOpenAI
import httpx
from qdrant_client import QdrantClient
from mem0 import Memory
from graphiti_core import Graphiti
from graphiti_core.driver.kuzu_driver import KuzuDriver
from graphiti_core.llm_client.openai_generic_client import OpenAIGenericClient
from graphiti_core.llm_client.config import LLMConfig
from graphiti_core.embedder.openai import OpenAIEmbedder,OpenAIEmbedderConfig
from graphiti_core.nodes import EpisodeType
from graphiti_core.graph_queries import get_fulltext_indices
from graphiti_core.cross_encoder.client import CrossEncoderClient
MODEL='qwen-local'; LLM=f'http://127.0.0.1:{LLM_PORT}/v1'; EMB=f'http://127.0.0.1:{EMB_PORT}/v1'
KEY='local-only'; MAX_CHARS=2400; K=5
MAN=json.loads((DATA/'manifest.json').read_text())
# Deterministic prefix selection, fixed before observing results. Two first corpus records, 24 turns each.
PLAN=json.loads(Path(os.environ['LAB_PLAN']).read_text())
OWNER=os.environ['LAB_OWNER']
SEL=PLAN['selection'][OWNER]
CORPUS=[c for c in MAN['corpus'] if c['owner']==OWNER]
assert len(CORPUS)==1
CORPUS[0]['turns']=[t for t in CORPUS[0]['turns'] if t['id'] in set(SEL['turn_ids'])]
QS={OWNER:[q for q in MAN['questions'] if q['id'] in set(SEL['question_ids'])]}
assert len(QS[OWNER])==len(SEL['question_ids'])
MAX_CHARS=int(PLAN['context_chars']);K=int(PLAN['top_k'])
def normalize(s):return re.sub(r'\b(a|an|the)\b',' ',str(s).lower().translate(str.maketrans('','',string.punctuation))).split()
def score(pred,ans):
 a,b=normalize(pred),normalize(ans);n=sum((collections.Counter(a)&collections.Counter(b)).values())
 return dict(f1=2*n/(len(a)+len(b)) if a or b else 1.,exact=float(a==b))
def record(filename,obj):
 if filename=='private_contexts.jsonl' and not PLAN['save_context']:return
 with (ROOT/filename).open('a') as f:f.write(json.dumps(obj,ensure_ascii=False)+'\n')
def chunks(turns):
 by_id={t['id']:t for t in turns}
 return [[by_id[i] for i in block] for block in SEL['chunks']]
def body(ts):return '\n'.join(t['stored'] for t in ts)
def time_of(t):
 return datetime.strptime(t['text'].split(' | ',1)[0],'%I:%M %p on %d %B, %Y').replace(tzinfo=timezone.utc)
def health(port,proc):
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
 for _ in range(600):
  if proc.poll() is not None:raise RuntimeError(f'server {port} quit')
  try:
   req=urllib.request.Request(f'http://127.0.0.1:{port}/health',headers={'Authorization':'Bearer '+KEY})
   with op.open(req,timeout=2) as r:
    if json.load(r)['status']=='ok':return
  except Exception:time.sleep(.2)
 raise RuntimeError(f'server {port} not ready')
def launch(name,port,args):
 exe=os.getenv('LLAMA_SERVER','/tmp/llama-bin/llama-b13435/llama-server')
 log=(ROOT/(name+'.log')).open('w'); p=subprocess.Popen([exe,'--host','127.0.0.1','--port',str(port),'--api-key',KEY,*args],stdout=log,stderr=log);return p,log
def client(endpoint):return OpenAI(api_key=KEY,base_url=endpoint,http_client=httpx.Client(trust_env=False),timeout=int(os.getenv('LLM_TIMEOUT','600')),max_retries=0)
def async_client(endpoint,transport=None,timeout=600):
 return AsyncOpenAI(api_key=KEY,base_url=endpoint,http_client=httpx.AsyncClient(trust_env=False,transport=transport),timeout=timeout,max_retries=0)
def progress(stage,**fields):
 tmp=ROOT/'progress.tmp'
 tmp.write_text(json.dumps(dict(stage=stage,**fields),ensure_ascii=False))
 tmp.replace(ROOT/'progress.json')
def answer(api,q,context,presentation=False):
 prompt='Answer the question using only the supplied memory context. Give a short answer, no explanation. If evidence is insufficient, say Insufficient information.'+('\n'+PRESENTATION if presentation else '')+'\nMemory context:\n'+context+'\nQuestion: '+q['question']
 start=time.perf_counter(); x=api.chat.completions.create(model=MODEL,messages=[{'role':'user','content':prompt}],temperature=0,max_tokens=int(PLAN['answer_tokens']),seed=int(PLAN['seed']))
 pred=x.choices[0].message.content or ''
 return dict(prediction=pred,abstention=int(not pred.strip() or pred.strip().lower().startswith('insufficient')),**score(pred,q['answer']),context_chars=len(context),prompt_tokens=x.usage.prompt_tokens,completion_tokens=x.usage.completion_tokens,seconds=time.perf_counter()-start)
def qa(engine,c,contexts,api):
 for q in QS[c['owner']]:
  try:
   payload=contexts(q['question'])
   context,items=payload[:2]
   audit=payload[2] if len(payload)>2 else {}
   context=context[:MAX_CHARS]
   record('private_contexts.jsonl',dict(engine=engine,question_id=q['id'],context=context,items=items,**audit))
   result=answer(api,q,context,presentation='presentation' in FEATURES.get(engine,()))
   diagnostic=evidence_metrics(audit['source_ids'],q['evidence']) if 'source_ids' in audit else {}
   record('qa.jsonl',dict(engine=engine,question_id=q['id'],category=q['category'],items=items,status='ok',**result,**diagnostic,**({'temporal_notes':len(audit['temporal_derivations'])} if 'temporal_derivations' in audit else {})))
  except Exception as e:
   logging.exception('QA %s %s',engine,q['id'])
   record('qa.jsonl',dict(engine=engine,question_id=q['id'],category=q['category'],status='error',error=type(e).__name__))
  print('QA',engine,q['id'],flush=True)
def run_dream(c,api,engine='DREAM'):
 features=FEATURES[engine]
 owner=c['owner'];store=InMemoryVersionedMemoryStore();start=time.perf_counter()
 for t in c['turns']:
  raw=dict(id='eu_'+t['id'],content=t['stored'],confidence=.5,reliability=.5,uncertainty=.5,contradiction=0.,grounding='UNVERIFIED',state='ACTIVE',integrity='INTACT')
  store.put(make_memory(raw,owner))
 ret=SemanticRetriever(store,owner,c['turns'])
 if 'expansion' in features:ret=ExpandedRetriever(ret,c['turns'])
 record('ingest.jsonl',dict(engine=engine,owner=owner,status='ok',records=len(c['turns']),seconds=time.perf_counter()-start))
 def ctx(query):
  tr=InMemoryTraceStore();p=GovernedMemoryPipeline(ret,InfluencePolicyEngine(),HygieneGate(tr),GovernedContextBuilder(tr,max_characters=MAX_CHARS))
  d=p.run(owner_id=owner,query=query,limit=K,as_of='2026-07-20T00:00:00Z')
  text,notes=temporal_context(d.context,MAX_CHARS) if 'temporal' in features else (d.context.text[:MAX_CHARS],[])
  # Only count fully rendered authorized entries. No gold evidence used here.
  entries=[e for e in d.context.manifest.entries if e.content in text]
  return text,len(entries),{'source_ids':[e.memory_id.removeprefix('eu_') for e in entries],
      'temporal_derivations':notes,'retrieved_ids':[x.memory.memory_id for x in d.retrieved],
      'admitted_ids':[e.memory_id for e in entries],
      'gate_decisions':[{'memory_id':a.memory.memory_id,'action':a.gate.action.value,'trace_id':a.gate.trace_id} for a in d.authorized]}
 qa(engine,c,ctx,api)
def run_mem0(c,api):
 owner=c['owner'];start=time.perf_counter()
 with tempfile.TemporaryDirectory() as folder:
  mem=Memory.from_config({'vector_store':{'provider':'qdrant','config':{'client':QdrantClient(':memory:'),'embedding_model_dims':384,'collection_name':'native'}},'embedder':{'provider':'openai','config':{'api_key':KEY,'openai_base_url':EMB,'model':'bge-local','embedding_dims':384}},'llm':{'provider':'openai','config':{'api_key':KEY,'openai_base_url':LLM,'model':MODEL,'temperature':0,'max_tokens':1024}},'history_db_path':folder+'/history.db'})
  if PLAN['mem0_limits'].get('response_format')=='json_schema':
   progress('mem0_schema_probe')
   probe_schema(mem.llm,lambda event:record('mem0_llm.jsonl',event))
   print('MEM0 NESTED SCHEMA PROBE OK',flush=True)
  blocks=chunks(c['turns'])
  for i,ts in enumerate(blocks):
   tick=time.perf_counter()
   progress('mem0_ingest',chunk=i+1,total=len(blocks))
   print('INGEST START Mem0',owner,f'{i+1}/{len(blocks)}',flush=True)
   guard=Mem0ExtractionGuard(mem.llm,PLAN['mem0_limits'],lambda event:record('mem0_llm.jsonl',dict(chunk=i,**event)))
   try:
    # Preserve native inference, embeddings and deduplication. Retry the LLM
    # extraction only, before Mem0's native processing/writes.
    x=guarded_add(mem,guard,[{'role':'user','content':body(ts)}],user_id=owner,infer=True)
    record('ingest.jsonl',dict(engine='Mem0',owner=owner,chunk=i,status='ok',records=len(x.get('results',[])),seconds=time.perf_counter()-tick,chat_requests=guard.calls,invalid_responses=guard.invalid))
   except Exception as e:
    record('ingest.jsonl',dict(engine='Mem0',owner=owner,chunk=i,status='error',error=type(e).__name__,seconds=time.perf_counter()-tick,chat_requests=guard.calls,invalid_responses=guard.invalid))
    logging.exception('Mem0 ingestion')
    raise
   print('INGEST Mem0',owner,i,flush=True)
  def ctx(query):
   r=mem.search(query,filters={'user_id':owner},top_k=K)['results']
   return '\n'.join(x['memory'] for x in r),len(r)
  qa('Mem0',c,ctx,api)
class UnusedCrossEncoder(CrossEncoderClient):
 async def rank(self,*args,**kwargs):raise RuntimeError('not part of default RRF search')
async def run_graphiti(c,api):
 owner=c['owner'];limits=PLAN['graphiti_limits'];guard=GraphitiGuard(limits,lambda event:record('graphiti_llm.jsonl',event))
 graph_api=async_client(LLM,transport=guard,timeout=limits['request_seconds'])
 g=Graphiti(graph_driver=KuzuDriver(),llm_client=OpenAIGenericClient(config=LLMConfig(api_key=KEY,base_url=LLM,model=MODEL,small_model=MODEL,temperature=0,max_tokens=limits['max_tokens']),client=graph_api,max_tokens=limits['max_tokens']),embedder=OpenAIEmbedder(config=OpenAIEmbedderConfig(api_key=KEY,base_url=EMB,embedding_model='bge-local',embedding_dim=384),client=async_client(EMB)),cross_encoder=UnusedCrossEncoder(),max_coroutines=1)
 try:
  progress('graphiti_setup')
  for statement in get_fulltext_indices(g.driver.provider):await asyncio.wait_for(g.driver.execute_query(statement),limits['episode_seconds'])
  blocks=chunks(c['turns'])
  for i,ts in enumerate(blocks):
   tick=time.perf_counter()
   progress('graphiti_ingest',chunk=i+1,total=len(blocks))
   guard.begin(f'chunk-{i}')
   print('INGEST START Graphiti',owner,f'{i+1}/{len(blocks)}',flush=True)
   try:
    r=await asyncio.wait_for(g.add_episode(name=f'{owner}-{i}',episode_body=body(ts),source_description='LoCoMo conversation excerpt',reference_time=time_of(ts[0]),source=EpisodeType.text),limits['episode_seconds'])
    guard.check()
    record('ingest.jsonl',dict(engine='Graphiti',owner=owner,chunk=i,status='ok',nodes=len(r.nodes),edges=len(r.edges),seconds=time.perf_counter()-tick,chat_requests=guard.requests,invalid_responses=guard.invalid))
   except Exception as e:
    record('ingest.jsonl',dict(engine='Graphiti',owner=owner,chunk=i,status='error',error=type(e).__name__,seconds=time.perf_counter()-tick,chat_requests=guard.requests,invalid_responses=guard.invalid,circuit=guard.tripped));logging.exception('Graphiti ingestion');raise
   print('INGEST Graphiti',owner,i,flush=True)
  for i,q in enumerate(QS[owner]):
   progress('graphiti_qa',question=i+1,total=len(QS[owner]))
   try:
    guard.begin(f"qa-{q['id']}")
    r=await asyncio.wait_for(g.search(q['question'],num_results=K),limits['episode_seconds'])
    guard.check()
    context='\n'.join(f'{e.fact}'+(f' | valid from {e.valid_at}' if e.valid_at else '')+(f' | valid until {e.invalid_at}' if e.invalid_at else '') for e in r)[:MAX_CHARS]
    record('private_contexts.jsonl',dict(engine='Graphiti',question_id=q['id'],context=context,items=len(r)))
    result=answer(api,q,context)
    record('qa.jsonl',dict(engine='Graphiti',question_id=q['id'],category=q['category'],items=len(r),status='ok',**result))
   except Exception as e:
    logging.exception('Graphiti search/QA');record('qa.jsonl',dict(engine='Graphiti',question_id=q['id'],category=q['category'],status='error',error=type(e).__name__))
   print('QA Graphiti',q['id'],flush=True)
 finally:
  try:await asyncio.wait_for(g.close(),10)
  finally:await graph_api.close()
if __name__=='__main__':
 engine=os.environ['LAB_ENGINE']
 chosen=CORPUS
 (ROOT/'selection.json').write_text(json.dumps({c['owner']:{'turn_ids':[t['id'] for t in c['turns']],'question_ids':[q['id'] for q in QS[c['owner']]]} for c in CORPUS},indent=2))
 servers=[]
 try:
  servers.append(launch(f'qwen_server_{LLM_PORT}',LLM_PORT,['-m',os.getenv('QWEN_MODEL','/tmp/qwen3b.gguf'),'-t',os.getenv('LLM_THREADS','6'),'-c',os.getenv('LLM_CONTEXT','16384'),'-ngl',os.getenv('LLM_GPU_LAYERS','0'),'--parallel','1','--alias',MODEL]))
  servers.append(launch(f'bge_server_{EMB_PORT}',EMB_PORT,['-m',os.getenv('BGE_MODEL','/tmp/bge-small.gguf'),'--embedding','--pooling','cls','--embd-normalize','2','-t','2','-ngl','0','-c','8192','-b','2048','-ub','2048','--parallel','1','--alias','bge-local']))
  for (p,_),port in zip(servers,[LLM_PORT,EMB_PORT]):health(port,p)
  api=client(LLM)
  test=api.chat.completions.create(model=MODEL,messages=[{'role':'user','content':'Return JSON with a string field named city with value Paris.'}],response_format={'type':'json_schema','json_schema':{'name':'smoke','schema':{'type':'object','properties':{'city':{'type':'string'}},'required':['city'],'additionalProperties':False}}},temperature=0,max_tokens=32)
  print('SMOKE',test.choices[0].message.content,flush=True)
  assert json.loads(test.choices[0].message.content)['city']=='Paris'
  for c in chosen:
   if engine in FEATURES:run_dream(c,api,engine)
   if engine=='Mem0':run_mem0(c,api)
   if engine=='Graphiti':asyncio.run(run_graphiti(c,api))
 finally:
  for p,log in servers:
   if p.poll() is None:p.terminate()
   try:p.wait(timeout=10)
   except subprocess.TimeoutExpired:p.kill();p.wait()
   log.close()
