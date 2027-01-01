"""Re-score already evaluated W alternatives without attributing fallback
conventional attempts to an advanced-geometry switch. No routing or new trials.
python -B audit/check_windows.py formal
"""
from check_gates import *
import itertools
SHAPE={'C1':'S','C2':'L','C3':'U','C4':'H','C5':'P'}
def numbers(t,key):
    return (int(t[key+'_incidence']),int(t[key+'_lifts']),float(t[key+'_mm']))
def beats(a,b):
    if a[:2]!=b[:2]:return a[:2]<b[:2]
    return a[2]<b[2]-1e-7
def details(root,seed,mapping):
    d=root/str(seed)/'W';base=d.parent/'B3'
    check_done(d);check_done(base)
    rec=read(d/'task.json')
    need(rec['mode']=='stationary' and rec['arm']=='W' and rec['calls']==rec['budget']==10240 and rec['parent_sha256']==sha(base/'routes.json') and rec['source_code']==sha(BASE/'extra_windows.py') and rec['catalog']==read(root/'shared/F/catalog.json'),('W provenance',seed))
    ch=intcsv(base/'channels.csv')
    start=intcsv(base/'routes_choices.csv')
    data=rows(d/'evaluations.csv')
    windows=rows(d/'windows.csv')
    need(len(data)==10240 and len(windows)==3072,(seed,'rows'))
    oldset=set()
    for w in windows:
        i=int(w['route_id']);h=int(w['level']);rel=w['relation'];code=w['contrast']
        need(int(start[i]['used'])==h and rel==PORTS[i]['relation'] and int(w['seed'])==seed,(i,code,'parent'))
        need((i,code) not in oldset and (code in ('C1','C4') or SHAPE[code]=={'opposite':'P','adjacent':'L','same':'U'}[rel]),'windows')
        oldset.add((i,code))
        orig=numbers(w,'old')
        need(orig[:2]==(int(ch[i]['crossing_incidence']),int(ch[i]['transitions'])) and abs(orig[2]-float(ch[i]['length_mm']))<1e-7,(seed,i,'incumbent'))
        trials=data[(i-1)*10:i*10]
        score={-1:orig};family={-1:'T'}
        for a,t in enumerate(trials):
            need(t['stage']=='window' and int(t['slot'])==a and int(t['call'])==(i-1)*10+a+1 and int(t['route_id'])==i and int(t['level'])==h,(i,a,'evaluation'))
            k=int(t['key']);c,mask,*_=mapping['info'][i-1][k]
            need(c[0]=='T' or c[0]==('T','T','T','T','S','S',{'opposite':'P','adjacent':'L','same':'U'}[rel],{'opposite':'P','adjacent':'L','same':'U'}[rel],'H','H')[a],(i,a,c))
            need(int(t['family'])==FAMILIES[c] and mask&(1<<h) and t['assigned']==start[i]['assigned'],(i,a,'mapper'))
            if int(t['feasible']):score[a]=(int(t['crossings']),int(t['lifts']),float(t['length_mm']))
            family[a]=c
        fixed=[-1,0,1]+([4,5,6,7] if code=='C4' else [])
        displaced=[2,3]
        extra=([4,5] if code=='C1' else [8,9] if code=='C4' else [6,7])
        active=[a for a in extra if family[a][0]==SHAPE[code]]
        paired=[x if x in active else y for x,y in zip(extra,displaced)]
        need(len(active)==int(w['eligible']) and sum(a in score for a in active)==int(w['feasible_extra']),('W counters',i,code))
        def best(seq):return min(score[k] for k in seq if k in score)
        basevalue=best(fixed+displaced);raw=best(fixed+extra);rawplus=best(fixed+displaced+extra)
        need((basevalue,raw,rawplus)==tuple(numbers(w,x) for x in ('base','equal','nested')),('W raw replay',seed,i,code))
        equal=best(fixed+paired);plus=best(fixed+displaced+active)
        need(plus<=basevalue and plus<=equal,'set inclusion')
        r=dict(seed=seed,route_id=i,relation=rel,contrast=code,level=h,slots_off=len(fixed)+1,slots_equal=len(fixed)+1,
            genuine_slots=len(active),feasible_genuine=sum(k in score for k in active),
            genuine_windows=int(bool(active)),feasible_windows=int(any(k in score for k in active)),
            raw_nested_wins=int(w['improved_nested']),raw_equal_wins=int(w['improved_equal']),
            raw_displacement=int(w['displaced_loss']),fallback_only_win=int(beats(rawplus,basevalue) and not beats(plus,basevalue)),
            raw_numerical_tie=int(rawplus<basevalue and not beats(rawplus,basevalue)),
            strict_equal_wins=int(beats(equal,basevalue)),strict_equal_losses=int(beats(basevalue,equal)),
            strict_nested_wins=int(beats(plus,basevalue)),strict_displacement=int(beats(plus,equal)),
            nested_lower_incidence=int(plus[0]<basevalue[0]),nested_equal_incidence_fewer_lifts=int(plus[0]==basevalue[0] and plus[1]<basevalue[1]),
            nested_length_only=int(plus[:2]==basevalue[:2] and beats(plus,basevalue)))
        for key,vals in [('base',basevalue),('strict_equal',equal),('strict_nested',plus)]:
            for k,v in zip(('incidence','lifts','mm'),vals):r[key+'_'+k]=v
        yield r
def summarize(records,byseed):
    g=defaultdict(list)
    for r in records:
        for kind in [r['relation'],'all']:
            g[(r['seed'] if byseed else 'all',r['contrast'],kind)].append(r)
    result=[]
    for (seed,code,rel),rs in sorted(g.items()):
        t=dict(seed=seed,contrast=code,relation=rel,n_windows=len(rs))
        for k in list(rs[0])[list(rs[0]).index('genuine_slots'):]:
            vals=[q[k] for q in rs]
            if k.endswith(('_mm','_incidence','_lifts')) and not k.startswith('nested_'):t['mean_'+k]=statistics.mean(vals)
            else:t[k]=sum(vals)
        for q in ('incidence','lifts','mm'):
            for x in ('equal','nested'):
                t['delta_'+x+'_'+q]=statistics.mean(r['strict_'+x+'_'+q]-r['base_'+q] for r in rs)
        need(t['nested_lower_incidence']+t['nested_equal_incidence_fewer_lifts']+t['nested_length_only']==t['strict_nested_wins'],('partition',t))
        result.append(t)
    return result
def main():
    a=argparse.ArgumentParser();a.add_argument('campaign',nargs='?',default='formal');a.add_argument('--available',action='store_true')
    z=a.parse_args()
    need(z.campaign.isidentifier(),'name')
    root=BASE/'08_Results'/z.campaign;dest=OUT/('gates_'+z.campaign)
    core=crosscheck(root)
    meta=read(dest/'catalogue_check.json')
    need(meta['core_lock']==sha(root/'core_lock.json') and meta['mapping_sha256']==sha(dest/'mapping.json.gz'),'mapping')
    with gzip.open(dest/'mapping.json.gz') as f:mapping=json.load(f)
    seeds=core['seeds']
    if z.available:seeds=[s for s in seeds if (root/str(s)/'W/done.json').is_file()]
    rs=list(itertools.chain.from_iterable(details(root,s,mapping) for s in seeds))
    prefix='partial_' if z.available else ''
    with gzip.open(dest/(prefix+'W_filtered_detail.csv.gz'),'wt',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(rs[0]));w.writeheader();w.writerows(rs)
    save(dest/(prefix+'W_filtered_by_seed.csv'),summarize(rs,True))
    table=summarize(rs,False)
    save(dest/(prefix+'W_filtered_summary.csv'),table)
    print(len(seeds),'seeds',len(rs),'contrasts')
    for t in table:
        if t['relation']=='all':print(t,flush=True)
if __name__=='__main__':main()
