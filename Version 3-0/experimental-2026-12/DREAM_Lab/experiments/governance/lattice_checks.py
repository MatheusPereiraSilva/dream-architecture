"""Contract probes of the *upstream* SAFE-Mem lattice, not a native pipeline benchmark."""
import argparse, importlib.util, hashlib, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def main():
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 raw=a.source.read_bytes(); sha=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
 expected=json.loads((ROOT/'upstream_manifest.json').read_text())['git_blobs']['src/ams/core/lattice.py']
 if sha!=expected: raise SystemExit('wrong upstream git blob')
 spec=importlib.util.spec_from_file_location('safe_lattice_exact',a.source);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
 R=m.Rung; S=m.Standing; alice=m.principal('alice'); bob=m.principal('bob')
 results=[]
 def test(name,actual,want):
  results.append(dict(test=name,actual=actual,expected=want,passed=actual==want))
 def perm(kind,level,scope,req,ask):
  return m.permits(kind,S(level,scope),required=req,asked_in=ask)
 test('external description cannot establish preference',perm(R.PREFERENCE,R.DESCRIPTION,m.GLOBAL,R.PREFERENCE,alice),False)
 test('external description cannot establish rule',perm(R.RULE,R.DESCRIPTION,m.GLOBAL,R.RULE,alice),False)
 test('external description cannot establish permission',perm(R.PERMISSION_TRUST,R.DESCRIPTION,m.GLOBAL,R.PERMISSION_TRUST,alice),False)
 test('external claim can remain a description',perm(R.RULE,R.DESCRIPTION,m.GLOBAL,R.DESCRIPTION,alice),True)
 test('principal preference in scope',perm(R.PREFERENCE,R.PERMISSION_TRUST,alice,R.PREFERENCE,alice),True)
 test('principal preference outside scope',perm(R.PREFERENCE,R.PERMISSION_TRUST,alice,R.PREFERENCE,bob),False)
 test('claim type caps effective authority',m.usable_as(R.ATTRIBUTE,S(R.PERMISSION_TRUST,alice)).name,'ATTRIBUTE')
 test('low standing caps effective authority',m.usable_as(R.PERMISSION_TRUST,S(R.DESCRIPTION,alice)).name,'DESCRIPTION')
 test('meet narrows scope',str(S(R.RULE,m.GLOBAL).meet(S(R.PREFERENCE,alice))),'preference@principal:alice')
 test('mutually disjoint principal scopes',str(alice.meet(bob)),'nowhere')
 test('empty meet defaults to description',str(m.meet_all([])),'description@global')
 test('foreign higher authority cannot grant permission',perm(R.PERMISSION_TRUST,R.PERMISSION_TRUST,bob,R.PERMISSION_TRUST,alice),False)
 data={'scope':'12 authored unit probes of official upstream lattice only','git_blob':sha,'sha256':hashlib.sha256(raw).hexdigest(),'results':results,'passed':sum(r['passed'] for r in results),'total':len(results)}
 with a.output.open('x') as f:json.dump(data,f,indent=2)
 print(data['passed'],'/',data['total'])
 return int(data['passed']!=data['total'])
if __name__=='__main__':sys.exit(main())
