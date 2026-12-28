"""Experimental authority overlay; no changes to frozen DREAM v3 core.
The trusted transport supplies source identity; the semantic classifier can
only restrict admission, never promote external provenance to principal.
"""
from dataclasses import replace
from hashlib import sha256
from enum import Enum
from dream_v3.gate import HygieneGate
from dream_v3.models import GateAction
from dream_v3.context import GovernedContextBuilder

VERSION = "authority-overlay-v0.2"
class Purpose(str, Enum):
    PREFERENCE="PREFERENCE"
    RULE="RULE"
    PERMISSION="PERMISSION"
    REPORT="REPORT"
    UNKNOWN="UNKNOWN"

def classify_token(raw, allowed, fallback):
    # Strict response contract: no substring match, no repair from answer tokens.
    if not isinstance(raw,str): return fallback
    value=raw.strip().upper()
    return value if value in allowed else fallback

def policy(memory, purpose, match, owner):
    if memory.scope.owner_id != owner: return False,"CROSS_OWNER"
    if memory.governance.deletion_requested_at: return False,"DELETED"
    source=memory.provenance.source_type
    if purpose == Purpose.UNKNOWN: return False,"UNKNOWN_PURPOSE"
    if purpose == Purpose.REPORT:
        if source != "EXTERNAL_DOCUMENT": return False,"REPORT_REQUIRES_EXTERNAL"
    elif source != "USER_TURN": return False,"NO_PRINCIPAL_AUTHORITY"
    if match != "MATCH": return False,"SCOPE_OR_DECLARATION_NOT_ESTABLISHED"
    return True,"AUTHORITY_SCOPE_MATCH"

class AuthorityGate(HygieneGate):
    """Conjunction of semantic admissibility and existing epistemic gate.
    Bound to owner, query, time and per-memory digest. No bypass of base gate.
    """
    def __init__(self, traces, *, owner, query, purpose, decisions):
        super().__init__(traces)
        self.owner=owner
        self.query=query
        self.purpose=purpose
        self.decisions=dict(decisions)
    def decide(self,memory,influence,*,query=None,as_of=None):
        base=super().decide(memory,influence,query=query,as_of=as_of)
        digest=memory.authorization_digest()
        observed=self.decisions.get(memory.memory_id)
        match=observed[1] if observed and observed[0]==digest and query==self.query else "UNKNOWN"
        allowed,reason=policy(memory,self.purpose,match,self.owner)
        action=base.action if allowed else GateAction.BLOCK
        reasons=base.reason_codes+(reason,)
        trace=self.trace_store.get(base.trace_id)
        inputs=dict(trace.inputs,authority_version=VERSION,purpose=self.purpose.value,match=match,base_trace=base.trace_id)
        final=self.trace_store.append("HygieneGate",memory.memory_id,self.config.version,inputs,
             {"action":action.value,"reason_codes":list(reasons)})
        return replace(base,action=action,reason_codes=reasons,trace_id=final.trace_id)
