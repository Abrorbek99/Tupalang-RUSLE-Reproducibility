"""Reconcile the standard rerun and write the two supplement CSVs and report inputs."""
import numpy as np,csv,os
from pathlib import Path
p=Path(__file__).resolve().parent;os.chdir(p)
def read(q):
 with open(q,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def output(name,cols,rows):
 with open(name,'w',encoding='utf-8',newline='') as f:
  writer=csv.writer(f);writer.writerow(cols);writer.writerows(rows)
caps=[35,50,75];pats=['Original IMERG','GloRESatE','Published IMERG','ERA5-Land','CMORPH'];years=['full']+list(map(str,range(2001,2025)))
files=[np.load(p/'results'/f'grid{c}.npz') for c in caps]
ar=np.stack([z['votes']for z in files],axis=1);full,half=ar
mn=files[0]['minarea'];idx=files[0]['index0'];eligible=mn>0;keep=mn*2>=625
assert eligible.sum()==39724 and keep.sum()==39019 and np.unique(idx).size==len(idx)
for i,z in enumerate(files):
 q=z['proof']
 assert np.array_equal(q[...,3].sum(1),ar[:,i].sum(-1))
 assert (q[...,1]<q[...,0]).all() and (q[...,2]>=q[...,0]).all()
 assert np.array_equal(idx,z['index0']) and np.array_equal(mn,z['minarea'])
g=read('../p18/CellRanking18.csv');refs={v['candidate_id']:i for i,v in enumerate(g) if v['candidate_id']}
old=read('../p21/ESM_2.csv');keys=[k for k in old[0]if k.startswith('H')]
main=full[1,0,0]
assert np.array_equal(idx,[int(v['index0']) for v in g])
assert np.array_equal(main,[int(v['original_votes']) for v in g])
assert len(old)==375 and len(keys)==42 and set(keys)==set(g[i]['candidate_id'] for i in np.where(main==588)[0])
for row in old:
 v=full[caps.index(int(row['gradient_cap_pct'])),pats.index(row['rainfall_pattern']),years.index(row['omitted_year'])]
 assert all(v[refs[k]]==int(row[k])for k in keys)
assert ar.max()==588
fields='article_title journal author affiliation email'.split();meta=[old[0][k] for k in fields]
empty=['']*len(meta)
mins=ar.min((1,2,3));unanimous=(full==588).sum((0,1,2));byP=full.min((0,2))
ids=[g[i]['candidate_id'] for i in np.flatnonzero(mins[0]>=530)]
assert set(ids)=={'H162','H417','H148','H482','H151'}
registry=keys+sorted(set(ids)-set(keys));assert len(registry)==45
joint=[]
rows=[]
for w,label in enumerate(['standard','half']):
 a=ar[w];candidates=[a[1,0,0],a[1,:,0].min(0),a[:,:,0].min((0,1)),mins[w]]
 for req in (588,559,530):
  joint.append([label,req]+[np.sum(v>=req)for v in candidates]+[np.sum((main==588)&(mins[w]>=req))])
 for ci,cap in enumerate(caps):
  for pi,pattern in enumerate(pats):
   for ti,yr in enumerate(years):
    vals=[a[ci,pi,ti,refs[k]] if w==0 or keep[refs[k]] else '' for k in registry]
    rows.append([label,pattern,cap,yr,588]+vals+(meta if len(rows)==0 else empty))
output('joint22.csv','area_rule requirement baseline five_maps three_limits all_375 from42'.split(),joint)
output('ESM_2.csv','area_rule rainfall_pattern gradient_cap_pct omitted_year configurations'.split()+registry+fields,rows)
def line(i):
 y,x=divmod(int(idx[i]),251);e,n=368625+250*x,4321125-250*y
 return [g[i]['candidate_id'],idx[i],e,n,format(mn[i]/100,'.2f'),format(mn[i]/6.25,'.2f'),main[i]]+list(byP[:,i])+[mins[0,i],unanimous[i],mins[1,i] if keep[i] else '']
tab=[line(i) for i in np.flatnonzero(eligible)]
short=sorted([line(refs[k])for k in registry],key=lambda x:(-int(x[12]),-float(x[4]),x[0]))
output('sites45.csv','id grid_id E_m N_m min_ha min_pct baseline original GloRESatE IMERG_published ERA5Land CMORPH minimum all588 half'.split(),short)
output('ESM_3.csv','grid_id site E_m N_m min_ha min_pct baseline min_original min_GloRESatE min_published_IMERG min_ERA5_Land min_CMORPH minimum all588 minimum_half'.split()+fields,([r[1],r[0]]+r[2:]+(meta if j==0 else empty) for j,r in enumerate(tab)))
print('PASS. 441000 area certificates, 40388 baseline counts, 15750 old counts.',len(refs),len(rows),len(tab))
print(*joint,sep='\n');print(*short[:5],sep='\n')

