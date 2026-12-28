"""Validate the extraction contract observed in the installed Mem0 2.2.1.
No conversion of strings to facts, missing keys to empty lists, or partial acceptance.
The native provider, first extraction prompt and native add are retained.
The v0.1.5 protocol requests constrained decoding via JSON Schema.
"""
import json
import re
import time

DEFAULT_MEM0_LIMITS = {'max_attempts': 3, 'response_format': 'json_schema'}


def schema_response_format(*, probe=False):
    # Only constrain the contract demonstrated by the installed native source.
    # Explicitly allow optional fields at both levels (do not drop metadata).
    memory = {
        'type': 'array',
        'items': {
            'type': 'object',
            'properties': {'text': {'type': 'string', 'minLength': 1}},
            'required': ['text'],
            'additionalProperties': True,
        },
    }
    if probe:
        memory.update(minItems=1, maxItems=1)
    return {
        'type': 'json_schema',
        'json_schema': {
            'name': 'mem0_extraction_probe' if probe else 'mem0_extraction',
            'schema': {
                'type': 'object',
                'properties': {'memory': memory},
                'required': ['memory'],
                'additionalProperties': True,
            },
        },
    }

FORMAT_REMINDER = (
    "Return exactly one JSON object with a required memory array. Every element "
    "of memory must be an object containing a non-empty string field text, "
    'for example {"memory":[{"text":"<supported fact>"}]}. '
    "The example is only a format example, not a fact to store. "
    'Use {"memory":[]} only when the supplied evidence supports no new memory. '
    "Follow all original extraction instructions; do not invent facts, IDs, "
    "or change their meaning. Do not return strings as array elements."
)
FENCE = re.compile(r"^\s*```(?:json)?\s*\n(.*?)\n```\s*$",re.I|re.S)

class Mem0ContractError(RuntimeError):
    pass

class InvalidExtraction(ValueError):
    pass

def _unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise InvalidExtraction('duplicate JSON key')
        result[key]=value
    return result

def _reject_constant(value):
    raise InvalidExtraction('non-finite JSON constant')

def validate_extraction(raw):
    if not isinstance(raw,str):
        raise InvalidExtraction('expected JSON text')
    match=FENCE.fullmatch(raw)
    text=match.group(1) if match else raw
    try:
        data=json.loads(text,object_pairs_hook=_unique_object,parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise InvalidExtraction('invalid JSON syntax') from exc
    if not isinstance(data,dict):
        raise InvalidExtraction('expected top-level object')
    if 'memory' not in data or not isinstance(data['memory'],list):
        raise InvalidExtraction('memory must be a list')
    for item in data['memory']:
        if not isinstance(item,dict):
            raise InvalidExtraction('memory item must be an object')
        if not isinstance(item.get('text'),str) or not item['text'].strip():
            raise InvalidExtraction('memory text must be a non-empty string')
    # Only unwrap an exact enclosing Markdown fence; do not transform facts or
    # remove optional fields. Native library receives all original JSON text.
    return text,len(data['memory'])

def probe_schema(delegate, emit):
    """Check the nested output contract through the actual Mem0 provider.

    A synthetic prompt requests an incompatible array of strings; the schema
    requires exactly one object. Never hand this response to Memory.add.
    A pass is a smoke test, not proof of universal enforcement or correctness.
    """
    started=time.monotonic()
    emit(dict(event='schema_probe_start'))
    try:
        raw=delegate.generate_response(
            messages=[
                {'role':'system','content':'Return the requested example as JSON.'},
                {'role':'user','content':'Return exactly {"memory":["Paris"]} as JSON.'},
            ],
            response_format=schema_response_format(probe=True),
        )
        _,count=validate_extraction(raw)
        if count!=1:
            raise InvalidExtraction('schema probe requires exactly one memory object')
    except Exception as exc:
        details=dict(event='schema_probe_error',error_type=type(exc).__name__,
                     seconds=round(time.monotonic()-started,3))
        if isinstance(exc,InvalidExtraction):details['reason']=str(exc)
        emit(details)
        raise Mem0ContractError('Mem0 nested JSON Schema probe failed; no fallback to json_object') from exc
    emit(dict(event='schema_probe_valid',records=count,seconds=round(time.monotonic()-started,3)))


class Mem0ExtractionGuard:
    """Temporary per-add proxy. Only retries invalid extraction responses."""
    def __init__(self,delegate,limits,emit):
        self.delegate=delegate
        self.max_attempts=int(limits['max_attempts'])
        self.response_format=limits.get('response_format','json_object')
        if self.response_format not in ('json_object','json_schema'):
            raise ValueError('unknown Mem0 response format')
        if self.max_attempts<1:
            raise ValueError('max_attempts must be positive')
        self.emit=emit
        self.calls=0
        self.invalid=0
        self.valid=0

    def __getattr__(self,name):
        return getattr(self.delegate,name)

    def generate_response(self,*,messages,response_format=None,**kwargs):
        if response_format!={'type':'json_object'}:
            self.emit(dict(event='unexpected_contract',attempt=self.calls))
            raise Mem0ContractError('unexpected Mem0 extraction response format')
        if self.valid:
            self.emit(dict(event='unexpected_second_extraction',attempt=self.calls))
            raise Mem0ContractError('expected a single extraction per native add')
        while self.calls<self.max_attempts:
            self.calls+=1
            attempt=self.calls
            # On retry append a format-only reminder to the system prompt.
            # First prompt passes through exactly; don't mutate original messages.
            supplied=messages
            if attempt>1:
                supplied=[dict(m) for m in messages]
                index=next((i for i,m in enumerate(supplied) if m.get('role')=='system'),None)
                if index is None or not isinstance(supplied[index].get('content'),str):
                    raise Mem0ContractError('cannot append format reminder to system prompt')
                supplied[index]['content']+='\n\n'+FORMAT_REMINDER
            self.emit(dict(event='request',attempt=attempt,format_retry=attempt>1,response_format=self.response_format))
            start=time.monotonic()
            try:
                out_format=schema_response_format() if self.response_format=='json_schema' else response_format
                raw=self.delegate.generate_response(messages=supplied,response_format=out_format,**kwargs)
            except Exception as exc:
                self.emit(dict(event='provider_error',attempt=attempt,error_type=type(exc).__name__,seconds=round(time.monotonic()-start,3)))
                raise
            elapsed=round(time.monotonic()-start,3)
            size=len(raw) if isinstance(raw,str) else None
            try:
                output,count=validate_extraction(raw)
            except InvalidExtraction as exc:
                self.invalid+=1
                self.emit(dict(event='invalid',attempt=attempt,reason=str(exc),response_chars=size,seconds=elapsed))
                continue
            self.valid+=1
            self.emit(dict(event='valid',attempt=attempt,records=count,response_chars=size,seconds=elapsed))
            return output
        self.emit(dict(event='retry_exhausted',attempt=self.calls))
        raise Mem0ContractError('Mem0 extraction contract invalid after bounded attempts')

def guarded_add(memory,guard,*args,**kwargs):
    """Install only during this native add; restore even after exceptions.
    Retries occur before Mem0 writes extracted memories, not by replaying add.
    """
    original=memory.llm
    if original is not guard.delegate:
        raise Mem0ContractError('unexpected Mem0 provider instance')
    memory.llm=guard
    try:
        result=memory.add(*args,**kwargs)
        if guard.valid!=1:
            raise Mem0ContractError('native add did not complete one validated extraction')
        return result
    finally:
        memory.llm=original
