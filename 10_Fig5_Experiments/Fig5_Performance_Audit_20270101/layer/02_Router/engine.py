"""Compile and launch the native solver and verify all exported checkpoints."""
from wg import *
from collections import Counter
import subprocess,netlist,layers,catalogue,verify,platform,math
import psutil

ROUTER=BASE/'02_Router';BUILD=ROUTER/'build'
EXE=BUILD/('kernel.exe' if os.name=='nt' else 'kernel')
def build(zig=None,force=False):
    builddir=ensure(BUILD)
    sources={rel(ROUTER/f):sha(ROUTER/f)for f in ('primitives.hpp','kernel.cpp','advanced.hpp')}
    if not force and EXE.is_file()and (BUILD/'build.json').exists():
        status=read(BUILD/'build.json')
        if status.get('inputs')==sources and status.get('exe')==sha(EXE):return EXE
    local=BASE.parent/'tmp/oe_audit_1228/cc/ziglang/zig.exe'
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(BUILD/'global'),ZIG_LOCAL_CACHE_DIR=str(BUILD/'local'),TEMP=str(BUILD),TMP=str(BUILD))
    zig=zig or os.environ.get('ZIG_EXE') or shutil.which('zig') or (str(local) if local.exists() else None)
    if not zig:
        try:
            import ziglang
            zig=str(Path(ziglang.__file__).parent/('zig.exe'if os.name=='nt'else'zig'))
        except ImportError:pass
    compiler=[str(zig),'c++'] if zig else [os.environ.get('CXX','g++')]
    cmd=compiler+['-O3','-DNDEBUG','-std=c++17','-Wall','-Wextra',str(ROUTER/'kernel.cpp'),'-o',str(EXE)]
    version=subprocess.check_output(compiler+['--version'],env=env).decode().splitlines()[0]
    with (BUILD/'compile.log').open('wb') as f:
        subprocess.run(cmd,cwd=BASE,env=env,check=True,stdout=f,stderr=subprocess.STDOUT)
    write(BUILD/'build.json',dict(utc=timestamp(),command=cmd,compiler=version,inputs=sources,exe=sha(EXE)))
    return EXE

def run_kernel(dest,cache,labels,seed,cfg,mode,dp=0,move_xy=True,joint=True,allow=False,start=None,first=0,checkpoint=0):
    dest=ensure(dest)
    catalog=read(cache/'catalog.json')
    require(catalog['features']==catalogue.features(cfg) and catalog['sha256']==sha(cache/'catalog.bin'),'mismatched candidate bank')
    mask=sum((1<<i)for i,k in enumerate(['conventional','short_s','inclined','through','extra_planar']) if cfg[k])
    flags=['vertical','short_s','through','inclined','variable_radius','calibrated','conventional','diagonal','compact','opposite_tangent','extra_planar']
    if mode=='pool':
        import model
        atomic(dest/'vertical.in',''.join(str(model.db()[0]['V'+str(step)]['fund_db'])+'\n' for step in range(50,451,50)).encode())
    args=list(map(str,[EXE,cache/'catalog.bin',labels,dest,mode,seed,cfg.get('step_mm',.286),cfg.get('attempts',35),dp,int(move_xy),int(joint),int(allow),int(cfg['vertical']),mask,cfg.get('label_fee',.12),cfg.get('cross_fee',.04),checkpoint,start if start is not None else '-',first]))
    rec=dict(cwd=str(BASE),command=args,seed=seed,mode=mode,start=timestamp(),labels_sha256=sha(labels),input_sha256=sha(NET),binary_sha256=sha(EXE),catalog=catalog,flags={f:cfg[f] for f in flags},move_xy=move_xy,joint=joint,allow_crossings=allow,dp_budget=dp,start_sha256=sha(start)if start else None,free_mb=psutil.virtual_memory().available//2**20)
    write(dest/'task.json',rec)
    stamp=time.perf_counter()
    with (dest/'routing.log').open('wb')as log:
        command=subprocess.Popen(args,cwd=BASE,stdout=log,stderr=subprocess.STDOUT)
        try:rc=command.wait(timeout=cfg.get('timeout_s',3600))
        except subprocess.TimeoutExpired:
            command.kill();command.wait();rc=-99
    rec.update(finish=timestamp(),elapsed_s=time.perf_counter()-stamp,returncode=rc)
    write(dest/'task.json',rec)
    require(rc in (0,2),(mode,rc,(dest/'routing.log').read_text('utf8',errors='replace')[-900:]))
    return rec

def labels_for(dest,cfg,seed,method):
    rr=netlist.load();fixed=netlist.locks(rr);dest=ensure(dest)
    z,d=layers.assign(rr,fixed,method,seed,dest,cfg.get('sa_steps',60000),cfg.get('sa_initial',6.),cfg.get('sa_final',.03))
    atomic(dest/'labels.in',''.join('%d %d\n'%(i+1,int(j))for i,j in enumerate(z)).encode())
    return dest/'labels.in',d

def export_plan(reader,moves,out,cfg,allow=False,check=True):
    out=ensure(out)
    obj=catalogue.schedules(moves)
    b=reader.routes(obj)
    board(out/'routes.json',b)
    v=verify.check_file(out/'routes.json',out,allow,cfg)if check else {}
    return v

def retention(dest,labels):
    z=dict(tuple(map(int,t.split()))for t in labels.read_text().splitlines())
    info=[];n=0;total=0;matched=0;hits=0
    for r in read(dest/'routes.json')['routes']:
        i=r['route_id'];t=z[i];d=Counter()
        for p in r['parts']:
            if p['kind']=='flat':
                h=round((p['z_mm']+.325)*20);d[h]+=math.fsum(catalogue.length(v) for v in p['primitives'])
        body=max(d,key=d.get);pinned=False
        if not pinned:
            n+=1;matched+=d[t];total+=sum(d.values());hits+=body==t
        info.append(dict(route_id=i,locked=int(pinned),assigned=t,longest_flat_level=body,target_flat_mm=d[t],total_flat_mm=sum(d.values()),body_match=int(t==body)))
    table(dest/'label_retention.csv',info)
    return dict(movable_measured=n,body_matches=hits,movable_body_match_fraction=hits/n if n else None,movable_flat_length_match=matched/total if total else None)
def reconcile(dest,v):
    log=rows(dest/'progress.csv')[-1]
    if not v['passed']:return
    require(v['routed']==int(log['routed']) and v['transitions']==int(log['transitions']) and abs(v['length_m']*1000-float(log['length_mm']))<1e-5 and v['crossings']==int(log['crossings']),('native disagreement',log,v['crossings'],v['length_m'],v['transitions']))
    count=rows(dest/'counts.csv')[0]
    require(v['inclined']==int(count['retained2'])and v['through']==int(count['retained3']),'device mismatch')
    require(int(count['retained1'])==sum(int(x['short_s'])>0 for x in rows(dest/'channels.csv')),'short S usage')
    require(int(count['multi_attempted'])==int(count['multi_committed'])+int(count['rolled_back']),'missing transactions')
    return count
