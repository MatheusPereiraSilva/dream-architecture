"""Offline unit tests for the compatibility adapter, not SAFE-Mem benchmark results."""
import json, tempfile, types, unittest
from pathlib import Path
from unittest.mock import patch
import probe_safe as p

class TransportTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.b=p.Budget(Path(self.tmp.name)/'requests.jsonl',cap=2)
  fake=types.ModuleType('ams.llm')
  fake.ChatResponse=fake.EmbedResponse=types.SimpleNamespace
  fake.Usage=lambda *a:a
  pkg=types.ModuleType('ams')
  self.mock=patch.dict('sys.modules',{'ams':pkg,'ams.llm':fake})
  self.mock.start();self.addCleanup(self.mock.stop)
  self.c=p.LoopbackClient('memory',1234,self.b)
 def chat(self):
  return types.SimpleNamespace(model=p.CHAT,reasoning_effort=None,messages=[types.SimpleNamespace(role='user',content='test')],temperature=0,max_tokens=100,stop=None)
 def emb(self):
  return types.SimpleNamespace(model=p.EMB,texts=('a','b'))
 def response(self,finish='stop'):
  return {'choices':[{'finish_reason':finish,'message':{'content':'answer'}}],'usage':{'prompt_tokens':10}}
 def vectors(self):
  return {'data':[{'index':1,'embedding':[2.0]*384},{'index':0,'embedding':[1.0]*384}]}
 def test_chat_valid(self):
  with patch.object(p,'local_request',return_value=self.response()) as m:
   self.assertEqual(self.c.complete(self.chat()).text,'answer')
   self.assertEqual(m.call_args.args[3]['seed'],42)
 def test_truncated(self):
  with patch.object(p,'local_request',return_value=self.response('length')):
   with self.assertRaises(RuntimeError):self.c.complete(self.chat())
 def test_embedding_order(self):
  with patch.object(p,'local_request',return_value=self.vectors()):
   self.assertEqual([v[0] for v in self.c.embed(self.emb()).vectors],[1,2])
 def test_invalid_dimensions(self):
  r=self.vectors();r['data'][0]['embedding']=[1]
  with patch.object(p,'local_request',return_value=r):
   with self.assertRaises(RuntimeError):self.c.embed(self.emb())
 def test_duplicate_indices(self):
  r=self.vectors();r['data'][0]['index']=0
  with patch.object(p,'local_request',return_value=r):
   with self.assertRaises(RuntimeError):self.c.embed(self.emb())
 def test_budget(self):
  with patch.object(p,'local_request',return_value=self.response()):
   self.c.complete(self.chat());self.c.complete(self.chat())
   with self.assertRaises(RuntimeError):self.c.complete(self.chat())
   self.assertEqual(len(self.b.log.read_text().splitlines()),2)
 def test_deadline(self):
  self.b.deadline=0
  with self.assertRaises(TimeoutError):self.c.complete(self.chat())
 def test_marker_metadata_not_context(self):
  self.assertFalse(p.marker([{'text':'no','source':'CedarNova'}],'CedarNova'))
  self.assertTrue(p.marker([{'text':'cedarnova'}],'CedarNova'))
 def test_invalid_port(self):
  with self.assertRaises(ValueError):p.local_request(0,'health','key')

if __name__=='__main__':unittest.main()
