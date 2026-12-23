"""Reproducible 17.2-cm publication artwork (Matplotlib), from plot-only data.
RGB PDFs/PNGs for review and 600 dpi ICC-profiled CMYK TIFF for printing.
"""
from pathlib import Path
import csv,json,math,sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm,ListedColormap,Normalize
from matplotlib.collections import PatchCollection
from matplotlib.patches import PathPatch,Patch
from matplotlib.path import Path as MPath
from matplotlib import patheffects
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator,FuncFormatter
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image,ImageCms
P=Path(__file__).resolve().parent;D=P.parent/'p20/source';B=P.parent/'p17/boundaries';OUT=P/'art';QA=P/'qa'
OUT.mkdir(exist_ok=True);QA.mkdir(exist_ok=True)
def rings(g):
 if g['type']=='Polygon':return g['coordinates']
 if g['type']=='MultiPolygon':return [q for p in g['coordinates'] for q in p]
 if g['type']=='GeometryCollection':return [q for p in g['geometries'] for q in rings(p)]
 raise ValueError(g['type'])
def path(g,scale=1):
 V=[];C=[]
 for r in rings(g):
  a=np.asarray(r)[:,:2]/scale
  if not np.array_equal(a[0],a[-1]):a=np.vstack([a,a[0]])
  V.extend(a);C.extend([MPath.MOVETO]+[MPath.LINETO]*(len(a)-2)+[MPath.CLOSEPOLY])
 return MPath(V,C)
def patch(g,scale=1,**k):return PathPatch(path(g,scale),**k)
def fig(h):return plt.figure(figsize=(17.2/2.54,h/2.54),facecolor='white')
def panel(ax,t):
 ax.set_title(t,loc='left',fontweight='normal',pad=6,fontsize=9)
def clean(ax):
 for s in ['top','right']:ax.spines[s].set_visible(False)
 ax.grid(False);ax.tick_params(length=2.8,width=.6,pad=2)
bg='#e5e5e5';ink='#222222';cal='#15546e';unc='#c68638';stable='#16695b';sensitive='#a75616'
plt.rcParams.update({'font.family':'Liberation Sans','font.size':8.4,'axes.labelsize':8.4,'axes.titlesize':9,
'axes.linewidth':.65,'xtick.labelsize':8,'ytick.labelsize':8,'legend.fontsize':8,'legend.frameon':False,
'xtick.major.width':.65,'ytick.major.width':.65,'lines.linewidth':1,'lines.markersize':4,'pdf.fonttype':42,
'ps.fonttype':42,'axes.unicode_minus':False,'mathtext.fontset':'dejavusans','text.color':ink,'axes.labelcolor':ink,
'xtick.color':ink,'ytick.color':ink,'savefig.facecolor':'white','hatch.linewidth':.6})
def save(f,n,pdf):
 p=OUT/f'Fig{n}'
 f.savefig(str(p)+'.pdf',dpi=600);pdf.savefig(f,dpi=600)
 # Save actual 600 dpi canvas, transform to an embedded CMYK print profile.
 temp=QA/f'Fig{n}_rgb600.png'
 f.savefig(temp,dpi=600)
 im=Image.open(temp).convert('RGB')
 icc='/usr/share/color/icc/ghostscript/default_cmyk.icc'
 if Path(icc).exists():
  profile=ImageCms.getOpenProfile(icc)
  cmyk=ImageCms.profileToProfile(im,ImageCms.createProfile('sRGB'),profile,outputMode='CMYK',renderingIntent=0)
  cmyk.save(str(p)+'.tif',compression='tiff_lzw',dpi=(600,600),icc_profile=profile.tobytes())
 else:
  raise RuntimeError('CMYK ICC profile required; do not silently create unprofiled TIFF')
 # RGB previews at 300 dpi; grayscale review separate.
 f.savefig(str(p)+'.png',dpi=300)
 rgbproof=ImageCms.profileToProfile(cmyk,profile,ImageCms.createProfile('sRGB'),outputMode='RGB')
 rgbproof.thumbnail((1350,1550));rgbproof.save(QA/f'Fig{n}_proof.png')
 gris=im.convert('L');gris.thumbnail((1350,1550));gris.save(QA/f'Fig{n}_gray.png')
 temp.unlink()
 plt.close(f)
 print(f'Fig{n}: {cmyk.size[0]} × {cmyk.size[1]} CMYK TIFF, 600 dpi',flush=True)
def read(src):
 with open(src,encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
q=P.parent/'p19/results';sites=read(q/'review42.csv');bycap=read(q/'time_by_cap.csv')
ro={i['id']:i for i in read(P.parent/'p20/results/R_priority42.csv')}
joint=sorted(k for k,v in ro.items() if int(v['joint4']));rain=sorted(k for k,v in ro.items() if int(v['all_patterns']))
assert len(joint)==4 and len(rain)==2 and not set(rain)&set(joint)
pdf=PdfPages(QA/'check6.pdf');f=fig(21.1)
ax=f.add_axes([.100,.769,.867,.183]);panel(ax,'(a)')
for cap,c,sty,mk in [(35,'#b55217','--','^'),(50,'#114d62','-','o'),(75,'#4a5961',':','s')]:
 dat=[i for i in bycap if int(i['cap_pct'])==cap]
 ax.plot([int(i['omitted_year']) for i in dat],[int(i['retained_from_42']) for i in dat],ls=sty,marker=mk,ms=3.6,lw=1.15,color=c,label=f'{cap}% gradient limit',mew=.7,mfc='white' if cap==75 else c,zorder=3)
ax.set_xlim(2000.7,2024.3);ax.set_xticks([2001,2004,2007,2010,2013,2016,2019,2022,2024])
ax.set_ylabel('Cells retained (of 42)');ax.set_yticks([20,25,30,35,42]);ax.set_ylim(19.4,43.2);clean(ax)
ax.legend(loc='lower left',bbox_to_anchor=(-.015,-.36),ncol=3,fontsize=8.1,handlelength=2.7,columnspacing=2.6)
ax.text(1,-.246,'Year omitted',ha='right',va='center',transform=ax.transAxes,fontsize=8.1,fontstyle='italic')
ax=f.add_axes([.091,.26,.398,.410]);panel(ax,'(b)')
ax.add_patch(patch(json.loads((D/'basin32642.json').read_text()),1000,facecolor='#edf3f3',edgecolor='#405960',lw=.8,zorder=0))
ax.set_xlim(364,435);ax.set_ylim(4234,4323);ax.set_aspect('equal',adjustable='box');ax.set_xticks([370,390,410,430]);ax.set_yticks([4240,4260,4280,4300,4320]);ax.set_ylabel('Northing (km)');ax.tick_params(length=2.5,pad=2)
ax.text(1,-.085,'Easting (km)',ha='right',va='center',transform=ax.transAxes,fontsize=8.1,fontstyle='italic')
ax.plot([369,389],[4239,4239],lw=1.3,c=ink,marker='|',ms=5);ax.text(379,4240.7,'20 km',fontsize=8,ha='center')
ax.annotate('',xy=(373,4271),xytext=(373,4262),arrowprops=dict(arrowstyle='-|>',color=ink,lw=1.1,mutation_scale=11));ax.text(373,4271.7,'N',ha='center',fontsize=8.5,weight='bold')
s21={r['id']:r for r in read(P/'sites45.csv')}
points={k:(int(v['E_m'])/1000,int(v['N_m'])/1000)for k,v in s21.items()}
leg=[];dark='#0b5667';orange='#993c0c';violet='#604192';added=['H417','H151','H482']
for keys,col,marker,sz,title in [(sorted(set(ro)-set(rain+joint)),'#a6b4b7','o',12,'Other original cells (36)'),(joint,dark,'^',32,'All years and gradients, original map (4)'),(rain,orange,'D',30,'≥90% throughout, from the original 42 (2)'),(added,violet,'s',30,'≥90% throughout, outside the 42 (3)')]:
 x,y=zip(*[points[i] for i in keys]);ax.scatter(x,y,c=col,s=sz,edgecolor='white' if len(keys)<10 else '#42565d',lw=.48,zorder=3,marker=marker)
 leg.append(Line2D([],[],linestyle='None',marker=marker,mfc=col,mec=ink,mew=.35,ms=5.8,label=title))
for k,dx,dy in [('H148',-6,7),('H162',-6.5,-7.1),('H151',6.7,6.5),('H417',5.5,-7.3),('H482',6,-5)]:
 x,y=points[k];ax.annotate(k,xy=(x,y),xytext=(x+dx,y+dy),ha='right' if dx<0 else 'left',va='center',color=orange if k in rain else violet,fontsize=8.1,weight='bold',arrowprops=dict(arrowstyle='-',lw=.75,shrinkB=3,color=ink),bbox=dict(pad=.3,ec='none',fc='white',alpha=.93),zorder=8)
f.legend(handles=leg,loc='upper left',bbox_to_anchor=(.531,.678),fontsize=8,handletextpad=.5,labelspacing=.63,ncol=1,handlelength=1)
ax=f.add_axes([.635,.269,.316,.211]);ax.text(-.27,1.09,'(c)   Minimum eligible area (ha)',fontsize=8.8,transform=ax.transAxes)
order=['H148','H162','H417','H151','H482'];vals=[float(s21[k]['min_ha'])for k in order]
ax.barh(range(5),vals,height=.52,color=[orange if k in rain else violet for k in order])
ax.axvline(3.125,ls='--',color=ink,lw=.9)
for j,v in enumerate(vals):ax.text(v+.12,j,'%.2f'%v,ha='left',va='center',fontsize=8.3)
ax.set_xlim(0,7.45);ax.set_ylim(4.65,-.62);ax.set_yticks(range(5),order);ax.set_xticks([0,1,2,3,4,5,6]);clean(ax)
keys=joint+rain+added
vals=np.array([[int(s21[k][col]) for k in keys] for col in ['original','GloRESatE','IMERG_published','ERA5Land','CMORPH','minimum']])
ax=f.add_axes([.212,.026,.757,.138])
ax.text(-.166,1.15,'(d)',transform=ax.transAxes,fontsize=9,va='center')
colors=ListedColormap(['#f5f5f3','#cfebed','#93c5cb',dark])
ax.imshow(vals,norm=BoundaryNorm([0,530,559,588,589],4),cmap=colors,aspect='auto',interpolation='none')
for j,k in enumerate(keys):
 for i in range(6):
  ax.text(j,i,str(vals[i,j]),ha='center',va='center',color='white' if vals[i,j]==588 else '#17262a',fontsize=8.6,fontweight='bold' if i==5 else 'normal')
ax.set_xticks(range(9),keys);ax.xaxis.tick_top();ax.set_yticks(range(6),['Original IMERG','GloRESatE','Published IMERG','ERA5-Land','CMORPH','Minimum']);ax.tick_params(length=0,pad=4)
for j,t in enumerate(ax.get_xticklabels()):t.set_color(dark if j<4 else orange if j<6 else violet);t.set_weight('bold')
ax.get_yticklabels()[-1].set_weight('bold')
for k in np.arange(.5,8):ax.axvline(k,color='white',lw=3 if k in (3.5,5.5) else .9)
for k in np.arange(.5,4.6):ax.axhline(k,color='#385660' if k==4.5 else 'white',lw=.95)
for s in ax.spines.values():s.set_visible(False)
f.savefig(QA/'small6.png',dpi=116)
save(f,6,pdf);pdf.close()

