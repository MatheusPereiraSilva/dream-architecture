"""Bound Graphiti's actual HTTP chat requests; do not fabricate JSON or facts."""
import asyncio
import json
import time
import httpx


DEFAULT_LIMITS = {
    'max_tokens': 2048,
    'request_seconds': 90,
    'episode_seconds': 150,
    'invalid_responses': 3,
    'requests_per_stage': 64,
}

class GraphitiLimitError(RuntimeError):
    pass

class GraphitiGuard(httpx.AsyncBaseTransport):
    """An async transport around the existing loopback OpenAI client.
    A circuit breaker is local to the unit; once open, retries cannot send HTTP.
    All successfully returned responses are original server responses.
    """
    def __init__(self, limits, emit, inner=None):
        self.limits = dict(limits)
        self.emit = emit
        self.inner = inner if inner is not None else httpx.AsyncHTTPTransport(retries=0)
        self.stage = 'setup'
        self.requests = 0
        self.invalid = 0
        self.tripped = None

    def begin(self, stage):
        self.check()
        self.stage = stage
        self.requests = 0
        self.invalid = 0

    def check(self):
        if self.tripped:
            raise GraphitiLimitError(self.tripped)

    def event(self, event, **details):
        self.emit(dict(stage=self.stage,request=self.requests,event=event,**details))

    def trip(self, reason):
        if not self.tripped:
            self.tripped = reason
            self.event('circuit_open',reason=reason)
        raise GraphitiLimitError(self.tripped)

    def bad(self, reason, **details):
        self.invalid += 1
        self.event('invalid',reason=reason,invalid_count=self.invalid,**details)
        if self.invalid >= self.limits['invalid_responses']:
            self.trip('invalid response budget exhausted')
        raise GraphitiLimitError(reason)

    def capped_payload(self, payload):
        if not isinstance(payload,dict):
            self.trip('invalid chat request body')
        if payload.get('stream'):
            self.trip('unexpected streaming chat request')
        requested = [payload[k] for k in ('max_tokens','max_completion_tokens','n_predict')
                     if type(payload.get(k)) is int and payload[k] > 0]
        cap = min([self.limits['max_tokens'],*requested])
        payload = dict(payload)
        # llama-server's existing QA path uses max_tokens. Remove competing aliases.
        payload.pop('max_completion_tokens',None)
        payload.pop('n_predict',None)
        payload['max_tokens'] = cap
        return payload, cap

    async def handle_async_request(self, request):
        self.check()
        if request.method!='POST' or not request.url.path.endswith('/chat/completions'):
            self.trip('unexpected Graphiti LLM endpoint')
        if request.url.host not in ('127.0.0.1','localhost'):
            self.trip('non-loopback Graphiti endpoint')
        if self.requests >= self.limits['requests_per_stage']:
            self.trip('request budget exhausted')
        self.requests += 1
        try:
            payload = json.loads(await request.aread())
        except (ValueError,TypeError):
            self.trip('malformed outbound JSON')
        payload, cap = self.capped_payload(payload)
        headers = [(k,v) for k,v in request.headers.multi_items()
                   if k.lower() not in ('content-length','transfer-encoding')]
        bounded = httpx.Request(request.method,request.url,headers=headers,
            content=json.dumps(payload,ensure_ascii=False).encode('utf-8'),extensions=request.extensions)
        # Record whether Graphiti itself requested an explicit schema without
        # recording prompts, schema bodies, or content and without changing it.
        fmt = payload.get('response_format')
        kind = fmt.get('type') if isinstance(fmt,dict) else None
        if kind not in ('json_schema','json_object','text'):
            kind = 'absent' if fmt is None else 'other'
        nested = fmt.get('json_schema') if isinstance(fmt,dict) else None
        explicit = (isinstance(nested,dict) and isinstance(nested.get('schema'),dict)
                    or isinstance(fmt,dict) and isinstance(fmt.get('schema'),dict))
        self.event('request',effective_max_tokens=cap,response_format=kind,explicit_schema=bool(explicit))
        start = time.monotonic()
        async def exchange():
            response = await self.inner.handle_async_request(bounded)
            try:
                await response.aread()
            except BaseException:
                await response.aclose()
                raise
            return response
        try:
            response = await asyncio.wait_for(exchange(),self.limits['request_seconds'])
        except (TimeoutError,httpx.TimeoutException):
            self.trip('chat request timed out')
        except httpx.TransportError as exc:
            self.bad('transport error',error_type=type(exc).__name__)
        seconds = round(time.monotonic()-start,3)
        try:
            if not response.is_success:
                self.bad('HTTP error',status=response.status_code,seconds=seconds)
            try:
                obj = response.json()
                choice = obj['choices'][0]
                finish = choice.get('finish_reason')
                usage = obj.get('usage') or {}
                generated = usage.get('completion_tokens')
                prompt = usage.get('prompt_tokens')
                content = choice['message']['content']
            except (ValueError,KeyError,TypeError,IndexError,AttributeError):
                self.bad('malformed completion envelope',seconds=seconds)
            attrs = dict(finish_reason=finish,completion_tokens=generated,prompt_tokens=prompt,seconds=seconds)
            if finish == 'length' or (type(generated) is int and generated > cap):
                self.bad('completion truncated or exceeded cap',**attrs)
            try:
                decoded = json.loads(content)
            except (ValueError,TypeError):
                self.bad('invalid structured JSON',**attrs)
            if not isinstance(decoded,(dict,list)):
                self.bad('unexpected structured JSON type',**attrs)
            self.event('valid',**attrs)
        except BaseException:
            await response.aclose()
            raise
        return response

    async def aclose(self):
        await self.inner.aclose()
