"""Create a QGIS field file with cell centres, including the standard full grid."""
import os,csv,math
from pathlib import Path
from osgeo import ogr,osr,gdal
os.chdir(Path(__file__).resolve().parent)
def read(f):
 with open(f,encoding='utf-8-sig',newline='')as t:return list(csv.DictReader(t))
out='Tupalang_Sites22.gpkg'
if os.path.exists(out):raise FileExistsError('Choose a separate output folder or move the existing GeoPackage before running.')
ogr.UseExceptions();gdal.UseExceptions()
d=ogr.GetDriverByName('GPKG').CreateDataSource(out)
s=osr.SpatialReference();s.ImportFromEPSG(32642)
w=osr.SpatialReference();w.ImportFromEPSG(4326);w.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tf=osr.CoordinateTransformation(s,w)
def write(name,cols,data):
 keys=cols.split()
 t=d.CreateLayer(name,s,ogr.wkbPoint,options=['SPATIAL_INDEX=YES'])
 for k in keys:t.CreateField(ogr.FieldDefn(k,ogr.OFTString if k in ('site','id','pair_id','role') else ogr.OFTReal if k in ('min_pct','min_ha','lon','lat','elev','slope_deg','dist_m') else ogr.OFTInteger))
 t.StartTransaction()
 for r in data:
  x,y=int(r['E_m']),int(r['N_m'])
  pt=ogr.Geometry(ogr.wkbPoint);pt.AddPoint_2D(x,y)
  f=ogr.Feature(t.GetLayerDefn());f.SetGeometry(pt)
  for k in keys:
   if r[k]!='':f.SetField(k,str(r[k]))
  t.CreateFeature(f);f=None
 t.CommitTransaction()
def assemble():
 cells=read('ESM_3.csv')
 write('grid_39724','grid_id site E_m N_m min_ha min_pct baseline min_original min_GloRESatE min_published_IMERG min_ERA5_Land min_CMORPH minimum all588 minimum_half',cells)
 data={x['id']:x for x in read('pairs45_source.csv')}
 pa=read('sites45.csv')
 comp=[]
 for x in pa:
  h=x['id'];c='C'+h[1:];a=data[h];b=data[c]
  assert x['E_m']==a['E'] and x['N_m']==a['N'] and a['LC24']==b['LC24'] and a['pair']==b['pair']
  gridrow,gridcol=divmod(int(x['grid_id']),251)
  assert int(a['row'])==gridrow and int(a['col'])==gridcol
  for v in [a,b]:
   lon,lat,_=tf.TransformPoint(int(v['E']),int(v['N']))
   assert abs(lon-float(v['lon']))<1e-6 and abs(lat-float(v['lat']))<1e-6
  dist=round(math.hypot(int(a['E'])-int(b['E']),int(a['N'])-int(b['N'])),2)
  focus=int(x['minimum'])>=530
  x.update(pair_id=c,lon=a['lon'],lat=a['lat'],elev=a['elev'],LC24=a['LC24'],slope_deg=a['slope_deg'],dist_m=dist,role=('candidate' if x['half'] else 'area_review') if focus else 'original_other',original42=int(int(x['baseline'])==588))
  comp.append(dict(id=c,pair_id=h,E_m=b['E'],N_m=b['N'],lon=b['lon'],lat=b['lat'],elev=b['elev'],LC24=b['LC24'],slope_deg=b['slope_deg'],dist_m=dist,role=x['role']))
 shared='id pair_id role E_m N_m lon lat elev LC24 slope_deg dist_m'
 cols=shared+' grid_id original42 min_ha min_pct baseline original GloRESatE IMERG_published ERA5Land CMORPH minimum all588 half'
 write('priority_45',cols,pa);write('comparison_45',shared,comp)
 write('minimum90_5',cols,[x for x in pa if int(x['minimum'])>=530])
 write('half90_4',cols,[x for x in pa if x['half'] and int(x['half'])>=530])
 write('comparison_4',shared,[x for x in comp if x['role']=='candidate'])
assemble();d=None
d=ogr.Open(out)
for j,expect in enumerate([39724,45,45,5,4,4]):
 t=d.GetLayer(j);print(t.GetName(),t.GetFeatureCount(),t.GetSpatialRef().GetAuthorityCode(None))
 assert t.GetFeatureCount()==expect and t.GetSpatialRef().GetAuthorityCode(None)=='32642'
 assert all(f.GetGeometryRef().IsValid() for f in t)
assert sorted(f['id'] for f in d.GetLayerByName('half90_4'))==['H148','H151','H162','H417']
assert next(f for f in d.GetLayerByName('minimum90_5') if f['id']=='H482')['half'] is None
d=None
