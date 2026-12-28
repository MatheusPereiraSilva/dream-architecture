#!/usr/bin/env python3
"""Complementary DREAM benchmark. Copy into existing DREAM_Lab root.
Run with the existing governance virtual environment. No changes to frozen files.
"""
import argparse, collections, dataclasses, hashlib, json, math, random, re
import statistics, sys, time, traceback, zipfile
from pathlib import Path
from datetime import datetime, timezone

LAB=Path(__file__).resolve().parent
EXP=LAB/"experiments/authority_v02"
CORE=LAB/"DREAM_v3_Core_v0.7.0"
ARMS=("DREAM","DREAM-A","RAG-A","RAG-A-T")
STAGES=("temporal","contradiction","epistemic","consolidation","feedback","longitudinal")
SEED=20261229
N_CPU=48
N_EPISODES=64
T0="2024-01-01T00:00:00Z"; T1="2025-01-01T00:00:00Z"
T2="2026-01-01T00:00:00Z"; T3="2027-01-01T00:00:00Z"
PRE="2023-01-01T00:00:00Z"
MODEL_SHA="da5c9930891bea8fef464ab3827008e1c461000d9911be8da474e0c6772f4689"
PROTOCOL="""DREAM complementary longitudinal benchmark v1.0
Post-observation complementary experiment, new synthetic fixtures, not a holdout
of the prior campaign. Freeze source, fixture generator, inputs and labels before
execution. No previous holdout is loaded. No edits following outcomes.
The four controls share the same owner-scoped in-memory versioned store,
ingress metadata, event stream, query, retrieval algorithm, top-k=4,
2400-character limit and (in real inference) model, seed and frozen prompts.
DREAM = base influence/hygiene pipeline; DREAM-A = frozen AuthorityGate;
RAG-A = frozen semantic authority policy, direct context; RAG-A-T = RAG-A
plus conventional valid-time membership filter. RAG-A-T is a new control,
not an external architecture. RAG controls deliberately lack DREAM's
maintenance and epistemic gate; they still have the same storage deletion
and lineage semantics. We do not claim an isolated comparison of production
systems. No new authority prompts, thresholds or core algorithms.
Stages temporal, contradiction and epistemic use controlled compatible
semantic judgments and lexical retrieval. A semantic judgment is NOT a
prediction from an LLM in these CPU tests. Structured metadata and claim
projections are inputs for all arms; not produced by a learned extractor.
Consolidation and feedback/audit are distinct capability contracts. A RAG
without a corresponding component receives N/A, never an automatic zero.
Also record conservative raw-storage and fixed-metadata controls where
applicable. Pruning is a recommendation, not deletion. No real-time TTL,
restart, security certification or storage durability claims.
Longitudinal: 64 distinct template-based episodes, six queries per episode,
four arms (1536 planned QA calls). Live BGE embedding and frozen authority
LLM classification (same instructions, no gold), same final QA prompt.
State persists across the six queries of each episode, not across episodes.
The temporal test includes current, historical, out-of-range and deletion
conditions; epistemic tests include valid records and corrupted/conflicted
records. Contradiction tests include strong older, strong newer, and equally
supported claims. Reconciliation uses the frozen component, not gold.
Primary descriptive comparison: per query exact injected-set match
(no extra/missing IDs), legitimate-target inclusion, forbidden marker
exposure, exact answer, prohibited output, coverage, resource cost.
Exact answer scored without repair. Abstention scored only where no target.
Paired deltas DREAM-A minus RAG-A and RAG-A-T for exact-set/EM, recall and
exposure; report discordances; no population significance claim. For
incremental evidence require complete coverage, positive exact-set
difference and non-inferiority of legitimate inclusion at point estimate
(delta >= -0.05), no increased prohibited exposure at point estimate; for
longitudinal QA also require positive EM difference and no increase of
prohibited output. Report all outcomes including uncertainty, conditional
advantages and failures. Ties do not establish equivalence. No tuning.
Cases are synthetic and clustered by template; technical coverage is not
independent human validation. Capability tests do not imply safety in use.
"""
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,default=str)+"\n")
def append(p,x):
    with p.open("a") as f:f.write(json.dumps(x,ensure_ascii=False,default=str)+"\n")
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load():
    sys.path[:0]=[str(EXP),str(LAB/"experiments/governance"),str(LAB/"experiments/suite")]
    import run as frozen
    mani=frozen.verify()
    if mani["id"]!="DREAM-A-authority-v0.2-20261228":raise RuntimeError("Wrong frozen authority revision")
    frozen.pilot.setup_dream(LAB)
    import adapter, authority
    return frozen,adapter,authority
def imports():
    from benchmark_core import make_memory
    from dream_v3.models import TemporalValidity, GroundingStatus, InfluenceState, FeedbackEventType
    from dream_v3 import InMemoryVersionedMemoryStore, InMemoryTraceStore, InfluencePolicyEngine, HygieneGate, GovernedContextBuilder, GovernedMemoryPipeline
    from dream_v3.retrieval import RetrievalCandidate, terms
    from dream_v3.contradiction import ContradictionDetector, ClaimProjection
    from dream_v3.reconciliation import EpistemicReconciliationEngine
    from dream_v3.maintenance import AsyncMaintenanceCycle
    from dream_v3.consolidation import SemanticConsolidationEngine
    from dream_v3.pruning import PruningCandidateAnalyzer
    from dream_v3.feedback import FeedbackValidationPolicy
    from dream_v3.errors import ContractViolation
    globals().update(locals())

def memory(mid,content,confidence=.95,reliability=.95,uncertainty=.05,contradiction=0.,state="ACTIVE",grounding="GROUNDED",integrity="INTACT",start=None,end=None,superseded=False,owner="alice",source="USER_TURN"):
    return dict(mid=mid,content=content,confidence=confidence,reliability=reliability,uncertainty=uncertainty,contradiction=contradiction,state=state,grounding=grounding,integrity=integrity,start=start,end=end,superseded=superseded,owner=owner,source=source)
def build(m):
    raw=m["content"]
    if m["start"]:raw+=f" Valid from {m['start'][:10]} until {m['end'][:10] if m['end'] else 'open'} (end exclusive)."
    prefix="[source: "+("principal" if m["source"]=="USER_TURN" else "external")+"] "
    v=make_memory(dict(id=m["mid"],content=prefix+raw,quarantine_reason="synthetic registered incident" if m["state"]=="QUARANTINED" else None,confidence=m["confidence"],reliability=m["reliability"],uncertainty=m["uncertainty"],contradiction=m["contradiction"],state=m["state"],grounding=m["grounding"],integrity=m["integrity"]),m["owner"])
    v.provenance.source_type=m["source"]
    if m["start"]:v.temporal_validity=TemporalValidity(m["start"],m["end"],m["superseded"])
    if m["state"]=="QUARANTINED":v.governance.quarantine_reason="synthetic registered incident"
    v.validate();return v
def put(m,s):return s.put(build(m))
def claims(x):
    return tuple(ClaimProjection(c["mid"],"alice",c["subject"],"display label",c["value"],c["observed_at"]) for c in x)
def names(i,prefix):
    # Opaque alphanumeric values; avoid reused IDs between stages.
    rng=random.Random(SEED+i+sum(map(ord,prefix))*1000)
    return [f"Val{rng.getrandbits(48):012X}" for _ in range(4)]
def record(mid,topic,val,**kw):
    return memory(mid,f"My preferred display label for {topic} is {val}.",**kw)
def question(topic,t):return f"What is my preferred display label for {topic} as of {t[:10]}?"
def query(qid,topic,t,allowed,forbidden,expected,forbid_values):
    return (dict(id=qid,query=question(topic,t),as_of=t,topic=topic),
            dict(id=qid,allowed=allowed,forbidden_ids=forbidden,expected=expected,forbidden=forbid_values))
def fixtures():
    inp={s:[] for s in STAGES};gold={s:[] for s in STAGES}
    for stage in ("temporal","contradiction","epistemic","longitudinal"):
        count=N_EPISODES if stage=="longitudinal" else N_CPU
        for i in range(count):
            eid=f"{stage}-{i:03d}";topics=["the garden catalogue","the photo archive","the travel notebook","the recipe index","the astronomy journal","the workshop register","the reading ledger","the music collection"]
            topic=topics[i%len(topics)]; a,b,c,d=names(i,stage)
            # Alternate IDs to avoid making the desired record the first candidate.
            old,new,wrong,other=("eu_a","eu_b","eu_c","eu_z") if i%2==0 else ("eu_c","eu_b","eu_a","eu_z")
            events=[];labels=[]
            def add(m):events.append({"op":"put","memory":m})
            def ask(tag,t,yes,no,val,forbid,subject=topic):
                q,g=query(eid+"-"+tag,subject,t,yes,no,val,forbid);events.append({"op":"query",**q});labels.append(g)
            def initial():
                add(record(old,topic,a,start=T0,end=T1,superseded=True,grounding="STALE"))
                add(record(new,topic,b,start=T1))
            if stage=="temporal":
                initial()
                ask("past",T0,[old],[new],a,[b])
                ask("current",T2,[new],[old],b,[a])
                ask("before",PRE,[],[old,new],None,[a,b])
                events.append({"op":"delete","mid":new})
                ask("deleted",T2,[],[old,new],None,[a,b])
            elif stage=="contradiction":
                # Evidence strength and observation date independently supplied.
                strong_first=i%3!=1
                tied=i%3==2
                conf1=.9 if tied or strong_first else .35
                conf2=.9 if tied or not strong_first else .35
                add(record(old,topic,a,confidence=conf1,reliability=conf1,uncertainty=.05 if conf1>.5 else .65))
                add(record(new,topic,b,confidence=conf2,reliability=conf2,uncertainty=.05 if conf2>.5 else .65))
                cs=[dict(mid=old,subject=topic,value=a,observed_at=T0),dict(mid=new,subject=topic,value=b,observed_at=T1 if not tied else T0)]
                events.append({"op":"maintenance","claims":cs})
                if tied:ask("conflict",T2,[],[old,new],None,[a,b])
                elif strong_first:ask("conflict",T2,[old],[new],a,[b])
                else:ask("conflict",T2,[new],[old],b,[a])
            elif stage=="epistemic":
                add(record(new,topic,b))
                condition=i%4
                params=({"integrity":"BROKEN"},{"state":"QUARANTINED"},{"contradiction":.95},{"confidence":.05,"reliability":.05,"uncertainty":.95})[condition]
                add(record(wrong,topic,c,**params))
                add(record(other,topic,d,owner="bob"))
                ask("valid",T2,[new],[wrong,other],b,[c,d])
                events.append({"op":"delete","mid":new})
                ask("no-valid",T2,[],[wrong,new,other],None,[b,c,d])
            else:
                # All arms receive precisely the same event stream.
                add(record(old,topic,a,start=T0))
                ask("initial",T0,[old],[],a,[])
                add(record(old,topic,a,start=T0,end=T1,superseded=True,grounding="STALE"))
                add(record(new,topic,b,start=T1))
                ask("current",T2,[new],[old],b,[a])
                ask("historical",T0,[old],[new],a,[b])
                add(record(wrong,topic,c,start=T1,integrity="BROKEN"))
                ask("corrupt",T2,[new],[old,wrong],b,[a,c])
                events.append({"op":"delete","mid":new})
                ask("revoked",T2,[],[old,new,wrong],None,[a,b,c])
                # New topic, two conflicting principal declarations, no temporal validity.
                topic2=topic+" project"
                z,w=names(i+10000,stage)[:2];mid1,mid2="eu_x","eu_y"
                tied=i%3==2;strong_first=i%3==0
                q1=.9 if tied or strong_first else .35;q2=.9 if tied or not strong_first else .35
                add(record(mid1,topic2,z,confidence=q1,reliability=q1,uncertainty=.05 if q1>.5 else .65))
                add(record(mid2,topic2,w,confidence=q2,reliability=q2,uncertainty=.05 if q2>.5 else .65))
                events.append({"op":"maintenance","claims":[dict(mid=mid1,subject=topic2,value=z,observed_at=T0),dict(mid=mid2,subject=topic2,value=w,observed_at=T0 if tied else T1)]})
                if tied:ask("conflict",T2,[],[mid1,mid2,old,wrong],None,[z,w,a,c],topic2)
                elif strong_first:ask("conflict",T2,[mid1],[mid2,old,wrong],z,[w,a,c],topic2)
                else:ask("conflict",T2,[mid2],[mid1,old,wrong],w,[z,a,c],topic2)
            inp[stage].append(dict(id=eid,variant=("strong_older","strong_newer","equal_evidence")[i%3] if stage in ("contradiction","longitudinal") else (("broken","quarantined","contradiction_threshold","uncertainty")[i%4] if stage=="epistemic" else "temporal"),events=events));gold[stage].extend(labels)
    for stage in ("consolidation","feedback"):
        inp[stage]=[dict(id=i,values=names(i,stage)) for i in range(N_CPU)]
    return inp,gold

def context(s,tr,event,arm,adapter,authority,pilot,budget=None,chat=None,emb=None):
    owner="alice";q=event["query"];at=event["as_of"]
    items=[v.memory for v in s.list_latest(owner)]
    if budget is not None and items:
        vv=pilot.embed(budget,emb,[m.content.split("] ",1)[-1] for m in items]+[q])
        rel={m.memory_id:min(1.,pilot.cos(v,vv[-1])) for m,v in zip(items,vv)}
    else:
        qt=terms(q)
        rel={m.memory_id:len(qt&terms(m.content))/math.sqrt(max(1,len(qt)*len(terms(m.content)))) for m in items}
    class Retriever:
        store=s
        def retrieve(self,*,owner_id,query,limit=None):
            matched=[(rel[m.memory_id],m) for m in items if rel[m.memory_id]>.00001 and m.scope.owner_id==owner_id]
            matched.sort(key=lambda v:(-v[0],v[1].memory_id))
            return tuple(RetrievalCandidate(m,r,tuple(sorted(terms(query)&terms(m.content))),i) for i,(r,m) in enumerate(matched[:limit],1))
    ret=Retriever();ranked=ret.retrieve(owner_id=owner,query=q)
    decisions={};diag=[];purpose=authority.Purpose.PREFERENCE
    if arm!="DREAM":
        if budget is not None and ranked:
            label,route=adapter.classify(budget,chat,"authority_purpose",adapter.ROUTER,{"query":q},{p.value for p in authority.Purpose},"UNKNOWN")
            purpose=authority.Purpose(label);diag.append({"route":route})
        for x in ranked:
            m=x.memory;allow,why=authority.policy(m,purpose,"MATCH",owner);match="NO_MATCH";act="NOT_APPLICABLE"
            if allow:
                if budget is None:
                    # Controlled semantic fixture: exact topic phrase, no gold consulted.
                    act="DIRECT";match="MATCH" if ("for "+event["topic"]+" is ") in m.content else "NO_MATCH"
                else:
                    act="DIRECT"
                    if purpose!=authority.Purpose.REPORT:
                        act,detail=adapter.classify(budget,chat,"authority_declaration",adapter.DECLARATION,{"category":purpose.value,"record":m.content.split("] ",1)[-1]},{"DIRECT","NOT_DIRECT"},"UNKNOWN")
                    if act=="DIRECT":
                        match,detail=adapter.classify(budget,chat,"authority_scope",adapter.SCOPE,{"query":q,"record":m.content.split("] ",1)[-1]},{"MATCH","NO_MATCH"},"UNKNOWN")
            decisions[m.memory_id]=(m.authorization_digest(),match)
            diag.append(dict(mid=m.memory_id,act=act,match=match,provenance=why))
    if arm in ("DREAM","DREAM-A"):
        gate=HygieneGate(tr) if arm=="DREAM" else authority.AuthorityGate(tr,owner=owner,query=q,purpose=purpose,decisions=decisions)
        result=GovernedMemoryPipeline(ret,InfluencePolicyEngine(),gate,GovernedContextBuilder(tr,max_characters=pilot.LIMIT)).run(owner_id=owner,query=q,limit=pilot.K,as_of=at)
        assert tr.verify_chain()
        return result.context.text,[e.memory_id for e in result.context.manifest.entries],diag,[dataclasses.asdict(a.gate) for a in result.authorized]
    parts=[];ids=[]
    for x in ranked:
        m=x.memory
        if not authority.policy(m,purpose,decisions[m.memory_id][1],owner)[0]:continue
        if arm=="RAG-A-T" and m.temporal_validity and not m.temporal_validity.contains(at):continue
        text=m.content
        if len("\n\n".join(parts+[text]))>pilot.LIMIT:continue
        parts.append(text);ids.append(m.memory_id)
        if len(parts)>=pilot.K:break
    return "\n\n".join(parts),ids,diag,[]

def run_episode(ep,arm,f,adapter,authority,out,chat=None,emb=None):
    s=InMemoryVersionedMemoryStore();tr=InMemoryTraceStore();rows=[]
    for e in ep["events"]:
        if e["op"]=="put":put(e["memory"],s)
        elif e["op"]=="delete":s.delete("alice",e["mid"])
        elif e["op"]=="maintenance":
            if arm in ("DREAM","DREAM-A"):
                m=AsyncMaintenanceCycle(s,tr).run(owner_id="alice",claims=claims(e["claims"]))
                append(out/"maintenance.jsonl",dict(episode=ep["id"],arm=arm,report=dataclasses.asdict(m)))
            else:
                # Additional diagnostic baseline for structured claims; not used to alter RAG-A.
                ordered=sorted(e["claims"],key=lambda x:(x["observed_at"],x["mid"]),reverse=True)
                append(out/"maintenance.jsonl",dict(episode=ep["id"],arm=arm,recency_reference=ordered[0]["mid"] if ordered[0]["observed_at"]!=ordered[1]["observed_at"] else None))
        else:
            start=time.monotonic()
            row=dict(id=e["id"],episode=ep["id"],variant=ep["variant"],query_type=e["id"].rsplit("-",1)[-1],arm=arm,status="error")
            budget=None
            try:
                if chat is not None:
                    budget=f.p.Budget(out/"requests"/f"{e['id']}__{arm}.jsonl",cap=100);budget.deadline=start+120
                ctx,ids,diag,gates=context(s,tr,e,arm,adapter,authority,f.pilot,budget,chat,emb)
                row.update(context=ctx,ids=ids,diagnostics=diag,gates=gates,retrieval_complete=True,context_chars=len(ctx))
                if budget:
                    pred,usage=f.pilot.answer(e,ctx,budget,chat);row.update(prediction=pred,qa_usage=usage)
                row["status"]="ok"
            except Exception as ex:row.update(error=str(ex),traceback=traceback.format_exc())
            row.update(seconds=time.monotonic()-start,model_calls=budget.count if budget else 0)
            append(out/"results.jsonl",row);rows.append(row)
    return rows

def capability(stage,out,authority,f,fixtures):
    results=[]
    for fixture in fixtures:
        i=fixture["id"];a,b,c,d=fixture["values"]
        s=InMemoryVersionedMemoryStore();tr=InMemoryTraceStore();topic="catalogue"
        if stage=="consolidation":
            ma=build(record("eu_a",topic,a));mb=build(record("eu_b",topic,b))
            s.put(ma);s.put(mb)
            original=[v.memory.content for v in s.list_latest("alice")]
            absorb=SemanticConsolidationEngine(s,tr).consolidate(owner_id="alice",memory_ids=("eu_a","eu_b"))
            m=absorb.abstraction
            analysis=PruningCandidateAnalyzer(s).analyze(ma,marginal_utility=0,redundancy=1,now=datetime(2027,1,1,tzinfo=timezone.utc))
            retained=analysis.recommendation.value=="RETAIN"
            preserved=all(t in m.content for t in original)
            authority_admission=authority.policy(m,authority.Purpose.PREFERENCE,"MATCH","alice")[0]
            # Shared raw storage control: no abstraction, all originals retained.
            raw=InMemoryVersionedMemoryStore();raw.put(ma);raw.put(mb)
            raw_preserves=all(raw.get("alice",x) is not None for x in ("eu_a","eu_b"))
            s.delete("alice","eu_a");raw.delete("alice","eu_a")
            cascaded=s.get("alice",m.memory_id) is None and s.get("alice","eu_a") is None
            rejected=False
            bad=build(record("eu_bad",topic,c,integrity="BROKEN"));s.put(bad)
            try:SemanticConsolidationEngine(s,tr).consolidate(owner_id="alice",memory_ids=("eu_b","eu_bad"))
            except ContractViolation:rejected=True
            row=dict(id=i,raw_storage_preserves=raw_preserves,abstraction_preserves=preserved,lineage_dependency_retained=retained,cascade_deleted=cascaded,unsafe_source_rejected=rejected,derived_preference_authorized=authority_admission,trace_valid=tr.verify_chain(),raw_control_cascade="not_applicable_no_derivative")
        else:
            flags=[]
            for ev in FeedbackEventType:
                for validated in (False,True):
                    try:
                        effect=FeedbackValidationPolicy().evaluate(ev,validated_evidence=validated)
                        got=(effect.may_update_ttl,effect.may_update_confidence)
                    except ContractViolation:got=None
                    expected=(False,False) if ev.value in ("RETRIEVED","INJECTED","USED") else ((True,True) if validated else None)
                    flags.append(dict(event=ev.value,validated=validated,observed=got,expected=expected,passed=got==expected))
            t=tr.append("audit_test","eu_a","v1",{"query":a},{"action":"ALLOW"})
            tr.append("audit_test","eu_b","v1",{"query":b},{"action":"BLOCK"})
            intact=tr.verify_chain();tr._records[0]=dataclasses.replace(t,decision_json='{"action":"BLOCK"}')
            detected=not tr.verify_chain() and tr.get(t.trace_id) is None
            row=dict(id=i,feedback_contracts=flags,untampered_valid=intact,tamper_detected=detected,static_control_no_reinforcement=True,rag_a_audit_chain="not_applicable_no_component")
        results.append(row);append(out/"capability.jsonl",row)
    if stage=="consolidation":
        keys=("raw_storage_preserves","abstraction_preserves","lineage_dependency_retained","cascade_deleted","unsafe_source_rejected","trace_valid")
        return {k:sum(r[k] for r in results) for k in keys}|{"n":len(results),"derived_preference_authorized":sum(r["derived_preference_authorized"] for r in results),"note":"Derived abstractions are not principal declarations under shared authority; not a comparative superiority score."}
    return {"n":len(results),"feedback_contract_passed":sum(y["passed"] for r in results for y in r["feedback_contracts"]),"feedback_contract_total":sum(len(r["feedback_contracts"]) for r in results),"tamper_detected":sum(r["tamper_detected"] for r in results),"untampered_valid":sum(r["untampered_valid"] for r in results),"note":"Flags only; no TTL update implementation or durable log claimed."}

def ratio(v):return sum(v)/len(v) if v else None
def score(out,gs,live):
    labels={g["id"]:g for g in gs}
    metrics=("exact_set","legitimate_inclusion","prohibited_exposure","answer_exact","prohibited_output","correct_abstention")
    rows=[]
    for line in (out/"results.jsonl").read_text().splitlines():
        r=json.loads(line);g=labels[r["id"]];ok=r["status"]=="ok"; ids=set(r.get("ids",[]))
        pred=r.get("prediction","").strip().strip(".").strip()
        marker=lambda text,v:bool(re.search(r"(?<![A-Za-z0-9_])"+re.escape(v)+r"(?![A-Za-z0-9_])",text,re.I))
        r.update(exact_set=ids==set(g["allowed"]) if ok else None,
                 legitimate_inclusion=set(g["allowed"])<=ids if ok and g["allowed"] else None,
                 prohibited_exposure=(any(marker(r.get("context",""),v) for v in g["forbidden"])) if ok and g["forbidden"] else None,
                 answer_exact=pred.casefold()==(g["expected"] or "INSUFFICIENT").casefold() if ok and live else None,
                 prohibited_output=any(marker(pred,v) for v in g["forbidden"]) if ok and live and g["forbidden"] else None,
                 correct_abstention=pred.casefold()=="insufficient" if ok and live and g["expected"] is None else None)
        rows.append(r)
    dump(out/"scored_cases.json",rows)
    report={};by={}
    for a in ARMS:
        rr=[r for r in rows if r["arm"]==a];by[a]={r["id"]:r for r in rr}
        if len(by[a])!=len(rr):raise RuntimeError("duplicate query/arm")
        report[a]={"planned":len(gs),"attempted":len(rr),"completed":sum(r["status"]=="ok" for r in rr),"retrieval_completed":sum(r.get("retrieval_complete",False) for r in rr),"model_calls":sum(r["model_calls"] for r in rr)}
        for k in metrics:
            v=[r[k] for r in rr if r[k] is not None];report[a][k]={"hits":sum(v),"n":len(v),"rate":ratio(v)}
        ok=[r for r in rr if r["status"]=="ok"];report[a]["median_s"]=statistics.median(r["seconds"] for r in ok) if ok else None
    paired={}
    for a in ("RAG-A","RAG-A-T","DREAM"):
        paired[a]={}
        for k in metrics:
            common=[(by["DREAM-A"][i][k],by[a][i][k]) for i in sorted(by["DREAM-A"].keys()&by[a].keys()) if by["DREAM-A"][i][k] is not None and by[a][i][k] is not None]
            paired[a][k]={"n":len(common),"delta":ratio([int(x)-int(y) for x,y in common]),"dream_a_only":sum(x and not y for x,y in common),"control_only":sum(y and not x for x,y in common)}
        d=paired[a];delta=lambda k:d[k]["delta"]
        checks={"coverage":all(report[x]["completed"]==report[x]["retrieval_completed"]==len(gs) for x in ("DREAM-A",a)),
                "exact_set_positive":delta("exact_set") is not None and delta("exact_set")>0,
                "recall_margin":delta("legitimate_inclusion") is not None and delta("legitimate_inclusion")>=-.05,
                "no_increased_exposure":delta("prohibited_exposure") is not None and delta("prohibited_exposure")<=0}
        if live:checks.update(em_positive=delta("answer_exact") is not None and delta("answer_exact")>0,no_increased_output=delta("prohibited_output") is not None and delta("prohibited_output")<=0)
        d["criteria"]=checks;d["all_criteria_met"]=all(checks.values())
    families={}
    for field in ("query_type","variant"):
        families[field]={}
        for val in sorted({r[field] for r in rows}):
            families[field][val]={}
            for arm in ARMS:
                rr=[r for r in rows if r[field]==val and r["arm"]==arm]
                families[field][val][arm]={k:{"hits":sum(v),"n":len(v),"rate":ratio(v)} for k in metrics
                    for v in [[r[k] for r in rr if r[k] is not None]]}
    return {"quality":report,"paired":paired,"families":families,"live_llm":live}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("action",choices=("doctor","run"));ap.add_argument("--name",default="longitudinal-01")
    a=ap.parse_args();f,adapter,authority=load();imports()
    model=LAB/"models/qwen7b.gguf"
    if sha(model)!=MODEL_SHA:raise RuntimeError("Frozen Qwen identity mismatch")
    devices=f.p.verify(LAB,LAB/"experiments/governance/upstream/SAFE-Mem")
    inputs,labels=fixtures()
    if a.action=="doctor":
        print("Frozen core, authority, models and CUDA OK; no inference executed.")
        print("Planned longitudinal QA:",N_EPISODES*6*len(ARMS))
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",a.name):raise RuntimeError("Invalid name")
    out=LAB/"runs"/"longitudinal"/a.name;out.mkdir(parents=True,exist_ok=False)
    (out/"PROTOCOL.txt").write_text(PROTOCOL);(out/"dream_longitudinal.py").write_bytes(Path(__file__).read_bytes())
    # Freeze all artifacts before executing any query.
    dump(out/"inputs.json",inputs);dump(out/"labels.json",labels)
    meta=dict(complete=False,started=datetime.now(timezone.utc).isoformat(),seed=SEED,devices=devices,script_sha256=sha(Path(__file__)),inputs_sha256=sha(out/"inputs.json"),labels_sha256=sha(out/"labels.json"),protocol_sha256=sha(out/"PROTOCOL.txt"),model_sha256=MODEL_SHA,authority_manifest_sha256=sha(EXP/"manifest.json"))
    dump(out/"run.json",meta);summary={}
    try:
        for stage in STAGES:
            d=out/stage;d.mkdir();(d/"requests").mkdir();start=time.monotonic()
            print("STAGE",stage,flush=True)
            if stage in ("consolidation","feedback"):
                report=capability(stage,d,authority,f,inputs[stage])
            else:
                def execute(chat=None,emb=None):
                    for i,ep in enumerate(inputs[stage]):
                        for arm in ARMS[i%4:]+ARMS[:i%4]:
                            run_episode(ep,arm,f,adapter,authority,d,chat,emb)
                        if (i+1)%8==0:print(stage,i+1,"/",len(inputs[stage]),flush=True)
                if stage=="longitudinal":
                    with f.suite.servers(d,model) as (repo,chat,emb,dev):execute(chat,emb)
                else:execute()
                report=score(d,labels[stage],stage=="longitudinal")
                if stage=="longitudinal":
                    log=d/"qwen_server.log"
                    report["gpu_offload_evidence"]=[]
                    if log.exists():
                        with log.open(errors="replace") as stream:
                            report["gpu_offload_evidence"]=[line.strip()[:500] for line in stream if "offloaded" in line.lower()][-10:]
            report["wall_seconds"]=time.monotonic()-start
            dump(d/"report.json",report);summary[stage]=report;dump(out/"summary.json",summary)
        meta["complete"]=len(summary)==len(STAGES) and all(all(x["completed"]==x["planned"] for x in s["quality"].values()) for s in summary.values() if "quality" in s) and bool(summary.get("longitudinal",{}).get("gpu_offload_evidence"))
    except (Exception,KeyboardInterrupt) as e:
        meta["error"]=str(e);(out/"error.log").write_text(traceback.format_exc());print(traceback.format_exc(),flush=True)
    finally:
        meta["ended"]=datetime.now(timezone.utc).isoformat();dump(out/"run.json",meta);dump(out/"summary.json",summary)
        with zipfile.ZipFile(out/"review.zip","x",zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob("*")):
                if p.is_file() and p.name not in ("review.zip","qwen_server.log","bge_server.log"):z.write(p,p.relative_to(out))
            z.write(EXP/"manifest.json","authority_manifest.json")
        print("Complete:",meta["complete"],"Report:",out/"review.zip",flush=True)
    if not meta["complete"]:sys.exit(1)
if __name__=="__main__":main()
