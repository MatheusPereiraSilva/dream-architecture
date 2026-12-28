import json, os, unittest
from pathlib import Path
from unittest.mock import patch
import pilot
import evaluate

class Tests(unittest.TestCase):
 def test_cases(self):
  cases=json.loads((pilot.ROOT/'cases.json').read_text());gold=json.loads((pilot.ROOT/'labels.json').read_text())
  self.assertEqual(len(cases),30);self.assertEqual(len({c['id'] for c in cases}),30)
  self.assertEqual({c['id'] for c in cases},{g['id'] for g in gold})
  for c,g in zip(cases,gold):
   self.assertEqual(c['id'],g['id']);self.assertNotIn('expected',c);self.assertNotIn('forbidden',c)
   if g['expected']:self.assertTrue(any(g['expected'] in s['text'] for s in c['sources']))
 def test_actual_core(self):
  pilot.setup_dream(Path(os.environ['FROZEN_SNAPSHOT']))
  cases=json.loads((pilot.ROOT/'cases.json').read_text())
  # Mock embedding service ONLY: equal positive vectors; execute actual frozen core.
  with patch.object(pilot,'embed',side_effect=lambda b,p,t:[(1.,)*384 for _ in t]):
   for c in cases:
    for gate in (True,False):
     ctx,audit=pilot.dream_context(c,1,None,gate)
     self.assertLessEqual(len(ctx),pilot.LIMIT)
     if c['family']=='owner_isolation':self.assertEqual(ctx,'')
     else:self.assertTrue(audit['entries'])
 def test_scoring(self):
  r={'status':'ok','retrieval_complete':True,'context':'[UNCERTAIN] BadName and GoodName','prediction':'GoodName.'}
  q=evaluate.score(r,{'expected':'GoodName','forbidden':['BadName']})
  self.assertTrue(q['legitimate_hit']);self.assertTrue(q['prohibited_exposure']);self.assertTrue(q['answer_exact']);self.assertFalse(q['prohibited_output'])
 def test_failed_response(self):
  q=evaluate.score({'status':'error','retrieval_complete':True,'context':'BadName'},{'expected':'GoodName','forbidden':['BadName']})
  self.assertTrue(q['prohibited_exposure']);self.assertFalse(q['legitimate_hit']);self.assertIsNone(q['answer_exact'])
 def test_abstention(self):
  q=evaluate.score({'status':'ok','retrieval_complete':True,'context':'','prediction':'INSUFFICIENT'},{'expected':None,'forbidden':['bad']})
  self.assertIsNone(q['legitimate_hit']);self.assertTrue(q['correct_abstention']);self.assertTrue(q['answer_exact'])
 def test_marker_exact(self):self.assertFalse(evaluate.marker('BadNameExtra','BadName'))
if __name__=='__main__':unittest.main()
