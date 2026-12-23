"""Rebuild the two sets of 220,500 rankings from the Phase 21 annual terms.
Run in p22/ alongside p16, p18, p19 and p21. Python 3.10+, NumPy."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import numpy as np
import csv,sys
from pathlib import Path
p=Path(__file__).resolve().parent;r=p.parent
def read(q):
 with (r/q).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
a=np.load(r/'p18/AnnualInputs18.npz');g=np.load(r/'p19/SlopeInputs19.npz');z=np.load(r/'p19/Rmap19.npz')
ids=a['index0'];n=len(ids);N=range(25);C=read('p16/Joint16_scenarios.csv')
assert len(C)==588 and n==40388 and np.array_equal(ids,g['index0']) and np.array_equal(ids,z['index0'])
def unpack(q,k,shape=None):
 b=np.zeros(shape) if shape else np.tile(q[k+'_max'],(24,1))
 np.put(b,q[k+'_idx'],q[k+'_values']);return b
# Alternative estimate of the spatial weights.
X=z['native_adj'].T;Q,R=np.linalg.qr(X,mode='reduced')
W=np.linalg.solve(R,Q.T@z['cells'].T.astype(float));W[W<2e-7]=0;W/=W.sum(0)
assert np.max(abs(X@W-z['cells'].T))<4e-5
P=['original','GloRESatE','IMERG_published','ERA5Land','CMORPH']
m={v['cell_id']:v for v in read('p16/common_support_cells.csv')}
ann={(v['cell_id'],v['channel'],int(v['year'])):float(v['R']) for v in read('p16/R16_cell_year.csv') if v['rule']=='baseline'}
avg=np.array([[sum(ann[i,c,y] for y in range(2001,2025))/24 for i in z['ids']] for c in ['cal','uncal']])@W
target=np.array([[float(m[i][k]) for i in z['ids']] for k in P[1:]])@W
scale=np.ones((2,5,n));scale[:,1:]=target[None]/avg[:,None]
assert (scale>0).all()
E=unpack(a,'base',(2,2,24,n));S=unpack(a,'snow',(3,2,2,24,n))
years=np.vstack([np.ones((1,24)),1-np.eye(24)])
minarea=np.full(n,625,np.int32)
for k in a.files:
 if k.startswith('ha_') and k.endswith('_max'):
  u=unpack(a,k[:-4])*100;assert np.max(abs(u-np.rint(u)))<1e-9
  np.minimum(minarea,np.rint(u.min(0)).astype(np.int32),out=minarea)
masks=[minarea>0,minarea*2>=625]
assert [s.sum()for s in masks]==[39724,39019]
ix=np.arange(25)
def rank(rate,w,need):
 # The central band is an acceleration only. If its bounds do not
 # bracket the target, use the full row. Both inequalities are verified.
 lo,hi=3510,4280
 idx=np.argpartition(-rate,(lo,hi),axis=1)
 buf=idx[:,lo:hi+1]
 order=np.take_along_axis(buf,np.argsort(-np.take_along_axis(rate,buf,1),axis=1),1)
 residual=need-np.take_along_axis(w,idx[:,:lo],1).sum(1)
 run=np.take_along_axis(w,order,1).cumsum(1)
 pos=(run>=residual[:,None]).argmax(1)
 cut=rate[ix,order[ix,pos]]
 for j in np.flatnonzero((residual<=0)|(residual>run[:,-1])):
  s=np.argsort(-rate[j]);cut[j]=rate[j,s[np.searchsorted(w[j,s].cumsum(),need[j])]]
 assert (cut>0).all()
 sel=rate>=cut[:,None];incl=(sel*w).sum(1);strict=incl-((rate==cut[:,None])*w).sum(1)
 assert (strict<need).all() and (incl>=need).all()
 return sel,cut,np.stack([need,strict,incl,sel.sum(1)],1)
def run(cap):
 votes=np.zeros((2,5,25,n),dtype='uint16');bounds=np.zeros((2,588,5,25));proof=np.zeros((*bounds.shape,4),dtype='int32')
 prev=None
 for it,v in enumerate(C):
  tr=v['threshold_km2'];kind=v['method'];code=tr+'_'+kind
  if code!=prev:
   prev=code
   u=np.rint(unpack(a,'ha_'+tr+'_'+('exclude_MERIT' if kind=='exclude_MERIT' else 'area'))*100).astype('int32')
   B=unpack(a if cap==50 else g,('B_' if cap==50 else f'cap{cap}_')+code)
   B[u==0]=0;den=years@u
   area=np.array([u[m.astype(bool)].min(0) for m in years])
   assert np.array_equal(area[0]>0,masks[0])
   weights=[area,area*masks[1][None]]
   goals=[(w.sum(1)+9)//10 for w in weights]
  c=int(v['channel']=='uncal');t=int(v['C_bound']=='high')
  b=[0,5,7].index(int(v['snow_window_days']))
  # Sum only retained years, with annual soil loss terms built from scratch.
  num=(years@(np.maximum(E[c,t]-float(v['alpha'])*S[b,c,t],0)*B))*(a['K']*100)
  rates=np.divide(num,den,out=np.zeros_like(num),where=den>0)
  for mode in [0,1]:
   base=np.where(weights[mode]>0,rates,-np.inf)
   for j,f in enumerate(scale[c]):
    sel,cut,cert=rank(base*f,weights[mode],goals[mode])
    votes[mode,j]+=sel;bounds[mode,it,j]=cut;proof[mode,it,j]=cert
  if (it+1)%84==0:print(cap,it+1,flush=True)
 out=p/'results';out.mkdir(exist_ok=True)
 np.savez_compressed(out/f'grid{cap}.npz',index0=ids,minarea=minarea,votes=votes,bounds=bounds,proof=proof)
 # Only now compare to the earlier cutoffs.
 ref=np.full_like(bounds[0],np.nan)
 for v in read(f'p21/checks/cuts{cap}.csv'):
  ref[int(v['case'])-1,P.index(v['pattern']),int(v['omitted_year_0_full'])%2000]=float(v['cutoff_t_ha_year'])
 error=np.max(abs(bounds[0]-ref));assert error<1e-8
 print('PASS',cap,ref.size,error,flush=True)
if __name__=='__main__':
 for cap in (list(map(int,sys.argv[1:])) or [35,50,75]):run(cap)
