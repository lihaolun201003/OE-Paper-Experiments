"""Secondary end-to-end interventions. Shares frozen code and the precomputed seed inputs.
The primary experiment lives under its own immutable campaign root.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from design import *
import campaign,worker,engine,enrich,catalogue,traceback,psutil,subprocess,concurrent.futures as cf
import argparse
ALL=['B0','B1','B2','C0','C1','C2']
def layout(root,seed,arm):
    lk=read(root/'lock.json')
    parent=RESULTS/lk['parent']
    q=read(parent/'protocol.json')
    base=parent/str(seed)
    directory=root/str(seed)/arm
    index=int(arm[-1]);top=arm.startswith('B')
    bank='c3' if top else 'c'+arm[-1]
    flags=cfg_for(q,bank)
    method=METHODS[index]if top else 'sa'
    labels=parent/'shared/symmetric/labels.in'if method=='symmetric'else base/method/'labels.in'
    paths={k:directory/k for k in ('Z','D3','R1','R2','R3','bank2','bank3','P2','P3','fresh')}
    paths['bank1']=parent/'shared'/bank
    if not top:
        ref=C_REF[arm]
        paths['Z']=base/('Z_'+ref)
        paths['D3']=base/('X_'+ref if index<3 else 'D3')
    common=[paths['bank1'],labels.parent]
    if not top:common+=[paths['Z'],paths['D3']]
    return parent,q,directory,paths,flags,labels,common
def steps(arm):
    return (['Z','D3']if arm.startswith('B')else[])+['R1','bank2','R2','P2','bank3','R3','P3','fresh']
def freeze(root,parent,test):
    if (root/'lock.json').exists():return
    require(not list(root.iterdir()),'choose fresh output location')
    cfg=campaign.check_lock(parent)
    require(test==(read(parent/'locked.json')['type']=='integration_test'),'pilot and primary must be separate')
    arms=['B3','C1'] if test else ALL
    code={rel(f):sha(f)for f in [Path(__file__).resolve(),ROOT/'EXTENDED_PROTOCOL.md']}
    atomic(root/'EXTENDED_PROTOCOL.md',(ROOT/'EXTENDED_PROTOCOL.md').read_bytes())
    jobs={f'{s}/{a}':steps(a)for s in cfg['seeds'] for a in arms}
    write(root/'lock.json',dict(utc=timestamp(),parent=parent.name,source_lock=sha(parent/'locked.json'),seeds=cfg['seeds'],arms=arms,code=code,pilot=test,order=jobs,protocol_hash=key(cfg),primary_reference='fresh/D6',optional='D4 D5 D5t D7',retry_limit=1))
    print('LOCK',root.name,len(jobs),'branches',flush=True)
def check(root):
    lock=read(root/'lock.json')
    require(sha(RESULTS/lock['parent']/'locked.json')==lock['source_lock'],'primary lock changed')
    for f,h in lock['code'].items():require(sha(BASE/f)==h,('source changed',f))
    return lock
def do_task(root,seed,arm,stage):
    lock=check(root)
    parent,cfg,d,p,flags,labels,common=layout(root,seed,arm)
    dest=ensure(p[stage]);t=time.perf_counter()
    try:
        b=cfg['budgets'];u=cfg['stage_seed_offset'];idx=steps(arm).index(stage)
        prev=steps(arm)[idx-1] if idx else None
        info=dict(utc=timestamp(),pid=os.getpid(),seed=seed,arm=arm,flags=flags,parent_lock=lock['source_lock'],stage=stage,label=rel(labels),label_sha256=sha(labels),upstream={rel(q):sha(q/'done.json') for q in common},previous=sha(p[prev]/'done.json') if prev else None)
        write(dest/'spec.json',info)
        if stage in ('bank2','bank3'):
            i=int(stage[-1])-1
            stats=enrich.extend(dest,p['bank'+str(i)],p['R'+str(i)],seed+u['refine'][i],flags,b['enrich_per_route'])
            result=dict(added=stats['added'],generation_s=stats['generation_s'],bank=stats['sha256'])
        elif stage=='fresh':
            import fresh,select_routes as sr
            boards={('Z_C3'if k=='Z'and arm=='B3'else k):p[k]for k in ['Z','D3','R1','R2','R3']}
            pools=[('P'+i,p['P'+i],catalogue.Reader(p['bank'+i],flags))for i in ['2','3']]
            cols,edges,ev=fresh.make(dest,flags,boards,pools,relax=True)
            solver=sr.Selector(dest,cols,edges,'extended_'+arm,cfg['budgets']['milp_seconds_per_solve'],flags)
            prep=time.perf_counter()-t
            ans=solver.run()
            for key0 in DII:worker.check_board(ans[key0],False)
            if arm=='B3':
                primary=parent/str(seed)/'fresh'
                for key0 in DII:require(sha(dest/key0/'routes.json')==sha(primary/key0/'routes.json'),('pilot replay',key0))
                for item in ('options.csv.gz','geometries.json.gz','edges.csv.gz'):require(sha(dest/item)==sha(primary/item),'pilot domain')
            result=dict(n_options=len(cols),n_edges=len(edges),transitions=solver.T0,count_proved=solver.manifest['count_proved_by_milp'],preparation_s=prep,validation_s=sum(v['validation_s']for v in ans.values()))
        else:
            prev=None
            if stage=='Z':mode='zero';ns=seed;dp=0;bank='bank1';joint=False
            elif stage=='D3':mode='factorial';ns=seed+u['zero_dp'];dp=b['zero_dp'];bank='bank1';prev='Z';joint=True
            elif stage.startswith('R'):
                i=int(stage[-1])-1;bank='bank'+stage[-1];ns=seed+u['refine'][i];dp=b['refine_dp'][i]
                mode='refine';joint=True;prev='D3'if not i else 'R'+str(i)
            else:
                i=int(stage[-1])-2;bank='bank'+stage[-1];ns=seed+u['pool'][i];dp=b['pool_dp'][i]
                mode='pool';joint=False;prev='R'+stage[-1]
            reader=catalogue.Reader(p[bank],flags)
            if prev:source,init=worker.matching_start(p[prev],reader)
            first=cfg['freeze_conditions']['first_zero'] if not prev else 0
            rec=engine.run_kernel(dest,p[bank],labels,ns,flags,mode,dp,True,joint,False,p[prev]/'final.moves'if prev else None,first)
            audit=worker.audit_calls(dest,dict(dp=dp),rec)
            result=dict(kernel_s=rec['elapsed_s'],post_dp=audit['post_dp'],initial_dp=audit['initial_dp'],mode=mode)
            if prev:
                require(catalogue.schedules(dest/'initial.moves')==init,'restored different projection')
                result.update(start_sha256=source['geometry_sha256'])
            if mode=='pool':
                require(catalogue.schedules(dest/'final.moves')==init,'obstacles changed')
                result.update(feasible=sum(1 for _ in catalogue.proposals(dest/'trials.moves')))
            else:
                v=engine.export_plan(reader,dest/'final.moves',dest,flags,False)
                counts=engine.reconcile(dest,v)
                write(dest/'retention.json',engine.retention(dest,labels))
                worker.check_board(v,False)
                require(not v['crossings'],'crossings')
                result.update(geometry=v['geometry_sha256'],transitions=v['transitions'],validation_s=v['validation_s'])
                # Ledger accounting is a separate invariant, including repeated edits to a net.
                if prev:
                    moves=rows(dest/'transactions.csv')
                    change=sum(int(e['before_t'])-int(e['after_t'])for e in moves if e['committed']=='1')
                    require(source['transitions']-v['transitions']==change,'transition accounting')
                if arm=='B3':
                    target=parent/str(seed)/('Z_C3'if stage=='Z'else stage)
                    require(sha(dest/'routes.json')==sha(target/'routes.json'),('pilot replay drift',stage))
        artifacts={x.relative_to(dest).as_posix():sha(x)for x in sorted(dest.rglob('*'))if x.is_file()and x.name not in ('process.log','done.json')}
        write(dest/'done.json',dict(id=rel(dest),status='ok',elapsed_s=time.perf_counter()-t,end=timestamp(),result=result,outputs=artifacts))
        print('ok',seed,arm,stage,result,flush=True)
    except Exception as e:
        write(dest/'failure.json',dict(utc=timestamp(),error=repr(e),trace=traceback.format_exc()))
        raise
def launch(root,k):
    dest=ensure(root/k)
    with (dest/'process.log').open('wb')as log:
        cmd=[sys.executable,'-B','-u',str(Path(__file__).resolve()),'task','--name',root.name,'--key',k]
        child=subprocess.Popen(cmd,cwd=BASE,stdout=log,stderr=subprocess.STDOUT)
        try:code=child.wait(timeout=43200)
        except subprocess.TimeoutExpired:child.kill();child.wait();code=-98
    return code
def state(root):
    lock=check(root);active=[];problems=[];count=0;complete=[]
    for b,items in lock['order'].items():
        for j in items:
            p=root/b/j
            if (p/'done.json').exists():count+=1
            elif (p/'failure.json').exists():problems.append(b+'/'+j)
            elif (p/'spec.json').exists():active.append(b+'/'+j)
        if (root/b/'fresh/done.json').exists():complete.append(b)
    return dict(done=count,requested=sum(len(v)for v in lock['order'].values()),branches=len(complete),total=len(lock['order']),active=active,problems=problems)
def run_queue(root,limit):
    lk=check(root);parent=RESULTS/lk['parent']
    campaign.check_lock(parent)
    attempts=Counter();done=set();failed=set();running={}
    pairs=list(lk['order'])
    for b in pairs:
        for s in lk['order'][b]:
            p=root/b/s
            if (p/'done.json').exists():
                for name,h in read(p/'done.json')['outputs'].items():require(sha(p/name)==h,('changed',p,name))
                done.add(b+'/'+s)
    amount=sum(len(z)for z in lk['order'].values())
    def info(kind,**kw):appendlog(root/'queue.jsonl',dict(event=kind,**kw))
    info('start',workers=limit,skip=len(done))
    with cf.ThreadPoolExecutor(limit)as executor:
        while True:
            ready=[];waiting=[]
            for b in pairs:
                if b in failed:continue
                k=next((b+'/'+s for s in lk['order'][b] if b+'/'+s not in done),None)
                if not k or k in running.values():continue
                i,a=b.split('/');common=layout(root,int(i),a)[-1]
                if not all((d/'done.json').exists() and read(d/'done.json')['status']=='ok' for d in common):
                    waiting.append(b);continue
                ready.append(k)
            primary=read(parent/'progress.json')if (parent/'active.json').exists()and (parent/'progress.json').exists()else{}
            free=psutil.virtual_memory().available/2**20
            other=primary.get('active',[])
            maximum=max(1,limit-len(other))
            slots=2-sum(k.split('/')[-1]in ('library','fresh','geometric','frozen')for k in [*other,*running.values()])
            for k in ready:
                if len(running)>=maximum:break
                heavy=k.endswith('/fresh')
                if heavy and slots<=0:continue
                mb=885 if heavy else 470
                if free-mb<1750 and (running or other):continue
                if free<mb:break
                require(shutil.disk_usage(root).free>8*2**30,'less than 8 GiB available')
                campaign.archive_interrupted(root,k)
                info('start_task',task=k,available_mb=free,primary=len(other))
                running[executor.submit(launch,root,k)]=k;free-=mb
                if heavy:slots-=1
            write(root/'progress.json',dict(utc=timestamp(),scope=amount,done=len(done),active=list(running.values()),failed=sorted(failed),waiting=waiting,primary=other))
            if not running:
                if not ready and not waiting:break
                if other:time.sleep(15);continue
                if waiting and not ready:
                    info('unavailable_parents',branches=waiting);break
                raise RuntimeError('insufficient available memory')
            completed,_=cf.wait(running,timeout=40,return_when=cf.FIRST_COMPLETED)
            for f in completed:
                k=running.pop(f);rc=f.result();attempts[k]+=1
                if not rc:done.add(k)
                elif attempts[k]>lk['retry_limit']:failed.add(k.rsplit('/',1)[0])
                info('finish',task=k,code=rc,attempt=attempts[k])
                print(len(done),'/',amount,k,rc,flush=True)
    info('end',done=len(done),failed=sorted(failed))
    print(state(root),flush=True)
    require(len(done)==amount,'see queue.jsonl')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['freeze','run','task','status'])
    ap.add_argument('--parent',default='formal');ap.add_argument('--name',default='extended')
    ap.add_argument('--pilot',action='store_true');ap.add_argument('--workers',default=7,type=int);ap.add_argument('--key')
    a=ap.parse_args();root=ensure(location(a.name));parent=location(a.parent)
    if a.action=='task':
        s,arm,step=a.key.split('/');do_task(root,int(s),arm,step);return
    if a.action=='status':print(state(root));return
    freeze(root,parent,a.pilot)
    if a.action=='run':
        if (root/'active.json').exists():require(not psutil.pid_exists(read(root/'active.json')['pid']),'already running')
        for k in state(root)['active']:require(not psutil.pid_exists(read(root/k/'spec.json')['pid']),'active task')
        write(root/'active.json',dict(pid=os.getpid(),utc=timestamp()))
        try:run_queue(root,a.workers)
        finally:(root/'active.json').unlink(missing_ok=True)
if __name__=='__main__':main()
