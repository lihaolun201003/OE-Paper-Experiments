"""Decompose observed events and the optical response; no changes to routing."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import *
from collections import defaultdict,Counter
import layers,math,statistics as st
g=layers.graph(netlist.load())
base=RESULTS/(sys.argv[1]if len(sys.argv)>1 else 'formal')
data=ensure(BASE/'diagnostics'/base.name)
agg=[];hist=[];family=[];counter=[];changed=[];loss=[]
for seed in CFG['seeds']:
    dd=base/str(seed)
    for arm,bank in CFG['banks'].items():
        if arm=='W':continue
        d=dd/arm
        if not (d/'done.json').exists():continue
        v=read(d/'validation.json')
        if not v['passed']:continue
        logs=rows(d/'events.csv');ch=rows(d/'channels.csv')
        label=[None]+[int(r['assigned_layer'])for r in rows(dd/CFG['methods'].get(arm,'sa')/'labels.csv')]
        pairs=Counter();diff=[];inter=[];same=[];predicted=[];bins=defaultdict(list)
        for r in logs:
            a,b=int(r['route_a']),int(r['route_b']);pairs[a,b]+=1
            if label[a]==label[b]:
                same.append((a,b))
                if g[a-1,b-1]:predicted.append((a,b))
            if g[a-1,b-1]:inter.append((a,b))
            else:diff.append((a,b))
            theta=float(r['angle_deg']);bins[next(v for v in [10,15,30,45,60,75,90.0001] if theta<v)].append(float(r['per_arm_db']))
        agg.append(dict(seed=seed,arm=arm,events=len(logs),pairs=len(pairs),excess_events=len(logs)-len(pairs),multi_event_pairs=sum(n>1 for n in pairs.values()),max_events_per_pair=max(pairs.values(),default=0),events_on_interleaved=len(inter),events_noninterleaved=len(diff),events_on_same_assigned_label=len(same),events_on_predicted_pairs=len(predicted),predicted_pairs_hit=len(set(predicted)),mean_angle_deg=st.mean(float(r['angle_deg'])for r in logs) if logs else None,mean_event_per_arm_db=st.mean(float(r['per_arm_db'])for r in logs) if logs else None))
        lower=5
        for t in [10,15,30,45,60,75,90.0001]:
            u=bins[t];hist.append(dict(seed=seed,arm=arm,lower_deg=lower,upper_deg=min(t,90),n=len(u),per_arm_db=st.mean(u) if u else None,mean_loss_contribution_db=math.fsum(u)/512))
            lower=t
        loss.append(dict(seed=seed,arm=arm,**{k:v[k]for k in ['mean_propagation_db','mean_planar_db','mean_spatial_db','mean_vertical_db','mean_crossing_db','mean_loss_db','max_loss_db','guarded','unconverged','unresolved_optical','unpriced_routes']}))
        if arm.startswith('D'):continue
        logs=rows(d/'evaluations.csv')
        for fam in range(5):
            tests=[r for r in logs if int(r['family'])==fam]
            family.append(dict(seed=seed,arm=arm,family=fam,offered=len(tests),unique=len(set((r['route_id'],r['level'],r['key'])for r in tests)),valid=sum(int(r['feasible'])for r in tests),fallback=sum(int(r['requested_family'])!=fam for r in tests),retained=sum(int(r['family'])==fam for r in rows(d/'routes_choices.csv'))))
        counter.append(dict(seed=seed,arm=arm,**Counter(r['reason']for r in logs),**Counter(r['stage'] for r in logs)))
        if arm not in ['C1','C2','C3','C4off','C5','A2']:continue
        parent='C4off' if arm=='A2' else 'B3'
        if not (dd/parent/'done.json').exists():continue
        r1=rows(dd/parent/'routes_choices.csv');r2=rows(d/'routes_choices.csv')
        ch0=rows(dd/parent/'channels.csv')
        require([x['assigned']for x in r1]==[x['assigned']for x in r2],'label mismatch')
        changed.append(dict(seed=seed,arm=arm,parent=parent,assigned_changed=0,used_level_changed=sum(a['used']!=b['used']for a,b in zip(r1,r2)),routed_geometry_changed=sum(a['geometry_id']!=b['geometry_id'] for a,b in zip(ch0,ch)),length_on_changed_level_m=math.fsum(float(c['length_mm'])-float(o['length_mm'])for a,b,c,o in zip(r1,r2,ch,ch0)if a['used']!=b['used'])/1000))
for name,items in [('Conflicts',agg),('Angle_Bins',hist),('Loss_Components',loss),('Trial_Families',family),('Rejections',counter),('Label_Drift',changed)]:
    if items:table(data/(name+'.csv'),items)
for arm in ('B0','B1','B2','B3','C1','C2','C3','C5','C4off','A2'):
    items=[r for r in agg if r['arm']==arm]
    if items:print(arm,len(items),{k:round(st.mean(r[k]for r in items),6)for k in list(items[0])[2:]})
