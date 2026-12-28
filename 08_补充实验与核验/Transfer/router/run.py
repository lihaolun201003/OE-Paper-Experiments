"""Run from an empty output directory. The entire input is connectivity_1024.csv and the published settings."""
import argparse,datetime,os,sys,shutil,subprocess,json,time,platform,traceback
from pathlib import Path
from raw import *
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def system(out,cmd,cwd,log,stdin=None):
    with (out/'commands.jsonl').open('a',encoding='utf8') as f:
        t=time.perf_counter()
        meta=dict(start=now(),cwd=str(cwd),argv=list(map(str,cmd)),stdin=str(stdin) if stdin else None,log=str(log))
        with log.open('wb') as o:
            r=subprocess.run(cmd,cwd=cwd,stdout=o,stderr=subprocess.STDOUT,stdin=stdin.open('rb') if stdin else None)
        meta.update(elapsed_s=time.perf_counter()-t,returncode=r.returncode)
        print(json.dumps(meta,ensure_ascii=False),file=f)
        return meta
def prep(out,zig,kind):
    import numpy,shapely
    if out.exists() and any(out.iterdir()):raise ValueError('provide a NEW output location')
    out.mkdir(parents=True,exist_ok=True)
    exe=out/(kind+'.exe')
    meta=dict(cmd=sys.argv,cwd=os.getcwd(),start_utc=now(),python=sys.version,platform=platform.platform(),numpy=numpy.__version__,shapely=shapely.__version__,zig=str(zig),compiler_version=subprocess.check_output([zig,'version']).decode().strip(),sha_inputs={f.relative_to(HERE).as_posix():sha(f) for f in [CSV,*sorted((HERE/'code').rglob('*.cpp')),*sorted((HERE/'code').rglob('*.py')),*sorted(HERE.glob('*.py')),*sorted(HERE.glob('*.json'))]})
    write(out/'run.json',meta)
    compile=system(out,[zig,'c++','-std=c++17','-O3','-DNDEBUG',HERE/('code/direct_8204/'+kind+'.cpp'),'-o',exe],out,out/'compile.log')
    if compile['returncode']:raise RuntimeError((out/'compile.log').read_text()[:1000])
    t=time.perf_counter();prepare(out/'work')
    write(out/'generated.json',dict(exe_sha256=sha(exe),generate_s=time.perf_counter()-t,inputs={s:sha(out/'work'/s) for s in ['board.in','locks.in']}))
    return exe
def assess(out,entry,h,partial=False):
    render(entry,partial)
    path=entry/('partial.json' if partial else 'routes.json')
    m=system(out,[sys.executable,'-B',HERE/'check.py',path,str(h)],entry,entry/'check.log')
    if m['returncode']:raise RuntimeError((entry/'check.log').read_text(encoding='utf8')[-1800:])
    v=json.loads((entry/'validation.json').read_bytes())
    return dict(check_s=m['elapsed_s'],**{k:v[k] for k in ['passed','routed','missing','crossings','violations','unresolved','lifts','length_mm','total_abs_dz_mm','max_height_change_um','min_3d_radius_mm','flat_routes','max_lifts','geometry_sha256']})
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--zig',required=True)
    args=p.parse_args();out=args.out.resolve()
    exe=prep(out,args.zig,'router')
    rows=[]
    for h,s in cfg['runs']:
        tag=f'H{h}_s{s}';e=out/tag;e.mkdir()
        row=dict(run=tag,heights=h,seed=s)
        cmd=[exe,tag,str(s),*[str(cfg[k]) for k in ['step_mm','sweeps','attempts','feeZ','feeLength','temperature','threshold']],str((20-h)//2)]
        m=system(out,cmd,out,e/'routing.log',out/'work/board.in')
        row.update(search_s=m['elapsed_s'],returncode=m['returncode'])
        try:
            if m['returncode'] not in (0,2):raise RuntimeError(m)
            row.update(assess(out,e,h,m['returncode']==2))
        except Exception:
            (e/'failure.log').write_text(traceback.format_exc(),encoding='utf8');row['passed']=False
        rows.append(row);table(out/'runs.csv',rows);print(row,flush=True)
    pack(out/'work')
    write(out/'disposition.json',dict(end=now(),failed=[x['run'] for x in rows if not x['passed']]))
if __name__=='__main__':main()

