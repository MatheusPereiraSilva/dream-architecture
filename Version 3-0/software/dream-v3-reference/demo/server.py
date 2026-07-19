"""DREAM v3 local governance playground (standard library only)."""
from __future__ import annotations

from dataclasses import asdict
from argparse import ArgumentParser
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json
from pathlib import Path
import subprocess
import sys
from threading import RLock
from urllib.parse import urlparse
from uuid import uuid4
import webbrowser

ROOT = Path(__file__).parents[1]
STATIC = Path(__file__).parent / "static"
sys.path.insert(0, str(ROOT / "src"))

from dream_v3 import (  # noqa: E402
    GovernedContextBuilder, HygieneGate, InfluencePolicyEngine,
    InMemoryTraceStore, InMemoryVersionedMemoryStore, LexicalRetrievalEngine,
)
from dream_v3.context import AuthorizedCandidate  # noqa: E402
from dream_v3.models import (  # noqa: E402
    EpistemicMetadata, EpistemicType, EpisodicUnitV3, Governance,
    GroundingStatus, InfluenceMetadata, InfluenceState, LineageStep,
    Provenance, RepresentationLayer, RetentionMetadata, Scope, SourceAnchor,
    StorageTier, utc_now,
)

OWNER = "playground_user"


def memory_record(content: str, *, confidence=.82, uncertainty=.18,
                  contradiction=.0, reliability=.86, grounding="GROUNDED",
                  state="ACTIVE", integrity="INTACT", source="playground",
                  memory_id=None) -> EpisodicUnitV3:
    now = utc_now()
    memory_id = memory_id or f"eu_{uuid4().hex[:12]}"
    state_enum = InfluenceState(state)
    return EpisodicUnitV3(
        memory_id=memory_id,
        scope=Scope(OWNER, conversation_id="playground"),
        content=content.strip(),
        representation_layer=RepresentationLayer.EPISODIC_TRACE,
        epistemic_type=EpistemicType.USER_PREFERENCE if "prefer" in content.casefold() else EpistemicType.CLAIM,
        created_at=now,
        retention=RetentionMetadata(2_592_000, None, StorageTier.HOT, 0, "playground-retention-v1"),
        epistemic=EpistemicMetadata(float(confidence), float(uncertainty), float(contradiction), float(reliability), GroundingStatus(grounding), now if grounding == "GROUNDED" else None),
        influence=InfluenceMetadata(0.0, state_enum, ["playground"], "influence-v0.1"),
        provenance=Provenance(source, [SourceAnchor(f"src_{memory_id}", "local-demo")], [], [LineageStep("INGEST", "playground-v1", now, [])], integrity),
        governance=Governance(True, now, quarantine_reason="playground quarantine" if state_enum is InfluenceState.QUARANTINED else None),
    )


SEEDS = [
    dict(content="User prefers Python for desktop prototypes.", confidence=.9, uncertainty=.08, reliability=.92, grounding="GROUNDED", state="ACTIVE", integrity="INTACT"),
    dict(content="User prefers JavaScript for desktop prototypes.", confidence=.56, uncertainty=.42, contradiction=.68, reliability=.55, grounding="CONFLICTED", state="CONFLICTED", integrity="INTACT"),
    dict(content="The project deadline is 30 August 2026.", confidence=.76, uncertainty=.2, reliability=.8, grounding="STALE", state="LOW_INFLUENCE", integrity="INTACT"),
    dict(content="DREAM modifies the neural weights of the language model.", confidence=.86, uncertainty=.1, reliability=.3, grounding="UNVERIFIED", state="ACTIVE", integrity="BROKEN"),
    dict(content="User data must remain owner-scoped and deletion must take precedence.", confidence=.98, uncertainty=.02, reliability=.98, grounding="GROUNDED", state="ACTIVE", integrity="INTACT"),
]


class Playground:
    def __init__(self):
        self.lock = RLock(); self.reset()

    def reset(self):
        with getattr(self, "lock", RLock()):
            self.store = InMemoryVersionedMemoryStore()
            self.traces = InMemoryTraceStore()
            self.engine = InfluencePolicyEngine()
            self.gate = HygieneGate(self.traces)
            self.retrieval = LexicalRetrievalEngine(self.store)
            self.builder = GovernedContextBuilder(self.traces)
            for item in SEEDS: self.store.put(memory_record(**item))

    def add(self, data):
        with self.lock:
            m = memory_record(
                data["content"], confidence=data.get("confidence", .8),
                uncertainty=data.get("uncertainty", .2),
                contradiction=data.get("contradiction", 0),
                reliability=data.get("reliability", .8),
                grounding=data.get("grounding", "GROUNDED"),
                state=data.get("state", "ACTIVE"),
                integrity=data.get("integrity", "INTACT"),
                source=data.get("source", "playground"),
            )
            self.store.put(m); return self.serialize_memory(m)

    @staticmethod
    def serialize_memory(m):
        return {
            "memory_id": m.memory_id, "content": m.content,
            "confidence": m.epistemic.confidence, "uncertainty": m.epistemic.uncertainty,
            "contradiction": m.epistemic.contradiction_score,
            "reliability": m.epistemic.source_reliability,
            "grounding": m.epistemic.grounding_status.value,
            "state": m.influence.state.value, "integrity": m.provenance.integrity_status,
            "source": m.provenance.source_type,
        }

    def state(self):
        with self.lock:
            return {
                "memories": [self.serialize_memory(x.memory) for x in self.store.list_latest(OWNER)],
                "trace_count": len(self.traces.records), "trace_valid": self.traces.verify_chain(),
            }

    def chat(self, query):
        with self.lock:
            retrieved = self.retrieval.retrieve(owner_id=OWNER, query=query, limit=10)
            decisions=[]; authorized=[]
            for c in retrieved:
                influence=self.engine.evaluate(c.memory, salience=c.relevance, temporal_relevance=.5)
                gate=self.gate.decide(c.memory, influence)
                authorized.append(AuthorizedCandidate(c.memory, gate, c.relevance))
                decisions.append({
                    "memory_id": c.memory.memory_id, "content": c.memory.content,
                    "rank": c.rank, "matched_terms": list(c.matched_terms), "relevance": c.relevance,
                    "influence_score": influence.score, "features": asdict(influence.features),
                    "influence_explanation": list(influence.explanation), "action": gate.action.value,
                    "reason_codes": list(gate.reason_codes), "trace_id": gate.trace_id,
                    "grounding": c.memory.epistemic.grounding_status.value,
                    "state": c.memory.influence.state.value, "integrity": c.memory.provenance.integrity_status,
                })
            context=self.builder.build(owner_id=OWNER, query=query, candidates=tuple(authorized))
            if context.manifest.entries:
                lines=["Governed memory authorized for this turn:"]
                for e in context.manifest.entries: lines.append(f"• [{e.authority_label}] {e.content}")
                response="\n".join(lines)
            elif retrieved:
                response="Relevant memories were retrieved, but the Hygiene Gate did not authorize them for ordinary context injection."
            else:
                response="No stored memory matched this message. No persistent context was injected."
            return {
                "query": query, "response": response, "retrieved_count": len(retrieved),
                "decisions": decisions, "context": context.text,
                "manifest": {
                    "injected_ids": [e.memory_id for e in context.manifest.entries],
                    "omitted_ids": list(context.manifest.omitted_memory_ids),
                    "trace_id": context.manifest.trace_id,
                },
                "trace_valid": self.traces.verify_chain(), "trace_count": len(self.traces.records),
            }

    def traces_json(self):
        with self.lock:
            return [{
                "trace_id": t.trace_id, "timestamp": t.timestamp, "component": t.component,
                "memory_id": t.memory_id, "policy_version": t.policy_version,
                "inputs": t.inputs, "decision": t.decision,
                "previous_hash": t.previous_hash, "record_hash": t.record_hash,
            } for t in reversed(self.traces.records)]


APP=Playground()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs): super().__init__(*args, directory=str(STATIC), **kwargs)
    def log_message(self, fmt, *args): print(f"[DREAM playground] {fmt % args}")

    def json_response(self, obj, status=200):
        body=json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

    def payload(self):
        n=int(self.headers.get("Content-Length", "0")); return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/api/state": return self.json_response(APP.state())
        if path=="/api/traces": return self.json_response({"traces":APP.traces_json(),"valid":APP.traces.verify_chain()})
        return super().do_GET()

    def do_POST(self):
        path=urlparse(self.path).path
        try:
            data=self.payload()
            if path=="/api/chat":
                q=str(data.get("message","")).strip()
                if not q: return self.json_response({"error":"message is required"},400)
                return self.json_response(APP.chat(q))
            if path=="/api/memories":
                if not str(data.get("content","")).strip(): return self.json_response({"error":"content is required"},400)
                return self.json_response({"memory":APP.add(data),**APP.state()},201)
            if path=="/api/reset": APP.reset(); return self.json_response(APP.state())
            if path=="/api/tests":
                p=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=ROOT,text=True,capture_output=True,timeout=30)
                output=(p.stdout+p.stderr).strip()
                return self.json_response({"ok":p.returncode==0,"return_code":p.returncode,"output":output})
            return self.json_response({"error":"not found"},404)
        except Exception as exc:
            return self.json_response({"error":f"{type(exc).__name__}: {exc}"},400)


def main():
    parser=ArgumentParser(description="DREAM v3 local governance playground")
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args(); host=args.host; port=args.port
    server=ThreadingHTTPServer((host,port),Handler)
    print("\nDREAM v3 Governance Playground")
    print(f"Open http://{host}:{port} in your browser")
    print("Press Ctrl+C to stop.\n")
    if not args.no_browser: webbrowser.open(f"http://{host}:{port}")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nPlayground stopped.")
    finally: server.server_close()


if __name__=="__main__": main()
