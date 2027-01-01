"""Historical layer-only replay.  Run with python -B -u replay.py."""
from wg import *
import netlist
from primitives import index
from study import CFG, flags
from permitted import allowed
from concurrent.futures import ProcessPoolExecutor
PROJ=BASE.parent.parent
PREV=PROJ/'Fig5_ReDesign_20270101'
PRE=PREV/'08_Results'/'formal'
OUT=BASE/'results'
OLD={'E5':'E5_seed11','COLD':'Cold_ON','OFF':'Cold_OFF'}
ARMS={name+'_'+bank:(name,bank) for name in ('E5','COLD') for bank in ('T','S')}
SEEDS=[11]+[s for s in CFG['seeds'] if s!=11]
def decode(x):
    parts=x['parts']
    require([a['kind'] for a in parts] in (['flat'],['flat','transition','flat','transition','flat']),x['route_id'])
    z=parts[len(parts)//2]['z_mm']
    h=index(z)
    require(0<=h<20 and abs(z-(h*.05-.325))<1e-9 and abs(h-index(x['start_z_mm']))<=9,'z')
    return h

def inputs():
    m={r['board']:r for r in rows(PREV/'audit/historical_boards.csv')}
    require(sha(PREV/'02_Router/permitted.py')==sha(BASE/'02_Router/permitted.py'),'backend')
    for bank in ['T','S']:
        for p in (OUT/'shared'/bank).iterdir():
            original=PRE/'shared'/bank/p.name
            if original.exists():expected=sha(original)
            else:expected=read(PROJ/'input_sha256.json')[p.relative_to(PROJ).as_posix()]
            require(sha(p)==expected,'bank')
    rr=netlist.load()
    source={}; by={}
    for label,hist in OLD.items():
        r=m[hist]
        raw=PROJ/r['file']
        require(sha(raw)==r['sha256'],'corrupt historical input')
        board=read(raw)
        source[label]=dict(historical_file=r['file'],sha256=r['sha256'],experiment=board['experiment'])
        c={x['route_id']:x for x in board['routes']}
        require(len(c)==len(board['routes'])==1024,'missing historical route')
        hs={}
        for route in rr:
            i=route['route_id'];x=c[i]
            for k in ['source_endpoint','target_endpoint','relation','start_z_mm','end_z_mm']:
                require(route[k]==x[k],(label,i,k))
            h=decode(x)
            require(abs(x['target_z_mm']-(h*.05-.325))<1e-9,'metadata/geometry disagreement')
            hs[i]=h
        by[label]=hs
        bs=''.join(f'{i} {h}\n' for i,h in hs.items()).encode()
        for s in SEEDS:
            path=OUT/str(s)/label/'labels.in'
            if path.exists():require(path.read_bytes()==bs,'inconsistent input')
            else:atomic(path,bs)
        source[label]['label_sha256']=sha(path)
    require(by['COLD']==by['OFF'],'Cold_OFF labels differ')
    write(BASE/'sources.json',dict(historical=source,net_sha256=sha(NET),code=code_hashes(),config_sha256=sha(BASE/'config.json'),catalogues={b:sha(OUT/'shared'/b/'bodies.jsonl.gz') for b in ['T','S']}))
    return by

def run(job):
    seed,arm=job
    name,bank=ARMS[arm]
    CFG['methods'][arm]=name; CFG['banks'][arm]=bank
    p=OUT/str(seed)/arm
    if (p/'retention.json').exists():
        v=read(p/'validation.json');task=read(p/'task.json')
        require(v['passed'] and v['routed']==1024 and task['calls']==10240 and task['labels_sha256']==sha(p.parent/name/'labels.in'),'resume')
        return seed,arm,'cached',v['crossings']
    result=allowed(OUT,seed,arm)
    require(result[0] and result[1]==1024,(seed,arm,result))
    return seed,arm,*result

if __name__=='__main__':
    labels=inputs()
    print('COLD != E5',sum(labels['COLD'][i]!=v for i,v in labels['E5'].items()),flush=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        for seeds in [[11],SEEDS[1:]]:
            for x in pool.map(run,[(seed,arm) for seed in seeds for arm in ARMS]):
                print(timestamp(),x,flush=True)

