"""Exact decomposition of event files. Never uses legacy or previous plans for solving."""
from study import *
from collections import Counter
import math,statistics,itertools,numpy as np
import layers,family
PREV=BASE.parents[1]/'Fig5_ReDesign_20270101'
FORMAL=PREV/'08_Results/formal'
HIST=PREV/'audit'
OLD=BASE.parents[1]/'OpticalWaveguideRouter2D/experiments/COLD_START_20_HEIGHT_1024/04_initial_3d_and_e5_repair/nonc4_programme'
OUT=ensure(BASE/'analysis')
relations=dict(same='U',adjacent='A',opposite='O')
rr=netlist.load();A=layers.graph(rr);W=np.load(RESULTS/'shared/projection.npy')
family_code=[relations[r['relation']] for r in rr]
tag=[family.family(r)for r in rr]
zc,_,_,fixed=family.plan(rr)
def ref(x):
    try:return x.relative_to(BASE).as_posix()
    except ValueError:return '../../'+x.relative_to(BASE.parents[1]).as_posix()
def group(i,j):
    return ''.join(sorted([family_code[i],family_code[j]]))
def summarize_one(arm,seed):
    isold=seed is None
    oldcontrol=arm in ('B0','B1','B2','B3','C1')
    if isold:
        d=HIST/'revalidation'/arm
        meta=next(row for row in rows(HIST/'historical_boards.csv')if row['board']==arm)
        geo=BASE.parents[1]/meta['file']
        raw=read(geo)['routes']
        bodies={r['route_id']:max((p for p in r['parts'] if p['kind']=='flat'),key=lambda p:sum(math.dist(q['p0'],q['p1'])for q in p['primitives']))['z_mm'] for r in raw}
        z=np.array([round((bodies[i+1]+.325)*20) for i in range(1024)])
        z2=z.copy()
        if arm=='E5_seed11':
            orig=rows(OLD/'E3_family_pure_sa_seed11/assignment_1024.csv')
            require(all((int(o['route_id'])==i+1 and int(z[i])==round((float(o['target_z_mm'])+.325)*20)) for i,o in enumerate(orig)),'history body')
            require(all(z[i-1]==v for i,v in fixed.items()),'U mismatch')
            require(all(family_code[i]=='U' or z[i] in family.ALLOC[tag[i]] for i in range(1024)),'family mismatch')
        method='legacy';s={};ev=[];task={};pre=[];starting=None
    else:
        d=(FORMAL if oldcontrol else RESULTS)/str(seed)/arm;geo=d/'routes.json'
        method=CFG['methods'].get(arm,'sa') if oldcontrol else 'labels_'+arm
        ld=d.parent/method
        labels=rows(ld/'labels.csv');choices=rows(d/'routes_choices.csv')
        z=np.array([int(x['assigned_layer'])for x in labels]);starting=np.array([int(x['start_layer'])for x in labels])
        z2=np.array([int(x['used'])for x in choices]);s=read(ld/'assignment.json')
        require(s['labels_sha256']==key(z.tolist()),'labels')
        require(len(choices)==1024 and all(int(c['route_id'])==i+1 and int(c['assigned'])==z[i] for i,c in enumerate(choices)),'ids')
        task=read(d/'task.json');require(task['labels_sha256']==sha(ld/'labels.in'),'input hash')
        bank='S' if arm=='C1' else 'T'
        require(task['flags']==flags(bank),'flags')
        require(task['catalog']['sha256']==read((FORMAL if bank=='S' else RESULTS)/'shared'/bank/'catalog.json')['sha256'],'bank')
        ev=rows(d/'evaluations.csv')
        require(task['calls']==len(ev)==10240 and all(int(x['call'])==k+1 for k,x in enumerate(ev)),'ledger')
        pre=[(int(x['route_id']),int(x['slot']),int(x['requested_key'])) for x in ev if x['stage']=='pack']
        require(len(pre)==6144,'pack')
        if s['method']=='sa':require(s['iterations']==60000 and s['temperature_start']==6 and s['temperature_end']==.03,'SA')
        require(s['final_score']==int((W if arm in ('G','X') else A)[z[:,None]==z].sum()//2),'recomputed objective')
    v=read(d/'validation.json');events=rows(d/'events.csv');cs=rows(d/'channels.csv')
    require(v['geometry_sha256']==sha(geo) and v['passed'] and v['ports_checked']==2048 and v['source_sha256']==sha(NET),'integrity')
    require(len(events)==v['verified_strict_events']==v['crossings'],'event count')
    groups={k:Counter() for k in ('OO','AO','OU','AA','AU','UU')}
    pairs=Counter()
    for e in events:
        a,b=sorted([int(e['route_a'])-1,int(e['route_b'])-1])
        k=group(a,b);u=groups[k]
        u['events']+=1;pairs[a,b]+=1
        if A[a,b]:u['interleaved_events']+=1
        else:u['not_interleaved_events']+=1
        if z[a]!=z[b]:u['different_target_events']+=1
        if z[a]!=z2[a] or z[b]!=z2[b]:u['retargeted_events']+=1
        h=round((float(e['z_um'])+325)/50)
        if h!=z2[a] or h!=z2[b]:u['off_body_events']+=1
    for (a,b),n in pairs.items():
        u=groups[group(a,b)]
        u['pairs']+=1;u['extra_events']+=n-1
        if n>1:u['multi_event_pairs']+=1
        if A[a,b]:u['interleaved_pairs']+=1
        else:u['not_interleaved_pairs']+=1
    require(len(pairs)==v['crossing_pairs'],'pairs')
    fields='events pairs interleaved_events not_interleaved_events extra_events multi_event_pairs interleaved_pairs not_interleaved_pairs different_target_events retargeted_events off_body_events'.split()
    data=dict(arm=arm,seed=seed,scope='historical_selected' if isold else 'previous' if oldcontrol else 'rerun',
              passed=v['passed'],routed=v['routed'],method=s.get('method',method),iterations=s.get('iterations'),initial_score=s.get('initial_score'),
              chord_prediction=int(A[z[:,None]==z].sum()//2),projection_proxy=int(W[z[:,None]==z].sum()//2),after_retarget_chord=int(A[z2[:,None]==z2].sum()//2),
              after_retarget_projection=int(W[z2[:,None]==z2].sum()//2),**{x:sum(y[x] for y in groups.values())for x in fields},
              **{g:y['events']for g,y in groups.items()},mean_incidence=2*len(events)/1024,max_incidence=max(int(x['crossing_incidence'])for x in cs),
              target_changed=sum(int(i!=j) for i,j in zip(z,z2)),U_changed=sum(int(i!=j and t=='U')for i,j,t in zip(z,z2,family_code)),
              calls=task.get('calls'),pack_calls=len(pre) if ev else None,rescue_calls=sum(x['stage']=='rescue'for x in ev)if ev else None,improve_calls=sum(x['stage']=='improve'for x in ev)if ev else None,
              unique_trials=len({(x['route_id'],x['key'],x['level'])for x in ev}) if ev else None,feasible_trials=sum(int(x['feasible'])for x in ev)if ev else None,
              **{k:v[k]for k in 'transitions length_m min_radius_mm max_step_um min_clearance_um min_angle_deg violations unresolved unpriced_routes'.split()},
              mean_loss_db=v.get('mean_loss_db'),total_crossing_db=v.get('total_crossing_db'),mean_crossing_db=v.get('mean_crossing_db'),
              mean_propagation_db=v.get('mean_propagation_db'),mean_planar_db=v.get('mean_planar_db'),mean_vertical_db=v.get('mean_vertical_db'),
              mean_angle_deg=statistics.mean(float(e['angle_deg']) for e in events),low_angle_lt_10=sum(float(e['angle_deg'])<10 for e in events),
              low_angle_lt_20=sum(float(e['angle_deg'])<20 for e in events),low_angle_lt_30=sum(float(e['angle_deg'])<30 for e in events),
              crossing_db_per_event=math.fsum(2*float(e['per_arm_db'])for e in events)/len(events),unconverged=v.get('unconverged'),
              routing_s=task.get('elapsed_s'),assignment_s=s.get('assignment_s'),labels_hash=key(z.tolist()),start_hash=key(starting.tolist())if starting is not None else None,
              loads_hash=key(np.bincount(z,minlength=20).tolist()),requested_pack_hash=key(pre)if pre else None,
              geometry_hash=sha(geo),validation_hash=sha(d/'validation.json'),events_hash=sha(d/'events.csv'),geometry=ref(geo),validation=ref(d/'validation.json'))
    layers_out=[]
    for i in range(20):
        orig=Counter(t for t,h in zip(tag,z) if h==i)
        fin=Counter(t for t,h in zip(tag,z2) if h==i)
        layers_out.append(dict(arm=arm,seed=seed,level=i,z_um=i*50-325,target_count=sum(orig.values()),actual_count=sum(fin.values()),
                               target_groups=' '.join(f'{t}={n}'for t,n in sorted(orig.items())),actual_groups=' '.join(f'{t}={n}'for t,n in sorted(fin.items()))))
    grouped=[dict(arm=arm,seed=seed,pair=g,**{x:y[x]for x in fields})for g,y in groups.items()]
    return data,grouped,layers_out
def summary(rows,by):
    ans=[]
    for group in dict.fromkeys(tuple(u[f]for f in by)for u in rows):
        xs=[r for r in rows if tuple(r[f]for f in by)==group]
        row=dict(zip(by,group),n=len(xs))
        for k in xs[0]:
            if k in by or k in ('seed','passed'):continue
            if all(type(r[k])in(int,float)for r in xs):row[k]=statistics.mean(r[k]for r in xs)
        if 'events'in row:
            row['events_sd']=statistics.stdev(r['events']for r in xs)if len(xs)>1 else None
        ans.append(row)
    return ans
def analyze(arms):
    boards=[];groups=[];loads=[]
    for arm in ['Cold_OFF','Cold_ON','E5_seed11']+arms:
        for seed in (CFG['seeds'] if arm in arms else [None]):
            b,g,l=summarize_one(arm,seed);boards.append(b);groups.extend(g);loads.extend(l)
        print(arm,flush=True)
    lookup={(b['arm'],b['seed']):b for b in boards}
    paired=[]
    for x,y in [('B0','B3'),('B0','X'),('B1','B3'),('B3','X'),('B2','G'),('B1','X'),('G','X'),('B3','C1'),('K0','K'),('B1','K0'),('B3','K'),('X','K')]:
        if x not in arms or y not in arms:continue
        for seed in CFG['seeds']:
            u,v=lookup[x,seed],lookup[y,seed]
            same_loads=(u['loads_hash']==v['loads_hash']);same_pack=u['requested_pack_hash']==v['requested_pack_hash']
            if 'C1' not in (x,y):require(same_pack,'unequal T requests')
            if x in ('K','K0') or y in ('K','K0'):require(same_loads==(x=='K0'and y=='K'),'family loads')
            else:require(same_loads,'capacities')
            if x in ('B1','K0') and y in ('B3','X','K'):require(u['labels_hash']==v['start_hash'],'start')
            if x=='B3' and y=='X':require(u['start_hash']==v['start_hash'],'paired start')
            paired.append(dict(control=x,treatment=y,seed=seed,identical_target_loads=same_loads,identical_pack_requests=same_pack,
                               before=u['events'],after=v['events'],reduction=u['events']-v['events'],relative_reduction=(u['events']-v['events'])/u['events'],
                               **{'delta_'+k:v[k]-u[k]for k in 'pairs extra_events target_changed retargeted_events interleaved_events not_interleaved_events transitions length_m mean_loss_db'.split()}))
    ps=summary(paired,['control','treatment'])
    for b in ps:
        diffs=[r['reduction'] for r in paired if r['control']==b['control']and r['treatment']==b['treatment']]
        b.update(sd_reduction=statistics.stdev(diffs),reduction_fraction=b['reduction']/b['before'],improved=sum(k>0 for k in diffs),minimum_reduction=min(diffs),maximum_reduction=max(diffs))
    table(OUT/'boards.csv',boards);table(OUT/'groups.csv',groups);table(OUT/'loads.csv',loads)
    table(OUT/'means.csv',summary(boards,['arm']));table(OUT/'group_means.csv',summary(groups,['arm','pair']))
    table(OUT/'paired.csv',paired);table(OUT/'paired_means.csv',ps)
if __name__=='__main__':analyze(sys.argv[1:] or ['B0','B1','B2','B3','C1','G','X','K0','K'])


