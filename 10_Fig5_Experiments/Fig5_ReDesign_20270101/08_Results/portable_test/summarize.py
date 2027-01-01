"""Consolidate checked boards. One physical board is one observation, aliases are never replicates."""
from wg import *
import statistics as st,math,collections,itertools,argparse
from scipy.stats import t
from spacing.check import inspect_board
from study import CFG
from collections import Counter,defaultdict
def avg(v):return st.mean(v) if v else None
def nums(v):return [float(x) for x in v if x not in (None,'')]
def getnums(a,k):return nums([r.get(k) for r in a])
def sumf(a,k):return math.fsum(float(r[k])for r in a)
def counts(a,k):return sum(int(r[k])for r in a)
def groups(rows,keys):
    out=defaultdict(list)
    for row in rows:out[tuple(row[k] for k in keys)].append(row)
    return out
REL={int(x['route_id']):x['relation'] for x in rows(NET)}
SCOPE=['all','opposite','adjacent','same']
NAMES=['Fig5a_Main_Comparison','Fig5b_Layer_Assignment_Ablation','Fig5c_Geometry_Ablation','Fig5d_Joint_Routing_Ablation']
ARMS=[[f'A{j}'for j in range(4)],[f'B{j}'for j in range(4)],[f'C{j}_{q}'for j in range(1,6)for q in ['OFF','ON']],[f'D{j}'for j in range(5)]]
def verify_archive(d):
    for file,h in read(d/'done.json')['files'].items():require(sha(d/file)==h,(d,file))
def collect(base,seed,arm,out,loads,checklist):
    d=base/str(seed)/arm
    verify_archive(d)
    v=read(d/'validation.json');q=read(d/'task.json');m=CFG['methods'].get(arm,'sa')
    md=d.parent/m;assign=read(md/'assignment.json');pr=rows(d/'progress.csv');init=next(x for x in pr if x['stage']=='initial')
    z=arm.startswith('D')
    require(q['labels_sha256']==sha(md/'labels.in') and q['input_sha256']==sha(NET)==v['source_sha256'] and q['catalog']['locked']==0,'lineage')
    require(v['geometry_sha256']==sha(d/'routes.json') and q['allow_crossings']==(not z),'validation source')
    k=read(d/'retention.json') if v['passed'] else {}
    cert=out/'witnesses'/f'{seed}_{arm}.json'
    if not cert.exists() or read(cert)['geometry_sha256']!=v['geometry_sha256']:write(cert,inspect_board(d))
    cv=read(cert)
    ch=rows(d/'channels.csv');ev=rows(d/'events.csv')
    evals=rows(d/'evaluations.csv');n=len(evals)
    require(n==int(pr[-1]['calls']) and n==(n if arm=='D0' else CFG['factorial_dp' if z else 'allow_dp']) and all(int(x['call'])==j for j,x in enumerate(evals,1)),('budget',seed,arm))
    if z and arm!='D0':
        require(q['start_sha256']==sha(d.parent/'D0'/'final.moves') and q['catalog']['sha256']==read(d.parent/'D0'/'task.json')['catalog']['sha256'],'shared start')
    if v['passed']:
        require(v['routed']==1024 and not v['violations'] and not v['unresolved'] and v['crossings']==len(ev)==int(pr[-1]['crossings']),'observed coverage')
        require((not z or not ev)and v['transitions']==counts(ch,'transitions') and counts(ch,'crossing_incidence')==2*len(ev),'metric reconciliation')
        require(abs(sumf(ch,'length_mm')/1000-v['length_m'])<1e-10,'length')
    if not z:
        require(not any(x['reason']=='lead_or_height'for x in evals),'eligibility')
    checklist.append(dict(seed=seed,source_arm=arm,passed=int(v['passed']),routed=v['routed'],crossings=v['crossings'],violations=v['violations'],unresolved=v['unresolved'],missing=v['missing'],unpriced=v['unpriced_routes'],uncertain_components=v.get('unconverged'),unresolved_optical=v.get('unresolved_optical'),guarded=v.get('guarded'),max_step_um=v['max_step_um'],max_gap_mm=v['max_gap_mm'],max_tangent_error=v['max_tangent_error'],evaluations=n,net_sha256=sha(NET),catalog_sha256=q['catalog']['sha256'],label_sha256=q['labels_sha256'],parent_moves_sha256=q.get('start_sha256'),geometry_sha256=sha(d/'routes.json'),validation_sha256=sha(d/'validation.json'),raw_directory=rel(d)))
    lab=rows(md/'labels.csv')
    if arm.startswith('B'):
        by=Counter(int(x['longest_flat_level']) for x in rows(d/'label_retention.csv')) if v['passed'] else Counter()
        e=Counter(int(x['z_um']) for x in ev)
        for j,h in enumerate(assign['layer_load']):
            loads.append(dict(arm=arm,seed=seed,level=j,height_um=j*50-325,assigned=h,actual_longest_flat=by[j],events=e[j*50-325],passed=int(v['passed'])))
    result={}
    for kind in SCOPE:
        in_scope=lambda i:kind=='all' or REL[int(i)]==kind
        sub=[a for a in ch if in_scope(a['route_id'])]
        logs=[a for a in evals if in_scope(a['route_id'])]
        evt=[a for a in ev if in_scope(a['route_a']) or in_scope(a['route_b'])]
        n0=len(sub);pairs={(a['route_a'],a['route_b'])for a in evt}
        res=dict(passed=int(v['passed']),routed=n0,source_arm=arm)
        if v['passed']:
            loss=getnums(sub,'loss_db');length=sumf(sub,'length_mm')
            res.update(crossings=len(evt),crossing_pairs=len(pairs),max_crossings=max(int(a['crossing_incidence'])for a in sub),mean_crossings=counts(sub,'crossing_incidence')/n0,transitions=counts(sub,'transitions'),max_transitions=max(int(a['transitions']) for a in sub),length_m=length/1000,mean_length_mm=length/n0,mean_loss_db=avg(loss) if len(loss)==n0 else None)
            for name in ('min_clearance_um','global_min_including_crossings_um','min_radius_mm'):res[name]=cv['groups'][kind][name]
            require(cv['groups'][kind]['crossing_events_incident']==len(evt),'event certificate')
            for name in ('short_s','inclined','through','ordinary','unconverged','guarded','unresolved_optical'):res[name]=counts(sub,name)
        if not z:
            res.update(geometry_feasible_rate=counts(logs,'feasible')/len(logs),candidate_evaluations=len(logs),feasible_candidates=counts(logs,'feasible'),distinct_route_key_level=len(set((a['route_id'],a['key'],a['level']) for a in logs)),prefilter_skips=counts(logs,'prefilter_skips'),conventional_evaluations=sum(a['family']=='0' for a in logs))
        if kind=='all':
            extra=read(d.parent/'D0'/'task.json')['elapsed_s'] if z and arm!='D0' else 0
            res.update(predicted_conflicts=assign['final_score'],body_label_match=k.get('movable_body_match_fraction'),flat_label_match=k.get('movable_flat_length_match'),routing_s=q['elapsed_s'],routing_with_construction_s=q['elapsed_s']+extra,assignment_s=assign['assignment_s'],validation_s=v['validation_s'],dp_calls=n if z else 0,initial_routed=int(init['routed']),initial_crossings=int(init['crossings']),initial_transitions=int(init['transitions']),violations=v['violations'],unresolved=v['unresolved'],unpriced_routes=v['unpriced_routes'])
            if z:
                ct=rows(d/'counts.csv')[0];res.update(joint_attempts=int(ct['multi_attempted']),joint_accepted=int(ct['multi_committed']),rollbacks=int(ct['rolled_back']),passive_repair_calls=sum(a['route_id']!=a['leader']for a in logs),ejected=int(ct['ejected']))
            if arm.startswith('B'):
                res.update(assignment_initial=assign['initial_score'] if m!='greedy' else None,best_iteration=assign['best_iteration'] if m=='sa'else None)
        result[kind]=res
    return result
METRICS='crossings crossing_pairs mean_crossings max_crossings transitions max_transitions length_m mean_length_mm mean_loss_db min_clearance_um min_radius_mm geometry_feasible_rate routing_s routing_with_construction_s body_label_match predicted_conflicts'.split()
def summarize(R,panels):
    means=[];pairs=[];details=[]
    for group,x in zip('ABCD',panels):
        for (arm,kind),a in groups(x,['arm','relation']).items():
            valid=[row for row in a if row['passed']]
            b=dict(panel=group,arm=arm,relation=kind,requested=len(a),valid=len(valid))
            for k in METRICS:
                u=getnums(valid,k);b[k]=avg(u);b[k+'_sd']=st.stdev(u) if len(u)>1 else None
            means.append(b)
        contrasts={'A':[('A1','A0'),('A2','A1'),('A3','A2'),('A3','A0')],'B':[('B3',f'B{j}')for j in range(3)],'C':[(f'C{j}_ON',f'C{j}_OFF')for j in range(1,6)],'D':[('D1','D0'),('D2','D0'),('D3','D0'),('D4','D0'),('D2','D1'),('D4','D3'),('D3','D1'),('D4','D2')]}[group]
        for kind in (SCOPE if group=='C' else ['all']):
            for later,early in contrasts:
                idx={(u['arm'],u['seed']):u for u in x if u['relation']==kind and u['passed']}
                for k in METRICS:
                    vs=[]
                    for seed in CFG['seeds']:
                        b=idx.get((early,seed),{}).get(k);a=idx.get((later,seed),{}).get(k)
                        if a is None or b is None:continue
                        vs.append((b,a))
                        details.append(dict(panel=group,relation=kind,contrast=later+'-'+early,seed=seed,metric=k,before=b,after=a,delta=a-b))
                    if not vs:continue
                    u=[a-b for b,a in vs];n=len(u);m=avg(u);base=avg([b for b,a in vs]);se=st.stdev(u)/math.sqrt(n) if n>1 else None
                    h=float(t.ppf(.975,n-1))*se if n>1 else None
                    pairs.append(dict(panel=group,relation=kind,contrast=later+'-'+early,metric=k,n=n,before=base,after=avg([a for b,a in vs]),delta=m,relative_change=m/base if base else None,sd=st.stdev(u) if n>1 else None,ci95_lo=m-h if h is not None else None,ci95_hi=m+h if h is not None else None,lower=sum(y<0 for y in u),tie=u.count(0),higher=sum(y>0 for y in u)))
    table(R/'Group_Means.csv',means);table(R/'Paired_Differences.csv',pairs);table(R/'Paired_By_Seed.csv',details)
def window_tables(base,out):
    allrows=[]
    for seed in CFG['seeds']:
        d=base/str(seed)/'W'
        verify_archive(d);w=rows(d/'windows.csv');p=read(d/'task.json');require(p['parent_sha256']==sha(d.parent/'B3'/'routes.json') and len(w)==3072 and p['calls']==10240,'stationary control')
        for (code,kind),a in groups(w,['contrast','relation']).items():
            row=dict(seed=seed,contrast=code,relation=kind,windows=len(a))
            for name in ('eligible','feasible_extra','improved_equal','improved_nested','displaced_loss'):row[name]=counts(a,name)
            for name in ('incidence','lifts','mm'):
                for group in ('base','equal','nested'):
                    row[group+'_'+name]=sumf(a,group+'_'+name)/len(a)
            allrows.append(row)
    table(out/'Stationary_Controls.csv',allrows)
def main():
    p=argparse.ArgumentParser();p.add_argument('campaign',nargs='?',default='formal');p.add_argument('--out',type=Path,default=DATA);p.add_argument('--partial',action='store_true');p.add_argument('--windows',action='store_true')
    a=p.parse_args();base=RESULTS/a.campaign;out=ensure(a.out)
    if a.windows:window_tables(base,out);return
    panels=[[]for i in range(4)];loads=[];checks=[];history=[]
    for seed in CFG['seeds']:
        res={}
        for method in CFG['methods'].values():verify_archive(base/str(seed)/method)
        z=base/str(seed)
        for j in ('random','greedy','sa'):
            require(read(z/j/'assignment.json')['layer_load']==read(z/'symmetric/assignment.json')['layer_load'],'load match')
        require([x['assigned_layer']for x in rows(z/'random/labels.csv')]==[x['start_layer'] for x in rows(z/'sa/labels.csv')],'SA origin')
        for row in rows(z/'sa/history.csv.gz'):
            if int(row['iteration'])%500==0:history.append(dict(seed=seed,**row))
        for arm in CFG['banks']:
            if arm=='W':continue
            d=z/arm
            if not (d/'done.json').exists():
                if a.partial:continue
                raise ValueError('missing '+str(d))
            f=out/'derived'/f'{seed}_{arm}.json'
            if f.exists():
                data=read(f)
                require(data['done']==sha(d/'done.json')and data['code']==sha(Path(__file__)),'refresh derived cache')
                res[arm]=data['result'];loads.extend(data['loads']);checks.append(data['check'])
            else:
                n=len(loads);res[arm]=collect(base,seed,arm,out,loads,checks)
                write(f,dict(code=sha(Path(__file__)),done=sha(d/'done.json'),result=res[arm],loads=loads[n:],check=checks[-1]))
            print(seed,arm,res[arm]['all']['passed'],flush=True)
        for j,arms in enumerate(ARMS):
            for arm in arms:
                ref=CFG['aliases'].get(arm,arm)
                if ref not in res:continue
                for kind in (SCOPE if j==2 else ['all']):
                    r=dict(arm=arm,seed=seed,relation=kind,**res[ref][kind])
                    if j==0 and kind=='all':r['routing_s']=r['routing_with_construction_s']
                    panels[j].append(r)
    if a.partial:return
    for name,x in zip(NAMES,panels):
        table(out/(name+'.csv'),[u if name==NAMES[2] else {k:v for k,v in u.items()if k!='relation'} for u in x])
    table(out/'Layer_Loads.csv',loads);table(out/'Annealing_500.csv',history);table(out/'Validation_Index.csv',checks)
    summarize(out,panels)
    if all((base/str(s)/'W/done.json').exists() for s in CFG['seeds']):window_tables(base,out)
    print('Final boards',len(checks),'passed',sum(a['passed']for a in checks),'rows',[len(x)for x in panels])
if __name__=='__main__':main()
