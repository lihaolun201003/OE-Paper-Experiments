"""Finish missing MILP objectives on the saved problem, retaining every failed solve.

Use only where HiGHS rejected an equality known to be feasible from a previous
accepted integer layout, or stopped before furnishing the subsequent objectives.
Completed selections and the entire library are never recomputed or modified.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from design import *
import argparse,select_routes as sr,fresh,numpy as np,traceback

def complete(src,dest):
    require((src/'failure.json').is_file() and (src/'library.json').is_file(),'missing failed source')
    data=read(src/'library.json');status=read(src/'failure.json')
    require((src/'D4/validation.json').is_file() and data['count_proved_by_milp'],'need completed D4')
    require(read(src/'D4/validation.json')['passed'],'missing feasible budget')
    require(not dest.exists()or not list(dest.iterdir()),'new destination required')
    ensure(dest);t0=time.perf_counter()
    spec=read(src/'spec.json')
    cfg=spec.get('flags',read(PROTOCOL)['kernel'])
    plan=dict(utc=timestamp(),source=rel(src),failed_message=status['error'],source_library_hash=sha(src/'library.json'),source_error_hash=sha(src/'failure.json'),options=data['options'],edges=data['edges'],geometries=data['geometries'],transitions=data['fixed_transitions'],method='retain accepted upstream objectives; same matrix, budget, costs, order, solver, limits and tolerances; disable MILP presolve only for unfinished objectives',script=sha(Path(__file__).resolve()))
    write(dest/'continuation.json',plan)
    try:
        cols,edges=fresh.reload(src)
        solver=sr.Selector(dest,cols,edges,data['domain'],data['timeout_s'],cfg)
        for f in ('options','edges','geometries','netlist'):require(solver.manifest[f]==data[f],('domain changed',f))
        solver.T0=data['fixed_transitions']
        solver.manifest.update(fixed_transitions=solver.T0,count_proved_by_milp=data['count_proved_by_milp'])
        write(dest/'library.json',solver.manifest)
        out={};copied=[]
        for a in DII:
            d=src/a
            if not (d/'validation.json').exists()or not(d/'solver.json').exists():continue
            v=read(d/'validation.json');obj=read(d/'solver.json')
            if not v['passed'] or obj.get('geometry_sha256')!=v['geometry_sha256']:continue
            require(obj['options_sha256']==data['options'] and obj['edges_sha256']==data['edges'] and v['transitions']==solver.T0,'inconsistent retained selection')
            shutil.copytree(d,dest/a);out[a]=v;copied.append(a)
        plan.update(preserved=copied,missing=[z for z in DII if z not in out]);write(dest/'continuation.json',plan)
        require('D4'in out and plan['missing'],'nothing to continue')
        print(rel(src),'retained',copied,'remaining',plan['missing'],flush=True)
        orig=sr.milp
        def no_presolve(*args,**kw):
            kw['options']['presolve']=False
            return orig(*args,**kw)
        sr.milp=no_presolve
        try:
            for a,n,values,unit in [('D5','length',solver.L,'1e-9 mm'),('D6','mean',solver.C,'1e-9 dB')]:
                if a in out:continue
                t=time.perf_counter()
                sel,q=solver.optimize(a,n,np.rint(values*1e9),budget=solver.T0)
                out[a]=solver.publish(a,sel,[q],time.perf_counter()-t,unit=unit)
            if 'D7' not in out:
                t=time.perf_counter();S=solver
                ii=np.array([int(q['column'])for q in rows(dest/'D6/chosen.csv')])
                mins=np.full(1024,np.inf);np.minimum.at(mins,S.index,S.C)
                floor,ceiling=float(max(mins)),float(max(S.C[ii]))
                grid=np.unique(S.C[(S.C>=floor)&(S.C<=ceiling)])
                lo,hi=0,len(grid)-1;solves=[]
                while lo<hi:
                    k=lo if not solves else (lo+hi)//2
                    col,rec=S.optimize('D7','cap%02d'%(1+len(solves)),np.zeros(S.n),cap=float(grid[k]),budget=S.T0)
                    solves.append(rec)
                    if col is not None:hi=k
                    else:lo=k+1
                peak=float(grid[lo])
                col,rec=S.optimize('D7','conditional_mean',np.rint(S.C*1e9),cap=peak,budget=S.T0)
                solves.append(rec)
                out['D7']=S.publish('D7',col,solves,time.perf_counter()-t,peak_floor_db=floor,peak_cap_db=peak,unit='exact catalog peak, conditional 1e-9 dB')
                require(abs(out['D7']['max_loss_db']-peak)<1e-9,'peak result mismatch')
            write(dest/'summary.json',out)
            if 'D5t' not in out:out['D5t']=solver.length_tie()
        finally:sr.milp=orig
        write(dest/'summary.json',out)
        write(dest/'done.json',dict(end=timestamp(),preserved=copied,completed=plan['missing'],elapsed_s=time.perf_counter()-t0,source=rel(src),transitions=solver.T0))
    except Exception as e:
        write(dest/'failure.json',dict(utc=timestamp(),error=repr(e),trace=traceback.format_exc()));raise
def directories(root):
    if (root/'lock.json').exists():
        for k in read(root/'lock.json')['order']:yield root/k/'fresh'
    else:
        for k,t in read(root/'tasks.json').items():
            if t['kind']in ('select','frozen'):yield root/k
def pending(root):
    active=(root/'active.json').exists()
    for d in directories(root):
        if not (d/'failure.json').exists() or not (d/'D4/validation.json').exists():continue
        if active:
            id0=d.relative_to(root).as_posix()
            failures=[json.loads(line) for line in (root/'queue.jsonl').read_text(encoding='utf8').splitlines()]
            if sum(x.get('task')==id0 and x.get('event')=='finish'and x.get('attempt',0)>1 for x in failures)<1:continue
        yield d
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',nargs='+',default=['extended'])
    p.add_argument('--out',type=Path,default=RESULTS/'continued')
    args=p.parse_args();failed=[]
    for name in args.campaign:
        root=location(name)
        for d in pending(root):
            dest=args.out/d.relative_to(RESULTS)
            if (dest/'done.json').is_file():continue
            if (dest/'failure.json').is_file():failed.append(rel(dest));continue
            try:complete(d,dest)
            except Exception:
                failed.append(rel(dest));print(traceback.format_exc(),flush=True)
    if failed:print('uncompleted',failed);raise SystemExit(2)

