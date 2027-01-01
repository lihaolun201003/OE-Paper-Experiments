"""Seed-specific XY refinement of a verified zero-crossing board from this run."""
from wg import *
from collections import Counter
import catalogue as cat, netlist, random, struct, math, model, devices

def perturbations(r,paths,ref,j,cap):
    """Alternate nearby offsets and new common tangents. Keep the short S gate strict."""
    n=r['route_id'];family,ps=paths[ref]
    if family!=0 or len(ps)!=5:ps=paths[0][1]
    if len(ps)<3:return
    a,b=cat.length(ps[0]),cat.length(ps[-1])
    if len(ps)==3 and r['relation']=='adjacent':a=b=6.25
    rng=random.Random(j*997+70279*n)
    for i in range(3*cap):
        h=([.04,.09,.165,.25,.5,.75,1.25,2.,3.,4.,6.,8.][i//4] if i<48 else 10**rng.uniform(-1.38,.99))
        hd=h*(1 if i%2==0 else -1)
        if i%4<2:
            x=a+hd;y=b-hd if r['relation']=='opposite' else b
        else:
            x=a+rng.uniform(-1.,1.)*h;y=b+rng.uniform(-1.,1.)*h
        if min(x,y)<.2:continue
        if r['relation']=='opposite' and sum([x,y])>70:continue
        body=cat.fit(r,x,y,True)
        if not body or cat.nshort(body):continue
        if any(min(t['p0'])< -1e-8 or max(t['p0'])>150+1e-8 for t in body):continue
        require(all(t in model.db()[1] for t in model.blocks(body)),'uncalibrated perturbation')
        yield body

def sig(body):
    return tuple((p['kind'],round(p['p0'][0],8),round(p['p0'][1],8),p.get('id','')) for p in body)

def extend(dest,cache,start,seed,cfg,cap):
    t=time.perf_counter();dest=ensure(dest)
    require(cfg['conventional'] and cfg['calibrated'] and 1<=cap<=120,'enrichment scope')
    native=read(start/'validation.json')
    require(native['passed'] and native['crossings']==0 and native['geometry_sha256']==sha(start/'routes.json'),'invalid enrichment source')
    active=cat.schedules(start/'final.moves')
    old=cat.Reader(cache,cfg);rr=netlist.load();fixed=netlist.locks(rr)
    require(key(old.routes(active))==key(read(start/'routes.json')['routes']),'parent projection drift')
    detail=[];tot=Counter();extra=0
    names=['ordinary','short_s','inclined','through','variable_radius']
    with (dest/'catalog.bin').open('wb') as f,(dest/'bodies.jsonl.gz').open('wb')as h,gzip.GzipFile(fileobj=h,filename='',mode='wb',mtime=0,compresslevel=2)as z:
        f.write(struct.pack('<ii',24031,1024))
        for r in rr:
            i=r['route_id'];options=json.loads(old.raw[i-1]);j=active[i][0];initial=len(options)
            seen={sig(ps) for fam,ps in options}
            if i not in fixed:
                for ps in perturbations(r,options,j,seed,cap):
                    token=sig(ps)
                    if token in seen:continue
                    seen.add(token);options.append([0,ps])
                    if len(options)==initial+cap:break
            require(len(options)<=512,'too many proposals')
            hist=Counter(fam for fam,ps in options);tot.update(hist)
            extra+=len(options)-initial
            detail.append(dict(route_id=i,locked=int(i in fixed),inherited=initial,focus=j,appended=len(options)-initial,**{key:hist[k] for k,key in enumerate(names)}))
            z.write(json.dumps(options,allow_nan=False,separators=(',',':')).encode()+b'\n')
            f.write(struct.pack('<iiii',i,cat.index(r['start_z_mm']),int(i in fixed),len(options)))
            for fam,ps in options:
                f.write(struct.pack('<ii',fam,len(ps)));cat.emit_stream(f,ps)
    table(dest/'catalog.csv',detail)
    rec=dict(sha256=sha(dest/'catalog.bin'),plans_sha256=sha(dest/'bodies.jsonl.gz'),input_sha256=sha(NET),features=cat.features(cfg),generation_s=time.perf_counter()-t,by_family={name:tot[i]for i,name in enumerate(names)},options=tot.total(),locked=len(fixed),extended_from=old.meta['sha256'],parent_board=native['geometry_sha256'],seed=seed,added=extra)
    write(dest/'catalog.json',rec);return rec
