"""Descriptive result tables from recorded crossing events, route IDs and accepted selections."""
from wg import *
from design import *
from effects import describe
import statistics,math,netlist,layers
from collections import Counter,defaultdict
from itertools import pairwise

def pooled(out,name,records,keys,metrics):
    if not records:return
    table(out/(name+'.csv'),records)
    merged=[];buckets=defaultdict(list)
    for r in records:buckets[tuple(r[k] for k in keys)].append(r)
    for label,items in buckets.items():
        for m in metrics.split():
            values=[v[m]for v in items if v.get(m)!=None]
            if values:merged.append(dict(**dict(zip(keys,label)),metric=m,**describe(values)))
    table(out/(name+'_stats.csv'),merged)

def crossing_results(root,out,seeds):
    pairs=[];byangle=[];profiles=[];top=layers.graph(netlist.load())
    cut=[5,10,20,30,45,60,75,90]
    for seed in seeds:
        for tag in PERMITTED:
            d=root/str(seed)/tag
            lab=root/'shared/symmetric' if tag=='B0' else d.parent/('random' if tag=='B1'else 'greedy'if tag=='B2'else'sa')
            heights={int(x['route_id']):int(x['assigned_um'])for x in rows(lab/'labels.csv')}
            score=read(lab/'assignment.json')['final_score']
            for stage,path in [('initial',d/'initial'),('final',d)]:
                if not(path/'validation.json').exists() or not read(path/'validation.json')['passed']:continue
                items=rows(path/'events.csv');unique=set();tagged=set();on_label=set()
                inside=0;off=0;angles=[];charges=[];other=0
                for r in items:
                    i,j=sorted([int(r['route_a']),int(r['route_b'])])
                    angles.append(float(r['angle_deg']));charges.append(2*float(r['per_arm_db']))
                    unique.add((i,j))
                    if heights[i]==heights[j] and top[i-1,j-1]:
                        tagged.add((i,j));inside+=1
                        if int(r['z_um'])==heights[i]:on_label.add((i,j))
                    elif heights[i]!=heights[j]:off+=1
                    else:other+=1
                labelling=dict(seed=seed,arm=tag,stage=stage,run_id=path.relative_to(root).as_posix())
                pairs.append(dict(**labelling,score=score,events=len(items),pairs=len(unique),tagged_events=inside,matched_pairs=len(tagged),missed_pairs=len(unique-tagged),unrealized_pairs=score-len(tagged),on_assigned_plane=len(on_label),different_label_events=off,nonalternating_same_label=other,matched_fraction_of_score=len(tagged)/score if score else None,tagged_fraction_of_events=inside/len(items)if items else None))
                total=math.fsum(charges)
                profiles.append(dict(**labelling,events=len(items),min_angle_deg=min(angles,default=None),median_angle_deg=statistics.median(angles)if angles else None,events_lt10=sum(x<10 for x in angles),events_lt20=sum(x<20 for x in angles),events_90=sum(abs(x-90)<1e-9 for x in angles),mean_charge_per_arm_db=total/2/len(items) if items else None,mean_crossing_db=total/1024,mean_lt10_db=math.fsum(y for x,y in zip(angles,charges) if x<10)/1024,mean_lt20_db=math.fsum(y for x,y in zip(angles,charges) if x<20)/1024))
                for lo,hi in pairwise(cut):
                    costs=[y for x,y in zip(angles,charges)if lo<=x and (x<hi or hi==90)]
                    byangle.append(dict(**labelling,from_deg=lo,to_deg=hi,include_upper=int(hi==90),events=len(costs),fraction_events=len(costs)/len(items)if items else None,mean_crossing_db=math.fsum(costs)/1024,fraction_crossing_loss=math.fsum(costs)/total if total else None))
    pooled(out,'Topology_realization',pairs,['arm','stage'],'score events pairs tagged_events matched_pairs missed_pairs unrealized_pairs on_assigned_plane different_label_events nonalternating_same_label matched_fraction_of_score tagged_fraction_of_events')
    pooled(out,'Crossing_angle',profiles,['arm','stage'],'events min_angle_deg median_angle_deg events_lt10 events_lt20 events_90 mean_charge_per_arm_db mean_crossing_db mean_lt10_db mean_lt20_db')
    pooled(out,'Angle_bins',byangle,['arm','stage','from_deg','to_deg','include_upper'],'events fraction_events mean_crossing_db fraction_crossing_loss')

def selection_results(root,out,seeds):
    samples=[];details=[];effect=[];sources=[]
    for s in seeds:
        p=root/str(s);d=p/'library'
        if not(d/'done.json').exists():continue
        opts=rows(d/'options.csv.gz')
        def category(a):
            source=a['sources'].split('|')
            if all(r.endswith('_opt') for r in source):return 'opt_only'
            if any(r.endswith('_opt') for r in source):return 'shared_opt'
            if any(r.endswith('_len') for r in source):return 'geometric_pool'
            return 'accepted_stages'
        hist=Counter(category(r)for r in opts)
        trials=Counter(r['style'] for r in rows(d/'trials.csv.gz'))
        local=read(d/'conflicts.json')
        samples.append(dict(seed=s,n_options=len(opts),conflicts=local['edges'],unresolved=local['unresolved'],feasible_length=trials['len'],feasible_optical=trials['opt'],exclusive_optical=hist['opt_only'],shared_optical=hist['shared_opt'],geometric_pool=hist['geometric_pool'],accepted_stages=hist['accepted_stages']))
        for a in DII:
            full=p/'fresh'/a;geo=p/'geometric'/a
            if not (full/'validation.json').exists():continue
            chosen=rows(full/'chosen.csv');columns=[opts[int(r['column'])]for r in chosen];h=Counter(category(v)for v in columns)
            counts=Counter(r for v in columns for r in v['sources'].split('|'))
            for src,n in sorted(counts.items()):sources.append(dict(arm=a,seed=s,source=src,selected_columns=n))
            details.append(dict(arm=a,seed=s,exclusive_optical=h['opt_only'],shared_optical=h['shared_opt'],geometric_pool=h['geometric_pool'],accepted_stages=h['accepted_stages'],n_chosen=len(chosen)))
            if not (geo/'validation.json').exists():continue
            u=read(full/'validation.json');v=read(geo/'validation.json')
            if not u['passed']or not v['passed']:continue
            if a=='D7' and abs(v['max_loss_db']-read(geo/'solver.json')['peak_cap_db'])>=1.e-9:continue
            changes={k:u[k]-v[k]for k in ('transitions','length_m','mean_loss_db','p95_loss_db','max_loss_db','mean_planar_db','mean_vertical_db','mean_spatial_db','mean_propagation_db')}
            effect.append(dict(arm=a,seed=s,comparison='new_minus_geometric',exclusive_optical=h['opt_only'],options_added=hist['opt_only'],same_transition_budget=int(u['transitions']==v['transitions']),**changes))
    pooled(out,'Optical_columns',samples,[],'n_options conflicts unresolved feasible_length feasible_optical exclusive_optical shared_optical geometric_pool accepted_stages')
    pooled(out,'Selection_origin',details,['arm'],'exclusive_optical shared_optical geometric_pool accepted_stages')
    if sources:table(out/'Origin_overlap.csv',sources)
    pooled(out,'Proposal_effect',effect,['arm'],'exclusive_optical options_added same_transition_budget transitions length_m mean_loss_db p95_loss_db max_loss_db mean_planar_db mean_vertical_db mean_spatial_db mean_propagation_db')

def run(root,out,seeds):
    crossing_results(root,out,seeds)
    selection_results(root,out,seeds)
