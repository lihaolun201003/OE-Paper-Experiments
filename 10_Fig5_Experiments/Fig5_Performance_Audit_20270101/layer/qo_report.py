"""Fixed exploratory extension. Compare every seed, including regressions."""
from priority_report import *
from check_layer import audit_sources

def extend(seed,arm):
    b,_=arm_data(seed,arm)
    root=RESULTS/'pilot' if seed==20270101 else RESULTS
    d=root/str(seed)/arm
    cs=rows(d/'channels.csv');choices=rows(d/'routes_choices.csv')
    names={(0,0):'O_straight',(2,0):'O_Q2',(2,1):'O_short_S',(4,2):'O_double_S',(4,0):'O_Q4'}
    kinds={};out=[]
    for c in cs:
        i=int(c['route_id'])-1
        if family_code[i]!='O':continue
        k=names[int(c['arcs']),int(c['short_s'])]
        kinds[i]=k
        out.append(dict(arm=arm,seed=seed,route_id=i+1,kind=k,flat_arcs=int(c['arcs']),length_mm=float(c['length_mm']),incidence=int(c['crossing_incidence']),target_changed=int(choices[i]['assigned']!=choices[i]['used'])))
    require(len(out)==256,'opposites')
    cnt=Counter(kinds.values())
    b.update({v:cnt[v]for v in names.values()})
    b.update(O_mean_mm=statistics.mean(x['length_mm']for x in out),O_horizontal_arcs=sum(x['flat_arcs']for x in out),
             O_target_changed=sum(x['target_changed'] for x in out))
    return b,out

def qo_report():
    pairs=[];trial=[];bs=[];cs=[]
    for seed in [20270101]+CFG['seeds']:
        left,before=extend(seed,'Q');right,after=extend(seed,'QO')
        require(left['labels_sha256']==right['labels_sha256'] and left['pack_sha256']==right['pack_sha256'],'candidate alignment')
        if seed==20270101:
            trial.extend([left,right]);continue
        bs.extend([left,right]);cs.extend(before+after)
        fields='events pairs AA OO AO AU OU UU not_interleaved single_L first_ok target_changed transitions length_m mean_loss_db adjacent_mean_mm O_straight O_Q2 O_short_S O_double_S O_Q4 O_mean_mm O_horizontal_arcs O_target_changed'.split()
        pairs.append(dict(control='Q',treatment='QO',seed=seed,before=left['events'],after=right['events'],reduction=left['events']-right['events'],relative_reduction=1-right['events']/left['events'],
                          fewer_arcs=sum(x['flat_arcs']>y['flat_arcs']for x,y in zip(before,after)),more_arcs=sum(x['flat_arcs']<y['flat_arcs']for x,y in zip(before,after)),
                          **{'delta_'+k:right[k]-left[k]for k in fields}))
    avg=summary(pairs,['control','treatment'])[0]
    diffs=[u['reduction']for u in pairs]
    avg.update(reduction_fraction=avg['reduction']/avg['before'],wins=sum(k>0 for k in diffs),min_reduction=min(diffs),max_reduction=max(diffs),sd_reduction=statistics.stdev(diffs))
    table(OUT/'qo_pairs.csv',pairs)
    table(OUT/'qo_boards.csv',bs)
    table(OUT/'qo_means.csv',summary(bs,['arm']))
    table(OUT/'qo_pair_mean.csv',[avg])
    table(OUT/'qo_opposite.csv',cs)
    table(OUT/'qo_pilot.csv',trial)
    table(OUT/'qo_manifest.csv',[dict(path=rel(BASE/p),sha256=sha(BASE/p))for p in ['run_qo.py','qo_report.py','02_Router/priority.py','02_Router/opriority.py','opposite_audit.py']])
    print(avg,flush=True)
if __name__=='__main__':
    audit_sources()
    qo_report()

