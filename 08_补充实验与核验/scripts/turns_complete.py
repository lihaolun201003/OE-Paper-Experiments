"""Recover the two missing single-mechanism geometries from each existing selection. No search or objective change."""
from oe_data import *
import importlib.util
sys.path.insert(0,str((D8/'turns').resolve()))
spec=importlib.util.spec_from_file_location('frozen_turn_export',D8/'turns/run.py')
export=importlib.util.module_from_spec(spec);spec.loader.exec_module(export)
from reprice import board_metrics,ports
folder=a/'Turns'
def run():
 folder.mkdir(exist_ok=True)
 groups=[];counts=[]
 dump(folder/'protocol.json',dict(input='Original 4 fixed window catalogs and published picks, no optimization or redrawing by hand.',aim='Verify that both single-mechanism arms also meet the geometric contract. Failure of reconstruction is recorded and cannot be an accepted arm.',control='ordinary changes, including long slopes on straight projections',supplement='biarc and through only; control + unrestricted and target replayed from stored geometries',solver_seed='None in this reconstruction. Original generation seeds retained.'))
 for name in ['A','B','C','B80']:
  root0=D8/'study'/name
  d=root0/'result';cat=j(d/'catalogue.json');chosen=j(d/'selection.json');initial=root0/'planar/routes_spatial.json';stat=j(d/'ablation.json')
  assert cat['source_sha256']==sha(initial) and chosen['catalogue_sha256']==sha(d/'catalogue.json')
  for arm in ['control','biarc','through','open','target']:
   missing=arm in ['biarc','through']
   dst=folder/name/arm if missing else (root0/'target' if arm=='target' else (d/'control' if arm=='control' else d))
   choices=chosen['groups'][arm]['picked'] if arm!='target' else j(root0/'budget.json')['solution']['selected']
   fam=Counter(cat['options'][i]['family'] for i in choices)
   if arm in ('control','through'):assert not fam['biarc']
   if arm in ('control','biarc'):assert not fam['turn_bridge']
   if missing:
    dump(dst/'spec.json',dict(arm=arm,source=ref(initial),source_sha256=sha(initial),catalog=ref(d/'catalogue.json'),selection=ref(d/'selection.json'),selection_sha256=sha(d/'selection.json'),selected=choices))
    try:
     export.validate(j(initial),dst,cat['options'],choices,sha(initial),False)
    except Exception:
     (dst/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
   path=dst/'routes_ramp.json';vr=j(dst/'validation.json')
   g,_,events=board_metrics(geom(path),ports)
   assert vr['board_sha256']==sha(path) and not events and g['routed']==1024 and g['transitions']==vr['lifts']
   if arm!='target':assert vr['lifts']==stat['arms'][arm]['lifts']
   rec=dict(run=name,arm=arm,rebuilt=missing,seed=j(root0/'settings.json')['seed'],initial=stat['initial_lifts'],windows=stat['windows'],candidates=stat['candidates'],selected=len(choices),biarc=fam['biarc'],through=fam['turn_bridge'],lifts=g['transitions'],vs_control=g['transitions']-stat['arms']['control']['lifts'],length_mm=g['length_mm'],dz_mm=g['vertical_travel_mm'],checked_channels=g['routed'],events=len(events),validation=ref(dst/'validation.json'),geometry=ref(path),sha256=sha(path))
   groups.append(rec);table('turns_20_arms.csv',groups)
   print(name,arm,g['transitions'],fam['biarc'],fam['turn_bridge'],flush=True)
if __name__=='__main__':run_log('turns_complete');run()
