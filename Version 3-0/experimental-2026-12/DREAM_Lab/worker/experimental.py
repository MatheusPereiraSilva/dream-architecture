"""Experimental adapters only. No answers/evidence labels are used in retrieval.
Original authorized text, authority labels, and core governance are preserved.
"""
from dataclasses import replace
from datetime import datetime, timedelta
import re

FEATURES = {
    'DREAM': (),
    'DREAM-T': ('temporal',),
    'DREAM-E': ('expansion',),
    'DREAM-P': ('presentation',),
    'DREAM-TEP': ('temporal', 'expansion', 'presentation'),
}
PRESENTATION = (
    "Memory labels describe epistemic authority. UNCERTAIN means an unverified "
    "report, not absent evidence. You may answer what a speaker reported if "
    "the report supports the answer; do not treat it as independently verified. "
    "Preserve uncertainty where relevant, do not resolve conflicts silently, "
    "and abstain when the supplied evidence is insufficient."
)
WEEKDAYS = ('monday','tuesday','wednesday','thursday','friday','saturday','sunday')
RELATIVE = re.compile(
    r'\b(?:yesterday|today|tomorrow|(?:last|next|this)\s+(?:month|year)|'
    r'(?:last|next)\s+(?:'+'|'.join(WEEKDAYS)+r'))\b', re.I)
HEADER = re.compile(r'^\[D\d+:\d+\]\s*(.*?)\s*\|\s*[^:\n]+:\s*(.*)$', re.S)

def temporal_references(content):
    """Resolve explicit English calendar expressions against the recorded date.
    These are phrase interpretations, not new verified event facts. Month/year
    precision is retained; unsupported/ambiguous expressions are not guessed.
    Only the spoken text is scanned (not image captions or recording headers).
    """
    m = HEADER.match(content)
    if not m:
        return ()
    try:
        anchor = datetime.strptime(m.group(1), '%I:%M %p on %d %B, %Y').date()
    except ValueError:
        return ()
    spoken = m.group(2).split(' [Image caption:', 1)[0]
    results = []
    for match in RELATIVE.finditer(spoken):
        phrase = ' '.join(match.group().lower().split())
        parts = phrase.split()
        if phrase in ('yesterday', 'today', 'tomorrow'):
            value = (anchor + timedelta(days={'yesterday':-1,'today':0,'tomorrow':1}[phrase])).isoformat()
        elif parts[1] == 'month':
            month = anchor.year*12+anchor.month-1+{'last':-1,'this':0,'next':1}[parts[0]]
            y, m = divmod(month, 12)
            value = f'{y:04d}-{m+1:02d} (month precision)'
        elif parts[1] == 'year':
            value = f"{anchor.year+{'last':-1,'this':0,'next':1}[parts[0]]:04d} (year precision)"
        else:
            # Strictly preceding/following weekday; not same-day.
            day = WEEKDAYS.index(parts[1])
            delta = ((anchor.weekday()-day)%7 or 7) if parts[0]=='last' else ((day-anchor.weekday())%7 or 7)
            value = (anchor+timedelta(days=-delta if parts[0]=='last' else delta)).isoformat()
        pair = (phrase, value)
        if pair not in results:
            results.append(pair)
    return tuple(results)

def temporal_context(context, max_chars):
    """Append optional derived notes only from core-admitted manifest entries.
    Never inject omitted/blocked source content or replace authority labels.
    Preserve the original context under the shared character cap.
    """
    text = context.text[:max_chars]
    notes = []
    if len(context.text) > max_chars:
        return text, notes
    for entry in context.manifest.entries:
        for phrase, value in temporal_references(entry.content):
            note = (f'[{entry.authority_label} | source={entry.memory_id} | '
                    f'derived calendar interpretation, not independently verified] '
                    f'"{phrase}" relative to recording date = {value}.')
            if len(text)+2+len(note) <= max_chars:
                text += '\n\n'+note
                notes.append({'memory_id':entry.memory_id,'authority':entry.authority_label,
                              'phrase':phrase,'value':value})
    return text, notes

class ExpandedRetriever:
    """Re-rank same-owner, same-session neighbours of semantic anchors.
    Keep relevance scores unchanged; no memory is authorized by proximity.
    At most two promoted neighbours from the first two anchors (radius two).
    All candidates still traverse the unmodified core influence engine/gate.
    """
    def __init__(self, base, turns):
        self.base = base
        self.store = base.store
        self.turns = tuple(turns)
        self.positions = {'eu_'+t['id']:i for i,t in enumerate(self.turns)}

    def retrieve(self, *, owner_id, query, limit=None):
        if limit is not None and limit < 1:
            return ()
        ranked = list(self.base.retrieve(owner_id=owner_id,query=query,limit=None))
        if not ranked:
            return ()
        anchors = ranked[:2]
        ordered = list(anchors)
        used = {c.memory.memory_id for c in ordered}
        for anchor in anchors:
            pos = self.positions.get(anchor.memory.memory_id)
            if pos is None:
                continue
            session = self.turns[pos]['session']
            neighbours = {'eu_'+self.turns[i]['id'] for i in range(max(0,pos-2),min(len(self.turns),pos+3))
                          if self.turns[i]['session']==session and i!=pos}
            for candidate in ranked:
                mid = candidate.memory.memory_id
                if mid in neighbours and mid not in used:
                    ordered.append(candidate)
                    used.add(mid)
                    break
        ordered.extend(c for c in ranked if c.memory.memory_id not in used)
        return tuple(replace(c,rank=i) for i,c in enumerate(ordered[:limit],1))

def evidence_metrics(ids, evidence):
    """Post-inference diagnostic only; not used to rank or generate."""
    expected = set(evidence)
    if not expected:
        return {}
    hit = len(set(ids)&expected)
    return {'evidence_hits':hit,'evidence_total':len(expected),
            'evidence_recall':hit/len(expected),'evidence_any':int(hit>0),
            'evidence_all':int(hit==len(expected))}
