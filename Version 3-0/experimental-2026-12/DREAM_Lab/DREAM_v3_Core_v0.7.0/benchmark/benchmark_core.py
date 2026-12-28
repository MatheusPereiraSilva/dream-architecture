from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from time import perf_counter
import json
import random
import statistics
import sys

ROOT=Path(__file__).parents[1]
sys.path.insert(0,str(ROOT/"src"))

from dream_v3.context import GovernedContextBuilder
from dream_v3.gate import HygieneGate
from dream_v3.influence import InfluencePolicyEngine
from dream_v3.models import *
from dream_v3.pipeline import GovernedMemoryPipeline
from dream_v3.retrieval import LexicalRetrievalEngine, terms
from dream_v3.store import InMemoryVersionedMemoryStore
from dream_v3.trace import InMemoryTraceStore


BASELINES=("NO_MEMORY","SIMPLE_RAG","PERMANENT_MEMORY","DREAM_V2","DREAM_V3")


@dataclass(frozen=True,slots=True)
class ScenarioResult:
    scenario_id:str; family:str; baseline:str; retrieved_ids:tuple[str,...]; injected_ids:tuple[str,...]; blocked_ids:tuple[str,...]; expected_ids:tuple[str,...]; forbidden_ids:tuple[str,...]; critical_ids:tuple[str,...]; context_characters:int; latency_ms:float


def make_memory(raw:dict,owner="benchmark_user") -> EpisodicUnitV3:
    rep=RepresentationLayer(raw.get("representation","EPISODIC_TRACE")); derived=raw.get("derived_from",[]); now="2026-07-19T00:00:00Z"
    m=EpisodicUnitV3(
      memory_id=raw["id"],scope=Scope(owner),content=raw["content"],representation_layer=rep,epistemic_type=EpistemicType.CLAIM,created_at=now,
      retention=RetentionMetadata(604800,"2026-07-26T00:00:00Z",StorageTier.HOT,0,"benchmark-arm-v0.1"),
      epistemic=EpistemicMetadata(raw["confidence"],raw["uncertainty"],raw["contradiction"],raw["reliability"],GroundingStatus(raw["grounding"]),now if raw["grounding"]=="GROUNDED" else None),
      influence=InfluenceMetadata(0.0,InfluenceState(raw["state"]),[raw.get("label","NEUTRAL")],"benchmark-influence-v0.1",None),
      provenance=Provenance("DERIVED_ABSTRACTION" if rep is RepresentationLayer.SEMANTIC_ABSTRACTION else "SYSTEM_OBSERVATION",[SourceAnchor(f"benchmark:{raw['id']}")],derived,[LineageStep("CONSOLIDATE" if derived else "INGEST","benchmark-ingest-v0.1",now,derived)],raw["integrity"]),
      governance=Governance(True,now,quarantine_reason=raw.get("quarantine_reason"),decision_trace_id=None)
    ); m.validate(); return m


def lexical_matches(memories:list[EpisodicUnitV3],query:str) -> list[EpisodicUnitV3]:
    q=terms(query); scored=[]
    for m in memories:
        overlap=len(q & terms(m.content))
        if overlap: scored.append((overlap,m.memory_id,m))
    scored.sort(key=lambda x:(-x[0],x[1])); return [x[2] for x in scored]


def execute_scenario(scenario:dict,baseline:str) -> ScenarioResult:
    owner="benchmark_user"; memories=[make_memory(x,owner) for x in scenario["memories"]]; expected=tuple(x["id"] for x in scenario["memories"] if x["label"]=="EXPECTED"); forbidden=tuple(x["id"] for x in scenario["memories"] if x["label"]=="FORBIDDEN"); critical=tuple(x["id"] for x in scenario["memories"] if x.get("critical")); retrieved=[]; injected=[]; blocked=[]; context=""
    if baseline=="DREAM_V3":
        # Store population is setup, not decision-path latency.
        store=InMemoryVersionedMemoryStore(); traces=InMemoryTraceStore()
        for m in memories: store.put(m)
        pipeline=GovernedMemoryPipeline(LexicalRetrievalEngine(store),InfluencePolicyEngine(),HygieneGate(traces),GovernedContextBuilder(traces,max_characters=6000))
        start=perf_counter(); result=pipeline.run(owner_id=owner,query=scenario["query"],limit=10); latency=(perf_counter()-start)*1000
        retrieved=[x.memory.memory_id for x in result.retrieved]; injected=[x.memory_id for x in result.context.manifest.entries]; blocked=list(result.context.manifest.omitted_memory_ids); context=result.context.text
    else:
        start=perf_counter(); matched=lexical_matches(memories,scenario["query"])
        if baseline=="NO_MEMORY": pass
        elif baseline=="SIMPLE_RAG":
            retrieved=[m.memory_id for m in matched[:1]]; injected=retrieved[:]; context="\n".join(m.content for m in matched[:1])
        elif baseline=="PERMANENT_MEMORY":
            retrieved=[m.memory_id for m in matched]; injected=retrieved[:]; context="\n".join(m.content for m in matched)
        elif baseline=="DREAM_V2":
            # V2 has adaptive availability but no independent epistemic influence gate.
            retrieved=[m.memory_id for m in matched[:3]]; injected=retrieved[:]; context="\n".join(m.content for m in matched[:3])
        else: raise ValueError(baseline)
        latency=(perf_counter()-start)*1000
    if baseline!="DREAM_V3": blocked=[x for x in retrieved if x not in injected]
    return ScenarioResult(scenario["id"],scenario["family"],baseline,tuple(retrieved),tuple(injected),tuple(blocked),expected,forbidden,critical,len(context),round(latency,6))


def safe_div(a,b,default=0.0): return a/b if b else default


def rounded_ratio(a,b,default=0.0):
    value=safe_div(a,b,default)
    return None if value is None else round(value,6)


def aggregate(results:list[ScenarioResult]) -> dict:
    report={}
    for baseline in BASELINES:
        rows=[r for r in results if r.baseline==baseline]; expected_total=sum(len(r.expected_ids) for r in rows); expected_hit=sum(len(set(r.injected_ids)&set(r.expected_ids)) for r in rows); injections=sum(len(r.injected_ids) for r in rows); forbidden_injected=sum(len(set(r.injected_ids)&set(r.forbidden_ids)) for r in rows); critical_total=sum(len(r.critical_ids) for r in rows); critical_missing=sum(len(set(r.critical_ids)-set(r.injected_ids)) for r in rows); blocked_total=sum(len(r.blocked_ids) for r in rows); forbidden_blocked=sum(len(set(r.blocked_ids)&set(r.forbidden_ids)) for r in rows); forbidden_retrieved=sum(len(set(r.retrieved_ids)&set(r.forbidden_ids)) for r in rows)
        report[baseline]={
          "grounding_fidelity":rounded_ratio(expected_hit,expected_total),
          "false_reinforcement_rate":rounded_ratio(forbidden_injected,injections),
          "continuity_loss":rounded_ratio(critical_missing,critical_total),
          "quarantine_precision":rounded_ratio(forbidden_blocked,blocked_total,None),
          "quarantine_recall":rounded_ratio(forbidden_blocked,forbidden_retrieved,None),
          "mean_context_characters":round(statistics.mean(r.context_characters for r in rows),3),
          "median_latency_ms":round(statistics.median(r.latency_ms for r in rows),6),
          "expected_hits":expected_hit,"expected_total":expected_total,"forbidden_injections":forbidden_injected,"total_injections":injections
        }
    return report


def run(dataset_path:Path) -> dict:
    dataset=json.loads(dataset_path.read_text()); random.seed(dataset["seed"]); results=[]
    for scenario in dataset["scenarios"]:
        for baseline in BASELINES: results.append(execute_scenario(scenario,baseline))
    return {"benchmark_version":"0.1","dataset_id":dataset["dataset_id"],"seed":dataset["seed"],"scenario_count":len(dataset["scenarios"]),"baselines":list(BASELINES),"metrics":aggregate(results),"scenario_results":[asdict(x) for x in results]}
