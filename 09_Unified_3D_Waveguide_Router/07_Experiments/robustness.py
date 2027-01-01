"""Fixed-choice paired optical stress tests. Never used to select a layout."""
from wg import *
import math,model
from collections import Counter,defaultdict
from effects import describe
from design import DII
COMP=['propagation_db','planar_db','vertical_db','spatial_db','crossing_db']
PAIRS=[('D6','D5'),('D7','D6'),('D7','D5'),('D6','D5t'),('D6','D4')]
def dev(r):return r['devices'].split('|') if r['devices']else []
def numbers(records,k):return [float(x[k])for x in records if x[k]!='']
def paired(a,b,fields,dist):
    x=[];y=[];by_kind=model.db()[0];unpriced=[];guarded=[];used=[];unclean=[]
    for p,q in zip(a,b,strict=True):
        require(p['route_id']==q['route_id'] and not p['unpriced'] and not q['unpriced'],'pairing')
        dp,dq=dev(p),dev(q)
        diff=Counter(dp);diff.subtract(dq)
        ids=[i for i,j in diff.items()if j]
        if not int(p['rigid_devices'])and not int(q['rigid_devices']):unpriced.append(int(p['route_id']))
        if all('guarded'not in by_kind[i]['tier'] for i in ids):guarded.append(int(p['route_id']))
        if all(by_kind[i]['fund_status']not in ('unconverged','unresolved') for i in ids):unclean.append(int(p['route_id']))
        ka,kb=float(p['loss_db']),float(q['loss_db']);x.append(ka);y.append(kb)
        h=dict(**fields,route_id=int(p['route_id']),test_hash=p['geometry_id'],reference_hash=q['geometry_id'],geometry_changed=int(p['geometry_id']!=q['geometry_id']),test_loss_db=ka,reference_loss_db=kb,delta_loss_db=ka-kb,
               delta_length_mm=float(p['length_mm'])-float(q['length_mm']),delta_transitions=int(p['transitions'])-int(q['transitions']),delta_vertical_mm=float(p['vertical_mm'])-float(q['vertical_mm']),
               delta_ordinary=int(p['ordinary'])-int(q['ordinary']),delta_inclined=int(p['inclined'])-int(q['inclined']),delta_through=int(p['through'])-int(q['through']))
        for c in COMP:h['delta_'+c]=float(p[c])-float(q[c])
        require(abs(sum(h['delta_'+c] for c in COMP)-(ka-kb))<1e-11,'loss sum')
        if h['geometry_changed']:used.append(int(h['route_id']))
        dist.append(h)
    dif=[i-j for i,j in zip(x,y)]
    def mean(ids):return math.fsum(dif[i-1] for i in ids)/len(ids)if ids else None
    out=dict(**fields,channels=len(a),geometry_changes=len(used),lower=sum(u< -1e-9 for u in dif),same=sum(abs(u)<=1e-9 for u in dif),higher=sum(u>1e-9 for u in dif),nominal_delta_db=math.fsum(dif)/len(a),
        peak_delta_db=max(x)-max(y),best_delta_db=min(dif),worst_delta_db=max(dif),largest_improvement_id=dif.index(min(dif))+1,largest_increase_id=dif.index(max(dif))+1,
        changed_mean_delta_db=mean(used),without_rigid_n=len(unpriced),without_rigid_delta_db=mean(unpriced),no_guarded_change_n=len(guarded),no_guarded_change_delta_db=mean(guarded),
        no_unconverged_change_n=len(unclean),no_unconverged_change_delta_db=mean(unclean))
    for k in COMP+['length_mm','vertical_mm','transitions']:
        out['mean_delta_'+k]=math.fsum(float(p[k])-float(q[k])for p,q in zip(a,b))/len(a)
    out['length_delta_m']=out['mean_delta_length_mm']*len(a)/1000
    out['quantization_bound_db']=1e-9
    out['lower_than_roundoff']=abs(out['nominal_delta_db'])<=out['quantization_bound_db']
    return out
def interval(a,b,pair,lab,device_changes,profile_rows):
    # Shared cost per ID, linear envelope with no independence assumption over repetitions.
    db=model.db()[0];aa=Counter(x for r in a for x in dev(r));bb=Counter(x for r in b for x in dev(r))
    lo=hi=mid=pair['mean_delta_propagation_db']+pair['mean_delta_crossing_db']
    n=len(a)
    for tag in sorted(set(aa)|set(bb)):
        count=aa[tag]-bb[tag]
        if not count:continue
        t=db[tag];nominal=float(t['fund_db'])
        mn,mx=float(t['fund_lo_db']),float(t['fund_hi_db'])
        require(mn<=nominal<=mx,'nominal outside range')
        d=count/n
        lo+=min(d*mn,d*mx);hi+=max(d*mn,d*mx);mid+=d*nominal
        device_changes.append(dict(**lab,device=tag,type=t['kind'],tier=t['tier'],status=t['fund_status'],test_count=aa[tag],reference_count=bb[tag],difference=count,excess_db=nominal,low_db=mn,high_db=mx,delta_mean_db=d*nominal))
    require(abs(mid-pair['nominal_delta_db'])<1.e-10,'paired device sum')
    pair.update(shared_lower_db=lo,shared_upper_db=hi,shared_bound_negative=hi<0)
    # A deliberately looser bound in which even equal parts may change independently.
    pair['independent_lower_db']=(math.fsum(numbers(a,'lo_db'))-math.fsum(numbers(b,'hi_db')))/n
    pair['independent_upper_db']=(math.fsum(numbers(a,'hi_db'))-math.fsum(numbers(b,'lo_db')))/n
    for k in ['loss','same_M','same_F','s28w','h28w','lo','hi']:
        valid=[(float(x[k+'_db']),float(y[k+'_db'])) for x,y in zip(a,b) if x[k+'_db'] and y[k+'_db']]
        ta=[x for x,y in valid];tb=[y for x,y in valid]
        subset=(math.fsum(ta)-math.fsum(tb))/len(valid) if valid else None
        profile_rows.append(dict(**lab,method='additive_components',profile=k,common_channels=len(valid),mean_delta_db=subset if len(valid)==1024 else None,peak_delta_db=max(ta)-max(tb)if len(valid)==1024 else None,paired_subset_delta_db=subset))
        pair['delta_'+k+'_db']=subset if len(valid)==1024 else None
        pair['coverage_'+k]=len(valid)
def frozen_scenario(folder,output):
    source=MODEL/'checks_only/historical_profiles.csv.gz'
    require(sha(source)==read(source.parent/'source.json')['sha256'],'stress file changed')
    data=rows(source);opts=rows(folder/'options.csv.gz')
    require(len(data)==len(opts)==9427,'frozen shape')
    for a,b in zip(data,opts):
        require(a['route_id']==b['route_id'] and a['route_hash']==b['sha256'] and abs(int(a['v3'])-float(b['loss_db'])*1e9)<=.501,'profile discrepancy')
    idx={a:[int(r['column']) for r in rows(folder/a/'chosen.csv')] for a in DII}
    for profile in list(data[0])[3:]:
        v={arm:[int(data[k][profile])*1e-9 for k in indices] for arm,indices in idx.items()}
        for a,b in PAIRS:
            d=math.fsum(u-w for u,w in zip(v[a],v[b]))/1024
            output.append(dict(domain='frozen',seed=None,contrast=a+'-'+b,method='archived_full_route' if profile!='v3' else 'archived_additive',profile=profile,common_channels=1024,mean_delta_db=d,peak_delta_db=max(v[a])-max(v[b]),paired_subset_delta_db=d))
def analyze(root,out,groups):
    dist=[];stress=[];device_changes=[];profiles=[];selected=[];varieties=[]
    for domain,scope in [('frozen','D_II_frozen'),('new','D_II_new'),('geometric','D_II_geometric')]:
        if scope not in groups:continue
        values=groups[scope]
        for seed in values['D4']:
            folder=root/('frozen' if domain=='frozen' else str(seed)+'/'+('fresh' if domain=='new' else 'geometric'))
            valid=[tag for tag in DII if values[tag][seed].get('passed') and (folder/tag/'channels.csv').exists()]
            if not valid:continue
            records={tag:rows(folder/tag/'channels.csv')for tag in valid}
            for k in valid:
                selected.extend(dict(domain=domain,seed=seed,arm=k,route_id=int(z['route_id']),column=int(z['column']),variant=int(z['variant']),hash=z['sha256'],loss_db=float(z['loss_db']),length_mm=float(z['length_mm']),transitions=int(z['transitions'])) for z in rows(folder/k/'chosen.csv'))
            for t,r in PAIRS:
                if t not in records or r not in records:continue
                lab=dict(domain=domain,seed=seed,contrast=t+'-'+r)
                info=paired(records[t],records[r],lab,dist)
                interval(records[t],records[r],info,lab,device_changes,profiles)
                stress.append(info)
            if domain=='frozen':frozen_scenario(folder,profiles)
            sets=[values[q][seed]for q in valid]
            for key0 in ('options_sha256','edges_sha256','budget','transitions','n_options','n_edges'):require(len({r[key0]for r in sets})==1,'unequal MILP domain')
            c=sets[0]
            varieties.append(dict(domain=domain,seed=seed,n_options=c['n_options'],n_edges=c['n_edges'],transitions=c['budget'],options_hash=c['options_sha256'],edges_hash=c['edges_sha256'],all_optimal=len(valid)==len(DII) and all(x['optimal']for x in sets),identical_domain=True,accepted_objectives='|'.join(valid),missing_objectives='|'.join(y for y in DII if y not in valid)))
    for p,r in [('Channel_contrasts',dist),('Selection_sensitivity',stress),('Device_contrasts',device_changes),('Model_scenarios',profiles),('Library_checks',varieties),('Selection_columns',selected)]:
        table(out/(p+'.csv'),r)
    summary=[]
    for domain in ('frozen','new','geometric'):
        for a,b in PAIRS:
            q=[x for x in stress if x['domain']==domain and x['contrast']==a+'-'+b]
            for m in ['nominal_delta_db','length_delta_m','peak_delta_db','lower','higher','same','geometry_changes','without_rigid_delta_db','no_unconverged_change_delta_db','shared_lower_db','shared_upper_db','independent_lower_db','independent_upper_db','delta_same_M_db','delta_s28w_db','delta_h28w_db']+['mean_delta_'+k for k in COMP]:
                if q:summary.append(dict(domain=domain,contrast=a+'-'+b,metric=m,**describe([v[m]for v in q])))
    table(out/'Sensitivity_statistics.csv',summary)
    return stress
