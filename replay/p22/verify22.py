"""Verify archived selection totals, grid minima, and the comparisons in Table 11."""
import csv,hashlib,json,os,sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
os.chdir(root)
def read(f):
 with open(f,encoding='utf-8-sig',newline='')as t:return list(csv.DictReader(t))
src=read('ESM_2.csv');grid=read('ESM_3.csv')
assert len(src)==750 and len(grid)==39724
pats=['original','GloRESatE','IMERG_published','ERA5Land','CMORPH']
rl=['standard','half'];matrix=[]
for cap in [35,50,75]:
 f=np.load(f'results/grid{cap}.npz')
 idx,mn=f['index0'],f['minarea'];v=f['votes'];d=f['bounds'];certificate=f['proof']
 ref=np.full(d[0].shape,np.nan)
 for c in read(f'../p21/checks/cuts{cap}.csv'):
  ref[int(c['case'])-1,pats.index(c['pattern']),int(c['omitted_year_0_full'])%2000]=float(c['cutoff_t_ha_year'])
 assert np.isfinite(ref).all()
 delta=float(np.max(abs(ref-d[0])));assert delta<1e-8
 for mode in range(2):
  target,strict,inclusive,count=certificate[mode].transpose(3,0,1,2)
  checks=(strict<target)&(inclusive>=target)&(target>0)&(count>0)
  assert checks.all() and np.all(count.sum(0)==v[mode].sum(-1))
  matrix.append([rl[mode],cap,checks.size,int(checks.sum()),delta if not mode else ''])
v=np.stack([np.load(f'results/grid{c}.npz')['votes'] for c in [35,50,75]],axis=1)
k=mn>0;h=mn*2>=625
assert np.array_equal(idx[k],[int(r['grid_id']) for r in grid])
assert (np.array([int(round(float(r['min_ha'])*100))for r in grid])==mn[k]).all()
for j,key in enumerate(['min_original','min_GloRESatE','min_published_IMERG','min_ERA5_Land','min_CMORPH']):
 assert np.array_equal(v[0,:,j].min((0,1))[k],[int(r[key]) for r in grid])
for a,lab in [(v[0,1,0,0],'baseline'),(v[0].min((0,1,2)),'minimum'),((v[0]==588).sum((0,1,2)),'all588'),(np.where(h,v[1].min((0,1,2)).astype(int),-1),'minimum_half')]:
 assert np.array_equal(a[k],[int(x[lab]or -1) for x in grid])
for key in [q for q in src[0]if q.startswith('H')]:
 j=next(i for i,x in enumerate(grid) if x['site']==key)
 vals=[int(row[key]or -1) for row in src]
 ref=v[...,np.flatnonzero(k)[j]].astype(int)
 if not h[k][j]:ref[1].fill(-1)
 assert np.array_equal(ref.ravel(),vals)
assert [sum(int(r['minimum'] or -1)>=n for r in grid)for n in [530,559,588]]==[5,0,0]
assert [sum(int(r['minimum_half'] or -1)>=n for r in grid)for n in [530,559,588]]==[4,0,0]
assert np.array_equal((v[0,1,:,0]==588).sum(-1),[42,144,111,65,261])
assert np.sum(np.all(v[0,1,1:,0,:]==588,axis=0))==8
check=read('joint22.csv')
assert [[int(x[q])for q in ['baseline','five_maps','three_limits','all_375','from42']]for x in check]==[[42,2,0,0,0],[109,12,7,0,0],[181,22,16,5,2],[42,2,0,0,0],[106,12,7,0,0],[176,21,15,4,2]]
with open('checks22.csv','w',newline='',encoding='utf-8')as f:
 w=csv.writer(f);w.writerow(['rule','cap_pct','rankings','passed_area_check','max_abs_delta_from21_t_ha_yr']);w.writerows(matrix)
print('Grid, 750 rows of site counts, Table 10, Table 11 and 441,000 area threshold checks passed.')
for q in ['ESM_2.csv','ESM_3.csv','sites45.csv','joint22.csv']:
 sig=hashlib.sha256(Path(q).read_bytes()).hexdigest()
 ref=root/'expected'/q
 if ref.exists():
  assert read(q)==read(ref),q
 print(q,sig)

