"""Equal-budget US vs Q. Actual curve checks include the sign of every L."""
from analyze_layer import *
from run_priority import REF
from math import degrees,pi
def curves(p,arm,seed):
    routes=read(p)['routes']
    out=[]
    for r in routes:
        i=int(r['route_id'])-1
        if family_code[i]!='A':continue
        ps=[p for f in r['parts']if f['kind']=='flat'for p in f['primitives']]
        ar=[p for p in ps if p['kind']=='arc']
        require(all(abs(p['radius']-15)<1e-6 for p in ar),'R15')
        sweeps=[float(p['sweep']) for p in ar]
        simple=len(ar)==1
        if simple:
            require(abs(abs(sweeps[0])-pi/2)<1e-7,'quarter L')
            require(all(min(abs(x-y)for x,y in zip(p['p0'],p['p1']))<1e-6 for p in ps if p['kind']=='line'),'oblique')
        out.append(dict(arm=arm,seed=seed,route_id=i+1,corner=tag[i],arcs=len(ar),single_L=int(simple),left_L=int(simple and sweeps[0]>0),right_L=int(simple and sweeps[0]<0),sweeps_deg='|'.join(str(degrees(a))for a in sweeps),radius_mm=ar[0]['radius']))
    require(len(out)==400,'adjacent')
    return out
def arm_data(s,a):
    root=RESULTS/'pilot' if s==20270101 else REF if a=='US' else RESULTS
    d=root/str(s)/a
    config=read(d/'task.json');v=read(d/'validation.json')
    require(v['complete'] and v['passed'] and v['routed']==1024 and v['geometry_sha256']==sha(d/'routes.json') and v['ports_checked']==2048,'full board')
    require(config['calls']==10240 and config['flags']==flags('S') and config['catalog']['sha256']==read(REF/'shared/US/catalog.json')['sha256'],'US')
    require(config['labels_sha256']==sha(d.parent/'labels_K/labels.in'),'K')
    ev=rows(d/'events.csv');cs=rows(d/'channels.csv')
    sh=curves(d/'routes.json',a,s)
    choices=rows(d/'routes_choices.csv');ledger=rows(d/'evaluations.csv')
    pack=[(int(r['route_id']),int(r['slot']),int(r['requested_key']))for r in ledger if r['stage']=='pack']
    require(len(ledger)==10240 and len(pack)==6144 and len(ev)==v['verified_strict_events']==v['crossings'],'ledger')
    first={int(r['route_id']):r for r in ledger if r['stage']=='pack' and r['slot']=='0'}
    for e in sh:
        i=e['route_id'];require(first[i]['key']=='0','initial L')
        require(e['single_L']==int(choices[i-1]['key']=='0'),'chosen L')
        e.update(first_ok=int(first[i]['feasible']),first_reason=first[i]['reason'],short_S=int(cs[i-1]['short_s']!='0'),length_mm=float(cs[i-1]['length_mm']),incidence=int(cs[i-1]['crossing_incidence']))
    counts=Counter()
    for e in ev:
        i,j=int(e['route_a'])-1,int(e['route_b'])-1
        k=group(i,j);counts[k]+=1
        if k=='AA':
            counts['AA_same_corner' if tag[i]==tag[j] else 'AA_mixed_corner']+=1
            if max(int(cs[i]['arcs']),int(cs[j]['arcs']))>1:counts['AA_with_detour']+=1
        if not A[i,j]:counts['not_interleaved']+=1
    fields='OO AO OU AA AU UU AA_same_corner AA_mixed_corner AA_with_detour not_interleaved'.split()
    b=dict(arm=a,seed=s,passed=v['passed'],routed=v['routed'],events=len(ev),pairs=v['crossing_pairs'],mean_incidence=2*len(ev)/1024,max_incidence=max(int(x['crossing_incidence'])for x in cs),
           **{k:counts[k]for k in fields},**{k:sum(r[k]for r in sh)for k in ('single_L','left_L','right_L','short_S','first_ok')},
           other_3Q=sum(r['arcs']==3 and not r['short_S']for r in sh),adjacent_mean_mm=statistics.mean(r['length_mm'] for r in sh),
           target_changed=sum(r['assigned']!=r['used']for r in choices),calls=len(ledger),pack_calls=len(pack),
           rescue_calls=sum(r['stage']=='rescue'for r in ledger),unique_trials=len({(r['route_id'],r['key'],r['level'])for r in ledger}),feasible_trials=sum(int(r['feasible'])for r in ledger),
           **{k:v[k]for k in 'transitions length_m min_radius_mm max_step_um min_clearance_um min_angle_deg violations unresolved unpriced_routes unconverged mean_loss_db'.split()},
           elapsed_s=config['elapsed_s'],pack_sha256=key(pack),labels_sha256=config['labels_sha256'],geometry_sha256=sha(d/'routes.json'),verify_sha256=sha(d/'validation.json'),validation=ref(d/'validation.json'))
    return b,sh

def report():
    old=curves(OLD/'E5_joint_repair_final/routes_l3d.json','E5_seed11',11)
    require(sum(r['left_L']for r in old)==sum(r['right_L']for r in old)==200,'legacy signs')
    table(OUT/'historical_adjacent.csv',old)
    ps=[];rs=[];final=[];trial=[]
    for s in [20270101]+CFG['seeds']:
        u,first=arm_data(s,'US');q,second=arm_data(s,'Q')
        require(u['labels_sha256']==q['labels_sha256'] and u['pack_sha256']==q['pack_sha256'],'alignment')
        if s==20270101:
            trial.extend([u,q]);continue
        for i,j in zip(first,second):
            require(i['route_id']==j['route_id'],'paired route')
        final.extend([u,q])
        rs.extend(first+second)
        fields='events pairs AA OO AO AU OU UU AA_with_detour AA_mixed_corner not_interleaved single_L left_L right_L short_S other_3Q first_ok target_changed transitions length_m mean_loss_db adjacent_mean_mm'.split()
        ps.append(dict(control='US',treatment='Q',seed=s,events_before=u['events'],events_after=q['events'],reduction=u['events']-q['events'],relative_reduction=1-q['events']/u['events'],
                       became_L=sum(i['single_L']<j['single_L']for i,j in zip(first,second)),lost_L=sum(i['single_L']>j['single_L']for i,j in zip(first,second)),
                       **{'delta_'+k:q[k]-u[k]for k in fields}))
    table(OUT/'priority_boards.csv',final)
    table(OUT/'priority_pilot.csv',trial)
    table(OUT/'priority_means.csv',summary(final,['arm']))
    table(OUT/'priority_pairs.csv',ps)
    table(OUT/'priority_adjacent.csv',rs)
    avg=summary(ps,['control','treatment'])[0];df=[x['reduction']for x in ps]
    avg.update(reduction_fraction=avg['reduction']/avg['events_before'],wins=sum(k>0 for k in df),min_reduction=min(df),max_reduction=max(df),sd_reduction=statistics.stdev(df))
    table(OUT/'priority_pair_mean.csv',[avg])
    table(OUT/'priority_manifest.csv',[dict(path=ref(p),sha256=sha(p))for p in [BASE/'run_priority.py',BASE/'priority_report.py',BASE/'02_Router/priority.py',BASE/'02_Router/permitted.py',REF.parent/'family_v2.py',REF/'shared/US/catalog.json',RESULTS/'shared/US/catalog.json']])
    print(avg)
if __name__=='__main__':report()

