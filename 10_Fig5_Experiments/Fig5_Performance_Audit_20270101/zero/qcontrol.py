"""Port-only 368-return reconstruction. Keeps 32 ordinary options and all 1024 nets mutable."""
from experiment import *
import priority as permitted,port_u
BR=BASE/'family_fixed'
LAY=BASE.parent/'layer/08_Results'
ARMS={'QT':('UT','K'),'QR':('US','K0')}
def setup():
    rr=netlist.load()
    levels=port_u.u_layers(rr)
    depth=port_u.u_arms(rr)
    conv=catalogue.orthogonal.conventional
    def nested(r,n):
        i=r['route_id']
        if i in depth:
            for j in range(n):
                u=depth[i]+.01*j
                if j==n-1:u=max(u,5.50) # full 450 um ramp + two leads for rescue
                yield catalogue.tangent(r,u,u)
        else:yield from conv(r,n)
    table(BR/'arms.csv',[dict(route_id=i,level=levels[i],arm_mm=depth[i])for i in sorted(depth)])
    for b in ('UT','US'):
        CFG['catalogues'][b]=CFG['catalogues'][b[1:]]
        d=BR/'shared'/b
        if (d/'catalog.json').exists():continue
        catalogue.orthogonal.conventional=nested
        try:meta=catalogue.generate(d,flags(b))
        finally:catalogue.orthogonal.conventional=conv
        src=PREV/'shared'/b[1:]
        require(rows(src/'catalog.csv')==rows(d/'catalog.csv'),'candidate counts')
        with gzip.open(src/'bodies.jsonl.gz','rb')as f,gzip.open(d/'bodies.jsonl.gz','rb')as g:
            changed=[i for i,(a,k) in enumerate(zip(f,g),1) if a!=k]
        require(changed==sorted(depth),'only U templates may change')
        meta.update(changed_ids=changed,reference_sha256=sha(src/'catalog.bin'))
        write(d/'audit.json',meta)
        print(b,len(changed),meta['options'],flush=True)
def execute(arg):
    s,a,trial=arg
    b,label=ARMS[a]
    CFG['catalogues'][b]=CFG['catalogues'][b[1:]]
    key=a+('_pilot' if trial else '')
    CFG['methods'][key]='labels_'+label
    CFG['banks'][key]=b
    src=LAY/str(s)/('labels_'+label)/'labels.in'
    dest=BR/str(s)/('labels_'+label)/'labels.in'
    if not dest.exists():atomic(dest,src.read_bytes())
    z=dict(tuple(map(int,l.split())) for l in dest.read_text().splitlines())
    require(all(z[i]==k for i,k in port_u.u_layers(netlist.load()).items()),'U heights')
    if (BR/str(s)/key/'validation.json').exists():return 'existing',arg
    return [arg,permitted.allowed(BR,s,key)]
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--pilot',action='store_true')
    p.add_argument('--prepare',action='store_true')
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--arms',default='QT,QR')
    a=p.parse_args()
    require((BR/'shared/US/catalog.json').exists() and (BR/'shared/UT/catalog.json').exists(),'prepare via family_v2.py')
    if not a.prepare:
        for seed in ([8854] if a.pilot else CFG['seeds']):
            for tag in ['labels_K','labels_K0']:
                src=LAY/str(seed)/tag/'labels.in'
                dest=BR/str(seed)/tag/'labels.in'
                if not dest.exists():atomic(dest,src.read_bytes())
                require(sha(src)==sha(dest),'label mismatch')
        with ProcessPoolExecutor(max_workers=a.workers)as ex:
            jobs=[ex.submit(execute,(s,t,a.pilot))for s in ([8854] if a.pilot else CFG['seeds']) for t in a.arms.split(',')]
            for f in as_completed(jobs):print(f.result(),flush=True)




