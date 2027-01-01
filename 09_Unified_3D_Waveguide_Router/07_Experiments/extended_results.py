"""Long-budget experimental results. Read only completed intervention data and the original references."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from design import *
import analysis,effects,extended,math,argparse,types,statistics
from analysis import subset,VALID,LOSS,BASIC,NATIVE,MECH,ID_FIELDS,LAYERS
from collections import defaultdict,Counter
def clock_for(d,k):
    done=read(d/'done.json');v=done['result']
    if k=='fresh':
        sol=sum(read(d/j/'solver.json')['runtime_s'] for j in DII)
        return max(0.,done['elapsed_s']-v['validation_s']-sol)
    return v.get('generation_s',v.get('kernel_s'))
def output(root,out,corrected=()):
    out=ensure(out)
    require(not (out/'manifest.json').exists(),'pass a new output directory')
    lk=read(root/'lock.json');parent=RESULTS/lk['parent'];seeds=lk['seeds']
    ref=analysis.Experiment(parent,out);ref.timings()
    groups=defaultdict(lambda:defaultdict(dict))
    allruns=[];logs=[];budgets=[];usage=[];traces=[];stages=[];maps=[];solvers=[];rows_e=[];fail=[];changes={}
    for other in corrected:
        x=read(other/'lock.json')
        for b in x['order']:
            require(x['original_run']==rel(root/b),'unrelated correction')
            if (other/b/'fresh/done.json').exists():changes[b]=other
    continuations={}
    def resumed(leaf,b):
        return RESULTS/'continued'/leaf.name/b/'fresh'
    def finished(leaf,b):
        return (resumed(leaf,b)/'done.json').is_file() or (resumed(leaf,b)/'D6/validation.json').is_file()
    for other in corrected:
        for b in read(other/'lock.json')['order']:
            if finished(other,b):changes[b]=other
    for b in lk['order']:
        alt=changes.get(b,root)
        if finished(alt,b):continuations[b]=alt
    def extend_objectives(leaf,b,original):
        d=resumed(leaf,b)
        progression=read(d/'continuation.json');s,arm=b.split('/')
        early=leaf/b/'fresh'
        require(progression['source_library_hash']==sha(early/'library.json'),'mismatched continuation')
        if 'missing'not in progression:return original
        new=original
        for q in progression['missing']:
            folder=d/q
            if not (folder/'validation.json').exists() or not (folder/'solver.json').exists():continue
            v=read(folder/'validation.json');sol=read(folder/'solver.json')
            flags=read(early/'spec.json')['flags']
            r=dict(seed=int(s),branch=arm,campaign='continued/'+leaf.name,task_status='continued_after_solver_failure',stage='fresh',strategy=q,method=METHODS[int(arm[1])] if arm.startswith('B') else 'sa',domain='new_extended',run_id=folder.relative_to(RESULTS).as_posix(),file=rel(folder/'routes.json'),**subset(v,VALID),**{f'enable_{name}':int(flags[name])for name in ['short_s','inclined','through','vertical','variable_radius']})
            r.update(subset(sol,'optimal solver_gap solver_s budget n_options n_edges max_price_error_db max_length_error_mm peak_floor_db peak_cap_db options_sha256 edges_sha256'.split()))
            r.update(incremental_s=sol['runtime_s'],runtime_s=None,count_proved=True)
            allruns.append(r);rows_e.append(r)
            for t in sol['stages']:solvers.append(dict(run_id=r['run_id'],branch=arm,seed=int(s),arm=q,**{a:x for a,x in t.items()if a!='options'}))
            if q=='D6' and v['passed'] and sol.get('geometry_sha256')==v['geometry_sha256']:
                require(not original['passed'],'cannot replace accepted D6')
                new=r
        return new
    def extract(leaf,branch):
        sd,arm=branch.split('/');s=int(sd)
        _,cfg,d,p,flags,label,common=extended.layout(leaf,s,arm)
        baseinfo=read(label.parent/'assignment.json')
        lab=dict(seed=s,branch=arm,campaign=leaf.name,method=label.parent.name,**{f'enable_{z}':int(flags[z])for z in ['short_s','inclined','through','vertical','variable_radius']},**subset(baseinfo,[i for i in LAYERS if i!='method']))
        # R3 does not consume P2. Only MILP selection needs both pools.
        paths={k:i.relative_to(parent).as_posix()for k,i in p.items()if i.is_relative_to(parent)}
        if arm.startswith('B'):
            elapsed=ref.cost[paths['bank1']]+ref.cost[label.parent.relative_to(parent).as_posix()]
        else:elapsed=ref.lineage(paths['D3'])
        pooltime=0.;failed=None;d6=None
        for k in lk['order'][branch]:
            stage=p[k];rid=stage.relative_to(RESULTS).as_posix()
            done=(stage/'done.json').exists()
            if not done and (stage/'failure.json').exists():
                z=read(stage/'failure.json');failed=k
                fail.append(dict(**lab,stage=k,error=z['error'],run_id=rid,path=rel(stage/'failure.json')))
            status='ok'if done else 'failed'if failed==k else 'blocked' if failed else 'pending'
            state=read(stage/'done.json')if done else {}
            cost=clock_for(stage,k) if done else None
            logs.append(dict(**lab,stage=k,run_id=rid,status=status,task_s=state.get('elapsed_s'),computation_s=cost,file=rel(stage)))
            partial_selection=k=='fresh' and not done and (stage/'D4/validation.json').exists() and status=='failed'
            if not done and not(stage/'validation.json').exists() and not partial_selection:continue
            if done:
                if k.startswith('P'):pooltime+=cost
                else:elapsed+=cost
            if k.startswith('bank'):continue
            common_fields=dict(**lab,stage=k,task_s=state.get('elapsed_s'),task_status=status,incremental_s=cost,runtime_s=elapsed if done else None)
            if k=='fresh':
                # A subsequent secondary objective can fail after other objectives were
                # already solved and independently accepted. Leave runtime missing in that case.
                for choice in DII:
                    folder=stage/choice
                    if not (folder/'validation.json').exists() or not (folder/'solver.json').exists():continue
                    v=read(folder/'validation.json')
                    sol=read(folder/'solver.json')
                    r=dict(**common_fields,domain='new_extended',run_id=rid+'/'+choice,strategy=choice,file=rel(folder/'routes.json'),**subset(v,VALID))
                    r.update(subset(sol,'optimal solver_gap solver_s budget n_options n_edges max_price_error_db max_length_error_mm peak_floor_db peak_cap_db options_sha256 edges_sha256'.split()))
                    used=list(dict.fromkeys(['D4']+(['D5'] if choice=='D5t' else [])+[choice]))
                    r.update(incremental_s=sol['runtime_s'],runtime_s=elapsed+pooltime+sum(read(stage/h/'solver.json')['runtime_s']for h in used) if done else None)
                    if not done:r.update(task_status='accepted_before_later_failure' if v['passed'] else 'failed')
                    r['count_proved']=read(stage/'library.json')['count_proved_by_milp']
                    allruns.append(r);rows_e.append(r)
                    if choice=='D6' and v['passed'] and sol.get('geometry_sha256')==v['geometry_sha256']:d6=r
                    for t in sol['stages']:
                        solvers.append(dict(run_id=r['run_id'],branch=arm,seed=s,arm=choice,**{a:x for a,x in t.items()if a!='options'}))
                continue
            if (stage/'budget.json').exists():
                b=read(stage/'budget.json');t=read(stage/'task.json');by=b['counts']
                record=dict(**common_fields,run_id=rid,domain='zero_extended',strategy=k,kernel_s=t['elapsed_s'],native_seed=t['seed'],generated_options=t['catalog']['options'],catalog_sha256=t['catalog']['sha256'],**subset(b,['initial_dp','post_dp','post_leaders','post_repairs']),**by)
                budgets.append(record)
                for i,f in enumerate(['ordinary','short_s','inclined','through','variable_radius']):
                    usage.append(dict(seed=s,branch=arm,stage=k,run_id=rid,family=f,enabled=int(flags[f if i else 'conventional']),generated=t['catalog']['by_family'][f],tickets=by['evaluated'+str(i)],feasible_or_soft=by['feasible_or_soft'+str(i)],installed=by['installed'+str(i)],retained_routes=None if k.startswith('P')else by['retained'+str(i)]))
                if k.startswith('P'):continue
                v=read(stage/'validation.json')
                r=dict(**record,file=rel(stage/'routes.json'))
                r.update(subset(v,VALID))
                if (stage/'retention.json').exists():r.update(read(stage/'retention.json'))
                if not v['passed']:
                    for fld in ['length_m','crossings','transitions','vertical_mm']+LOSS:r[fld]=None
                allruns.append(r)
                for row in rows(stage/'progress.csv'):traces.append(dict(run_id=rid,seed=s,branch=arm,**row))
        if d6 is not None:return d6
        return dict(**lab,stage='fresh',strategy='D6',passed=False,task_status='blocked'if failed else 'pending',run_id=(d/'fresh/D6').relative_to(RESULTS).as_posix(),blocked_at=failed)

    def add(scope,arm,s,r):
        groups[scope][arm][s]=r
        maps.append(dict(scope=scope,arm=arm,seed=s,run_id=r['run_id'],passed=r['passed'],source=r['campaign'],status=r['task_status'],blocked_at=r.get('blocked_at')))
    require(not lk['pilot'],'formal seed set required')
    for s in seeds:
        key0=str(s)+'/fresh'
        orig=ref.board(key0,parent/key0/'D6','selection','D6')
        orig.update(campaign=parent.name,run_id=parent.name+'/'+orig['run_id'],method='sa',enable_short_s=1,enable_inclined=1,enable_through=1,enable_vertical=1,enable_variable_radius=0)
        for z in 'BC':
            scope='E_'+z;corrected_scope=scope+'_recovered'
            include=any(b.split('/')[1].startswith(z)for b in set(changes)|set(continuations))
            for arm in [z+str(i)for i in range(4)]:
                b=f'{s}/{arm}'
                r=orig if arm[-1]=='3' else extract(root,b)
                add(scope,arm,s,r)
                if include:
                    v=r
                    if b in changes:
                        require(not r['passed'],'cannot replace an accepted observation')
                        v=extract(changes[b],b)
                    if b in continuations:v=extend_objectives(continuations[b],b,v)
                    add(corrected_scope,arm,s,v)
    metrics=list(dict.fromkeys(['method','enable_short_s','enable_inclined','enable_through']+BASIC+LOSS+MECH+['n_options','n_edges','solver_s','solver_gap','optimal','median_loss_db','p99_loss_db','above_1_db','above_1_5_db','worst_id','file']))
    for x in maps:
        r=groups[x['scope']][x['arm']][x['seed']]
        stages.append(dict(**x,**subset(r,[k for k in metrics if k not in x])))
    for name,rs in [('All_runs',allruns),('End_to_end',stages),('Experiment_map',maps),('Loss_objectives',rows_e),('Task_index',logs),('Search_budgets',budgets),('Module_exposure',usage),('Search_history',traces),('Solver_stages',solvers),('Failures',fail)]:
        if rs:table(out/(name+'.csv'),rs)
    stats,delta=effects.statistics(groups,out)
    for r in delta:
        if r['metric']not in ('transitions','mean_loss_db'):continue
        print(r['scope'],r['contrast'],r['metric'],r['n'],r['mean'],r['ci_low'],r['ci_high'],flush=True)
    compact=[]
    for scope,arms in groups.items():
        for a,x in arms.items():
            def avg(k):
                values=[r[k] for r in x.values()if r['passed'] and r.get(k)!=None]
                return statistics.mean(values)if values else None
            compact.append(dict(scope=scope,arm=a,requested=len(x),accepted=sum(r['passed']for r in x.values()),**{k:avg(k) for k in ['crossings','transitions','vertical_mm','length_m','mean_loss_db','p95_loss_db','max_loss_db','short_s','inclined','through','runtime_s']}))
    table(out/'Means.csv',compact)
    obj=types.SimpleNamespace(all=allruns,root=RESULTS,out=out,ct=Counter())
    analysis.Experiment.channels(obj)
    summary=dict(utc=timestamp(),parent=parent.name,campaign=root.name,requested=len(lk['order']),complete=sum(1 for b in lk['order']if(root/b/'fresh/done.json').exists()),accepted_D6_original=sum(1 for x in maps if x['scope']in ('E_B','E_C') and x['arm'][-1]!='3' and x['passed']),failures=fail,corrections={b:k.name for b,k in changes.items()},continued={b:rel(resumed(w,b)) for b,w in continuations.items()},distinct_boards=len(allruns),accepted_boards=sum(r['passed']for r in allruns),channel_rows=obj.ct['channels'],files={p.name:sha(p)for p in out.glob('*.csv')})
    write(out/'manifest.json',summary)
    print({k:t for k,t in summary.items()if k not in ('files','failures')},flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--campaign',default='extended')
    p.add_argument('--corrections',nargs='*',default=[])
    p.add_argument('--out',type=Path,default=DATA/'Extended')
    a=p.parse_args()
    output(location(a.campaign),a.out,[location(q)for q in a.corrections])
