"""ROU-04. Preserve existing exploratory runs and archive four scheduled extensions. Readback uses a distinct event/length extractor."""
from reprice import *
import shutil,zipfile,statistics
base=a/'Levels';prior=a/'P0/cold'
def archive():
 raw=w/'layer_followup'
 assert (raw/'disposition.json').is_file()
 shutil.copytree(raw,base/'runs',ignore=shutil.ignore_patterns('*.exe','*.pdb','*.lib','*.obj'))
 assert j(base/'runs/generated.json')['inputs']==j(prior/'generated.json')['inputs']
 for k,v in j(base/'runs/run.json')['sha_inputs'].items():
  assert sha(base/k)==v
  if k!='protocol.json':assert sha(a/'P0'/k)==v
def compute():
 rows=[];fund=[]
 for d in (prior,base/'runs'):
  for row in c(d/'runs.csv'):
   sub=d/row['run'];p=sub/('routes.json'if (sub/'routes.json').exists()else 'partial.json')
   v=j(sub/'validation.json')
   assert v['source_sha256']==j(base/'protocol.json')['sha256']and v['geometry_sha256']==sha(p)==row['geometry_sha256']
   h=int(row['heights']);seed=int(row['seed'])
   r0=geom(p)
   met,detail,evt=board_metrics(r0,ports)
   assert len(r0)==v['routed']==met['routed'] and met['transitions']==v['lifts'] and abs(met['length_mm']-v['length_mm'])<1e-5
   assert len(evt)==v['crossings']and v['max_height_change_um']<=450+1e-6 and v['min_3d_radius_mm']>=15-1e-7
   assert set(v['used_levels_um'])<=set(range(-325+(20-h)*25,626-(20-h)*25,50))
   if v['passed']:
    check,charges=charging(r0,detail,evt,'fund')
    fund.extend(dict(run=row['run'],**t)for t in check)
    priced=sum(t['total_db']is not None for t in check)
   else:priced=None
   coded='primary'if h==20 else 'exploratory'if seed==8854 else 'matched_followup'
   rows.append(dict(run=row['run'],stage=coded,seed=seed,levels=h,available_first_um=-325+(20-h)*25,available_last_um=625-(20-h)*25,used=len(v['used_levels_um']),routed=v['routed'],missing=v['missing'],passed=v['passed'],events=len(evt),lifts=v['lifts'],length_mm=v['length_mm'],travel_mm=v['total_abs_dz_mm'],max_step_um=v['max_height_change_um'],flat=v['flat_routes'],max_lifts=v['max_lifts'],priced=priced,sha256=sha(p),geometry=ref(p),validation=ref(sub/'validation.json')))
 R={(x['levels'],x['seed']):x for x in rows}
 assert len(rows)==9 and set(R)=={(h,i)for h in (20,18,16)for i in (8854,1144,261)}
 for v in rows:
  d=R[20,v['seed']]
  for k in ['lifts','length_mm','travel_mm']:v['delta_'+k]=v[k]-d[k] if v['passed']and d['passed']else None
 table('levels_9.csv',rows);table('levels_pricing.csv.gz',fund)
 for h in [20,18,16]:
  group=[R[h,s]for s in [8854,1144,261]]
  print('levels',h,[u['lifts']for u in group],[u['priced']for u in group],[(k,statistics.fmean(x[k] for x in group if x['passed']))for k in ['lifts','length_mm','travel_mm']])
def compare():
 src=w/'layers_copy'
 report=j(src/'receipt.json')
 assert report['generation']==j(base/'runs/generated.json')['inputs']
 assert report['driver']==sha(P(__file__).with_name('repeat_levels.py'))
 for file,h in report['inputs'].items():assert sha(base/file)==h
 mirror=base/'repeat';mirror.mkdir()
 for file in ['repeat.log','receipt.json']:shutil.copyfile(src/file,mirror/file)
 with zipfile.ZipFile(mirror/'raw.zip','x',zipfile.ZIP_DEFLATED)as z:
  for v in report['outputs']:
   rel=v['file']
   assert sha(base/'runs'/rel)==sha(src/'data'/rel)==v['sha256']
   z.write(src/'data'/rel,rel)
  for rel in ['runs.csv','run.json','generated.json','commands.jsonl','disposition.json','compile.log']:z.write(src/'data'/rel,rel)
 assert len(report['outputs'])==16
 print('16/16 independently recompiled outputs matched.')
if __name__=='__main__':
 run_log('levels_'+sys.argv[1])
 if sys.argv[1]=='archive':archive();compute()
 elif sys.argv[1]=='compare':compare()
 elif sys.argv[1]=='check':compute()
 else:raise ValueError('archive, compare or check')
