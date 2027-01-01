"""Dependency-aware queue with isolated subprocesses and immutable completed tasks."""
from wg import *
from design import *
import concurrent.futures as cf
import subprocess,psutil,traceback,platform,engine,importlib.metadata as md
def freeze(name,protocol=PROTOCOL,pilot=False):
    root=ensure(location(name))
    if (root/'locked.json').is_file():
        check_lock(root)
        return root
    require(not list(root.iterdir()),'campaign directory is not empty')
    cfg=read(protocol);require(cfg['input_sha256']==sha(NET)==RAW_SHA,'netlist')
    require(len(set(cfg['seeds']))==len(cfg['seeds']),'duplicate seeds')
    if pilot:
        require(name.lower().startswith('pilot'),'use a pilot* name')
        cfg['seeds']=[1908];cfg['kernel'].update(sa_steps=5000)
        cfg['budgets'].update(allowed_dp=816,zero_dp=980,local_dp=3264,free_window_slots=12,refine_dp=[1224,1632,2448],enrich_per_route=8,pool_dp=[3264,6528])
    else:require(len(cfg['seeds'])>=5,'paired experiment requires at least five seeds')
    jobs=tasks(cfg)
    engine.build()
    write(root/'protocol.json',cfg)
    write(root/'tasks.json',jobs)
    attached=[NET,INP/'reconstructed_ports.csv',INP/'physics.json',MODEL/'crossing_nodes.csv',MODEL/'devices.csv.gz',MODEL/'registered_local.json']
    if (ROOT/'EXPERIMENT_PROTOCOL.md').exists():
        atomic(root/'EXPERIMENT_PROTOCOL.md',(ROOT/'EXPERIMENT_PROTOCOL.md').read_bytes())
    require(pilot or (root/'EXPERIMENT_PROTOCOL.md').exists(),'protocol missing')
    spec=code_hashes()
    # Keep the exact routing/validation source apart from later analysis scripts.
    import zipfile
    with zipfile.ZipFile(root/'source.zip','w',compression=zipfile.ZIP_DEFLATED)as archive:
        for p in spec:archive.write(BASE/p,p)
    env={k:md.version(k) for k in ['numpy','scipy','shapely','psutil']}
    vm=psutil.virtual_memory()
    lock=dict(utc=timestamp(),type='integration_test' if pilot else 'protocol',config_digest=key(cfg),tasks_digest=key(jobs),code=spec,binary=sha(engine.EXE),sources_sha256=sha(root/'source.zip'),build=read(engine.BUILD/'build.json'),inputs={rel(p):sha(p)for p in attached},historical_controls_only={rel(p):sha(p) for p in (INP/'frozen').glob('*') if p.is_file()},python=sys.version,environment=env,platform=platform.platform(),cpu=platform.processor(),physical_cores=psutil.cpu_count(logical=False),logical_cores=psutil.cpu_count(),ram_mb=vm.total//2**20,available_mb=vm.available//2**20,free_gb=shutil.disk_usage(BASE).free//2**30)
    if (root/'EXPERIMENT_PROTOCOL.md').exists():lock['protocol_md_sha256']=sha(root/'EXPERIMENT_PROTOCOL.md')
    write(root/'locked.json',lock)
    print('LOCKED',name,lock['utc'],len(jobs),'tasks',lock['config_digest'],flush=True)
    return root
def check_lock(root,source=True):
    lk=read(root/'locked.json')
    cfg=read(root/'protocol.json')
    require(lk['config_digest']==key(cfg) and lk['tasks_digest']==key(read(root/'tasks.json'))==key(tasks(cfg)),'plan changed')
    if source:
        for p,h in {**lk['code'],**lk['inputs']}.items():require(sha(BASE/p)==h,('locked file changed',p))
        require(sha(engine.EXE)==lk['binary'] and sha(root/'source.zip')==lk['sources_sha256'],'locked binary or source')
        if lk.get('protocol_md_sha256'):require(sha(root/'EXPERIMENT_PROTOCOL.md')==lk['protocol_md_sha256'],'locked protocol')
    return cfg
def audit_done(task,full=False):
    p=task/'done.json'
    if not p.exists():return ''
    r=read(p)
    if full:
        for n,h in r['outputs'].items():require(sha(task/n)==h,('artifact changed',task,n))
        for ref,h in read(task/'spec.json')['parent_tasks'].items():
            base=task
            for k in Path(r['id']).parts:base=base.parent
            require(sha(base/ref/'done.json')==h,('input changed',ref))
    return r['status']
def status(root,full=False):
    jobs=read(root/'tasks.json');stats=Counter();fails=[];active=[]
    for key0 in jobs:
        tag=audit_done(root/key0,full)
        if not tag:
            if (root/key0/'failure.json').exists():tag='failed';fails.append(key0)
            elif (root/key0/'spec.json').exists():tag='in_progress';active.append(key0)
            else:tag='pending'
        stats[tag]+=1
    result=dict(campaign=root.name,tasks=len(jobs),states=stats,failed=fails,active=active)
    print(json.dumps(result,ensure_ascii=False))
    return result
def archive_interrupted(root,k):
    dest=(root/k).resolve()
    if not dest.exists():return
    require(dest.is_relative_to(root.resolve()) and dest!=root and not (dest/'done.json').exists(),'never replace completed work')
    require((dest/'process.log').exists()or not any(dest.iterdir()),'unrecognized work directory')
    backup=ensure(root/'interrupted')/(k.replace('/','-')+'-'+str(time.time_ns()))
    require(backup.resolve().is_relative_to(root.resolve()) and not backup.exists(),'archive target')
    os.replace(dest,backup)
    appendlog(root/'queue.jsonl',dict(event='preserved_attempt',task=k,archive=rel(backup)))
def single(root,row):
    name=row['id'];dest=ensure(root/name)
    start=time.perf_counter()
    with (dest/'process.log').open('wb')as out:
        cmd=[sys.executable,'-X','utf8','-u','-B','-c','import wg,worker; worker.main()',root.name,name]
        compare=subprocess.Popen(cmd,cwd=BASE,stdout=out,stderr=subprocess.STDOUT)
        try:rc=compare.wait(timeout=43200)
        except subprocess.TimeoutExpired:
            compare.kill();compare.wait();rc=-98
    if rc==0 and (dest/'done.json').is_file():
        state=audit_done(dest);reason=''
    else:
        state='failed'
        reason=(dest/'process.log').read_text('utf8',errors='replace')[-700:]
        if not (dest/'failure.json').is_file():write(dest/'failure.json',dict(id=name,utc=timestamp(),returncode=rc,error=reason))
    return dict(state=state,rc=rc,seconds=time.perf_counter()-start,reason=reason)
def run(name,group,seeds=None,workers=None):
    root=location(name)
    if not (root/'locked.json').exists():freeze(name)
    cfg=check_lock(root);q=select(tasks(cfg),cfg,group,seeds or cfg['seeds'])
    if 'frozen'in q:
        for n,h in read(root/'locked.json')['historical_controls_only'].items():require(sha(BASE/n)==h,'frozen input')
    settings=cfg['runtime'];workers=min(workers or settings['workers'],max(1,psutil.cpu_count(logical=False)-1))
    require(workers>=1,'workers')
    if (root/'active.json').exists():
        old=read(root/'active.json')
        require(not psutil.pid_exists(old['pid']),'another queue is active')
        for k in q:
            t=root/k
            if (t/'spec.json').exists() and not (t/'done.json').exists() and not (t/'failure.json').exists():
                require(not psutil.pid_exists(read(t/'spec.json')['pid']),'previous worker still active')
    write(root/'active.json',dict(pid=os.getpid(),utc=timestamp()))
    try:return execute(root,q,settings,workers)
    finally:(root/'active.json').unlink(missing_ok=True)
def execute(root,q,settings,workers):
    finished={};pending=OrderedDict();running={};attempts=Counter();t0=time.perf_counter()
    def event(kind,**kw):
        info=psutil.virtual_memory()
        appendlog(root/'queue.jsonl',dict(event=kind,available_mb=info.available//2**20,active=len(running),**kw))
    for k,r in q.items():
        flag=audit_done(root/k,True)
        if flag:finished[k]=flag
        else:pending[k]=r
    skipped=len(finished)
    print('QUEUE',root.name,'tasks',len(q),'skip',skipped,'workers',workers,flush=True)
    event('queue_start',jobs=len(q),skip=skipped,workers=workers)
    heavy={'library','select','frozen'}
    def update():
        write(root/'progress.json',dict(utc=timestamp(),scope=len(q),complete=Counter(finished.values()),active=list(running.values()),pending=len(pending),elapsed_s=time.perf_counter()-t0))
    def priority(z):
        # Schedule long independent chains early while also rotating the other seeds.
        j=q[z];s=j.get('tag','')
        if j['kind']=='bank' or j['kind']=='assignment':return 0
        if z=='frozen':return 1
        if s in ('Z_C3','D3','R1','R2','R3','P2','P3','bank2','bank3','library','fresh'):return 2
        if s in ('B0','B3','C3','Z_B3','raw','D0','D1','D2'):return 3
        if j['kind']=='select':return 5
        return 4
    with cf.ThreadPoolExecutor(workers)as pool:
        while pending or running:
            for k,row in list(pending.items()):
                if any(finished.get(i) in ('partial','failed','blocked') for i in row['parents']):
                    finished[k]='blocked';pending.pop(k);event('blocked',task=k,parents=row['parents'])
            avail=psutil.virtual_memory().available/2**20
            slots=settings['solver_slots']-sum(q[k]['kind']in heavy for k in running.values())
            ready=sorted([k for k,r in pending.items()if all(finished.get(i)=='ok' for i in r['parents'])],key=priority)
            for k in ready:
                if len(running)>=workers:break
                is_heavy=q[k]['kind']in heavy
                if is_heavy and slots<=0:continue
                estimate=875 if is_heavy else 360
                if avail-estimate<settings['minimum_available_mb'] and running:continue
                require(avail>max(640,estimate),'available memory too low for one task')
                require(shutil.disk_usage(root).free>2*2**30,'less than 2 GiB free')
                archive_interrupted(root,k)
                event('start',task=k);pending.pop(k)
                running[pool.submit(single,root,q[k])]=k
                avail-=estimate
                if is_heavy:slots-=1
            update()
            if running:
                done,_=cf.wait(running,timeout=90,return_when=cf.FIRST_COMPLETED)
                for f in done:
                    k=running.pop(f);result=f.result();state=result['state'];attempts[k]+=1
                    event('finish',task=k,attempt=attempts[k],**result)
                    if state=='failed' and attempts[k]<=settings['retries']:
                        pending[k]=q[k]
                    else:finished[k]=state
                    print('[%d/%d]'%(len(finished),len(q)),state,k,round(result['seconds'],2),result['reason'] if state=='failed' else '',flush=True)
            elif pending:
                require(any(finished.get(x)in ('blocked','failed','partial') for r in pending.values() for x in r['parents']),'unresolved dependencies')
        update()
    report=dict(scope=len(q),skip=skipped,states=dict(Counter(finished.values())),runtime_s=time.perf_counter()-t0)
    event('queue_end',**report);print(json.dumps(report),flush=True)
    return all(s=='ok'for s in finished.values())
