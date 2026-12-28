"""Recover a log-only intermediate via an observational checkpoint. No warm source data other than the archived 8204 board."""
from pathlib import Path
import sys,os,json,subprocess,datetime,concurrent.futures,shutil,gzip,traceback
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'code/direct_8204'))
import board as geometry_module
sys.path.insert(0,str(here.parent/'scripts'))
from reprice import *
config=j(here/'protocol.json')
def main(folder,zig):
 folder=folder.resolve();folder.mkdir()
 tool=folder/'router.exe';wd=folder/'work'
 def execute(dst,argv,log,stdin=None):
  with (dst/log).open('wb') as fd:
   t=datetime.datetime.now(datetime.timezone.utc).isoformat()
   job=subprocess.run(argv,cwd=folder,stdin=stdin.open('rb') if stdin else None,stdout=fd,stderr=subprocess.STDOUT)
  v=dict(cmd=[str(v) for v in argv],cwd=str(folder),start=t,finish=datetime.datetime.now(datetime.timezone.utc).isoformat(),rc=job.returncode,stdin=str(stdin) if stdin else None)
  dump(dst/(log+'.json'),v);assert job.returncode==0
 dump(folder/'context.json',dict(cmd=sys.argv,cwd=str(P.cwd()),input=ref(here.parent/'Warm/original.json.gz'),protocol_sha=sha(here/'protocol.json')))
 assert all(sha(here/'code'/p)==h for p,h in config['code'].items())
 execute(folder,[zig,'c++','-std=c++17','-O3','-DNDEBUG',here/'code/direct_8204/router.cpp','-o',tool],'compile.log')
 input=folder/'source.json';input.write_bytes(gzip.open(here.parent/'Warm/original.json.gz').read())
 assert sha(input)==config['sha256']
 geometry_module.prepare(input,wd,92)
 dump(folder/'inputs.json',{p.name:sha(p) for p in wd.glob('*')})
 def run(k):
  cfg=config['presets'][k].copy()
  if k!='A':cfg['sweeps']=0
  e=folder/k;e.mkdir()
  args=[str(cfg[key]) for key in ('seed','step','sweeps','attempts','fee_z','fee_length','temperature','stop')]
  rows=[]
  try:
   execute(e,[tool,k,*args],'routing.log',wd/'board.in')
   arch=D8/'study'/k;hist=r(arch/'routing.log').splitlines();raw=r(e/'routing.log').splitlines()
   for name in (['first','terminal'] if k=='A' else ['first']):
    d=e/name;d.mkdir()
    shutil.copyfile(e/('first_moves.txt' if name=='first' else 'moves.txt'),d/'moves.txt')
    geometry_module.render(input,d,False)
    geo=d/'routes_spatial.json'
    # Keep the archived renderer's validation report distinct from the port-CSV recheck.
    audit=d/'independent';audit.mkdir()
    copy=audit/'routes_spatial.json';shutil.copyfile(geo,copy)
    execute(audit,[sys.executable,'-B',here.parent/'Warm/warmcheck.py',copy,'20'],'extra.log')
    val=j(audit/'validation.json')
    m,st,events=board_metrics(geom(geo),ports)
    assert val['passed'] and val['lifts']==m['transitions'] and not events and abs(m['length_mm']-val['length_mm'])<1e-4
    n=1+next(t for t,v in enumerate(raw) if v.startswith('-1 ')) if name=='first' else len(raw)
    rows.append(dict(run=k,checkpoint=name,seed=cfg['seed'],step=cfg['step'],routed=val['routed'],crossings=len(events),lifts=val['lifts'],max_step=val['max_height_change_um'],valid=val['passed'],length_mm=val['length_mm'],log_equal=raw[:n]==hist[:n] and (name=='first' or len(hist)==n),prefix_n=n,terminal_moves_equal=sha(d/'moves.txt')==sha(arch/'planar/moves.txt') if name=='terminal' else None,terminal_geometry_equal=sha(geo)==sha(arch/'planar/routes_spatial.json') if name=='terminal' else None,sha256=sha(geo),geometry='NEW/Rebuild/runs/'+geo.relative_to(folder).as_posix()))
    print(k,name,rows[-1]['lifts'],rows[-1]['log_equal'],flush=True)
  except Exception:
   (e/'failure.log').write_text(traceback.format_exc(),encoding='utf8');print(traceback.format_exc()[-340:],flush=True)
  return rows
 with concurrent.futures.ThreadPoolExecutor(2) as ex:rows=sum(list(ex.map(run,['A','B','C'])),[])
 table(folder/'replay.csv',rows)
 dump(folder/'disposition.json',dict(records=len(rows),errors=[p.relative_to(folder).as_posix() for p in folder.rglob('failure.log')]))
if __name__=='__main__':main(P(sys.argv[1]),sys.argv[2])
