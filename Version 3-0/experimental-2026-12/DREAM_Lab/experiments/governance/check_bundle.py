import argparse, hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--lab',type=Path,required=True);a=ap.parse_args()
 freeze=json.loads((ROOT/'freeze_manifest.json').read_text());pilot=json.loads((ROOT/'pilot_manifest.json').read_text())
 groups=[(a.lab,freeze['source_files']), (ROOT,pilot['files'])]
 for base,files in groups:
  errors=[]
  for name,want in files.items():
   path=base/name
   if not path.is_file() or digest(path)!=want:errors.append(name)
  print(f'{base}: {len(files)-len(errors)}/{len(files)} hashes OK')
  if errors:raise SystemExit('Arquivos ausentes/modificados (não alterados automaticamente): '+', '.join(errors))
if __name__=='__main__':main()
