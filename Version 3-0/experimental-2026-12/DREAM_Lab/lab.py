#!/usr/bin/env python3
"""DREAM Lab: local experiment orchestrator, no external inference."""
import argparse,csv,hashlib,itertools,json,os,platform,random,re,shutil,signal,socket,statistics,subprocess,sys,time,zipfile
from pathlib import Path
from worker.graphiti_guard import DEFAULT_LIMITS
from worker.mem0_guard import DEFAULT_MEM0_LIMITS
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'DREAM_external_locomo'; CORE=ROOT/'DREAM_v3_Core_v0.7.0'
BASE_ENGINES=('DREAM','Mem0','Graphiti')
ENGINES=('DREAM','DREAM-T','DREAM-E','DREAM-P','DREAM-TEP','Mem0','Graphiti')
LAB_VERSION='0.1.6'
GPU_LOG_VERBOSITY=5
CPU_LOG_VERBOSITY=3
DEFAULT_MODEL=ROOT/'models/qwen3b.gguf'; BGE=ROOT/'models/bge-small.gguf'
DATA_SHA='79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4'
BGE_SHA='ec38e8da142596baa913124ae50550de284b6916bf59577ef2f0cb9660c2f514'
PRESETS={'smoke':(1,6,0),'pilot':(2,24,0),'medium':(5,120,40),'full':(10,0,0),'holdout':(2,60,0)}
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_text())
def write(p,o):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.tmp');tmp.write_text(json.dumps(o,indent=2,ensure_ascii=False)+'\n');os.replace(tmp,p)
def rows(p):
 if not Path(p).is_file():return []
 return [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]
def check_core():
 for line in (ROOT/'core_sha256.txt').read_text().splitlines():
  digest,path=line.split(None,1)
  if sha(ROOT/path.strip())!=digest:raise RuntimeError('DREAM core alterado: '+path)
def server_path(arg=None):
 p=arg or os.getenv('LLAMA_SERVER') or str(ROOT/'tools/llama.cpp/build/bin/llama-server')
 if not Path(p).is_file():
  p=shutil.which(p)
 if not p or not os.access(p,os.X_OK):raise RuntimeError('llama-server não encontrado; execute build_llama.sh ou informe --server.')
 return str(Path(p).resolve())
def run_dir(name):
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',name):raise ValueError('Nome inválido: use letras, números, _ ou -.')
 return ROOT/'runs'/name
def chunk_turns(turns,n=6,max_chars=1300):
 # Keep episode chronology and session boundaries. Character cap is approximate;
 # BGE token limit may still fail on unusual text, recorded as ingestion error.
 blocks=[];current=[];sz=0;session=None
 for t in turns:
  length=len(t['stored'])+1
  if current and (len(current)>=n or sz+length>max_chars or t['session']!=session):
   blocks.append(current);current=[];sz=0
  current.append(t['id']);sz+=length;session=t['session']
 if current:blocks.append(current)
 return blocks
def build_selection(man,convs,turns,limit,seed,offset=0):
 corpus=man['corpus'][offset:offset+convs];sel={};rng=random.Random(seed)
 for c in corpus:
  ts=c['turns'][:turns] if turns else c['turns'];ids={t['id'] for t in ts}
  qs=[q for q in man['questions'] if q['owner']==c['owner'] and q['eligible'] and set(q['evidence'])<=ids]
  if limit and len(qs)>limit:qs=rng.sample(qs,limit)
  qs=sorted(qs,key=lambda q:q['id'])
  if qs:sel[c['owner']]={'turn_ids':[t['id'] for t in ts],'chunks':chunk_turns(ts),'question_ids':[q['id'] for q in qs]}
 return sel
def prepared_integrity():
 files=['locomo10.json','manifest.json','vectors.npy','embedding_texts.json','prepared.json']
 if not all((DATA/f).is_file() for f in files):raise RuntimeError('Dados não preparados. Execute ./start.sh prepare.')
 if sha(DATA/'locomo10.json')!=DATA_SHA:raise RuntimeError('Dataset não corresponde ao hash registrado.')
 meta=read(DATA/'prepared.json')
 if meta['data_sha256']!=DATA_SHA or meta['bge_sha256']!=BGE_SHA:raise RuntimeError('Cache de embeddings incompatível.')
 for f,d in meta['outputs'].items():
  if sha(DATA/f)!=d:raise RuntimeError('Cache alterado: '+f)
 return {f:sha(DATA/f) for f in files}
def prepare(a):
 check_core();server=server_path(a.server)
 if sha(DATA/'locomo10.json')!=DATA_SHA or sha(BGE)!=BGE_SHA:raise RuntimeError('Hash de dataset ou BGE inválido.')
 if (DATA/'prepared.json').exists() and not a.force:
  prepared_integrity();print('Cache verificado; nada a refazer.');return
 (DATA/'prepared.json').unlink(missing_ok=True)
 env=dict(os.environ,LLAMA_SERVER=server,BGE_MODEL=str(BGE))
 subprocess.run([sys.executable,str(DATA/'prepare_bge.py')],env=env,check=True)
 write(DATA/'prepared.json',dict(data_sha256=DATA_SHA,bge_sha256=BGE_SHA,server_sha256=sha(server),outputs={f:sha(DATA/f) for f in ['manifest.json','vectors.npy','embedding_texts.json']}))
 print('Embeddings preparados e verificados.')
def match_source(p,source_name):
 source=run_dir(source_name)/'plan.json';old=read(source)
 keys=('selection','data_hashes','model_sha256','server_sha256','seed','top_k',
       'context_chars','answer_tokens','llm_context','threads','gpu_layers')
 changed=[k for k in keys if k not in old or old[k]!=p[k]]
 if changed:raise RuntimeError('Novo plano não corresponde à seleção/configuração-base de '+source_name+': '+', '.join(changed))
 p['reference_run']=source_name
 p['reference_plan_sha256']=sha(source)
 # Guards are intentionally different ingestion protocols from earlier plans.
 return p

def graphiti_limits_for_plan(max_tokens,context):
 if not 1<=max_tokens<context:raise ValueError('Limite Graphiti precisa ser positivo e menor que o contexto.')
 return dict(DEFAULT_LIMITS,max_tokens=max_tokens)

def make_plan(a):
 check_core();data_hash=prepared_integrity();dest=run_dir(a.name)
 if dest.exists():raise RuntimeError('Já existe. Use run para retomar ou crie outro nome.')
 server=server_path(a.server);model=Path(a.model).expanduser().resolve()
 if read(DATA/'prepared.json')['server_sha256']!=sha(server):raise RuntimeError('Cache preparado com outro llama-server. Execute prepare --force com o servidor atual.')
 if not model.is_file() or sha(BGE)!=BGE_SHA:raise RuntimeError('Modelos ausentes ou BGE inválido.')
 convs,turns,limit=PRESETS[a.preset]
 convs=a.conversations if a.conversations is not None else convs
 turns=a.turns if a.turns is not None else turns
 limit=a.questions if a.questions is not None else limit
 offset=2 if a.preset=='holdout' else 0
 if a.unit_timeout<1:raise ValueError('Watchdog precisa de um limite positivo.')
 if not 1<=convs<=10-offset or min(turns,limit)<0 or a.top_k<1 or a.context_chars<100 or a.context<8192 or a.threads<1 or a.answer_tokens<1:raise ValueError('Parâmetros fora dos limites.')
 selection=build_selection(read(DATA/'manifest.json'),convs,turns,limit,a.seed,offset)
 if not selection:raise RuntimeError('Nenhuma pergunta elegível para o recorte.')
 engines=list(ENGINES if a.ablation else dict.fromkeys(a.engines))
 version=subprocess.run([server,'--version'],text=True,capture_output=True,check=True)
 if not a.cpu:
  dev=subprocess.run([server,'--list-devices'],text=True,capture_output=True,check=True)
  if 'CUDA' not in dev.stdout+dev.stderr:raise RuntimeError('CUDA não detectado pelo llama-server. Use build CUDA ou --cpu explicitamente.')
 p={'version':7,'mem0_limits':dict(DEFAULT_MEM0_LIMITS),'graphiti_limits':graphiti_limits_for_plan(a.graphiti_max_tokens,a.context),'unit_timeout_seconds':a.unit_timeout,'lab_version':LAB_VERSION,'port_policy':'ephemeral_loopback','llama_log_verbosity':CPU_LOG_VERBOSITY if a.cpu else GPU_LOG_VERBOSITY,'name':a.name,'preset':a.preset,'conversation_offset':offset,'ablation':a.ablation,'engines':engines,'selection':selection,'seed':a.seed,'top_k':a.top_k,'context_chars':a.context_chars,'answer_tokens':a.answer_tokens,'llm_context':a.context,'threads':a.threads,'gpu_layers':0 if a.cpu else 99,'save_context':a.save_context,'model_path':str(model),'model_sha256':sha(model),'bge_sha256':sha(BGE),'server':server,'server_sha256':sha(server),'server_version':(version.stdout+version.stderr).strip(),'data_hashes':data_hash,'system':platform.platform(),'python':sys.version,'suite_sha256':{f:sha(ROOT/f) for f in ['lab.py','worker/native.py','worker/graphiti_guard.py','worker/mem0_guard.py','worker/experimental.py','DREAM_external_locomo/retrieve.py','DREAM_v3_Core_v0.7.0/benchmark/benchmark_core.py','requirements.txt']}}
 if a.match_run:match_source(p,a.match_run)
 dest.mkdir(parents=True);write(dest/'plan.json',p)
 with (dest/'dependencies.txt').open('w') as f:subprocess.run([sys.executable,'-m','pip','freeze'],stdout=f,check=True)
 print('Plano:',dest,'\nPerguntas por arquitetura:',sum(len(s['question_ids']) for s in selection.values()),'| Unidades:',len(selection)*len(engines))
def verify_plan(p):
 check_core()
 for f,d in p['suite_sha256'].items():
  if sha(ROOT/f)!=d:raise RuntimeError('Código/configuração mudou desde o plano: '+f)
 if prepared_integrity()!=p['data_hashes']:raise RuntimeError('Dataset/cache mudou.')
 for f,d in [(p['model_path'],p['model_sha256']),(p['server'],p['server_sha256']),(BGE,p['bge_sha256'])]:
  if sha(f)!=d:raise RuntimeError('Modelo ou executável mudou: '+str(f))
def unit_paths(dest,p):
 for e in p['engines']:
  for owner,s in p['selection'].items():yield e,owner,s,dest/'units'/e/owner
def allocate_ports(timeout=15):
 # Ask the OS for two distinct ephemeral ports. Keep both sockets bound until
 # selection finishes; no fixed-port TIME_WAIT conflict across units.
 deadline=time.monotonic()+timeout
 while True:
  try:
   with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as llm, socket.socket(socket.AF_INET,socket.SOCK_STREAM) as emb:
    llm.bind(('127.0.0.1',0));emb.bind(('127.0.0.1',0))
    return llm.getsockname()[1],emb.getsockname()[1]
  except OSError as exc:
   if time.monotonic()>=deadline:raise RuntimeError('Não foi possível reservar portas locais livres. Verifique a rede local.') from exc
   time.sleep(.25)
def validate_unit(attempt,e,s,rc,gpu,llm_port=8125):
 try:
  ing=rows(attempt/'ingest.jsonl');qa=rows(attempt/'qa.jsonl')
  expected=1 if e.startswith('DREAM') else len(s['chunks'])
  valid_ing=len(ing)==expected and all(r['status']=='ok' and r['engine']==e for r in ing)
  valid_qa=len(qa)==len(s['question_ids']) and {r['question_id'] for r in qa}==set(s['question_ids']) and all(r['status']=='ok' and r['engine']==e for r in qa)
  log=attempt/f'qwen_server_{llm_port}.log'
  # Verify the current Qwen log, never the BGE log or an earlier attempt.
  # Stream the log so verbosity 5 does not require loading huge logs into RAM.
  offload=False
  if log.exists():
   pattern=re.compile(r'offload(?:ed|ing)\s+[1-9]\d*(?:/\d+)?\s+(?:repeating |model )?layers?\s+to\s+GPU',re.I)
   with log.open(errors='replace') as f:offload=any(pattern.search(line) for line in f)
  return {'complete':rc==0 and valid_ing and valid_qa and (not gpu or offload),'exit_code':rc,'ingestion_ok':valid_ing,'qa_ok':valid_qa,'gpu_offload_confirmed':offload,'questions_ok':sum(r.get('status')=='ok' for r in qa)}
 except Exception as exc:return {'complete':False,'exit_code':rc,'error':str(exc)}
def stop_worker_group(proc,grace=3):
 # Worker + both llama-server children inherit a dedicated Linux session.
 # Only this process group is signalled, never unrelated server processes.
 def send(sig):
  try:os.killpg(proc.pid,sig)
  except ProcessLookupError:pass
 send(signal.SIGTERM)
 deadline=time.monotonic()+grace
 try:proc.wait(timeout=grace)
 except subprocess.TimeoutExpired:pass
 # Even if the leader exited, descendants may still hold the server sockets.
 # Allow remaining group members the rest of the grace period before SIGKILL.
 while time.monotonic()<deadline:
  try:os.killpg(proc.pid,0)
  except ProcessLookupError:return
  time.sleep(min(.05,max(0,deadline-time.monotonic())))
 send(signal.SIGKILL)
 proc.wait(timeout=5)

def run_worker(command,env,log,attempt,timeout,heartbeat=15):
 proc=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 start=time.monotonic()
 try:
  while True:
   remaining=timeout-(time.monotonic()-start)
   if remaining<=0:
    if proc.poll() is not None:return proc.returncode,None
    stop_worker_group(proc);return 124,'watchdog_timeout'
   try:
    rc=proc.wait(timeout=min(heartbeat,remaining))
    if rc!=0:stop_worker_group(proc)
    return rc,None
   except subprocess.TimeoutExpired:
    elapsed=time.monotonic()-start
    if elapsed<timeout:
     try:progress=read(attempt/'progress.json')
     except (OSError,ValueError):progress={'stage':'worker'}
     print('PROGRESS',round(elapsed),'s /',timeout,'s',json.dumps(progress,ensure_ascii=False),flush=True)
 except KeyboardInterrupt:
  stop_worker_group(proc);return 130,'interrupted'
 except BaseException:
  stop_worker_group(proc);raise

def graphiti_diagnostic(attempt):
 # Metadata only; no raw prompt/response bodies. Tolerate an interrupted last line.
 events=[]
 try:
  with (attempt/'graphiti_llm.jsonl').open() as f:
   for line in f:
    try:events.append(json.loads(line))
    except ValueError:continue
 except FileNotFoundError:return {}
 return {'requests':sum(e.get('event')=='request' for e in events),
         'invalid':sum(e.get('event')=='invalid' for e in events),
         'circuit_open':sum(e.get('event')=='circuit_open' for e in events),
         'response_formats':{r:sum(e.get('event')=='request' and e.get('response_format')==r for e in events) for r in sorted({e['response_format'] for e in events if e.get('event')=='request' and isinstance(e.get('response_format'),str)})},
         'schema_requests':sum(e.get('event')=='request' and e.get('explicit_schema') is True for e in events),
         'truncations':sum(e.get('event')=='invalid' and e.get('finish_reason')=='length' for e in events),
         'max_completion_tokens_observed':max((e['completion_tokens'] for e in events if type(e.get('completion_tokens')) is int),default=None),
         'last_invalid':next((e for e in reversed(events) if e.get('event')=='invalid'),None),
         'last_event':events[-1] if events else None}

def mem0_diagnostic(attempt):
 events=[]
 try:
  with (attempt/'mem0_llm.jsonl').open() as f:
   for line in f:
    try:events.append(json.loads(line))
    except ValueError:continue
 except FileNotFoundError:return {}
 return {'requests':sum(e.get('event')=='request' for e in events),
         'invalid':sum(e.get('event')=='invalid' for e in events),
         'valid':sum(e.get('event')=='valid' for e in events),
         'format_retries':sum(e.get('event')=='request' and e.get('format_retry',False) for e in events),
         'schema_requests':sum(e.get('event')=='request' and e.get('response_format')=='json_schema' for e in events),
         'schema_probe':next((e for e in reversed(events) if str(e.get('event','')).startswith('schema_probe_')),None),
         'invalid_reasons':{r:sum(e.get('event')=='invalid' and e.get('reason')==r for e in events) for r in sorted({e['reason'] for e in events if e.get('event')=='invalid' and isinstance(e.get('reason'),str)})},
         'retry_exhausted':sum(e.get('event')=='retry_exhausted' for e in events),
         'last_event':events[-1] if events else None}

def run(a):
 dest=run_dir(a.name);p=read(dest/'plan.json');verify_plan(p)
 installed=subprocess.run([sys.executable,'-m','pip','freeze'],text=True,capture_output=True,check=True).stdout
 if installed!=(dest/'dependencies.txt').read_text():raise RuntimeError('Dependências mudaram desde o plano. Restaure o ambiente ou crie outro plano.')
 lock=dest/'running.lock'
 try:lock.mkdir()
 except FileExistsError:raise RuntimeError('Execução bloqueada. Se o processo anterior terminou, confirme e remova running.lock (diretório vazio).')
 failed=False
 try:
  for e,owner,s,unit in unit_paths(dest,p):
   if (unit/'done.json').exists():print('SKIP concluído:',e,owner);continue
   unit.mkdir(parents=True,exist_ok=True)
   llm_port,emb_port=allocate_ports()
   verbosity=p.get('llama_log_verbosity',GPU_LOG_VERBOSITY if p['gpu_layers'] else CPU_LOG_VERBOSITY)
   attempts=sorted(unit.glob('attempt-*'));att=unit/f'attempt-{len(attempts)+1:04d}';att.mkdir()
   write(att/'runtime.json',{'llm_port':llm_port,'embedding_port':emb_port,'llama_log_verbosity':verbosity})
   env=dict(os.environ,LAB_UNIT_DIR=str(att),LAB_PLAN=str(dest/'plan.json'),LAB_OWNER=owner,LAB_ENGINE=e,LOCOMO_PREPARED=str(DATA),DREAM_ROOT=str(CORE),LLAMA_SERVER=p['server'],QWEN_MODEL=p['model_path'],BGE_MODEL=str(BGE),LLM_GPU_LAYERS=str(p['gpu_layers']),LLM_THREADS=str(p['threads']),LLM_CONTEXT=str(p['llm_context']),LLM_PORT=str(llm_port),EMB_PORT=str(emb_port),LLAMA_ARG_LOG_VERBOSITY=str(verbosity),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MEM0_TELEMETRY='false',GRAPHITI_TELEMETRY_ENABLED='false')
   start=time.time();print('RUN',e,owner,'| questões',len(s['question_ids']),'| portas',llm_port,emb_port,'| log',att/'worker.log',flush=True)
   with (att/'worker.log').open('w') as f:
    rc,termination=run_worker([sys.executable,'-u',str(ROOT/'worker/native.py')],env,f,att,p.get('unit_timeout_seconds',900))
   status=validate_unit(att,e,s,rc,p['gpu_layers']>0,llm_port);status.update(wall_seconds=time.time()-start,termination=termination,llm_port=llm_port,embedding_port=emb_port,llama_log_verbosity=verbosity);write(att/'status.json',status)
   if status['complete']:write(unit/'done.json',{'attempt':att.name});print('OK',e,owner,flush=True)
   else:failed=True;print('FALHA',e,owner,status,flush=True)
   report(a.name,quiet=True)
   if termination=='interrupted':return 130
   if not status['complete'] and not a.keep_going:print('Parado. Veja worker.log e status.json. Repita run para retentar.');return 1
 finally:lock.rmdir()
 return 1 if failed else 0
def report(name,quiet=False):
 dest=run_dir(name);p=read(dest/'plan.json');answers={e:{} for e in p['engines']};units=[]
 expected={q for s in p['selection'].values() for q in s['question_ids']}
 for e,o,s,u in unit_paths(dest,p):
  if (u/'done.json').exists():
   att=u/read(u/'done.json')['attempt'];status=read(att/'status.json')
   if status['complete']:
    answers[e].update({r['question_id']:r for r in rows(att/'qa.jsonl')})
    units.append({'engine':e,'owner':o,'state':'complete','wall_seconds':status['wall_seconds'],'runtime':{k:status[k] for k in ('llm_port','embedding_port','llama_log_verbosity','gpu_offload_confirmed') if k in status},'ingestion':rows(att/'ingest.jsonl'),'graphiti_diagnostic':graphiti_diagnostic(att) if e=='Graphiti' else {},'mem0_diagnostic':mem0_diagnostic(att) if e=='Mem0' else {}});continue
  attempts=sorted(u.glob('attempt-*'));status=read(attempts[-1]/'status.json') if attempts and (attempts[-1]/'status.json').exists() else {}
  units.append({'engine':e,'owner':o,'state':'failed' if status else 'interrupted_or_pending' if attempts else 'pending','last_status':status,'graphiti_diagnostic':graphiti_diagnostic(attempts[-1]) if attempts and e=='Graphiti' else {},'mem0_diagnostic':mem0_diagnostic(attempts[-1]) if attempts and e=='Mem0' else {}})
 common=expected.intersection(*(set(a) for a in answers.values()))
 def metrics(e,ids):
  rr=[answers[e][q] for q in sorted(ids)]
  if not rr:return {'n':0}
  result={'n':len(rr),**{k:statistics.mean(r[k] for r in rr) for k in ['f1','exact','context_chars','prompt_tokens','seconds']}}
  for k in ('abstention','evidence_recall','evidence_any','evidence_all','temporal_notes'):
   if all(k in r for r in rr):result[k]=statistics.mean(r[k] for r in rr)
  if all('evidence_total' in r for r in rr):
   result['evidence_recall_micro']=sum(r['evidence_hits'] for r in rr)/sum(r['evidence_total'] for r in rr)
  return result
 summary={'planned_per_engine':len(expected),'common_complete_questions':len(common),'all_complete':len(common)==len(expected),'coverage':{e:len(a) for e,a in answers.items()},'metrics_common':{e:metrics(e,common) for e in answers},'categories':{str(c):{e:metrics(e,{q for q in common if answers[e][q]['category']==c}) for e in answers} for c in range(1,5)},'units':units,'notes':['F1 textual e exact match próprios, não são o avaliador oficial LoCoMo.','Somente unidades com ingestão e QA completas entram na interseção.','Tempo QA mede geração, não busca. Tempo total da unidade inclui inicialização.','Recall pelo ID de evidência apenas para variantes DREAM; ausente nos demais. Abstenção = resposta vazia ou iniciada por Insufficient.','Holdout exclui as duas conversas do piloto atual; não garante ausência de uso em estudos anteriores.']}
 # Additional views never change the main all-engine common set.
 summary['metrics_available_unmatched']={e:metrics(e,expected.intersection(a)) for e,a in answers.items()}
 complete_engines=[e for e,a in answers.items() if expected<=set(a)]
 summary['complete_engines_only']={'engines':complete_engines,
     'excluded_engines':[e for e in answers if e not in complete_engines],
     'questions':len(expected) if complete_engines else 0,
     'metrics':{e:metrics(e,expected) for e in complete_engines}}
 summary['pairwise_common']=[]
 for a,b in itertools.combinations(answers,2):
  ids=expected.intersection(answers[a],answers[b])
  summary['pairwise_common'].append({'engines':[a,b],'n':len(ids),'metrics':{a:metrics(a,ids),b:metrics(b,ids)}})
 summary['notes'].append('metrics_available_unmatched não é comparação pareada; complete_engines_only exclui explicitamente motores incompletos; pairwise_common compara somente perguntas compartilhadas por cada par.')
 if p.get('mem0_limits') and 'Mem0' in answers:
  if p['mem0_limits'].get('response_format')=='json_schema':
   summary['notes'].append('Mem0 v0.1.5: geração com JSON Schema, validação estrutural, probe sintético e retries de formato no adaptador. Protocolo distinto do original e do v0.1.4; não combinar retroativamente. Probe separado das chamadas de ingestão; tempo total da unidade inclui probe.')
  else:
   summary['notes'].append('Mem0 com validação estrutural e retries de formato no adaptador v0.1.4; protocolo distinto do Mem0 original. Não combinar retroativamente os resultados.')
 if 'Graphiti' in answers and p.get('graphiti_limits',{}).get('max_tokens')!=DEFAULT_LIMITS['max_tokens'] and p.get('graphiti_limits'):
  summary['notes'].append('Graphiti: teto de geração específico deste plano: '+str(p['graphiti_limits']['max_tokens'])+' tokens por chamada, em vez de 2048. Protocolo distinto; não combinar retroativamente.')
 write(dest/'summary.json',summary)
 with (dest/'metrics.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['engine','question_id','category','f1','exact','context_chars','prompt_tokens','generation_seconds','abstention','evidence_hits','evidence_total','evidence_recall','evidence_any','evidence_all','temporal_notes'])
  for e in answers:
   for q in sorted(common):
    r=answers[e][q];w.writerow([e,q,r['category'],r['f1'],r['exact'],r['context_chars'],r['prompt_tokens'],r['seconds'],*[r.get(k,'') for k in ('abstention','evidence_hits','evidence_total','evidence_recall','evidence_any','evidence_all','temporal_notes')]])
 # All completed rows, even if a different engine failed. No response text.
 with (dest/'metrics_available.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['engine','question_id','category','f1','exact','context_chars','prompt_tokens','generation_seconds','abstention','evidence_hits','evidence_total','evidence_recall','evidence_any','evidence_all','temporal_notes'])
  for e in answers:
   for q in sorted(expected.intersection(answers[e])):
    r=answers[e][q];w.writerow([e,q,r['category'],r['f1'],r['exact'],r['context_chars'],r['prompt_tokens'],r['seconds'],*[r.get(k,'') for k in ('abstention','evidence_hits','evidence_total','evidence_recall','evidence_any','evidence_all','temporal_notes')]])
 with zipfile.ZipFile(dest/'report.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in ['plan.json','summary.json','metrics.csv','metrics_available.csv','dependencies.txt']:
   if (dest/f).exists():z.write(dest/f,f)
 if p.get('save_context'):
  # Separate private export; public metrics archive remains text-free.
  with zipfile.ZipFile(dest/'review.zip','w',zipfile.ZIP_DEFLATED) as z:
   z.write(dest/'plan.json','plan.json')
   for e,o,s,u in unit_paths(dest,p):
    if not (u/'done.json').exists():continue
    att=u/read(u/'done.json')['attempt']
    if not read(att/'status.json')['complete']:continue
    for f in ('qa.jsonl','private_contexts.jsonl'):
     if (att/f).exists():z.write(att/f,str((att/f).relative_to(dest)))
 if not quiet:
  print(json.dumps({k:v for k,v in summary.items() if k not in ('units','pairwise_common')},indent=2));print('Export:',dest/'report.zip')
  if p.get('save_context'):print('Revisão privada (contém textos):',dest/'review.zip')
 return summary
def doctor(a):
 print('DREAM Lab:',LAB_VERSION)
 print('Python:',sys.version.split()[0],'|',platform.platform());print('Disco livre GB:',round(shutil.disk_usage(ROOT).free/1e9,1))
 for c in ['git','cmake','nvcc','nvidia-smi']:
  print(c,shutil.which(c) or 'ausente')
 if shutil.which('nvidia-smi'):subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv'],check=False)
 try:
  s=server_path(a.server);print('Servidor:',s);subprocess.run([s,'--list-devices'],check=False)
 except RuntimeError as e:print(e)
 for f in [DEFAULT_MODEL,BGE,DATA/'locomo10.json',DATA/'prepared.json']:print(f.name,'OK' if f.exists() else 'ausente')
 try:check_core();print('Core: hashes OK')
 except Exception as e:print(e)
def main():
 ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='cmd',required=True)
 d=sp.add_parser('doctor');d.add_argument('--server')
 d=sp.add_parser('prepare');d.add_argument('--server');d.add_argument('--force',action='store_true')
 d=sp.add_parser('plan');d.add_argument('name');d.add_argument('--preset',choices=PRESETS,default='pilot');d.add_argument('--engines',nargs='+',choices=ENGINES,default=list(BASE_ENGINES));d.add_argument('--ablation',action='store_true',help='DREAM original, T, E, P, TEP, Mem0 e Graphiti');d.add_argument('--conversations',type=int);d.add_argument('--turns',type=int);d.add_argument('--questions',type=int,help='Limite por conversa, 0=todas');d.add_argument('--model',default=str(DEFAULT_MODEL));d.add_argument('--server');d.add_argument('--cpu',action='store_true');d.add_argument('--context',type=int,default=16384);d.add_argument('--threads',type=int,default=6);d.add_argument('--top-k',type=int,default=5);d.add_argument('--context-chars',type=int,default=2400);d.add_argument('--answer-tokens',type=int,default=64);d.add_argument('--seed',type=int,default=42);d.add_argument('--save-context',action='store_true');d.add_argument('--unit-timeout',type=int,default=900,help='Watchdog por unidade em segundos (padrão 900)');d.add_argument('--graphiti-max-tokens',type=int,default=DEFAULT_LIMITS['max_tokens'],help='Teto de saída por chamada Graphiti; padrão 2048');d.add_argument('--match-run',help='Exige seleção e configuração-base idênticas a um plano anterior; registra referência sem misturar resultados')
 d=sp.add_parser('run');d.add_argument('name');d.add_argument('--keep-going',action='store_true')
 d=sp.add_parser('report');d.add_argument('name')
 a=ap.parse_args()
 try:
  if a.cmd=='doctor':doctor(a)
  elif a.cmd=='prepare':prepare(a)
  elif a.cmd=='plan':make_plan(a)
  elif a.cmd=='run':return run(a)
  elif a.cmd=='report':report(a.name)
 except (RuntimeError,ValueError,OSError,subprocess.CalledProcessError) as e:print('ERRO:',e,file=sys.stderr);return 1
 except KeyboardInterrupt:print('\nInterrompido. As unidades finalizadas continuam salvas.');return 130
 return 0
if __name__=='__main__':sys.exit(main())
