import json, unittest
from collections import Counter
from pathlib import Path
import suite, public_qa
class SuiteTests(unittest.TestCase):
 def test_plan(self):
  sets=[]
  for st,n in [('governance30',30),('governance300',300),('governance1000',1000)]:
   c,g=map(suite.read,suite.case_files(st))
   self.assertEqual(len(c),n);self.assertEqual(len(g),n)
   self.assertEqual(len({r['id'] for r in c}),n);self.assertEqual({r['id'] for r in c},{r['id'] for r in g})
   for x,y in zip(c,g):
    self.assertEqual(x['id'],y['id']);self.assertNotIn('expected',x);self.assertEqual(len(x['sources']),2)
    if y['expected']:self.assertTrue(any(y['expected'] in s['text'] for s in x['sources']))
   sets.append({v for r in g for v in [r['expected'],*r['forbidden']] if v})
  self.assertFalse(sets[0]&sets[1] or sets[1]&sets[2] or sets[0]&sets[2])
 def test_loco_format(self):
  d=[{'sample_id':'x','conversation':{'session_1':[{'dia_id':'D1:1','speaker':'a','text':'sample'}],'session_1_date_time':'date'},'qa':[{'question':'q','answer':'a','category':5}]}]
  _,docs,qs=next(public_qa.groups('locomo',d));self.assertEqual(docs[0][0],'D1:1');self.assertEqual(qs[0]['category'],5)
 def test_long_format(self):
  d=[{'question_id':'x','haystack_session_ids':['s'],'haystack_dates':['d'],'haystack_sessions':[[{'role':'user','content':'a','has_answer':True}]],'question':'q','question_type':'single-session-user','answer':'a','answer_session_ids':['s'],'question_date':'d'}]
  _,docs,qs=next(public_qa.groups('longmemeval',d));self.assertNotIn('has_answer',docs[0][1]);self.assertEqual(qs[0]['id'],'x')
if __name__=='__main__':unittest.main()
