"""Rebuild audit tables. No solver or optical feedback. Fail closed on any mismatch."""
from experiment import *
from collections import Counter,defaultdict
import math,statistics as st,itertools
import numpy as np
L=BASE.parent/'layer/08_Results'
SW=BASE.parent/'swap/results'
O=ensure(BASE/'summary')
rels={r['route_id']:r['relation'][0].upper() for r in netlist.load()}
pins=set(netlist.nesting_templates(netlist.load()))
assert len(pins)==208
def path(p):return os.path.relpath(p,BASE.parent).replace('\\','/')
def summary(xs,out,grp='arm'):
    results=[]
    for label in dict.fromkeys(x[grp]for x in xs):
        group=[r for r in xs if r[grp]==label]
        row={grp:label,'n':len(group)}
        for k in group[0]:
            if k in ('seed',grp):continue
            values=[v.get(k)for v in group]
            if all(isinstance(u,(float,int))for u in values):
                row[k]=st.mean(values)
                if k in ['events','pairs','transitions','length_m','mean_loss_db','total_calls','changed','old_T','T']:row[k+'_sd']=st.stdev(values)if len(values)>1 else None
        results.append(row)
    table(O/out,results)
def check(p,geom=None):
    if geom is None:geom=p
    v=read(p/'validation.json')
    require(sha(geom/'routes.json')==v['geometry_sha256'] and v['source_sha256']==sha(NET) and v['passed'] and v['routed']==1024 and v['violations']==v['unresolved']==v['unpriced_routes']==0,(p,v.get('problem_examples')))
    ch=rows(p/'channels.csv')
    require([int(c['route_id'])for c in ch]==list(range(1,1025)),'id')
    T=[int(c['transitions'])for c in ch]
    require(sum(T)==v['transitions'] and abs(math.fsum(float(c['length_mm']) for c in ch)/1000-v['length_m'])<1e-8,'metrics')
    require(abs(st.mean(float(c['loss_db'])for c in ch)-v['mean_loss_db'])<1e-9,'loss')
    e=rows(p/'events.csv');cnt=Counter(''.join(sorted(rels[int(z[t])] for t in ('route_a','route_b'))) for z in e)
    require(sum(cnt.values())==v['crossings'] and sum(int(c['crossing_incidence']) for c in ch)==2*len(e),'event count')
    return dict(routed=v['routed'],events=v['crossings'],pairs=v['crossing_pairs'],repeated=v['crossings']-v['crossing_pairs'],transitions=v['transitions'],length_m=v['length_m'],mean_loss_db=v['mean_loss_db'],min_radius_mm=v['min_radius_mm'],min_clearance_um=v['min_clearance_um'],max_lifts=max(T),flat=T.count(0),two=T.count(2),excess=sum(max(0,t-2)for t in T),pin_flat=sum(T[i-1]==0 for i in pins),pin_lifts=sum(T[i-1]for i in pins),pin_m=math.fsum(float(ch[i-1]['length_mm']) for i in pins)/1000,short_s=v['short_s'],inclined=v['inclined'],through=v['through'],**{k:cnt[k]for k in ['AA','AO','AS','OO','OS','SS']},max_incidence=max(int(c['crossing_incidence'])for c in ch),validation=path(p/'validation.json'),geometry=path(geom/'routes.json'),hash=v['geometry_sha256'],passed=True)
def audit_3d(seed,cell,arm,tag='formal'):
    root=PREV/str(seed) if cell=='F0' else BASE/tag/str(seed)/cell
    p=root/arm
    if not (p/'validation.json').exists():return
    h=read(p/'task.json');v=check(p)
    require(h['catalog']['sha256']==read(BANKS/cell/'catalog.json')['sha256'] and h['binary_sha256']==sha(engine.EXE) and h['input_sha256']==sha(NET) and not h['allow_crossings'] and v['events']==0,'native')
    lab=BASE/'labels'/({'formal':'base','integrated':'X','grouped':'K'}[tag])/str(seed)/'labels.in'
    require(sha(lab)==h['labels_sha256'],'labels')
    trim=int(cell[1])*208
    require(h['catalog']['locked']==trim,'lock')
    ch=rows(p/'channels.csv')
    require(sum(int(ch[i-1]['transitions'])for i in pins)==0 or not trim,'pins')
    order=['D0']+(['D4','R1'] if arm=='R1' else [] if arm=='D0' else [arm])
    calls=defaultdict(int);runtime=0;last=None
    for sub in order:
        d=root/sub;hist=read(d/'task.json')
        require(last==hist['start_sha256'] and hist['labels_sha256']==h['labels_sha256'],'lineage')
        calls[sub]=int(rows(d/'counts.csv')[0]['calls'])
        if sub in ('R0','D4'):require(calls[sub]==20480,'equal post budget')
        last=sha(d/'final.moves');runtime+=hist['elapsed_s']
    total=sum(calls.values())
    if arm=='R1':require(total==int(rows(PREV/str(seed)/'D0/counts.csv')[0]['calls'])+20480,'cumulative mismatch')
    # Independent ledger count, including all passive repair calls.
    passive=0;count=0
    with (p/'evaluations.csv').open()as f:
        next(f)
        for count,line in enumerate(f,1):
            t,i,j,*_=line.split(',',3);require(int(t)==count,'serial');passive+=i!=j
    c=rows(p/'counts.csv')[0]
    require(int(c['calls'])==calls[arm]==count and int(c['multi_attempted'])==int(c['multi_committed'])+int(c['rolled_back']),'budget')
    pack=rows(root/'D0/progress.csv')
    labels={int(i):int(z)for i,z in (l.split()for l in lab.read_text().splitlines())}
    matches=0;aligned=0.;flat=0.
    for r in read(p/'routes.json')['routes']:
        i=r['route_id']
        if trim and i in pins:continue
        levels=Counter()
        for part in r['parts']:
            if part['kind']=='flat':
                z=round(20*(part['z_mm']+.325));levels[z]+=math.fsum(catalogue.length(t)for t in part['primitives'])
        matches+=int(max(levels,key=levels.get)==labels[i]);aligned+=levels[labels[i]];flat+=sum(levels.values())
    return dict(arm=({'formal':'','integrated':'X_','grouped':'K_'}[tag])+cell+'_'+arm,seed=seed,**v,locked=trim,first_pack=int(pack[0]['routed']),ejected=int(pack[-1]['ejected']),construction_calls=calls['D0'],post_calls=total-calls['D0'],total_calls=total,last_stage_calls=count,last_passive=passive,last_attempts=int(c['multi_attempted']),last_committed=int(c['multi_committed']),last_rolled_back=int(c['rolled_back']),native_s=runtime,matches=matches,eligible=1024-trim,fraction_aligned=aligned/flat,labels=h['labels_sha256'],start=h['start_sha256'],bank=h['catalog']['sha256'])
def audit_B(s,arm,p):
    if not(p/'validation.json').exists():return
    v=check(p);h=read(p/'task.json')
    require(h['calls']==10240 and h['catalog']['locked']==0,'B budget')
    tally=Counter()
    with (p/'evaluations.csv').open(encoding='utf-8-sig')as f:
        for n,r in enumerate(csv.DictReader(f),1):tally[r['stage']]+=1;require(int(r['call'])==n,'B ledger')
    require(sum(tally.values())==10240 and tally['pack']==6144,'calls')
    q=rows(p/'routes_choices.csv')
    adj_simple=sum(int(x['key'])==0 and rels[int(x['route_id'])]=='A' for x in q)
    return dict(arm=arm,seed=s,**v,single_Q=adj_simple,calls=h['calls'],rescue=tally['rescue'],improve=tally['improve'],mismatch=sum(x['assigned']!=x['used']for x in q),labels=h['labels_sha256'],bank=h['catalog']['sha256'],native_s=h['elapsed_s'])
def pairs(records,tests,stem):
    data={(r['arm'],r['seed']):r for r in records}
    by_seed=[];pairs=[]
    for a,b,scope in tests:
        both=[s for s in CFG['seeds'] if (a,s) in data and (b,s)in data]
        if not both:continue
        for metric in ('events','pairs','repeated','transitions','length_m','mean_loss_db','total_calls','flat','excess','matches'):
            if metric not in data[a,both[0]]:continue
            base=[data[a,s][metric]for s in both];other=[data[b,s][metric]for s in both]
            delta=[x-y for x,y in zip(other,base)]
            n=len(delta);avg=st.mean(delta);sd=st.stdev(delta)if n>1 else None
            error=2.2621571628540993*sd/math.sqrt(n) if n==10 else None
            pairs.append(dict(reference=a,test=b,interpretation=scope,n=n,metric=metric,control=st.mean(base),treatment=st.mean(other),diff=avg,pct_of_control=100*avg/st.mean(base)if st.mean(base)else None,sd=sd,lo95=avg-error if error!=None else None,hi95=avg+error if error!=None else None,lower=sum(d<0 for d in delta),equal=delta.count(0),higher=sum(d>0 for d in delta)))
            for s,x,y,d in zip(both,base,other,delta):by_seed.append(dict(reference=a,test=b,metric=metric,seed=s,control=x,treatment=y,diff=d))
    table(O/(stem+'_pairs.csv'),pairs);table(O/(stem+'_delta.csv'),by_seed)
def report(strict=False):
    zs=[];bs=[];ds=[]
    for s in CFG['seeds']:
        for cell in ['F0','F1','K0','K1','X_K1','K_K1']:
            for arm in (['D0','R0'] if cell.endswith('_K1') else ['D0','D4','R0','R1']if cell=='K1' else ['D0','D4']):
                row=audit_3d(s,cell[-2:],arm,{'X_K1':'integrated','K_K1':'grouped'}.get(cell,'formal'))
                if row:zs.append(row)
        for arm,src in [('B0',PREV),('B1',PREV),('B2',PREV),('B3',PREV),('C1',PREV),('X',L),('G',L),('K',L),('K0',L),('UT',BASE/'family_fixed'),('US',BASE/'family_fixed'),('UR',BASE/'family_fixed'),('Q',L),('QO',L),('QT',BASE/'family_fixed'),('QR',BASE/'family_fixed'),('E5_T',SW),('E5_S',SW),('COLD_T',SW),('COLD_S',SW)]:
            row=audit_B(s,arm,src/str(s)/arm)
            if row:bs.append(row)
        p=BASE/'deep'/str(s)
        if (p/'result.json').is_file():
            v=read(p/'result.json');line=rows(p/'ancestry.csv')
            for a in ['R1','R2','R3','mix']:
                q=check(p if a=='mix'else p/a,None if a=='mix'else U/str(s)/a)
                ds.append(dict(arm=a,seed=s,**q,pre_calls=sum(int(x['dp']) for x in line[:{'R1':3,'R2':4}.get(a,5)]),changed=v['changed'] if a=='mix'else 0,ncols=v['columns'],edges=v['conflicts']))
    if strict:require([len(zs),len(bs),len(ds)]==[140,200,40],'missing rows')
    for k,ls in [('D',zs),('B',bs),('Deep',ds)]:
        if ls:table(O/(k+'_seeds.csv'),ls);summary(ls,k+'_means.csv')
        print(k,Counter(x['arm']for x in ls),flush=True)
    if strict:require([len(zs),len(bs),len(ds)]==[140,200,40],'missing rows')
    tests=[]
    for j in ('D0','D4'):
        for x,y,g in [('F0','F1','混合库内固定预布策略'),('K0','K1','紧凑库内固定预布策略'),('F0','K0','不预布时替换目录及抽样'),('F1','K1','同预布时替换目录及抽样'),('F0','K1','系统组合')]:
            tests.append((x+'_'+j,y+'_'+j,g))
    tests.extend([('K1_D0','K1_D4','追加20480次'),('K1_D4','K1_R0','同一初解同评估预算，切换重排策略'),('K1_D4','K1_R1','追加节省预算'),('F0_D4','K1_R1','总预算配平的系统比较'),('K1_D0','X_K1_D0','仅更换SA标签'),('K1_R0','X_K1_R0','仅更换SA标签')])
    tests.extend([('K1_D0','K_K1_D0','仅换分族SA标签'),('K1_R0','K_K1_R0','仅换分族SA标签')])
    pairs(zs,tests,'D')
    pairs(bs,[('B0','B3','原始策略'),('B3','X','同起点仅换目标'),('G','X','相同投影代理，贪心对退火'),('B3','K','恢复分族与容量'),('K0','K','同族随机对退火'),('K','UT','仅改传统U库'),('UT','US','同族同回返开启S'),('UR','US','同U及S，随机对退火'),('Q','QO','探索性对边少弧优先'),('US','Q','SA下邻边单弯优先'),('UR','QR','随机下邻边单弯优先'),('UT','QT','无S时邻边单弯优先'),('QT','Q','单弯优先下切换S'),('QR','Q','单弯优先下随机对退火'),('B3','US','多项改动'),('B3','Q','多项改动'),('B3','E5_T','旧标签迁移'),('E5_T','E5_S','旧标签下开启S'),('COLD_T','E5_T','两份旧标签'),('COLD_S','E5_S','两份旧标签')],'B')
    if ds:pairs(ds,[('R1','R2','追加预算并扩库'),('R2','R3','追加预算并扩库'),('R3','mix','单种子内有限整路库重选')],'Deep')
    for rr in (bs,zs):
        for s in CFG['seeds']:
            by={r['arm']:r for r in rr if r['seed']==s}
            for a,b in [('UT','US'),('K','UT'),('US','Q'),('Q','QO'),('QT','Q'),('UT','QT'),('UR','QR'),('E5_T','E5_S'),('F0_D4','K1_R1'),('K1_D4','K1_R0')]:
                if a in by and b in by:require(by[a]['labels']==by[b]['labels'],'unpaired')
            if 'K1_R0'in by and 'K1_D4'in by:require(by['K1_R0']['start']==by['K1_D4']['start'],'common D0')
            if 'Q'in by and 'QR'in by:require(by['Q']['bank']==by['QR']['bank'],'Q bank')
            if 'US'in by and 'UR'in by:require(by['US']['bank']==by['UR']['bank'],'U bank')
if __name__=='__main__':report('--strict'in sys.argv)




