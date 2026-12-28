"""Additional deterministic ID-split control in an isolated copy of the original 20H backend."""
from pathlib import Path
import sys,hashlib,shutil,json,subprocess,csv,time,zipfile,os,datetime
here=Path(__file__).resolve().parent
root=here.parents[4]
if __name__=='__main__' and len(sys.argv)==2:
    inp=root/'OpticalWaveguideRouter2D'
    sand=Path(sys.argv[1]).resolve()
    assert not sand.exists()
    sand.mkdir(parents=True)
    e=Path('experiments/COLD_START_20_HEIGHT_1024')
    base=Path('outputs/manual_c4_new_connectivity')
    with zipfile.ZipFile(here/'frozen_backend.zip','w',zipfile.ZIP_DEFLATED) as z:
        for rel in ['four_side_1024', e/'03_fanout_and_xy/run_initial_20h',e/'01_height_config',e/'07_g123/run_xyz_joint_1024_20h/baseline_authoritative',base/'NEW_MANUAL_CSV_1024_FULL_CAMPAIGN/inputs/connectivity_1024.csv',base/'NEW_MANUAL_CSV_1024_FULL_CAMPAIGN/phase2_2d_selected/routes_1024.json']:
            p=inp/rel
            for x in ([p] if p.is_file() else p.rglob('*')):
                if not x.is_file() or '__pycache__' in x.parts or x.suffix.lower() not in {'.py','.json','.csv','.txt','.yaml'}:continue
                if 'four_side_1024' in x.parts and x.suffix.lower()!='.py':continue
                z.write(x,x.relative_to(inp))
    with zipfile.ZipFile(here/'frozen_backend.zip') as z:z.extractall(sand)
    cmd=[sys.executable,'-B','-u',str(Path(__file__).resolve()),'--inside',str(sand)]
    meta=dict(start=datetime.datetime.now(datetime.timezone.utc).isoformat(),wrapper=sys.argv,cmd=cmd,inputs_hash=hashlib.sha256((here/'frozen_backend.zip').read_bytes()).hexdigest(),random_seed=None,grouping='deterministic route_id',controls='20H fixed family allocation and 368 frozen return routes, original D56 and R15, two standard repair budgets (600,1200), no annealing',purpose='Sensitivity of the deterministic family split to ordering, same allocation as archived four annealing seeds')
    (sand/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    t=time.perf_counter()
    with (sand/'driver.log').open('wb') as f:rc=subprocess.call(cmd,cwd=sand,stdout=f,stderr=subprocess.STDOUT)
    (sand/'status.json').write_text(json.dumps(dict(rc=rc,elapsed=time.perf_counter()-t),indent=2))
    print((sand/'driver.log').read_text(encoding='utf8',errors='replace')[-740:]);sys.exit(rc)
elif __name__=='__main__':
    wd=Path(sys.argv[2]).resolve()
    assert sys.argv[1]=='--inside' and Path.cwd()==wd
    sys.path.insert(0,str(wd))
    from four_side_1024.fanout1024.coldstart20 import run_nonc4 as n
    n.B.assert_20_height_profile('matched')
    modules=n._nonc4()
    path=modules['paths'].experiment_dir('E1_family_pure')
    assert path.is_relative_to(wd)
    d=n.experiment_family_pure(order='route_id')
    print(d)
    if int(d['routes'])==1024:
        s=n._validate_dir(modules,path,print)
        print('geometric validator',s.get('validation_pass'),s.get('violation_count'))

