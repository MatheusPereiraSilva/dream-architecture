import json,tempfile,unittest,types,socket
from pathlib import Path
from unittest.mock import patch
import lab

class LabTests(unittest.TestCase):
 def test_chunk_session_and_cap(self):
  t=[{'id':'1','stored':'a'*700,'session':'s1'},{'id':'2','stored':'b'*700,'session':'s1'},{'id':'3','stored':'c','session':'s2'},{'id':'4','stored':'d','session':'s2'}]
  self.assertEqual(lab.chunk_turns(t),[['1'],['2'],['3','4']])
 def test_selection_no_missing_evidence_and_determinism(self):
  m={'corpus':[{'owner':'a','turns':[{'id':'x','stored':'x','session':'s'},{'id':'y','stored':'y','session':'s'}]}],
     'questions':[{'id':'q1','owner':'a','eligible':True,'evidence':['x']},{'id':'q2','owner':'a','eligible':True,'evidence':['y']},{'id':'q3','owner':'a','eligible':False,'evidence':['x']}]}
  self.assertEqual(lab.build_selection(m,1,1,0,42)['a']['question_ids'],['q1'])
  self.assertEqual(lab.build_selection(m,1,0,1,42),lab.build_selection(m,1,0,1,42))
 def test_validation(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);s={'question_ids':['q'],'chunks':[['x']]}
   (p/'qa.jsonl').write_text(json.dumps({'engine':'DREAM','status':'ok','question_id':'q'})+'\n')
   (p/'ingest.jsonl').write_text(json.dumps({'engine':'DREAM','status':'ok'})+'\n')
   self.assertTrue(lab.validate_unit(p,'DREAM',s,0,False)['complete'])
   self.assertFalse(lab.validate_unit(p,'DREAM',s,1,False)['complete'])
   self.assertFalse(lab.validate_unit(p,'DREAM',s,0,True)['complete'])
   (p/'qwen_server_8125.log').write_text('offloaded 29/29 layers to GPU')
   self.assertTrue(lab.validate_unit(p,'DREAM',s,0,True)['complete'])
   (p/'ingest.jsonl').write_text(json.dumps({'engine':'DREAM','status':'error'})+'\n')
   self.assertFalse(lab.validate_unit(p,'DREAM',s,0,False)['complete'])
 def test_report_excludes_uncompleted_unit(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t); dest=root/'runs'/'experiment'
   plan={'engines':['DREAM','Mem0'],'selection':{'owner':{'question_ids':['q']}}}
   lab.write(dest/'plan.json',plan)
   for e in plan['engines']:
    p=dest/'units'/e/'owner'/'attempt-0001';p.mkdir(parents=True)
    r={'question_id':'q','engine':e,'category':4,'status':'ok','f1':1,'exact':1,'context_chars':100,'prompt_tokens':20,'seconds':1}
    (p/'qa.jsonl').write_text(json.dumps(r)+'\n')
    (p/'ingest.jsonl').write_text(json.dumps({'status':'ok'})+'\n')
    lab.write(p/'status.json',{'complete':True,'wall_seconds':1})
   lab.write(dest/'units/DREAM/owner/done.json',{'attempt':'attempt-0001'})
   with patch.object(lab,'ROOT',root):
    s=lab.report('experiment',quiet=True);self.assertEqual(s['coverage'],{'DREAM':1,'Mem0':0});self.assertEqual(s['common_complete_questions'],0);self.assertEqual(s['complete_engines_only']['engines'],['DREAM']);self.assertEqual(s['complete_engines_only']['excluded_engines'],['Mem0']);self.assertEqual(s['metrics_available_unmatched']['DREAM']['n'],1);self.assertEqual(s['pairwise_common'][0]['n'],0)
    lab.write(dest/'units/Mem0/owner/done.json',{'attempt':'attempt-0001'})
    s=lab.report('experiment',quiet=True);self.assertEqual(s['common_complete_questions'],1);self.assertTrue(s['all_complete'])
    self.assertTrue((dest/'report.zip').exists())
 def test_resume_skips_complete_and_retries_failed(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);dest=root/'runs'/'resume'
   p={'engines':['DREAM','Mem0'],'selection':{'o':{'question_ids':['q'],'chunks':[['x']]}},'server':'test','model_path':'test','gpu_layers':0,'threads':1,'llm_context':8192}
   lab.write(dest/'plan.json',p);(dest/'dependencies.txt').write_text('fake\n')
   seen=[];ports=[];fail=[True]
   def fake_run(args,env,log,attempt,timeout):
    e=env['LAB_ENGINE'];att=Path(env['LAB_UNIT_DIR']);seen.append(e);ports.append((env['LLM_PORT'],env['EMB_PORT']))
    self.assertEqual(env['LLAMA_ARG_LOG_VERBOSITY'],'3')
    if e=='Mem0' and fail[0]:return 1,None
    (att/'ingest.jsonl').write_text(json.dumps({'engine':e,'status':'ok'})+'\n')
    (att/'qa.jsonl').write_text(json.dumps({'engine':e,'question_id':'q','category':4,'status':'ok','f1':1,'exact':1,'context_chars':100,'prompt_tokens':20,'seconds':1})+'\n')
    return 0,None
   args=types.SimpleNamespace(name='resume',keep_going=False)
   with patch.object(lab,'ROOT',root),patch.object(lab,'verify_plan'),patch.object(lab,'allocate_ports',side_effect=[(18001,18002),(18003,18004),(18005,18006)]),patch.object(lab.subprocess,'run',return_value=types.SimpleNamespace(stdout='fake\n')),patch.object(lab,'run_worker',side_effect=fake_run):
    self.assertEqual(lab.run(args),1);self.assertEqual(seen,['DREAM','Mem0'])
    fail[0]=False;self.assertEqual(lab.run(args),0);self.assertEqual(seen,['DREAM','Mem0','Mem0'])
    self.assertEqual(lab.report('resume',quiet=True)['common_complete_questions'],1)
    self.assertEqual(len(set(ports)),3)
 def test_ephemeral_ports_avoid_active_listener(self):
  with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as active:
   active.bind(('127.0.0.1',0));active.listen()
   occupied=active.getsockname()[1]
   a,b=lab.allocate_ports()
   self.assertNotEqual(a,b);self.assertNotIn(occupied,(a,b))
   with socket.socket() as s,socket.socket() as t:
    s.bind(('127.0.0.1',a));t.bind(('127.0.0.1',b))
 def test_gpu_validation_dynamic_ports_and_zero_layers(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);s={'question_ids':['q'],'chunks':[['x']]}
   (p/'qa.jsonl').write_text(json.dumps({'engine':'DREAM','status':'ok','question_id':'q'})+'\n')
   (p/'ingest.jsonl').write_text(json.dumps({'engine':'DREAM','status':'ok'})+'\n')
   (p/'qwen_server_8125.log').write_text('offloaded 29/29 layers to GPU')
   (p/'bge_server_49152.log').write_text('offloaded 29/29 layers to GPU')
   self.assertFalse(lab.validate_unit(p,'DREAM',s,0,True,49151)['complete'])
   (p/'qwen_server_49151.log').write_text('offloaded 0/29 layers to GPU')
   self.assertFalse(lab.validate_unit(p,'DREAM',s,0,True,49151)['complete'])
   (p/'qwen_server_49151.log').write_text('offloaded 29/29 layers to GPU')
   self.assertTrue(lab.validate_unit(p,'DREAM',s,0,True,49151)['complete'])
 def test_gpu_worker_receives_verbose_logging(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);dest=root/'runs'/'gpu'
   p={'engines':['DREAM'],'selection':{'o':{'question_ids':['q'],'chunks':[['x']]}},'server':'test','model_path':'test','gpu_layers':99,'threads':1,'llm_context':8192,'llama_log_verbosity':5}
   lab.write(dest/'plan.json',p);(dest/'dependencies.txt').write_text('fake\n')
   def fake_run(args,env,log,attempt,timeout):
    att=Path(env['LAB_UNIT_DIR'])
    self.assertEqual(env['LLAMA_ARG_LOG_VERBOSITY'],'5')
    self.assertEqual(env['LLM_PORT'],'19001');self.assertEqual(env['EMB_PORT'],'19002')
    (att/'ingest.jsonl').write_text(json.dumps({'engine':'DREAM','status':'ok'})+'\n')
    (att/'qa.jsonl').write_text(json.dumps({'engine':'DREAM','question_id':'q','category':4,'status':'ok','f1':1,'exact':1,'context_chars':100,'prompt_tokens':20,'seconds':1})+'\n')
    (att/'qwen_server_19001.log').write_text('offloaded 29/29 layers to GPU')
    return 0,None
   args=types.SimpleNamespace(name='gpu',keep_going=False)
   with patch.object(lab,'ROOT',root),patch.object(lab,'verify_plan'),patch.object(lab,'allocate_ports',return_value=(19001,19002)),patch.object(lab.subprocess,'run',return_value=types.SimpleNamespace(stdout='fake\n')),patch.object(lab,'run_worker',side_effect=fake_run):
    self.assertEqual(lab.run(args),0)
    summary=lab.report('gpu',quiet=True)
    self.assertTrue(summary['all_complete'])
    self.assertEqual(summary['units'][0]['runtime']['llm_port'],19001)
    self.assertTrue(summary['units'][0]['runtime']['gpu_offload_confirmed'])
 def test_safe_run_name(self):
  for n in ['../x','a/b','a b','']:
   with self.assertRaises(ValueError):lab.run_dir(n)
 def test_frozen_core(self):lab.check_core()

if __name__=='__main__':unittest.main()
