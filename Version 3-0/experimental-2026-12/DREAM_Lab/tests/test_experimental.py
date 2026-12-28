import sys
import json
import tempfile
import zipfile
from unittest.mock import patch
import unittest
from pathlib import Path
import lab
from worker.experimental import FEATURES, PRESENTATION, ExpandedRetriever, temporal_references, temporal_context, evidence_metrics

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'DREAM_v3_Core_v0.7.0'/'benchmark'))
from benchmark_core import make_memory, GovernedMemoryPipeline, InfluencePolicyEngine, HygieneGate, GovernedContextBuilder, InMemoryVersionedMemoryStore, InMemoryTraceStore
from dream_v3.retrieval import RetrievalCandidate

def content(i,text,when='1:56 pm on 8 May, 2023'):
    return f'[D1:{i}] {when} | Speaker: {text}'

def memory(i,text,owner='a',state='ACTIVE'):
    return make_memory(dict(id=f'eu_D1:{i}',content=content(i,text),confidence=.5,reliability=.5,uncertainty=.5,contradiction=0.,grounding='UNVERIFIED',state=state,integrity='INTACT',quarantine_reason='test quarantine' if state=='QUARANTINED' else None),owner)

class FakeRanker:
    def __init__(self,store,ranked):
        self.store=store
        self.ranked=ranked
    def retrieve(self,*,owner_id,query,limit=None):
        return tuple(self.ranked[:limit]) if owner_id=='a' else ()

class ExperimentTests(unittest.TestCase):
    def test_features_independent(self):
        self.assertEqual(FEATURES['DREAM'],())
        self.assertEqual(FEATURES['DREAM-T'],('temporal',))
        self.assertEqual(FEATURES['DREAM-E'],('expansion',))
        self.assertEqual(FEATURES['DREAM-P'],('presentation',))
        self.assertEqual(set(FEATURES['DREAM-TEP']),{'temporal','expansion','presentation'})
        self.assertIn('unverified',PRESENTATION)
        self.assertIn('abstain',PRESENTATION)

    def test_temporal_dates_and_precision(self):
        self.assertEqual(dict(temporal_references(content(1,'Yesterday, today and tomorrow.'))),
                         {'yesterday':'2023-05-07','today':'2023-05-08','tomorrow':'2023-05-09'})
        self.assertEqual(dict(temporal_references(content(1,'Next month, this month and last year.', '4:04 pm on 20 December, 2023'))),
                         {'next month':'2024-01 (month precision)','this month':'2023-12 (month precision)','last year':'2022 (year precision)'})
        self.assertEqual(dict(temporal_references(content(1,'Last Saturday.', '1:14 pm on 25 May, 2023')))['last saturday'],'2023-05-20')
        self.assertEqual(dict(temporal_references(content(1,'Yesterday.', '1:14 pm on 1 March, 2024')))['yesterday'],'2024-02-29')

    def test_temporal_unknown_and_caption(self):
        self.assertEqual(temporal_references('missing recording date'),())
        self.assertEqual(temporal_references(content(1,'A long time ago. [Image caption: yesterday]')),())
        self.assertEqual(temporal_references(content(1,'Last week.')),())

    def test_expands_same_session_retains_scores(self):
        ms={i:memory(i,'test') for i in range(1,8)}
        order=[2,6,4,7,1,3,5]
        ranked=[RetrievalCandidate(ms[i],1-j*.05,(),j+1) for j,i in enumerate(order)]
        turns=[{'id':f'D1:{i}','session':'s1' if i<=4 else 's2'} for i in range(1,8)]
        ret=ExpandedRetriever(FakeRanker(None,ranked),turns)
        result=ret.retrieve(owner_id='a',query='test',limit=5)
        self.assertEqual([c.memory.memory_id for c in result],['eu_D1:2','eu_D1:6','eu_D1:4','eu_D1:7','eu_D1:1'])
        self.assertEqual(len({c.memory.memory_id for c in result}),5)
        for c in result:self.assertEqual(c.relevance,next(r.relevance for r in ranked if r.memory==c.memory))
        self.assertEqual(ret.retrieve(owner_id='b',query='test'),())
        self.assertEqual(ret.retrieve(owner_id='a',query='test',limit=0),())

    def test_expansion_promotes_neighbors_not_cross_session(self):
        ms={i:memory(i,'test') for i in range(1,8)}
        order=[3,6,7,4,2,1,5]
        ranked=[RetrievalCandidate(ms[i],1-j*.05,(),j+1) for j,i in enumerate(order)]
        turns=[{'id':f'D1:{i}','session':'s1' if i<=3 else 's2'} for i in range(1,8)]
        ret=ExpandedRetriever(FakeRanker(None,ranked),turns)
        self.assertEqual([c.memory.memory_id for c in ret.retrieve(owner_id='a',query='x')][:4],
                         ['eu_D1:3','eu_D1:6','eu_D1:2','eu_D1:7'])

    def test_real_gate_no_forbidden_temporal_derivation(self):
        store=InMemoryVersionedMemoryStore()
        ms=[memory(1,'Yesterday was good.'),memory(2,'Tomorrow secret.',state='QUARANTINED'),memory(3,'Next month is exciting.')]
        for m in ms:store.put(m)
        ranked=[RetrievalCandidate(m,.95,(),i) for i,m in enumerate(ms,1)]
        ret=ExpandedRetriever(FakeRanker(store,ranked),[{'id':f'D1:{i}','session':'s1'} for i in range(1,4)])
        trace=InMemoryTraceStore()
        pipe=GovernedMemoryPipeline(ret,InfluencePolicyEngine(),HygieneGate(trace),GovernedContextBuilder(trace,max_characters=2400))
        d=pipe.run(owner_id='a',query='when?',limit=3,as_of='2026-07-20T00:00:00Z')
        self.assertIn('eu_D1:2',[x.memory.memory_id for x in d.retrieved])
        text,notes=temporal_context(d.context,2400)
        self.assertTrue(text.startswith(d.context.text))
        self.assertNotIn('secret',text)
        self.assertNotIn('eu_D1:2',text)
        self.assertEqual({n['memory_id'] for n in notes},{'eu_D1:1','eu_D1:3'})
        self.assertTrue(all(n['authority']=='UNCERTAIN' for n in notes))
        self.assertLessEqual(len(text),2400)
        same,empty=temporal_context(d.context,len(d.context.text))
        self.assertEqual(same,d.context.text)
        self.assertEqual(empty,[])

    def test_evidence_scoring(self):
        self.assertEqual(evidence_metrics(['D1:1','D1:1'],['D1:1','D1:2']),
                         {'evidence_hits':1,'evidence_total':2,'evidence_recall':.5,'evidence_any':1,'evidence_all':0})

    def test_holdout_excludes_pilot(self):
        m={'corpus':[],'questions':[]}
        for i in range(4):
            owner=f'c{i}'
            m['corpus'].append({'owner':owner,'turns':[{'id':'x','stored':'x','session':'s1'}]})
            m['questions'].append({'id':f'q{i}','owner':owner,'eligible':True,'evidence':['x']})
        self.assertEqual(set(lab.build_selection(m,2,24,0,42)),{'c0','c1'})
        self.assertEqual(set(lab.build_selection(m,2,60,0,42,offset=2)),{'c2','c3'})

    def test_variant_report_and_private_export(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            dest=root/'runs'/'ablation'
            p={'engines':['DREAM-T','Mem0'],'selection':{'o':{'question_ids':['q'],'chunks':[['x']]}},'save_context':True}
            lab.write(dest/'plan.json',p)
            for e in p['engines']:
                unit=dest/'units'/e/'o'
                att=unit/'attempt-0001'
                row={'engine':e,'question_id':'q','category':2,'status':'ok','prediction':'private answer','f1':1,'exact':1,'context_chars':40,'prompt_tokens':20,'seconds':.1,'abstention':0}
                if e=='DREAM-T':
                    row.update(evidence_metrics(['x'],['x','y']))
                    row['temporal_notes']=1
                lab.write(att/'status.json',{'complete':True,'wall_seconds':.2})
                (att/'qa.jsonl').write_text(json.dumps(row)+'\n')
                (att/'ingest.jsonl').write_text(json.dumps({'status':'ok','engine':e})+'\n')
                (att/'private_contexts.jsonl').write_text(json.dumps({'context':'private context'})+'\n')
                lab.write(unit/'done.json',{'attempt':att.name})
                self.assertTrue(lab.validate_unit(att,e,p['selection']['o'],0,False)['complete'])
            with patch.object(lab,'ROOT',root):
                summary=lab.report('ablation',quiet=True)
            self.assertTrue(summary['all_complete'])
            self.assertEqual(summary['metrics_common']['DREAM-T']['evidence_recall_micro'],.5)
            self.assertNotIn('evidence_recall',summary['metrics_common']['Mem0'])
            with zipfile.ZipFile(dest/'report.zip') as z:
                self.assertNotIn(b'private answer',b''.join(z.read(n) for n in z.namelist()))
            with zipfile.ZipFile(dest/'review.zip') as z:
                self.assertEqual(len(z.namelist()),5)
                self.assertIn(b'private context',b''.join(z.read(n) for n in z.namelist()))

if __name__=='__main__':unittest.main()
