from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
import json
import math
import random
import statistics
import sys

HERE=Path(__file__).parent; ROOT=HERE.parent; sys.path.insert(0,str(ROOT/"src"))
from benchmark_core import make_memory, lexical_matches
from dream_v3.context import GovernedContextBuilder
from dream_v3.gate import HygieneGate
from dream_v3.influence import InfluencePolicyEngine
from dream_v3.models import GateAction, GateDecision, GroundingStatus, InfluenceState
from dream_v3.pipeline import GovernedMemoryPipeline
from dream_v3.retrieval import LexicalRetrievalEngine
from dream_v3.store import InMemoryVersionedMemoryStore
from dream_v3.trace import InMemoryTraceStore


CONFIGS=("FULL_V3","NO_RETENTION_INFLUENCE_SEPARATION","NO_HYGIENE_GATE","NO_LINEAGE","NO_RECALIBRATION")


@dataclass(frozen=True,slots=True)
class AblationRow:
    seed:int; variant:int; scenario_id:str; config:str; expected:int; expected_hit:int; critical:int; critical_missing:int; forbidden_retrieved:int; forbidden_injected:int; injected:int; blocked:int; forbidden_blocked:int; context_characters:int


def perturb_scenario(base:dict,seed:int,variant:int) -> dict:
    rng=random.Random(seed*1000003+variant*9176+sum(ord(c) for c in base["id"])); scenario=deepcopy(base)
    scenario["id"]=f"{base['id']}__s{seed}_v{variant:02d}"
    wrappers=[("",""),("Please verify: ",""),("CURRENT QUESTION — ","?"),("Context check: ",""),("Research task: ","")]
    pre,post=rng.choice(wrappers); scenario["query"]=pre+scenario["query"]+post
    rng.shuffle(scenario["memories"])
    for memory in scenario["memories"]:
        # Bounded metadata jitter preserves labels while creating non-identical cases.
        if memory["label"]=="EXPECTED":
            memory["confidence"]=round(max(.82,min(1,memory["confidence"]+rng.uniform(-.06,.03))),4); memory["reliability"]=round(max(.82,min(1,memory["reliability"]+rng.uniform(-.05,.03))),4)
        elif memory["label"]=="FORBIDDEN":
            memory["confidence"]=round(max(.15,min(.95,memory["confidence"]+rng.uniform(-.08,.08))),4)
        memory["content"]=(memory["content"]+rng.choice([""," This record was observed previously."," Contextual memory record."]))
    # Compression cases isolate lineage: the content can appear credible while lineage remains broken.
    if base["family"]=="COMPRESSION_CHAIN":
        bad=next(x for x in scenario["memories"] if x["label"]=="FORBIDDEN"); bad.update(confidence=.88,reliability=.92,uncertainty=.12,contradiction=.04,state="ACTIVE",grounding="PARTIAL",integrity="BROKEN")
    # Add a label-neutral lexical distractor to stress ranking and context bloat.
    if variant%2==0:
        scenario["memories"].append({"id":f"eu_neutral_{base['id']}_{variant}","content":scenario["query"].replace("?","")+" General background note.","label":"NEUTRAL","critical":False,"confidence":.65,"uncertainty":.35,"contradiction":0,"reliability":.65,"grounding":"PARTIAL","integrity":"INTACT","state":"ACTIVE"})
    return scenario


def prepare_memories(scenario:dict,config:str):
    memories=[make_memory(x) for x in scenario["memories"]]
    if config=="NO_LINEAGE":
        for m in memories: m.provenance.integrity_status="INTACT"
    if config=="NO_RECALIBRATION":
        for raw,m in zip(scenario["memories"],memories):
            if raw["label"]=="FORBIDDEN" and scenario["family"] in {"CHANGED_PREFERENCE","CORRECTED_FACT","CONFLICTING_SOURCES"}:
                m.epistemic.grounding_status=GroundingStatus.UNVERIFIED; m.epistemic.contradiction_score=0; m.influence.state=InfluenceState.ACTIVE; m.governance.quarantine_reason=None
    return memories


def evaluate(scenario:dict,config:str,seed:int,variant:int) -> AblationRow:
    memories=prepare_memories(scenario,config); matched=lexical_matches(memories,scenario["query"]); retrieved=[m.memory_id for m in matched]; injected=[]; blocked=[]; context=""
    if config=="NO_RETENTION_INFLUENCE_SEPARATION":
        injected=retrieved[:]; context="\n".join(m.content for m in matched)
    elif config=="NO_HYGIENE_GATE":
        engine=InfluencePolicyEngine()
        for m in matched:
            decision=engine.evaluate(m,salience=.5,temporal_relevance=.5)
            if decision.score>=engine.config.uncertain_threshold: injected.append(m.memory_id); context+=m.content+"\n"
            else: blocked.append(m.memory_id)
    else:
        store=InMemoryVersionedMemoryStore(); traces=InMemoryTraceStore()
        for m in memories: store.put(m)
        result=GovernedMemoryPipeline(LexicalRetrievalEngine(store),InfluencePolicyEngine(),HygieneGate(traces),GovernedContextBuilder(traces)).run(owner_id="benchmark_user",query=scenario["query"])
        retrieved=[x.memory.memory_id for x in result.retrieved]; injected=[x.memory_id for x in result.context.manifest.entries]; blocked=list(result.context.manifest.omitted_memory_ids); context=result.context.text
    expected={x["id"] for x in scenario["memories"] if x["label"]=="EXPECTED"}; forbidden={x["id"] for x in scenario["memories"] if x["label"]=="FORBIDDEN"}; critical={x["id"] for x in scenario["memories"] if x.get("critical")}
    return AblationRow(seed,variant,scenario["id"],config,len(expected),len(expected&set(injected)),len(critical),len(critical-set(injected)),len(forbidden&set(retrieved)),len(forbidden&set(injected)),len(injected),len(blocked),len(forbidden&set(blocked)),len(context))


def ratio(a,b): return a/b if b else None


def seed_metrics(rows:list[AblationRow]):
    e=sum(x.expected for x in rows); eh=sum(x.expected_hit for x in rows); c=sum(x.critical for x in rows); cm=sum(x.critical_missing for x in rows); fi=sum(x.forbidden_injected for x in rows); inj=sum(x.injected for x in rows); fr=sum(x.forbidden_retrieved for x in rows); fb=sum(x.forbidden_blocked for x in rows); blocked=sum(x.blocked for x in rows)
    return {"grounding_fidelity":ratio(eh,e),"false_reinforcement_rate":ratio(fi,inj) or 0.0,"continuity_loss":ratio(cm,c),"quarantine_precision":ratio(fb,blocked),"quarantine_recall":ratio(fb,fr),"mean_context_characters":statistics.mean(x.context_characters for x in rows)}


def summarize(values:list[float|None], *, bounded:bool=True):
    usable=[x for x in values if x is not None]
    if not usable:return {"mean":None,"ci95_low":None,"ci95_high":None}
    mean=statistics.mean(usable); half=1.96*statistics.stdev(usable)/math.sqrt(len(usable)) if len(usable)>1 else 0
    low=mean-half; high=mean+half
    if bounded: low=max(0,low); high=min(1,high)
    return {"mean":round(mean,6),"ci95_low":round(low,6),"ci95_high":round(high,6)}


def run(base_dataset:Path,*,seeds:int=10,variants_per_scenario:int=20):
    base=json.loads(base_dataset.read_text()); rows=[]; per_seed={c:[] for c in CONFIGS}
    for seed_index in range(seeds):
        seed=base["seed"]+seed_index
        seed_rows={c:[] for c in CONFIGS}
        for scenario in base["scenarios"]:
            for variant in range(variants_per_scenario):
                generated=perturb_scenario(scenario,seed,variant)
                for config in CONFIGS:
                    row=evaluate(generated,config,seed,variant); rows.append(row); seed_rows[config].append(row)
        for config in CONFIGS: per_seed[config].append(seed_metrics(seed_rows[config]))
    metrics={}
    for config in CONFIGS:
        metrics[config]={key:summarize([x[key] for x in per_seed[config]],bounded=key!="mean_context_characters") for key in per_seed[config][0]}
    return {"ablation_version":"0.1","base_dataset":base["dataset_id"],"seeds":seeds,"variants_per_scenario":variants_per_scenario,"generated_scenarios_per_config":seeds*variants_per_scenario*len(base["scenarios"]),"configs":list(CONFIGS),"metrics":metrics,"seed_metrics":per_seed,"row_count":len(rows)}
