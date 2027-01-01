"""Reconcile each exported geometry, all 1024 channels, event pairs and ledgers."""
from replay import *
from collections import Counter,defaultdict
import math,statistics as st
import numpy as np
import layers
RR=netlist.load()
REL={r['route_id']:{'same':'U','opposite':'O','adjacent':'A'}[r['relation']] for r in RR}
G=layers.graph(RR); I,J=np.where(np.triu(G,1))
KIND=['AA','AO','AU','OO','OU','UU']
CORE=['crossings','crossing_pairs','routed','transitions','length_m','short_s','min_radius_mm','min_clearance_um','min_angle_deg','max_step_um','unpriced_routes','mean_loss_db','validation_s']
def energy(h):
    v=np.array([h[i] for i in range(1,1025)],dtype=np.int8)
    return int(np.count_nonzero(v[I]==v[J]))
def digest_t_s():
    summary=[]
    with gzip.open(OUT/'shared/T/bodies.jsonl.gz','rb') as t,gzip.open(OUT/'shared/S/bodies.jsonl.gz','rb') as s:
        for i,(a,b) in enumerate(zip(t,s),1):
            x,y=map(json.loads,[a,b])
            require(x==y[:len(x)] and all(f==0 for f,_ in x) and all(f==1 for f,_ in y[len(x):]),'ordinary options are not preserved')
            summary.append(dict(route_id=i,relation=REL[i],T_ordinary=len(x),S_ordinary=len(x),S_added=len(y)-len(x),preserved_in_order=True))
    require(len(summary)==1024,'coverage');table(BASE/'candidate_inventory.csv',summary)
def file_map(p,k='route_id'):
    rr=rows(p); res={int(r[k]):r for r in rr}
    require(len(rr)==len(res)==1024,'channels')
    return res
def evaluate(arm,seed,p,geom,labels,raw=False):
    v=read(p/'validation.json');info={k:v.get(k) for k in CORE}
    require(v['passed'] and v['routed']==1024 and v['ports_checked']==2048 and v['unresolved']==v['violations']==0,'invalid')
    require(v['geometry_sha256']==sha(geom) and v['source_sha256']==RAW_SHA,'geometry hash')
    actual={x['route_id']:x for x in read(geom)['routes']};chs=file_map(p/'channels.csv')
    h={i:decode(x) for i,x in actual.items()};H=dict(tuple(map(int,x.split())) for x in labels.read_text().splitlines())
    require(len(actual)==len(h)==len(H)==1024,'assignment length')
    if raw:
        require(H==h,'historical decode changed')
    else:
        task=read(p/'task.json'); choices=file_map(p/'routes_choices.csv');keep=file_map(p/'label_retention.csv')
        env=ARMS[arm][1] if arm in ARMS else CFG['banks'][arm]
        require(task['flags']==flags(env) and task['catalog']['plans_sha256']==sha(OUT/'shared'/env/'bodies.jsonl.gz'),'wrong bank or config')
        require(task['input_sha256']==RAW_SHA and task['labels_sha256']==sha(labels) and task['budget']==task['calls']==10240,'ledger header')
        trials=rows(p/'evaluations.csv')
        require(len(trials)==10240 and all(n==int(x['call']) for n,x in enumerate(trials,1)),'calls')
        require(all(int(x['assigned'])==H[int(x['route_id'])] for x in trials),'evaluation input')
        requires=set((x['route_id'],x['key']) for x in trials if x['family']=='0')
        info.update(calls=len(trials),elapsed_s=task['elapsed_s'],rescue_trials=sum(t['stage']=='rescue' for t in trials),ordinary_trials=sum(t['family']=='0' for t in trials),ordinary_distinct_route_key=len(requires),ordinary_distinct_route_key_level=len({(x['route_id'],x['key'],x['level']) for x in trials if x['family']=='0'}),short_s_trials=sum(t['family']=='1' for t in trials),short_s_distinct_route_key=len({(x['route_id'],x['key']) for x in trials if x['family']=='1'}),feasible_attempts=sum(t['feasible']=='1' for t in trials),first_two_ordinary=sum(t['stage']=='pack' and int(t['slot'])<2 and t['family']=='0' for t in trials))
        require(info['first_two_ordinary']==2048 and info['ordinary_trials']+info['short_s_trials']==10240,'ordinary slots missing')
    events=rows(p/'events.csv');pairs=Counter();rel=Counter();inc=Counter();zz=Counter();tally=Counter()
    agg=[]
    for e in events:
        i,j=sorted([int(e['route_a']),int(e['route_b'])]);kind=''.join(sorted((REL[i],REL[j])))
        pairs[i,j]+=1;rel[kind]+=1;inc[i]+=1;inc[j]+=1;zz[int(e['z_um'])]+=1
        alt=bool(G[i-1,j-1]);pred=alt and H[i]==H[j];post=alt and h[i]==h[j]
        tally['input_graph_hit_events']+=int(pred)
        tally['post_graph_hit_events']+=int(post)
        tally['incident_to_height_change']+=int(h[i]!=H[i] or h[j]!=H[j])
        tally['at_both_real_body_heights']+=int(h[i]==h[j] and abs(50*h[i]-325-int(e['z_um']))<1e-6)
        tally['nonalternating_events']+=int(not alt)
        tally['U_incident_events']+=int('U' in kind)
        tally['cross_relation_events']+=int(kind[0]!=kind[1])
    require(len(events)==v['crossings']==v['verified_strict_events'] and len(pairs)==v['crossing_pairs'],'pair count')
    require(abs(sum(float(ch['length_mm']) for ch in chs.values())/1000-v['length_m'])<1e-7 and sum(int(ch['transitions']) for ch in chs.values())==v['transitions'],'channel sums')
    byroute=[]
    for r in RR:
        i=r['route_id'];c=chs[i]
        require(all(r[k]==actual[i][k] for k in ('source_endpoint','target_endpoint','source_side','target_side','relation')),'port mismatch')
        require(int(c['crossing_incidence'])==inc[i],'channel event discrepancy')
        if not raw:
            ch=choices[i]; k=keep[i]; trial=trials[int(ch['call'])-1]
            require(int(ch['assigned'])==int(k['assigned'])==H[i] and int(ch['used'])==int(k['longest_flat_level'])==h[i],'layer disagreement')
            require(int(trial['route_id'])==i and trial['key']==ch['key'] and trial['level']==ch['used'] and trial['feasible']=='1','selected trial disagreement')
        byroute.append(dict(arm=arm,order_seed=seed,route_id=i,source_endpoint=r['source_endpoint'],target_endpoint=r['target_endpoint'],relation=r['relation'],input_layer=H[i],actual_layer=h[i],retained=int(H[i]==h[i]),crossing_incidence=inc[i],length_mm=c['length_mm'],short_s=c['short_s'],transitions=c['transitions'],mean_route_loss_db=c['loss_db'],selected_key=None if raw else ch['key'],geometry_id=c['geometry_id']))
    load=[];loads=Counter(H.values())
    for l in range(20):
        z=l*50-325
        load.append(dict(arm=arm,order_seed=seed,layer=l,z_um=z,input_count=loads[l],actual_count=sum(x==l for x in h.values()),events_at_z=zz[z],**{k+'_assigned':sum(REL[i]==k and u==l for i,u in H.items()) for k in 'AOU'}))
    info.update(tally)
    info.update(input_layer_sha256=sha(labels),geometry_sha256=v['geometry_sha256'],input_graph_pairs=energy(H),post_graph_pairs=energy(h),input_graph_hit_pairs=sum(G[i-1,j-1] and H[i]==H[j] for i,j in pairs),max_channel=max(inc.values()),mean_channel=2*len(events)/1024,duplicate_events=len(events)-len(pairs),retained=sum(h[i]==H[i] for i in H),U_retained=sum(REL[i]=='U' and h[i]==H[i] for i in H),min_input_load=min(loads.values()),max_input_load=max(loads.values()),**{k:rel[k] for k in KIND})
    require(sum(rel.values())==len(events),'kind count')
    return dict(arm=arm,order_seed=seed,passed=True,**info),byroute,load

def main():
    inputs();digest_t_s()
    for module in ['wg.py','config.json','02_Router/permitted.py','02_Router/netlist.py','06_Validation/verify.py','03_Geometry/catalogue.py']:
        require(sha(PREV/module)==sha(BASE/module),'source changed')
    data=[];byroute=[];loads=[];comparisons=[]
    def add(*a):
        x,br,l=evaluate(*a);data.append(x);byroute.extend(br);loads.extend(l)
        return x
    history={r['board']:r for r in rows(PREV/'audit/historical_boards.csv')}
    for label,name in OLD.items():
        r=history[name]
        add('HIST_'+label,None,PREV/'audit/revalidation'/name,PROJ/r['file'],OUT/'11'/label/'labels.in',True)
    for seed in SEEDS:
        results={}
        for arm in ['B3','C1',*ARMS]:
            fresh=arm in ARMS
            p=(OUT if fresh else PRE)/str(seed)/arm
            m=ARMS[arm][0] if fresh else 'sa'
            results[arm]=add(arm,seed,p,p/'routes.json',p.parent/m/'labels.in')
        for old,new in [('B3','E5_T'),('C1','E5_S'),('B3','COLD_T'),('C1','COLD_S'),('COLD_T','E5_T'),('COLD_S','E5_S'),('B3','C1'),('COLD_T','COLD_S'),('E5_T','E5_S')]:
            a,b=results[old],results[new]
            if old[0]==new[0] and (old not in ('B3','C1')) or old=='B3' and new=='C1':
                require(a['input_layer_sha256']==b['input_layer_sha256'],'labels not paired')
            comparisons.append(dict(order_seed=seed,before=old,after=new,crossings_before=a['crossings'],crossings_after=b['crossings'],**{k+'_before_minus_after':a[k]-b[k] for k in ['crossings','crossing_pairs','length_m','transitions','retained','U_incident_events','ordinary_trials','ordinary_distinct_route_key',*KIND]}))
        print('Verified',seed,flush=True)
    table(BASE/'replay_boards.csv',data)
    table(BASE/'replay_channels.csv.gz',byroute)
    table(BASE/'replay_loads.csv',loads)
    table(BASE/'replay_pairs.csv',comparisons)
    table(BASE/'paired_effects.csv',effects(comparisons))
    table(BASE/'replay_summary.csv',stats(data))
def effects(pairs):
    for old,new in dict.fromkeys((p['before'],p['after']) for p in pairs):
        pp=[p for p in pairs if p['before']==old and p['after']==new]
        y=[p['crossings_before_minus_after'] for p in pp]
        yield dict(before=old,after=new,n=len(pp),fewer_events=sum(z>0 for z in y),same_events=y.count(0),more_events=sum(z<0 for z in y),min_delta=min(y),max_delta=max(y),sd_delta=st.stdev(y),**{k+'_mean':st.mean(p[k] for p in pp) for k in pp[0] if k.endswith('_before_minus_after')})
def stats(data):
    for arm in ['B3','C1',*ARMS]:
        xs=[d for d in data if d['arm']==arm]
        require(len(xs)==len(SEEDS),'incomplete')
        yield dict(arm=arm,n=len(xs),unique_inputs=len(set(x['input_layer_sha256'] for x in xs)),crossings_sd=st.stdev(x['crossings'] for x in xs),crossings_min=min(x['crossings'] for x in xs),crossings_max=max(x['crossings'] for x in xs),**{k+'_mean':st.mean(float(p[k]) for p in xs) for k in xs[0] if k not in ('order_seed','passed') and all(isinstance(p[k],(int,float,np.integer,np.floating)) for p in xs)})
if __name__=='__main__':main()
