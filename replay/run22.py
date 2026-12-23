"""Repeat the standard and half-cell analyses. Resume from completed caps unless --fresh."""
import argparse,os,subprocess,sys,concurrent.futures
from pathlib import Path
from zipfile import ZipFile
import hashlib
parser=argparse.ArgumentParser()
parser.add_argument('--jobs',type=int,choices=[1,2,3],default=1)
parser.add_argument('--fresh',action='store_true')
args=parser.parse_args()
base=Path(__file__).resolve().parent;os.chdir(base)
for line in (base/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
 if not line:continue
 sig,n=line.split('  ',1)
 if hashlib.sha256((base/n).read_bytes()).hexdigest()!=sig:raise ValueError('Changed input: '+n)
print('All input checksums match.',flush=True)
def run(cap):
 out=base/f'p22/results/grid{cap}.npz'
 if not args.fresh and out.exists():
  try:
   with ZipFile(out)as z:
    if z.testzip() is None and len(z.namelist())==5:
     print('Reusing',out.name,flush=True);return
  except Exception:pass
 subprocess.run([sys.executable,'p22/grid22.py',str(cap)],check=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs)as pool:list(pool.map(run,[35,50,75]))
for name in ['summary22.py','verify22.py']:subprocess.run([sys.executable,'p22/'+name],check=True)
print('Complete. See p22/ for CSV results.',flush=True)

