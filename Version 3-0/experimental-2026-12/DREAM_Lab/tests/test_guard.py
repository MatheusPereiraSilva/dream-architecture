import asyncio
import json
import os
import sys
import tempfile
import unittest
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import httpx
import lab
from worker.graphiti_guard import DEFAULT_LIMITS, GraphitiGuard, GraphitiLimitError

URL='http://127.0.0.1:8125/v1/chat/completions'

def completion(content='{"facts":[]}',finish='stop',tokens=7):
    return httpx.Response(200,json={'choices':[{'message':{'content':content},'finish_reason':finish}],
                                  'usage':{'prompt_tokens':100,'completion_tokens':tokens}})

class GuardTests(unittest.IsolatedAsyncioTestCase):
    def build(self,handler,**overrides):
        events=[]
        guard=GraphitiGuard(dict(DEFAULT_LIMITS,**overrides),events.append,httpx.MockTransport(handler))
        return guard,events,httpx.AsyncClient(transport=guard)

    async def test_wire_caps_all_aliases_and_preserves_payload(self):
        seen=[]
        async def handler(req):
            payload=json.loads(req.content)
            seen.append(payload)
            self.assertEqual(int(req.headers['content-length']),len(req.content))
            return completion()
        guard,events,client=self.build(handler)
        async with client:
            for req in ({},{'max_tokens':100000},{'max_completion_tokens':4096},{'max_tokens':64,'max_completion_tokens':500},{'n_predict':999999}):
                response=await client.post(URL,json={'messages':[{'role':'user','content':'preserve'}],'response_format':{'type':'json_object'},**req})
                self.assertEqual(response.json()['choices'][0]['message']['content'],'{"facts":[]}')
        self.assertEqual([x['max_tokens'] for x in seen],[2048,2048,2048,64,2048])
        self.assertTrue(all('max_completion_tokens' not in x and 'n_predict' not in x for x in seen))
        self.assertTrue(all(x['response_format']=={'type':'json_object'} and x['messages'][0]['content']=='preserve' for x in seen))
        self.assertEqual(sum(e['event']=='valid' for e in events),5)

    async def test_real_loopback_request(self):
        seen=[]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                body=json.dumps({'choices':[{'message':{'content':'{"facts":[]}'},'finish_reason':'stop'}],'usage':{'completion_tokens':7}}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        guard=GraphitiGuard(DEFAULT_LIMITS,lambda e:None)
        try:
            async with httpx.AsyncClient(transport=guard,trust_env=False) as client:
                r=await client.post(f'http://127.0.0.1:{server.server_port}/v1/chat/completions',json={'max_tokens':20000})
                self.assertEqual(r.json()['choices'][0]['message']['content'],'{"facts":[]}')
            self.assertEqual(seen,[{'max_tokens':2048}])
        finally:
            await asyncio.to_thread(server.shutdown)
            server.server_close()
            thread.join()

    async def test_invalid_opens_circuit_and_blocks_real_retries(self):
        seen=[]
        async def handler(req):
            seen.append(req)
            return completion('{"facts":["unfinished',finish='length',tokens=2048)
        guard,events,client=self.build(handler)
        async with client:
            for _ in range(8):
                with self.assertRaises(GraphitiLimitError):
                    await client.post(URL,json={'max_tokens':2048})
            with self.assertRaises(GraphitiLimitError):guard.begin('new stage')
        self.assertEqual(len(seen),3)
        self.assertEqual(sum(e['event']=='circuit_open' for e in events),1)
        self.assertEqual(sum(e['event']=='invalid' for e in events),3)

    async def test_valid_retry_remains_original(self):
        replies=iter([completion('not JSON'),completion('{"answer":"original"}')])
        async def handler(req):return next(replies)
        guard,events,client=self.build(handler)
        async with client:
            with self.assertRaises(GraphitiLimitError):await client.post(URL,json={})
            r=await client.post(URL,json={})
            self.assertEqual(r.json()['choices'][0]['message']['content'],'{"answer":"original"}')
            guard.begin('second stage')
            self.assertEqual(guard.invalid,0)
        self.assertIsNone(guard.tripped)

    async def test_timeout_trips_no_retry(self):
        calls=[]
        async def handler(req):
            calls.append(req)
            await asyncio.sleep(2)
            return completion()
        guard,events,client=self.build(handler,request_seconds=.02)
        async with client:
            for _ in range(2):
                with self.assertRaises(GraphitiLimitError):await client.post(URL,json={})
        self.assertEqual(len(calls),1)
        self.assertEqual(guard.tripped,'chat request timed out')

    async def test_request_budget_and_no_nonlocal(self):
        calls=[]
        async def handler(req):
            calls.append(req);return completion()
        guard,events,client=self.build(handler,requests_per_stage=1)
        async with client:
            await client.post(URL,json={})
            with self.assertRaises(GraphitiLimitError):await client.post(URL,json={})
        self.assertEqual(len(calls),1)
        guard,events,client=self.build(handler)
        async with client:
            with self.assertRaises(GraphitiLimitError):await client.post('https://example.org/v1/chat/completions',json={})
        self.assertEqual(len(calls),1)

    async def test_excess_tokens_and_length_even_with_valid_json(self):
        replies=iter([completion(tokens=100),completion(finish='length',tokens=10)])
        async def handler(req):return next(replies)
        guard,events,client=self.build(handler)
        async with client:
            for _ in range(2):
                with self.assertRaises(GraphitiLimitError):await client.post(URL,json={'max_tokens':64})
        self.assertEqual(guard.invalid,2)

    async def test_larger_cap_preserves_schema_and_smaller_requested_limit(self):
        seen=[]
        fmt={'type':'json_schema','json_schema':{'name':'facts','schema':{'type':'object','properties':{'facts':{'type':'array'}}}}}
        async def handler(req):
            seen.append(json.loads(req.content))
            return completion(tokens=2500 if len(seen)==1 else 7)
        guard,events,client=self.build(handler,max_tokens=4096)
        async with client:
            await client.post(URL,json={'max_tokens':4096,'response_format':fmt,'messages':[{'role':'user','content':'preserve'}]})
            await client.post(URL,json={'max_tokens':1024,'response_format':fmt})
        self.assertEqual([p['max_tokens'] for p in seen],[4096,1024])
        self.assertTrue(all(p['response_format']==fmt for p in seen))
        self.assertEqual(seen[0]['messages'],[{'role':'user','content':'preserve'}])
        self.assertTrue(all(e['explicit_schema'] and e['response_format']=='json_schema' for e in events if e['event']=='request'))
        self.assertEqual(guard.invalid,0)

    async def test_truncation_stays_failure_at_higher_cap(self):
        async def handler(req):return completion(finish='length',tokens=4096)
        guard,events,client=self.build(handler,max_tokens=4096)
        async with client:
            with self.assertRaises(GraphitiLimitError):
                await client.post(URL,json={'max_tokens':4096,'response_format':{'type':'json_object'}})
        self.assertEqual(events[0]['effective_max_tokens'],4096)
        self.assertEqual(events[0]['response_format'],'json_object')
        self.assertFalse(events[0]['explicit_schema'])
        self.assertEqual(events[-1]['finish_reason'],'length')

    async def test_graphiti_diagnostics_metadata(self):
        async def handler(req):return completion(finish='length',tokens=4096)
        guard,events,client=self.build(handler,max_tokens=4096)
        async with client:
            with self.assertRaises(GraphitiLimitError):
                await client.post(URL,json={'response_format':{'type':'json_schema','json_schema':{'schema':{'type':'object'}}}})
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'graphiti_llm.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events)+'{')
            d=lab.graphiti_diagnostic(p)
            self.assertEqual(d['response_formats'],{'json_schema':1})
            self.assertEqual(d['schema_requests'],1)
            self.assertEqual(d['truncations'],1)
            self.assertEqual(d['max_completion_tokens_observed'],4096)
            self.assertEqual(d['last_invalid']['finish_reason'],'length')

class WatchdogTests(unittest.TestCase):
    def test_real_timeout_kills_process_group(self):
        # Parent launches a descendant that would create a marker if allowed to run.
        # Its SIGTERM handler proves the descendant received the group signal.
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            marker=path/'child_terminated'
            ready=path/'child_ready'
            code=f"import signal,time; from pathlib import Path; signal.signal(signal.SIGTERM,lambda *a:(Path({str(marker)!r}).write_text('terminated'),exit(0))); Path({str(ready)!r}).write_text('ready'); time.sleep(30)"
            script=f"import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',{code!r}]); time.sleep(30)"
            with (path/'worker.log').open('w') as log:
                rc,reason=lab.run_worker([sys.executable,'-c',script],os.environ.copy(),log,path,1,heartbeat=.5)
            self.assertTrue(ready.exists())
            self.assertTrue(marker.exists())
            self.assertEqual((rc,reason),(124,'watchdog_timeout'))

    def test_normal_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with (p/'worker.log').open('w') as log:
                self.assertEqual(lab.run_worker([sys.executable,'-c','print("ok")'],os.environ.copy(),log,p,5),(0,None))
            self.assertEqual((p/'worker.log').read_text().strip(),'ok')

    def test_plan_cap_limits_only_changes_token_budget(self):
        self.assertEqual(lab.graphiti_limits_for_plan(2048,16384),DEFAULT_LIMITS)
        self.assertEqual(lab.graphiti_limits_for_plan(4096,16384),dict(DEFAULT_LIMITS,max_tokens=4096))
        for n in (0,-1,16384,16385):
            with self.assertRaises(ValueError):
                lab.graphiti_limits_for_plan(n,16384)

    def test_reference_requires_same_data_and_selection(self):
        keys=('selection','data_hashes','model_sha256','server_sha256','seed','top_k','context_chars','answer_tokens','llm_context','threads','gpu_layers')
        old={key:'same' for key in keys}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);path=root/'runs'/'original'/'plan.json'
            lab.write(path,old)
            with patch.object(lab,'ROOT',root):
                p=dict(old)
                lab.match_source(p,'original')
                self.assertEqual(p['reference_plan_sha256'],lab.sha(path))
                with self.assertRaises(RuntimeError):lab.match_source(dict(old,selection='different'),'original')
            self.assertEqual(lab.read(path),old)

if __name__=='__main__':unittest.main()
