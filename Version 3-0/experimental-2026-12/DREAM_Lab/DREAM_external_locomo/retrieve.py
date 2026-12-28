"""LoCoMo retrieval comparison. All systems ingest the exact same turn text.
DREAM semantic adapter replaces only lexical retrieval; governance core frozen.
Mem0 infer=False and Graphiti direct node/edge saves, not native LLM extraction.
"""
import os,sys,json,asyncio,tempfile,re
from pathlib import Path
from uuid import uuid5,NAMESPACE_URL
from datetime import datetime,timezone
from unittest.mock import patch
import numpy as np
ROOT=Path(__file__).parent; CORE=Path(os.getenv("DREAM_ROOT",ROOT.parent/"DREAM_v3_Core_v0.7.0"))
sys.path.insert(0,str(CORE/"benchmark"))
from benchmark_core import make_memory, GovernedMemoryPipeline, LexicalRetrievalEngine, InfluencePolicyEngine, HygieneGate, GovernedContextBuilder, InMemoryVersionedMemoryStore, InMemoryTraceStore
from dream_v3.retrieval import RetrievalCandidate,terms
os.environ["MEM0_TELEMETRY"]="false";os.environ["GRAPHITI_TELEMETRY_ENABLED"]="false"
os.environ["MEM0_DIR"]=tempfile.mkdtemp(prefix="locomo-mem0-")
manifest=json.loads((ROOT/"manifest.json").read_text());corpus=manifest["corpus"];questions=manifest["questions"]
texts=json.loads((ROOT/"embedding_texts.json").read_text());vectors=np.load(ROOT/"vectors.npy")
idx={t:i for i,t in enumerate(texts)}
normalized_idx={" ".join(t.split()):i for i,t in enumerate(texts)}
K=10
def vec(t):
 if t not in idx: t=re.sub(r"^\[D\d+:\d+\] ","",t,count=1)
 if t not in idx and " ".join(t.split()) in normalized_idx:return vectors[normalized_idx[" ".join(t.split())]]
 if t not in idx:raise KeyError("unknown embedding text "+repr(t[:70]))
 return vectors[idx[t]]
def qs(owner):return [q for q in questions if q["owner"]==owner]
def emit(f,q,results):
 f.write(json.dumps({"question_id":q["id"],"results":results},ensure_ascii=False)+"\n");f.flush()
class SemanticRetriever:
 def __init__(self,store,owner,turns):
  self.store=store;self.owner=owner;self.memories=[store.get(owner,"eu_"+x["id"]).memory for x in turns];self.mat=np.array([vec(x["text"]) for x in turns])
 def retrieve(self,*,owner_id,query,limit=None):
  if owner_id!=self.owner:return ()
  scores=self.mat@vec(query); candidates=[(float(s),m) for s,m in zip(scores,self.memories) if s>0.00001]
  candidates.sort(key=lambda x:(-x[0],x[1].memory_id))
  if limit is not None:candidates=candidates[:limit]
  return tuple(RetrievalCandidate(m,min(1.,s),tuple(sorted(terms(query)&terms(m.content))),i) for i,(s,m) in enumerate(candidates,1))
def dream(f):
 for c in corpus:
  owner=c["owner"];s=InMemoryVersionedMemoryStore()
  for r in c["turns"]:
   # Provenance of exact transcript is intact, but statement truth unverified.
   raw=dict(id="eu_"+r["id"],content=r["stored"],confidence=.5,reliability=.5,uncertainty=.5,contradiction=0.,grounding="UNVERIFIED",state="ACTIVE",integrity="INTACT")
   s.put(make_memory(raw,owner))
  retrievers={"DREAM_semantic":SemanticRetriever(s,owner,c["turns"]),"DREAM_lexical":LexicalRetrievalEngine(s)}
  for q in qs(owner):
   result={}
   for n,ret in retrievers.items():
    trace=InMemoryTraceStore();p=GovernedMemoryPipeline(ret,InfluencePolicyEngine(),HygieneGate(trace),GovernedContextBuilder(trace,max_characters=6000))
    d=p.run(owner_id=owner,query=q["question"],limit=K,as_of="2026-01-01T00:00:00Z")
    result[n]=[e.memory_id[3:] for e in d.context.manifest.entries]
   emit(f,q,result)
  print("dream",owner,flush=True)
def mem0(f):
 from mem0 import Memory
 from qdrant_client import QdrantClient
 class Embed:
  def embed(self,text,memory_action=None):return vec(text).tolist()
  def embed_batch(self,texts,memory_action=None):return [self.embed(t) for t in texts]
 class NoLLM:
  def __getattr__(self,name):raise RuntimeError("LLM extraction intentionally unavailable")
 for c in corpus:
  owner=c["owner"]
  with tempfile.TemporaryDirectory() as folder:
   with patch("mem0.memory.main.EmbedderFactory.create",return_value=Embed()),patch("mem0.memory.main.LlmFactory.create",return_value=NoLLM()):
    m=Memory.from_config({"vector_store":{"provider":"qdrant","config":{"client":QdrantClient(":memory:"),"embedding_model_dims":384,"collection_name":"locomo"}},"embedder":{"provider":"openai","config":{"model":"text-embedding-3-small","embedding_dims":384}},"llm":{"provider":"openai","config":{"model":"gpt-4o-mini"}},"history_db_path":folder+"/history.db"})
   for r in c["turns"]:
    m.add(r["stored"],user_id=owner,infer=False,metadata={"record_id":r["id"]})
   for q in qs(owner):
    x=m.search(q["question"],filters={"user_id":owner},top_k=K,threshold=.00001)["results"]
    emit(f,q,{"Mem0_semantic":[e["metadata"]["record_id"] for e in x]})
   print("mem0",owner,flush=True)
async def graphiti(f):
 from graphiti_core import Graphiti
 from graphiti_core.embedder.client import EmbedderClient
 from graphiti_core.llm_client.client import LLMClient
 from graphiti_core.cross_encoder.client import CrossEncoderClient
 from graphiti_core.driver.kuzu_driver import KuzuDriver
 from graphiti_core.nodes import EntityNode
 from graphiti_core.edges import EntityEdge
 from graphiti_core.search.search_config import SearchConfig,EdgeSearchConfig,EdgeSearchMethod
 from graphiti_core.search.search_filters import SearchFilters
 class Embed(EmbedderClient):
  async def create(self,input_data):return vec(input_data if isinstance(input_data,str) else input_data[0]).tolist()
  async def create_batch(self,input_data):return [vec(t).tolist() for t in input_data]
 class NoLLM(LLMClient):
  def __init__(self):super().__init__(None)
  async def _generate_response(self,*a,**kw):raise RuntimeError("LLM extraction unavailable")
  async def generate_response(self,*a,**kw):raise RuntimeError("LLM extraction unavailable")
 class NoReranker(CrossEncoderClient):
  async def rank(self,*a,**kw):raise RuntimeError("reranker disabled")
 def uid(*a):return str(uuid5(NAMESPACE_URL,"/".join(a)))
 created=datetime(2026,1,1,tzinfo=timezone.utc)
 for c in corpus:
  owner=c["owner"];driver=KuzuDriver();g=Graphiti(graph_driver=driver,embedder=Embed(),llm_client=NoLLM(),cross_encoder=NoReranker())
  # Turn graph, not extracted knowledge graph; each edge is a transcript turn.
  src=EntityNode(uuid=uid(owner,"conversation"),name=owner,group_id=owner,name_embedding=vec(c["turns"][0]["text"]).tolist());await src.save(driver)
  for r in c["turns"]:
   v=vec(r["text"]).tolist()
   dst=EntityNode(uuid=uid(owner,r["id"],"turn"),name=r["id"],group_id=owner,name_embedding=v);await dst.save(driver)
   edge=EntityEdge(uuid=uid(owner,r["id"],"edge"),source_node_uuid=src.uuid,target_node_uuid=dst.uuid,name="CONTAINS_TURN",fact=r["stored"],fact_embedding=v,group_id=owner,created_at=created,attributes={"record_id":r["id"]})
   await edge.save(driver)
  cfg=SearchConfig(edge_config=EdgeSearchConfig(search_methods=[EdgeSearchMethod.cosine_similarity],sim_min_score=.00001),limit=K)
  for q in qs(owner):
   resp=await g.search_(q["question"],config=cfg,group_ids=[owner],search_filter=SearchFilters(),query_vector=vec(q["question"]).tolist())
   emit(f,q,{"Graphiti_semantic":[e.attributes["record_id"] for e in resp.edges]})
  await g.close();del g,driver
  print("graphiti",owner,flush=True)
if __name__=="__main__":
 engine=sys.argv[1]
 with (ROOT/(engine+".jsonl")).open("w") as f:
  if engine=="dream":dream(f)
  elif engine=="mem0":mem0(f)
  elif engine=="graphiti":asyncio.run(graphiti(f))
  else:raise ValueError(engine)
