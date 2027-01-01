"""Rebuild all tabular results from accepted geometry and native execution logs."""
from wg import *
from design import *
from collections import defaultdict, Counter
import itertools,math,statistics as st,tempfile,contextlib
from functools import lru_cache
import effects,robustness

VALID='passed geometry_valid complete routed success_rate missing ports_checked crossings crossing_pairs verified_strict_events min_angle_deg transitions vertical_mm length_m mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db worst_id'.split()
LOSS=['mean_'+z+'_db'for z in ('propagation','planar','vertical','spatial','crossing')]
VALID+=LOSS+['total_'+x[5:]for x in LOSS]
VALID+='short_s short_s_joins inclined through straight_ramps ordinary arcs non_r15 min_clearance_um global_min_including_crossings_um min_radius_mm max_step_um max_gap_mm max_tangent_error violations unresolved unpriced_routes guarded unconverged unresolved_optical rigid_devices max_frame_error_um max_frame_error_per_um piece_count validation_s geometry_sha256 allow_crossings'.split()
ID_FIELDS='run_id domain seed strategy stage'.split()
BASIC='passed routed success_rate violations unresolved unpriced_routes crossings transitions vertical_mm length_m mean_loss_db p95_loss_db max_loss_db runtime_s'.split()
NATIVE='initial_dp post_dp calls post_leaders post_repairs kernel_s task_s'.split()
MECH='short_s inclined through ordinary min_clearance_um global_min_including_crossings_um min_radius_mm max_step_um'.split()
LAYERS='method graph_edges initial_score final_score terminal_score iterations accepted_moves best_iteration temperature_start temperature_end assignment_s movable'.split()
def subset(x,keys):return {k:x.get(k) for k in dict.fromkeys(keys)}
def as_number(v):
    if v=='':return None
    try:return int(v)
    except ValueError:
        try:return float(v)
        except ValueError:return v
def csv_stream(p):
    with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig',newline='')as f:yield from csv.DictReader(f)

class Experiment:
    def __init__(self,root,out):
        self.root=root;self.out=out;self.cfg=read(root/'protocol.json');self.jobs=tasks(self.cfg)
        self.all=[];self.recs={};self.cost={};self.logs=[];self.stages=[];self.usage=[];self.budgets=[];self.solver=[];self.registry=[];self.taskrecords=[]
        self.groups=defaultdict(lambda:defaultdict(dict))
        self.ct=Counter()
    @lru_cache(None)
    def done(self,key0):
        p=self.root/key0/'done.json'
        return read(p)if p.exists()else {}
    @lru_cache(None)
    def ancestors(self,k):
        return set().union({k},*(self.ancestors(j) for j in self.jobs[k]['parents']))
    def timings(self):
        for k,job in self.jobs.items():
            d=self.root/k;state=self.done(k)
            a=state.get('result',{});kind=job['kind']
            runtime=state.get('elapsed_s')
            chk=next((a[n]for n in ['validation_s','verification_s'] if n in a),0.)
            cost=None
            if state:
                if kind in ('bank','extend'):cost=a['generation_s']
                elif kind=='assignment':cost=a['assignment_s']
                elif kind in ('route','pool','windows'):cost=a['kernel_s']
                elif kind in ('select','frozen'):
                    solvers=sum(read(p)['runtime_s']for p in d.glob('D*/solver.json'))
                    cost=max(0.,runtime-chk-solvers)
                else:cost=max(0.,runtime-chk)
            self.cost[k]=cost
            status=state.get('status','failed' if (d/'failure.json').is_file()else'blocked_or_incomplete')
            self.taskrecords.append(dict(task=k,kind=kind,seed=job.get('seed'),status=status,task_s=runtime,computation_s=cost,validation_s=chk,parents='|'.join(job['parents']),end_utc=state.get('end'),report=rel(d)))
    def lineage(self,k,arm=None):
        deps=self.ancestors(k)
        if any(self.cost[x]is None for x in deps):return None
        total=math.fsum(self.cost[x] for x in deps)
        if arm:
            # D6 needs the count optimum, not D5 or D7. D5t also needs D5.
            for q in dict.fromkeys(['D4']+(['D5'] if arm=='D5t'else[])+[arm]):
                total+=read(self.root/k/q/'solver.json')['runtime_s']
        return total
    def board(self,k,where,stage,arm=None):
        job=self.jobs[k];kind=job['kind'];seed=job.get('seed')
        d=self.root/k;folder=where;path=folder/'validation.json'
        tag=arm if arm else job['tag']
        domain='frozen' if kind=='frozen'else 'geometric' if kind=='select'and job['subset'] else 'new' if kind=='select'else 'raw'if tag=='raw'else 'continuous'if kind=='windows'else 'cold'
        rid=folder.relative_to(self.root).as_posix()
        v=read(path)if path.exists()else {}
        if v.get('geometry_sha256'):require(v['geometry_sha256']==sha(folder/'routes.json'),('geometry changed',rid))
        a=self.done(k);props=a.get('result',{})
        geo_ok=v.get('passed',False)
        ok=geo_ok
        invalid_peak=False
        if arm=='D7' and (folder/'solver.json').exists() and geo_ok:
            cap=read(folder/'solver.json').get('peak_cap_db')
            invalid_peak=cap is None or abs(v['max_loss_db']-cap)>=1.e-9
            if invalid_peak:ok=False
        r=dict(run_id=rid,domain=domain,seed=seed,strategy=tag,stage=stage,task_status=a.get('status','incomplete'),**subset(v,VALID))
        r.update(method=job.get('method'),kernel_s=props.get('kernel_s')if stage!='initial'else None,task_s=a.get('elapsed_s') if stage!='initial'else None,validation_s=v.get('validation_s'),file=rel(folder/'routes.json'))
        r['passed']=bool(ok)
        r['geometric_pass']=bool(geo_ok)
        if not a and (d/'failure.json').exists():
            r.update(task_status='failed',failure=read(d/'failure.json').get('error'))
            if (d/'conflicts.json').exists():r.update(unresolved_candidate_pairs=read(d/'conflicts.json').get('unresolved'))
        if not ok:
            for field in ['transitions','crossings','vertical_mm','length_m']+LOSS+['total_'+x[5:] for x in LOSS]+['mean_loss_db','median_loss_db','p95_loss_db','max_loss_db','p99_loss_db','worst_id','above_1_db','above_1_5_db']:r[field]=None
        if kind in ('route','local','windows'):
            r['runtime_s']=self.lineage(k) if stage!='initial'else None
            r['incremental_s']=self.cost[k] if stage!='initial'else None
            r['start_sha256']=props.get('start_geometry')
            r.update(subset(props,['xy_changed','move_schedule_changed']))
            if 'label'in job and (self.root/job['label']/'assignment.json').exists():
                info=read(self.root/job['label']/'assignment.json');r.update(subset(info,LAYERS))
                r['layers_used_assignment']=sum(t>0 for t in info['layer_load']);r['assignment_sha256']=info['labels_sha256']
            r['levels_used_actual']=len(v.get('levels_um',[]))
            if (folder/'retention.json').exists():r.update(read(folder/'retention.json'))
            if kind in ('route','local') and (d/'budget.json').exists():
                q=read(d/'budget.json');native=read(d/'task.json')
                bank=native['catalog'];r.update(generated_options=bank['options'],bank_sha256=bank['sha256'],move_xy=int(native['move_xy']),joint=int(native['joint']))
                r.update({f'enable_{x}':int(y) for x,y in native['flags'].items()})
                if stage=='initial':
                    r.update(initial_dp=q['initial_dp'],post_dp=0,calls=q['initial_dp'])
                else:
                    r.update(subset(q,['initial_dp','post_dp','post_leaders','post_repairs']))
                    r.update(q['counts'])
                if kind=='local' and (d/'library.json').exists():
                    m=read(d/'library.json')
                    r.update(n_options=m['n_options'],n_edges=m['n_conflicts'],accepted=m['accepted'],isolated_reduction=m['isolated_reduction'],isolated_changes=m['local_only'],committed_reduction=m['committed_reduction'])
                    r.update({f'retained{y}':None for y in range(5)})
            if kind=='windows' and (d/'local.json').exists():
                m=read(d/'local.json');r.update(subset(m,['windows','window_slots','tickets','accepted','isolated_windows']))
                r.update({f'enable_{x}':int(m['flags'][x])for x in ['short_s','through','inclined','vertical','variable_radius','conventional']})
                r.update(generated_options=sum(z for y,z in m['by_kind'].items()if y.endswith('_constructed')),isolated_reduction=m['isolated_windows'],committed_reduction=m['accepted'])
            if 'start'in job and (self.root/job['start']/'validation.json').exists():
                sv=read(self.root/job['start']/'validation.json')
                r.update(start_transitions=sv.get('transitions'),start_length_m=sv.get('length_m'))
                if ok and sv.get('passed'):r.update(transitions_saved=sv['transitions']-r['transitions'],length_saved_m=sv['length_m']-r['length_m'])
        elif (folder/'solver.json').is_file():
            s=read(folder/'solver.json')
            r.update(subset(s,'optimal solver_gap solver_s budget n_options n_edges max_price_error_db max_length_error_mm peak_floor_db peak_cap_db options_sha256 edges_sha256'.split()))
            r.update(incremental_s=s['runtime_s'],runtime_s=self.lineage(k,arm))
            r['count_proved']=read(d/'library.json')['count_proved_by_milp']
            if not a and ok:r['task_status']='accepted_before_later_failure'
            if invalid_peak:r.update(optimal=False,solver_gap=None,task_status='failed_peak_condition',observed_peak_db=v.get('max_loss_db'))
            for stg in s['stages']:
                self.solver.append(dict(**subset(r,ID_FIELDS),**{j:t for j,t in stg.items() if j not in ['options','message','stage','optimal']},step=stg['stage'],optimal=stg['optimal'],solver_message=stg['message']))
        self.all.append(r);self.recs[rid]=r;return r
    def collect(self):
        self.timings()
        for k,job in self.jobs.items():
            p=self.root/k;t=job['kind']
            if t in ('select','frozen'):
                for arm in DII:self.board(k,p/arm,'selection',arm)
            if t in ('route','local','windows'):
                first=None
                if job.get('allow'):
                    first=self.board(k,p/'initial','initial')
                r=self.board(k,p,'final'if job.get('allow')else t if t!='route'else job['mode'])
                if first:
                    r.update(initial_crossings=first.get('crossings'),initial_transitions=first.get('transitions'),initial_body_matches=first.get('body_matches'),initial_length_m=first.get('length_m'),initial_loss_db=first.get('mean_loss_db'))
            if t in ('route','local','pool','windows'):self.exposure(k,job)
        self.group()
    def group(self):
        def put(scope,arm,seed,rid):
            rec=self.recs[rid];self.groups[scope][arm][seed]=rec
            self.registry.append(dict(scope=scope,arm=arm,seed=seed,run_id=rid))
        for seed in self.cfg['seeds']:
            base=str(seed)+'/'
            for a,q in A_REF.items():put('A',a,seed,base+q)
            for arm in PERMITTED[:4]:
                for s,t in [('B',arm),('B_initial',arm+'/initial'),('B_zero','Z_'+arm),('B_zero_post','X_'+arm)]:put(s,arm,seed,base+t)
            for a,q in C_REF.items():
                for scope,suf in [('C',q),('C_zero','Z_'+q),('C_zero_post','X_'+q if q!='C3'else'D3')]:put(scope,a,seed,base+suf)
            for scope,seq in [('D_I',DI),('C_local',ISOLATED),('C_window',WINDOWS)]:
                for j in seq:put(scope,j,seed,base+j)
            put('Raw','raw',seed,base+'raw')
            for j in DII:
                for source,s in [('fresh','new'),('geometric','geometric')]:put('D_II_'+s,j,seed,base+source+'/'+j)
            for tag,k in zip(['Start','D3','R1','R2','R3','D6'],['Z_C3','D3','R1','R2','R3','fresh/D6']):put('Pipeline',tag,seed,base+k)
        for j in DII:put('D_II_frozen',j,None,'frozen/'+j)
    def arm_data(self,scope,keys):
        for arm,group in self.groups[scope].items():
            for seed,x in group.items():
                yield dict(scope=scope,arm=arm,**subset(x,ID_FIELDS+keys))

    def exposure(self,k,job):
        d=self.root/k
        if not self.done(k) and not ((d/'budget.json').exists() and (d/'task.json').exists()):return
        stage=job['kind'];seed=job['seed']
        if stage=='windows':
            m=read(d/'local.json')
            for mech in ('ordinary','inclined','through'):
                h=m['by_kind']
                self.usage.append(dict(run_id=k,seed=seed,scope='analytic_window',family=mech,enabled=int(m['flags']['vertical'if mech=='ordinary'else mech]),generated=h.get(mech+'_constructed',0),tickets=h.get(mech+'_tickets',0),feasible=h.get(mech+'_feasible',0),accepted=m['inserted'].get(mech,0),retained_routes=m['inserted'].get(mech,0),invalid=h.get(mech+'_invalid',0)))
            return
        m=read(d/'task.json');budget=read(d/'budget.json');ct=budget['counts']
        a=dict(run_id=k,kind=stage,seed=seed,tag=job['tag'],incumbent=m['start_sha256'],kernel_s=m['elapsed_s'],budget=m['dp_budget'],**subset(budget,['initial_dp','post_dp','post_leaders','post_repairs']),**ct)
        if stage=='local':
            for f in range(5):a[f'retained{f}']=None
        self.budgets.append(a)
        final={};fixed=0
        if stage=='local' and not (d/'channels.csv').exists():return
        if stage=='local':
            local_counts=Counter()
            for r in rows(d/'channels.csv'):
                index=1 if int(r['short_s']) else 2 if int(r['inclined']) else 3 if int(r['through']) else 0
                local_counts[index]+=1
            final=dict(local_counts)
            fixed=read(d/'library.json')['accepted']-sum(local_counts[j] for j in (1,2,3,4))
        for j,name in enumerate(['ordinary','short_s','inclined','through','variable_radius']):
            on=m['flags']['conventional'if not j else name]
            installed=ct[f'installed{j}']
            if stage=='local':installed=final.get(j,0)if j else fixed
            last=final.get(j,0)if stage=='local'else ct[f'retained{j}']
            require(on or not (installed or last or ct[f'evaluated{j}']),('gate',k,name))
            self.usage.append(dict(run_id=k,seed=seed,scope=stage,family=name,enabled=int(on),generated=m['catalog']['by_family'][name],tickets=ct[f'evaluated{j}'],feasible_or_soft=ct[f'feasible_or_soft{j}'],initial_calls=budget['initial_by_family'].get(str(j),0),post_calls=budget['post_by_family'].get(str(j),0),installed=installed,retained_routes=last if stage!='pool' else None))
        for z in rows(d/'progress.csv'):
            self.logs.append(dict(run_id=k,seed=seed,tag=job['tag'],**{f:as_number(y)for f,y in z.items() if f!='assigned_flat_mm'}))
    def layers(self):
        loads=[];steps=[];aux=[];cols=[]
        def stream():
            for seed in self.cfg['seeds']:
                d=self.root/str(seed)/'sa'
                if not (d/'history.csv.gz').exists():continue
                for row in csv_stream(d/'history.csv.gz'):
                    z=dict(seed=seed,**row)
                    if int(row['iteration'])%500==0 or int(row['iteration'])==self.cfg['kernel']['sa_steps']:steps.append(z)
                    yield z
        init='seed iteration temperature route_i route_j delta accepted accepted_total current_score best_score best_iteration'.split()
        table(self.out/'Fig5b_annealing_history.csv',stream(),init)
        table(self.out/'Annealing_500_steps.csv',steps,init)
        heights=read(INP/'physics.json')['levels_um']
        for arm,g in self.groups['B'].items():
            for seed,r in g.items():
                if not r.get('assignment_sha256'):continue
                label=self.root/self.jobs[r['run_id']]['label']
                tags=rows(label/'labels.csv')
                d=self.root/r['run_id']
                for stage,q in [('initial',d/'initial'),('final',d)]:
                    if not (q/'label_retention.csv').exists():continue
                    data=rows(q/'label_retention.csv')
                    long=Counter(int(t['longest_flat_level'])for t in data)
                    raw=Counter(int(t['assigned_layer'])for t in tags)
                    initial=Counter(int(t['start_layer'])for t in tags)
                    same=Counter(int(t['assigned'])for t in data if int(t['body_match']))
                    for x,h in enumerate(heights):
                        loads.append(dict(seed=seed,arm=arm,stage=stage,level=x,height_um=h,starting_load=initial[x],assigned_load=raw[x],actual_longest_flat_load=long[x],matched_bodies=same[x]))
        table(self.out/'Layer_utilization.csv',loads)
    def channels(self):
        gc='route_id geometry_id length_mm transitions vertical_mm max_step_um crossing_incidence short_s short_s_joins inclined through straight_ramps ordinary arcs non_r15 min_radius_mm max_gap_mm max_tangent_error loss_db'.split()
        sc='route_id propagation_db planar_db vertical_db spatial_db crossing_db loss_db guarded unconverged unresolved_optical unpriced rigid_devices frame_length_error_um frame_k_error_per_um lo_db hi_db same_M_db same_F_db s28w_db h28w_db devices'.split()
        cg=['run_id','valid_board']
        with contextlib.ExitStack() as stack:
            def writer(name,headers):
                f=stack.enter_context((self.out/name).open('w',encoding='utf-8-sig',newline=''));w=csv.writer(f,lineterminator='\n')
                w.writerow(cg+headers);return w
            geo=writer('Per_channel_metrics.csv',gc);loss=writer('Loss_components.csv',sc)
            for row in self.all:
                tag=row['run_id'];p=self.root/tag/'channels.csv'
                if not p.exists():continue
                records=rows(p);v=[tag,int(row['passed'])]
                if row['passed']:require(len(records)==1024,'channel rows')
                for r in records:
                    geo.writerow(v+[r[x]for x in gc]);loss.writerow(v+[r[x]for x in sc])
                self.ct['channels']+=len(records)
    def figures(self):
        out=self.out;labels=['Baseline','Topology-aware layer assignment','3D geometric routing','Loss-aware joint 3D routing']
        detail=[];summary=[]
        paired=[s for s in self.cfg['seeds'] if all(self.groups['A'][a][s].get('passed') and self.groups['A'][a][s].get('mean_loss_db')!=None for a in SHARED)]
        for a,title in zip(SHARED,labels):
            items=[self.groups['A'][a][s] for s in paired]
            def m(k):return st.mean(x[k] for x in items)if items else None
            summary.append({'Routing strategy':title,'Crossings':m('crossings'),'Transitions':m('transitions'),'Total length (m)':m('length_m'),'Mean loss (dB)':m('mean_loss_db'),'Maximum loss (dB)':m('max_loss_db')})
            for seed,r in self.groups['A'][a].items():
                detail.append(dict(arm=a,name=title,paired=int(seed in paired),**subset(r,ID_FIELDS+BASIC+LOSS+MECH+NATIVE+['worst_id','file'])))
        table(out/'Fig5a_overall_comparison.csv',summary)
        table(out/'Fig5a_runs.csv',detail)
        bcols=LAYERS+'layers_used_assignment levels_used_actual initial_crossings initial_transitions initial_length_m initial_loss_db initial_body_matches body_matches movable_flat_length_match'.split()+BASIC+NATIVE+['accepted','assignment_sha256']
        table(out/'Fig5b_layer_assignment.csv',list(self.arm_data('B',bcols)))
        table(out/'Layer_transfer.csv',[x for s in ['B_zero','B_zero_post'] for x in self.arm_data(s,bcols)])
        ccols='enable_short_s enable_inclined enable_through enable_vertical enable_variable_radius'.split()+BASIC+MECH+['start_transitions','transitions_saved','generated_options','windows','tickets','window_slots','isolated_windows','isolated_reduction','committed_reduction','n_options','n_edges','accepted','incremental_s','start_sha256','task_status','unresolved_candidate_pairs','failure']+NATIVE
        table(out/'Fig5c_geometry_ablation.csv',[x for s in ['C','C_local','C_window','C_zero','C_zero_post']for x in self.arm_data(s,ccols)])
        dcols='move_xy joint start_transitions transitions_saved start_length_m length_saved_m xy_changed move_schedule_changed'.split()+BASIC+NATIVE+'multi_attempted multi_committed rolled_back soft_hits accepted start_sha256'.split()
        table(out/'Fig5d_joint_rerouting.csv',list(self.arm_data('D_I',dcols)))
        qcols='budget count_proved n_options n_edges'.split()+BASIC+LOSS+['total_'+x[5:]for x in LOSS]+'median_loss_db p99_loss_db above_1_db above_1_5_db worst_id solver_s solver_gap optimal peak_floor_db peak_cap_db max_price_error_db options_sha256 edges_sha256 task_status geometric_pass failure observed_peak_db'.split()
        table(out/'Fig5d_loss_objective_ablation.csv',[x for s in ['D_II_frozen','D_II_new','D_II_geometric']for x in self.arm_data(s,qcols)])
        table(out/'Pipeline_stages.csv',list(self.arm_data('Pipeline',BASIC+NATIVE+MECH+['start_transitions','transitions_saved','incremental_s'])))
        table(out/'Raw_construction.csv',list(self.arm_data('Raw',BASIC+MECH+NATIVE+['file'])))
        return paired
    def produce(self):
        self.collect();t=self.out
        fails=[]
        for raw in (self.root/'queue.jsonl').read_text(encoding='utf8').splitlines():
            entry=json.loads(raw)
            if entry['event']=='finish'and entry['state']!='ok':
                path=self.root/entry['task']
                cause=read(path/'failure.json').get('error')if(path/'failure.json').exists()else entry.get('reason')
                fails.append(dict(task=entry['task'],attempt=entry['attempt'],status=entry['state'],elapsed_s=entry['seconds'],utc=entry['utc'],final_task_status=self.done(entry['task']).get('status','failed'),reason=cause,log=rel(path)))
        if fails:table(t/'Failures.csv',fails)
        for filename,q in [('All_runs',self.all),('Experiment_map',self.registry),('Task_index',self.taskrecords),('Solver_stages',self.solver),('Search_history',self.logs),('Module_exposure',self.usage),('Search_budgets',self.budgets)]:
            table(t/(filename+'.csv'),q)
        seeds=self.figures()
        print('boards',len(self.all),'matched A',len(seeds),flush=True)
        self.layers()
        stats,contrast=effects.statistics(self.groups,t)
        print('statistics',len(stats),'contrast rows',len(contrast),flush=True)
        sensitivity=robustness.analyze(self.root,t,self.groups)
        import mechanisms
        mechanisms.run(self.root,t,self.cfg['seeds'])
        self.channels()
        info=dict(source=self.root.name,protocol=key(self.cfg),produced=timestamp(),seeds=self.cfg['seeds'],paired_A=seeds,boards=len(self.all),accepted=sum(r['passed']for r in self.all),channels=self.ct['channels'],files={q.name:sha(q)for q in t.glob('*.csv')})
        write(t/'manifest.json',info)
        print('channel rows',self.ct['channels'],'tables',len(info['files']),flush=True)
def run(root,out=None):
    t=ensure(out or DATA)
    require(not (t/'manifest.json').exists(),'choose a fresh output via --out')
    require((root/'locked.json').is_file(),'campaign lock')
    obj=Experiment(root,t);obj.produce()
    return obj
