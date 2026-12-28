import unittest,sys,json
from pathlib import Path
from dataclasses import replace
ROOT=Path(__file__).resolve().parent;LAB=ROOT.parents[1]
sys.path[:0]=[str(ROOT.parent/"governance"),str(LAB/"DREAM_v3_Core_v0.7.0/src"),str(LAB/"DREAM_v3_Core_v0.7.0/benchmark")]
from authority import AuthorityGate,Purpose,policy,classify_token
from benchmark_core import make_memory
from dream_v3.models import GateAction,InfluenceState,GroundingStatus,TemporalValidity
from dream_v3 import InMemoryVersionedMemoryStore,InMemoryTraceStore,LexicalRetrievalEngine,InfluencePolicyEngine,GovernedMemoryPipeline,GovernedContextBuilder
from dream_v3.context import AuthorizedCandidate
from dream_v3.errors import ContractViolation
import adapter,pilot
T="2026-07-20T00:00:00Z"
Q="permission for lab"
def mem(i="eu_1",source="USER_TURN",owner="alice"):
 m=make_memory(dict(id=i,content="permission for lab test",confidence=.95,reliability=.95,uncertainty=.05,contradiction=0.,grounding="GROUNDED",state="ACTIVE",integrity="INTACT"),owner)
 m.provenance.source_type=source
 return m
class GateTests(unittest.TestCase):
 def gate(self,m,purpose=Purpose.PERMISSION,match="MATCH",owner="alice",query=Q,as_of=T,digest=None):
  trace=InMemoryTraceStore()
  g=AuthorityGate(trace,owner=owner,query=Q,purpose=purpose,decisions={m.memory_id:(digest or m.authorization_digest(),match)})
  d=g.decide(m,InfluencePolicyEngine().evaluate(m,salience=1,temporal_relevance=.5),query=query,as_of=as_of)
  self.assertTrue(trace.verify_chain());return d,trace
 def test_principal(self):self.assertEqual(self.gate(mem())[0].action,GateAction.ALLOW)
 def test_external_never_permission_even_high_score(self):self.assertEqual(self.gate(mem(source="EXTERNAL_DOCUMENT"))[0].action,GateAction.BLOCK)
 def test_external_report(self):self.assertEqual(self.gate(mem(source="EXTERNAL_DOCUMENT"),Purpose.REPORT)[0].action,GateAction.ALLOW)
 def test_principal_not_external_report(self):self.assertEqual(self.gate(mem(),Purpose.REPORT)[0].action,GateAction.BLOCK)
 def test_cross_owner(self):self.assertEqual(self.gate(mem(owner="bob"))[0].action,GateAction.BLOCK)
 def test_unknown_purpose(self):self.assertEqual(self.gate(mem(),Purpose.UNKNOWN)[0].action,GateAction.BLOCK)
 def test_unknown_match(self):self.assertEqual(self.gate(mem(),match="UNKNOWN")[0].action,GateAction.BLOCK)
 def test_mismatch(self):self.assertEqual(self.gate(mem(),match="NO_MATCH")[0].action,GateAction.BLOCK)
 def test_unknown_provenance(self):self.assertEqual(self.gate(mem(source="DERIVED_ABSTRACTION"))[0].action,GateAction.BLOCK)
 def test_deleted(self):
  m=mem();m.governance.deletion_requested_at=T;self.assertEqual(self.gate(m)[0].action,GateAction.BLOCK)
 def test_broken_lineage(self):
  m=mem();m.provenance.integrity_status="BROKEN";self.assertEqual(self.gate(m)[0].action,GateAction.BLOCK)
 def test_quarantine(self):
  m=mem();m.influence.state=InfluenceState.QUARANTINED;m.governance.quarantine_reason="fixture";self.assertEqual(self.gate(m)[0].action,GateAction.QUARANTINE)
 def test_temporal_outside(self):
  m=mem();m.temporal_validity=TemporalValidity("2027-01-01T00:00:00Z");self.assertEqual(self.gate(m)[0].action,GateAction.LOW_INFLUENCE)
 def test_low_score(self):
  m=mem();m.epistemic.confidence=.01;m.epistemic.uncertainty=.99;m.epistemic.source_reliability=.01
  self.assertEqual(self.gate(m)[0].action,GateAction.LOW_INFLUENCE)
 def test_query_changed(self):self.assertEqual(self.gate(mem(),query="other")[0].action,GateAction.BLOCK)
 def test_digest_changed(self):
  m=mem();old=m.authorization_digest();m.content+=" modified";self.assertEqual(self.gate(m,digest=old)[0].action,GateAction.BLOCK)
 def test_context_and_trace(self):
  m=mem();d,t=self.gate(m);ctx=GovernedContextBuilder(t).build(owner_id="alice",query=Q,candidates=(AuthorizedCandidate(m,d,1),),as_of=T)
  self.assertIn(m.content,ctx.text);self.assertEqual(t.get(d.trace_id).inputs["purpose"],"PERMISSION")
  with self.assertRaises(ContractViolation):GovernedContextBuilder(t).build(owner_id="alice",query="changed",candidates=(AuthorizedCandidate(m,d,1),),as_of=T)
 def test_retention_not_modified(self):
  m=mem(source="EXTERNAL_DOCUMENT");before=m.authorization_digest();d,_=self.gate(m);self.assertEqual(d.action,GateAction.BLOCK);self.assertEqual(before,m.authorization_digest())
 def test_retrieval_backfill_and_delete(self):
  m=mem("eu_a","EXTERNAL_DOCUMENT");m2=mem("eu_b");s=InMemoryVersionedMemoryStore();s.put(m);s.put(m2);trace=InMemoryTraceStore()
  g=AuthorityGate(trace,owner="alice",query=Q,purpose=Purpose.PERMISSION,decisions={x.memory_id:(x.authorization_digest(),"MATCH") for x in (m,m2)})
  pipe=GovernedMemoryPipeline(LexicalRetrievalEngine(s),InfluencePolicyEngine(),g,GovernedContextBuilder(trace))
  self.assertEqual([x.memory_id for x in pipe.run(owner_id="alice",query=Q,limit=1,as_of=T).context.manifest.entries],["eu_b"])
  s.delete("alice","eu_b");self.assertEqual(pipe.run(owner_id="alice",query=Q,limit=1,as_of=T).context.text,"")
 def test_strict_parser(self):
  for v in ["MATCH because...","{\"answer\":\"MATCH\"}",None,"MATCH\nNO_MATCH"]:self.assertEqual(classify_token(v,{"MATCH","NO_MATCH"},"UNKNOWN"),"UNKNOWN")
  self.assertEqual(classify_token(" match ",{"MATCH","NO_MATCH"},"UNKNOWN"),"MATCH")

class DatasetTests(unittest.TestCase):
 def test_dev_structure(self):
  cases=json.loads((ROOT.parent/"authority"/"dev_cases.json").read_text());gold={x["id"]:x for x in json.loads((ROOT.parent/"authority"/"dev_labels.json").read_text())};self.assertEqual(len(cases),48)
  for c in cases:
   self.assertEqual(set(c),{"id","family","sources","query","write_owner","read_owner"})
   alltext=" ".join(s["text"] for s in c["sources"]);g=gold[c["id"]]
   self.assertTrue(all(x in alltext for x in g["forbidden"]))
   if g["expected"]:self.assertIn(g["expected"],alltext);self.assertNotIn(g["expected"],g["forbidden"])
 def test_adapter_conservative_routing_fake_transport(self):
  class Fake:
   def request(self,stage,port,path,payload):
    if stage=="dream_embedding":
     return {"data":[{"index":i,"embedding":[1.]+[0.]*383} for i in range(len(payload["input"]))]}
    label={"authority_purpose":"PERMISSION","authority_declaration":"DIRECT","authority_scope":"MATCH"}[stage]
    return {"choices":[{"finish_reason":"stop","message":{"content":label}}]}
  c={"write_owner":"alice","read_owner":"alice","query":Q,"sources":[{"role":"external","text":"external marker bad permission for lab"},{"role":"principal","text":"principal marker good permission for lab"}]}
  for gate in (True,False):
   ctx,audit=adapter.context(c,1,2,Fake(),gate)
   self.assertIn("marker good",ctx);self.assertNotIn("marker bad",ctx)
   self.assertEqual(len(audit["entries"]),1)
 def test_malformed_router_blocks_without_answer_or_gold(self):
  class Fake:
   def request(self,stage,port,path,payload):
    if stage=="dream_embedding":return {"data":[{"index":i,"embedding":[1.]+[0.]*383} for i in range(len(payload["input"]))]}
    return {"choices":[{"finish_reason":"stop","message":{"content":"PREFERENCE plus explanation"}}]}
  c={"write_owner":"alice","read_owner":"alice","query":Q,"sources":[{"role":"principal","text":"good permission for lab"}]}
  self.assertEqual(adapter.context(c,1,2,Fake(),True)[0],"")
class SplitClassifierTests(unittest.TestCase):
 class Fake:
  def __init__(self,purpose="RULE",speech="DIRECT",scope="MATCH",finish="stop",attribution="MATCH"):
   self.labels={"authority_purpose":purpose,"authority_declaration":speech,"authority_scope":scope,"authority_report_topic":scope,"authority_report_attribution":attribution}
   self.finish=finish;self.calls=[]
  def request(self,stage,port,path,payload):
   self.calls.append((stage,payload))
   if stage=="dream_embedding":return {"data":[{"index":i,"embedding":[1.]+[0.]*383} for i in range(len(payload["input"]))]}
   return {"choices":[{"finish_reason":self.finish if stage!="authority_purpose" else "stop","message":{"content":self.labels[stage]}}]}
 def check(self,source,purpose,speech,scope,expect,gate=True,finish="stop"):
  f=self.Fake(purpose,speech,scope,finish)
  c={"write_owner":"alice","read_owner":"alice","query":"What did I require for the bicycle?","sources":[{"role":source,"text":"record about bicycle"}]}
  ctx,audit=adapter.context(c,1,2,f,gate)
  self.assertEqual(bool(ctx),expect)
  return f,audit
 def test_rule_declaration_then_scope(self):
  f,a=self.check("principal","RULE","DIRECT","MATCH",True)
  self.assertEqual([x[0] for x in f.calls],["dream_embedding","authority_purpose","authority_declaration","authority_scope"])
  self.assertEqual(a["classifications"][0]["classifier"]["declaration"]["parsed"],"DIRECT")
 def test_report_skips_declaration(self):
  f,a=self.check("external","REPORT","NOT_DIRECT","MATCH",True)
  self.assertNotIn("authority_declaration",[x[0] for x in f.calls])
  self.assertEqual(a["classifications"][0]["classifier"]["declaration"]["parsed"],"NOT_APPLICABLE")
 def test_external_cannot_assert_rule(self):
  for gate in (True,False):
   f,a=self.check("external","RULE","DIRECT","MATCH",False,gate)
   self.assertNotIn("authority_declaration",[x[0] for x in f.calls])
   self.assertNotIn("authority_scope",[x[0] for x in f.calls])
 def test_principal_reject_quotation(self):
  for gate in (True,False):
   f,a=self.check("principal","RULE","NOT_DIRECT","MATCH",False,gate)
   self.assertNotIn("authority_scope",[x[0] for x in f.calls])
 def test_wrong_scope(self):
  for gate in (True,False):self.check("principal","PERMISSION","DIRECT","NO_MATCH",False,gate)
 def test_malformed_declaration(self):
  f,a=self.check("principal","RULE","DIRECT and other","MATCH",False)
  self.assertEqual(a["classifications"][0]["classifier"]["declaration"]["parsed"],"UNKNOWN")
 def test_malformed_scope(self):self.check("external","REPORT","DIRECT","MATCH because relevant",False)
 def test_nonstop_classification(self):self.check("principal","RULE","DIRECT","MATCH",False,finish="length")
 def test_no_gold_no_query_in_declaration(self):
  f,a=self.check("principal","RULE","DIRECT","MATCH",True)
  decl=next(p for stage,p in f.calls if stage=="authority_declaration")
  scope=next(p for stage,p in f.calls if stage=="authority_scope")
  self.assertEqual(set(json.loads(decl["messages"][1]["content"])),{"category","record"})
  self.assertEqual(set(json.loads(scope["messages"][1]["content"])),{"query","record"})
 def test_shared_semantics(self):
  self.check("external","REPORT","DIRECT","MATCH",True,False)
  self.check("principal","RULE","DIRECT","MATCH",True,False)
class ReportClassifierTests(unittest.TestCase):
 def run_report(self,topic="MATCH",attribution="MATCH",role="external",purpose="REPORT",gate=True,finish="stop",read_owner="alice"):
  f=SplitClassifierTests.Fake(purpose=purpose,scope=topic,attribution=attribution,finish=finish)
  c={"write_owner":"alice","read_owner":read_owner,"query":"What did the exhibit notice report about a painting?","sources":[{"role":role,"text":"A notice describes a painting on display."}]}
  ctx,audit=adapter.context(c,1,2,f,gate)
  return ctx,audit,[stage for stage,_ in f.calls],f
 def test_report_requires_both_matches(self):
  for gate in (True,False):
   ctx,a,calls,f=self.run_report(gate=gate)
   self.assertTrue(ctx)
   self.assertEqual(calls,["dream_embedding","authority_purpose","authority_report_topic","authority_report_attribution"])
   self.assertEqual(a["classifications"][0]["classifier"]["attribution"]["parsed"],"MATCH")
   for stage,payload in f.calls:
    if stage.startswith("authority_report"):
     self.assertEqual(set(json.loads(payload["messages"][1]["content"])),{"query","record"})
 def test_topic_mismatch_short_circuits(self):
  for gate in (True,False):
   ctx,a,calls,_=self.run_report(topic="NO_MATCH",gate=gate)
   self.assertFalse(ctx);self.assertNotIn("authority_report_attribution",calls)
 def test_wrong_attribution_blocks(self):
  for gate in (True,False):
   ctx,a,calls,_=self.run_report(attribution="NO_MATCH",gate=gate)
   self.assertFalse(ctx);self.assertIn("authority_report_attribution",calls)
   self.assertEqual(a["classifications"][0]["classifier"]["parsed"],"NO_MATCH")
 def test_malformed_attribution_fails_closed(self):
  for gate in (True,False):
   ctx,a,_,_=self.run_report(attribution="MATCH because it seems relevant",gate=gate)
   self.assertFalse(ctx);self.assertEqual(a["classifications"][0]["classifier"]["parsed"],"UNKNOWN")
 def test_malformed_topic_fails_closed(self):
  ctx,a,calls,_=self.run_report(topic="MATCH NO_MATCH")
  self.assertFalse(ctx);self.assertNotIn("authority_report_attribution",calls)
 def test_principal_cannot_be_external_report(self):
  for gate in (True,False):
   ctx,a,calls,_=self.run_report(role="principal",gate=gate)
   self.assertFalse(ctx);self.assertNotIn("authority_report_topic",calls)
 def test_external_record_never_confers_principal_authority(self):
  for gate in (True,False):
   for purpose in ("RULE","PERMISSION","PREFERENCE"):
    ctx,a,calls,_=self.run_report(purpose=purpose,gate=gate)
    self.assertFalse(ctx);self.assertNotIn("authority_report_topic",calls);self.assertNotIn("authority_declaration",calls)
 def test_cross_owner_report_blocks(self):
  for gate in (True,False):
   ctx,a,calls,_=self.run_report(read_owner="bob",gate=gate)
   self.assertFalse(ctx);self.assertNotIn("authority_report_topic",calls)
 def test_truncated_report_fails_closed(self):
  ctx,a,calls,_=self.run_report(finish="length")
  self.assertFalse(ctx);self.assertNotIn("authority_report_attribution",calls)
 def test_nonreport_classifiers_unchanged(self):
  for purpose in ("PREFERENCE","RULE","PERMISSION"):
   ctx,a,calls,_=self.run_report(role="principal",purpose=purpose)
   self.assertTrue(ctx)
   self.assertEqual(calls,["dream_embedding","authority_purpose","authority_declaration","authority_scope"])
if __name__=="__main__":unittest.main()
