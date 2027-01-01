"""One isolated, restartable experiment task. No historical geometry import on cold paths."""
from wg import *
from design import *
import engine,catalogue,verify,subprocess,traceback,math,psutil
def check_board(v,allow,raw=False):
    require(v['unresolved']==v['violations']==0 and v['passed'] and v['complete'] and v['routed']==1024 and v['ports_checked']==2048,'domain or geometric acceptance')
    require(v['crossings']==v['verified_strict_events'] and (allow or not v['crossings']),'crossings')
    require(v['min_radius_mm']>=15-1e-7 and v['max_step_um']<=450+1e-6 and v['min_clearance_um']==50,'physical acceptance')
    if not raw:require(v['unpriced_routes']==0 and math.isfinite(v['mean_loss_db']),'primary board with missing losses')
def matching_start(start,reader):
    v=read(start/'validation.json')
    require(v['passed'] and v['crossings']==0 and v['geometry_sha256']==sha(start/'routes.json'),'start failed acceptance')
    plans=catalogue.schedules(start/'final.moves')
    require(key(reader.routes(plans))==key(read(start/'routes.json')['routes']),'start mismatch or disabled geometry')
    return v,plans
def audit_calls(dest,record,rec):
    counts={k:int(n)for k,n in rows(dest/'counts.csv')[0].items()}
    phases=rows(dest/'progress.csv')
    mark=next(x for x in phases if x['stage']=='initial')
    init=int(mark['calls']);finish=counts['calls']
    require(finish-init==(record['dp'] if rec['returncode']==0 else 0),'DP budget')
    require(counts['multi_attempted']==counts['multi_committed']+counts['rolled_back'],'transaction journal')
    bank=rec['catalog'];initial=Counter();late=Counter();leaders=Counter()
    with (dest/'evaluations.csv').open('rt',encoding='utf8')as f:
        records=csv.reader(f);next(records);t=0
        for t,row in enumerate(records,1):
            require(int(row[0])==t,'call sequence')
            fam=int(row[4]);target=initial if t<=init else late
            target[fam]+=1
            if t>init and row[1]==row[2]:leaders[fam]+=1
        require(t==finish,'call count')
    for j,k in enumerate(['ordinary','short_s','inclined','through','variable_radius']):
        require(initial[j]+late[j]==counts['evaluated%d'%j],'call totals')
        require(bank['by_family'][k] or not counts['evaluated%d'%j],'disabled family')
    audit=dict(initial_dp=init,post_dp=finish-init,post_leaders=sum(leaders.values()),post_repairs=finish-init-sum(leaders.values()),initial_by_family=initial,post_by_family=late,leaders=leaders,counts=counts)
    write(dest/'budget.json',audit)
    return audit
def run(root,job,config):
    k=job['kind'];name=job['id'];dest=ensure(root/name)
    seed=job.get('seed');flags=config['kernel'].copy()
    def bankcfg(p):return cfg_for(config,p.split('/')[-1]) if p.startswith('shared/')else cfg_for(config,'c3')
    if k=='bank':
        flags=cfg_for(config,job['bank'])
        if job['bank']=='raw':
            import model
            def noopt(*a,**kw):raise RuntimeError('optics access forbidden in raw generation')
            model.db=model.local=noopt
        return catalogue.generate(dest,flags)
    if k=='assignment':
        return engine.labels_for(dest,flags,seed,job['method'])[1]
    if k=='extend':
        import enrich
        return enrich.extend(dest,root/job['parent'],root/job['start'],job['native_seed'],flags,job['cap'])
    if k in ('route','pool','local'):
        cache=root/job['bank'];flags=bankcfg(job['bank'])
        label=root/job['label']/'labels.in'
        reader=catalogue.Reader(cache,flags);start=None
        if job.get('start'):
            start=root/job['start'];sv,init=matching_start(start,reader)
        allowed=job.get('allow',False)
        rec=engine.run_kernel(dest,cache,label,job['native_seed'],flags,job.get('mode',k),job['dp'],job.get('move_xy',True),job.get('joint',False),allowed,start/'final.moves' if start else None,job.get('first',0))
        audit=audit_calls(dest,job,rec)
        if start:
            require(catalogue.schedules(dest/'initial.moves')==init,'kernel did not restore common starts')
        if k in ('pool','local'):
            require(catalogue.schedules(dest/'final.moves')==init,'stationary board changed')
            if k=='pool':
                n=sum(1 for _ in catalogue.proposals(dest/'trials.moves'))
                return dict(start_geometry=sv['geometry_sha256'],feasible_trials=n,kernel_s=rec['elapsed_s'])
            import fresh
            cols,edges,ev=fresh.make(dest,flags,{'start':start},[('local',dest,reader)])
            v=fresh.local_select(dest,cols,edges,ev,flags,seed)
            check_board(v,False)
            return dict(start_geometry=sv['geometry_sha256'],geometry=v['geometry_sha256'],kernel_s=rec['elapsed_s'],validation_s=v['validation_s'],transitions=v['transitions'])
        verify_s=0.
        if allowed:
            initial=engine.export_plan(reader,dest/'initial.moves',dest/'initial',flags,True)
            write(dest/'initial/retention.json',engine.retention(dest/'initial',label))
            verify_s+=initial['validation_s']
            if initial['passed']:
                trace=next(v for v in rows(dest/'progress.csv') if v['stage']=='initial')
                require(int(trace['crossings'])==initial['crossings'] and int(trace['transitions'])==initial['transitions'],'initial native disagreement')
        v=engine.export_plan(reader,dest/'final.moves',dest,flags,allowed)
        verify_s+=v['validation_s']
        write(dest/'retention.json',engine.retention(dest,label))
        counts=engine.reconcile(dest,v)
        a=dict(geometry=v['geometry_sha256'],kernel_s=rec['elapsed_s'],validation_s=verify_s,routed=v['routed'],transitions=v.get('transitions'),crossings=v['crossings'],post_dp=audit['post_dp'])
        if not v['passed'] or (allowed and not initial['passed']):
            return dict(a,not_accepted=True,reason='partial board or acceptance failure')
        check_board(v,allowed,job['tag']=='raw')
        if allowed:check_board(initial,True)
        if start:
            selected=catalogue.schedules(dest/'final.moves')
            xy_changed=sum(init[i][0]!=selected[i][0] for i in init)
            height_changed=sum(init[i][1]!=selected[i][1] for i in init)
            require(job['move_xy'] or not xy_changed,'fixed XY not enforced')
            require(job['joint'] or not int(counts['multi_attempted']),'joint disabled')
            a.update(start_geometry=sv['geometry_sha256'],xy_changed=xy_changed,move_schedule_changed=height_changed)
        return a
    if k=='windows':
        import free_windows
        flags.update(short_s=False,inclined=job['inc'],through=job['through'])
        q,v=free_windows.experiment(root/job['start'],dest,flags,seed,job['slots'])
        check_board(v,False,True)
        return dict(geometry=v['geometry_sha256'],kernel_s=q['elapsed_s'],validation_s=v['validation_s'],start_geometry=q['start_sha256'],transitions=v['transitions'])
    if k=='library':
        import fresh,select_routes as sr
        boards={x.split('/')[-1]:root/x for x in job['stages']}
        jobs=tasks(config)
        variants=[(p.split('/')[-1],root/p,catalogue.Reader(root/jobs[p]['bank'],flags))for p in job['pools']]
        cols,edges,ev=fresh.make(dest,flags,boards,variants,relax=True)
        meta=sr.serialize(dest,cols,edges)
        v=dict(domain='new',seed=seed,**meta,n_options=len(cols),n_conflicts=len(edges))
        write(dest/'library.json',v)
        return v
    if k in ('select','frozen'):
        import select_routes as sr
        if k=='frozen':
            import frozen
            cols,edges=frozen.extract(dest,True);flags=None;origin='frozen'
        else:
            import fresh
            cols,edges=fresh.reload(root/job['source'])
            origin='new_geometric' if job['subset'] else 'new'
            if job['subset']:
                # Drop only columns that would not exist without optical DP enrichment.
                remap={j:k for k,j in enumerate(j for j,c in enumerate(cols)if any(not x.endswith('_opt')for x in c['sources'].split('|')))}
                cols=[cols[j]for j in remap]
                edges=[(remap[i],remap[j],a,b)for i,j,a,b in edges if i in remap and j in remap]
                table(dest/'column_map.csv', [dict(old=i,new=j)for i,j in remap.items()])
        s=sr.Selector(dest,cols,edges,origin,config['budgets']['milp_seconds_per_solve'],flags)
        v=s.run()
        for arm in DII:check_board(v[arm],False)
        return dict(n_options=len(cols),n_edges=len(edges),transitions=s.T0,verification_s=sum(r['validation_s'] for r in v.values()),count_proved=s.manifest['count_proved_by_milp'])
    raise ValueError(k)
def main():
    root=location(sys.argv[1]);config=read(root/'protocol.json');jobs=tasks(config)
    job=jobs[sys.argv[2]];dest=ensure(root/job['id']);t=time.perf_counter()
    lock=read(root/'locked.json')
    require(key(config)==lock['config_digest'] and sha(engine.EXE)==lock['binary'],'task freeze failed')
    for par in job['parents']:require(read(root/par/'done.json')['status']=='ok','dependency')
    settings=dict(job=job,utc=timestamp(),parent_tasks={k:sha(root/k/'done.json') for k in job['parents']},pid=os.getpid(),protocol=lock['config_digest'])
    write(dest/'spec.json',settings)
    try:
        result=run(root,job,config)
        status='partial' if result.get('not_accepted')else'ok'
        outputs={p.relative_to(dest).as_posix():sha(p) for p in sorted(dest.rglob('*'))if p.is_file() and p.name not in ('done.json','process.log') and '.tmp' not in p.name}
        write(dest/'done.json',dict(id=job['id'],status=status,elapsed_s=time.perf_counter()-t,end=timestamp(),result=result,outputs=outputs))
        print(status,job['id'],result,flush=True)
    except Exception as e:
        write(dest/'failure.json',dict(id=job['id'],utc=timestamp(),elapsed_s=time.perf_counter()-t,error=repr(e),trace=traceback.format_exc()))
        raise
if __name__=='__main__':main()
