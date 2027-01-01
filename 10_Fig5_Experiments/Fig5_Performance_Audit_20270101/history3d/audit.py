"""Read-only audit of historical zero-crossing layouts. Outputs stay beside this file.
Run python -B audit.py --certificate to include the original read-only exact verifier.
"""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean,stdev
import json,gzip,csv,hashlib,math,sys,subprocess,re,ast,argparse
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
OPT=ROOT/'experiments/optimize_1024'
UN=ROOT/'Unified_3D_Waveguide_Router'
RED=ROOT/'Fig5_ReDesign_20270101'
UF=UN/'08_Results/formal'
RF=RED/'08_Results/formal'
SEEDS=(8854,1144,261,11,51,104729,130363,155921,181081,205019)
PAPER=ROOT/'OE_Paper/Revision_03/03_Supplementary/Supporting_Data/O0.json.gz'
def read(p):
    return json.loads(p.read_bytes())
def table(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def dump(name,rows):
    rows=list(rows)
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,keys)
        w.writeheader()
        w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p):return p.relative_to(ROOT).as_posix()
def ck(ok,where):
    if not ok:raise ValueError(where)
def close(a,b):return math.isclose(a,float(b),abs_tol=3e-7,rel_tol=1e-10)
def avg(rows,by):
    groups=defaultdict(list)
    for r in rows:groups[tuple(r[c] for c in by)].append(r)
    out=[]
    for key,rs in groups.items():
        m=dict(zip(by,key),boards=len(rs))
        for k in rs[0]:
            if k in by or k in ('seed','route_id','order'):continue
            a=[r.get(k) for r in rs]
            if not all(isinstance(v,(float,int)) for v in a):continue
            m[k]=mean(a)
            if k in ('lifts','length_m','mean_loss_db','excess','zero','delta_lifts','delta_length_m') and len(a)>1:
                m[k+'_sd']=stdev(a)
        out.append(m)
    return out
PORTS={int(a['route_id']):a for a in table(RED/'01_Inputs/reconstructed_ports.csv')}
FIX={i for i,r in PORTS.items() if int(r['locked'])}
NET_SHA=sha(RED/'01_Inputs/connections.csv')
ck(NET_SHA==sha(UN/'01_Inputs/connections.csv') and len(FIX)==208 and len(PORTS)==1024,'input')
def cohort(i):
    return 'nested208' if i in FIX else ('other160' if PORTS[i]['relation']=='same' else PORTS[i]['relation'])
def isdiag(a,b):
    return abs(a[0]-b[0])>1.e-7 and abs(a[1]-b[1])>1.e-7
def arclen(piece):
    """Projected arclength by Simpson quadrature on the true 3-D circle."""
    p,q=piece['start'],piece['end']
    if piece['kind']=='line3':
        return math.dist(p,q),math.dist(p[:2],q[:2])
    a=piece['sweep_rad'];r=piece['radius_mm'];z=piece['center'][2]
    ck(0<abs(a)<math.pi and r>=15-1e-6,(piece,'3d arc'))
    u=(p[2]-z)/r; v=((q[2]-z)/r-u*math.cos(a))/math.sin(a)
    def speed(t):
        return math.sqrt(max(0.,1-(-u*math.sin(t)+v*math.cos(t))**2))
    def calc(n):
        return r*abs(a)/(3*n)*(speed(0)+speed(a)+math.fsum((4 if i%2 else 2)*speed(a*i/n) for i in range(1,n)))
    x=calc(128)
    ck(abs(x-calc(64))<1e-7,(x,piece))
    return abs(a)*r,x

def measures(r):
    i=int(r['route_id']);ref=PORTS[i]
    ck(all(r[k]==ref[k] for k in ('source_endpoint','target_endpoint','relation','plane')),(i,'identity'))
    z=float(ref['start_z_mm']);ck(z==float(ref['end_z_mm']),'endpoint z')
    n=dz=turn=straight=skew=diag=non15=arcs=0
    l=xy=0.
    heights=[]
    for s in r['parts']:
        kind=s['kind']
        if kind=='flat':
            ck(close(z,s['z_mm']),(i,'plateau'))
            for a in s['primitives']:
                if a['kind']=='arc':
                    val=abs(a['sweep'])*a['radius']
                    arcs+=1;non15+=abs(a['radius']-15)>1e-6
                else:
                    ck(a['kind']=='line',a)
                    val=math.dist(a['p0'],a['p1'])
                    diag|=int(isdiag(a['p0'],a['p1']))
                l+=val;xy+=val
            continue
        if kind=='transition':
            z0,z1=s['z0'],s['z1']
            angle=math.acos(1.-abs(z0-z1)/(2*s['radius_mm']))
            extra=2*angle*s['radius_mm']
            ck(close(extra,s['length_mm']),(i,s))
            l+=extra;xy+=math.dist(s['start'],s['end'])
        else:
            ck(kind in ('through_ramp','skew_turn','long_ramp'),kind)
            curves=s['pieces']
            z0,z1=curves[0]['start'][2],curves[-1]['end'][2]
            tilt=any(t['kind']=='tilted_arc' for t in curves)
            if kind=='skew_turn':skew+=1
            elif tilt:turn+=1
            else:straight+=1
            for c in curves:
                a,b=arclen(c)
                l+=a;xy+=b
        delta=round((z1-z0)*1000)
        ck(close(z0,z) and 0<abs(delta)<=450 and delta%50==0,(i,z,s))
        n+=1;z=z1;dz+=abs(delta)
        heights.append(delta)
    ck(close(z,ref['end_z_mm']) and n!=1 and l>=xy-1e-7,(i,z,n,l,xy))
    return dict(route_id=i,cohort=cohort(i),lifts=n,travel_um=dz,zero=int(n==0),two=int(n==2),excess=max(0,n-2),
                reversals=sum(a*b<0 for a,b in zip(heights,heights[1:])),length_mm=l,xy_mm=xy,extra_mm=l-xy,
                diag_flat=diag,skew=skew,through_tilt=turn,through_straight=straight,arcs=arcs,non15=non15)
def aggregate(rs):
    n=len(rs);ns=Counter(x['lifts'] for x in rs)
    q=lambda k:math.fsum(x[k] for x in rs)
    out=dict(routes=n,lifts=q('lifts'),zero=ns[0],two=ns[2],three=ns[3],four=ns[4],five_up=sum(ns[x] for x in ns if x>4),
             excess=q('excess'),max_lifts=max(ns),reversals=q('reversals'),vertical_mm=q('travel_um')/1000,
             length_m=q('length_mm')/1000,xy_m=q('xy_mm')/1000,extra_m=q('extra_mm')/1000,mean_mm=q('length_mm')/n,
             diag_flat=q('diag_flat'),skew=q('skew'),through_tilt=q('through_tilt'),through_straight=q('through_straight'),non15_arcs=q('non15'))
    ck(out['lifts']==2*(n-ns[0])+out['excess'],'lift identity')
    if 'loss_db' in rs[0]:
        for k in ('loss_db','vertical_db','planar_db','propagation_db','spatial_db'):out['mean_'+k]=q(k)/n
    return out
def groups(rs):
    return {'all':rs,**{k:[a for a in rs if a['cohort']==k] for k in ('nested208','other160','opposite','adjacent')}}
def readboard(p,va):
    valid=read(va/'validation.json')
    ck(valid['geometry_sha256']==sha(p) and valid['source_sha256']==NET_SHA,(p,'hash'))
    ck(valid['passed'] and valid['complete'] and valid['routed']==1024 and not any(valid[k] for k in ('crossings','violations','unresolved','unpriced_routes')),(p,'pass'))
    ck(valid['min_radius_mm']>=15-1e-6 and valid['max_step_um']<=450+1e-6 and valid['min_clearance_um']>=50-1e-6,(p,'physics'))
    rows={int(q['route_id']):q for q in table(va/'channels.csv')}
    data=[]
    for r in read(p)['routes']:
        m=measures(r);c=rows[m['route_id']]
        ck(m['lifts']==int(c['transitions']) and close(m['length_mm'],c['length_mm']) and close(m['travel_um']/1000,c['vertical_mm']),(p,m,c))
        for k in ('loss_db','vertical_db','planar_db','propagation_db','spatial_db'):m[k]=float(c[k])
        data.append(m)
    ck(len(data)==len(rows)==1024 and {r['route_id'] for r in data}==set(PORTS),(p,'coverage'))
    data.sort(key=lambda r:r['route_id'])
    stat=aggregate(data)
    for x,y in (('length_m','length_m'),('lifts','transitions'),('vertical_mm','vertical_mm'),('mean_loss_db','mean_loss_db')):
        ck(close(stat[x],valid[y]),(p,x,stat[x],valid[y]))
    return data

def budgets(stage,seed,p):
    t=read(p/'task.json'); c=table(p/'counts.csv')[0]
    protocol=t['mode']
    if t['start_sha256']:
        par=p.parent/Path(t['command'][17]).parent.name
        ck(t['start_sha256']==sha(par/'final.moves')==sha(p/'initial.moves'),(p,'start'))
    ck(t['input_sha256']==NET_SHA and sha(p.parent/'sa/labels.in')==t['labels_sha256'],(p,'labels'))
    rows=table(p/'progress.csv')
    cfg=t['catalog']
    mode=t['mode'];logs=[x for x in rows if x['stage']=='pack']
    stat=dict(stage=stage,seed=seed,mode=mode,movable=1024-cfg['locked'],new_xy=cfg.get('added',0),
              xy0=cfg['by_family'].get('ordinary',0),xy4=cfg['by_family'].get('extra_planar',0),seconds=t['elapsed_s'])
    for k in ('calls','ejected','accepted','multi_attempted','multi_committed','rolled_back','evaluated0','evaluated4','retained0','retained4'):
        stat[k]=int(c[k])
    stat['calls_per_movable']=stat['calls']/stat['movable']
    ck(int(rows[-1]['calls'])==stat['calls'],(p,'calls'))
    if (p/'retention.json').exists():
        q=read(p/'retention.json')
        stat.update(movable_label=q['movable_body_match_fraction'],flat_length_label=q['movable_flat_length_match'])
    if logs:
        stat.update(pack_rounds=len(logs),first_routed=int(logs[0]['routed']),first_ejected=int(logs[0]['ejected']))
        ck(int(logs[-1]['routed'])==1024,(p,'incomplete'))
    else:
        ck(t['dp_budget']==stat['calls'],(p,'budget'))
        s=m=0
        for r in table(p/'transactions.csv'):
            if int(r['committed']):
                gain=int(r['before_t'])-int(r['after_t'])
                if int(r['n_routes'])>1:m+=gain
                else:s+=gain
        ck(int(rows[0]['transitions'])-int(rows[-1]['transitions'])==m+s,(p,'transaction ledger'))
        stat.update(single_net_saved=s,multi_net_saved=m)
    return stat

def studies():
    entries=[];steps=[];budget=[];delta=[];routes=[];hist=[];proof=[]
    def add(stage,seed,p,va):
        rs=readboard(p,va)
        proof.append(dict(stage=stage,seed=seed,board=rel(p),board_sha256=sha(p),validator=rel(va/'validation.json'),validation_sha256=sha(va/'validation.json')))
        for k,r in groups(rs).items():
            entries.append(dict(stage=stage,seed=seed,group=k,**aggregate(r)))
            count=Counter(x['lifts'] for x in r)
            hist.append(dict(stage=stage,seed=seed,group=k,**{'n'+str(n):count[n] for n in range(27)}))
        return rs
    def compare(stage,seed,rs,ref,base):
        for k,r in groups(rs).items():
            p=groups(ref)[k]
            a=aggregate(r);b=aggregate(p)
            ck(all(x['route_id']==y['route_id'] for x,y in zip(r,p)),'paired')
            m=dict(stage=stage,seed=seed,reference=base,group=k,
                   delta_lifts=a['lifts']-b['lifts'],delta_first_pair=2*(b['zero']-a['zero']),
                   delta_excess=a['excess']-b['excess'],delta_length_m=a['length_m']-b['length_m'],
                   delta_xy_m=a['xy_m']-b['xy_m'],delta_extra_m=a['extra_m']-b['extra_m'],
                   delta_mean_loss_db=a['mean_loss_db']-b['mean_loss_db'],
                   more_lifts=sum(x['lifts']>y['lifts'] for x,y in zip(r,p)),
                   fewer_lifts=sum(x['lifts']<y['lifts'] for x,y in zip(r,p)),
                   longer=sum(x['length_mm']>y['length_mm']+1e-7 for x,y in zip(r,p)),
                   shorter=sum(x['length_mm']<y['length_mm']-1e-7 for x,y in zip(r,p)))
            ck(m['delta_lifts']==m['delta_first_pair']+m['delta_excess'],'component')
            delta.append(m)
    for name in ('8204','1778'):
        obj=next(x for x in table(RED/'audit/historical_boards.csv') if x['board']=='Zero_'+name)
        historical=add(name,'archive',ROOT/obj['file'],RED/'audit/revalidation'/('Zero_'+name))
    ck(json.loads(gzip.decompress(PAPER.read_bytes()))['routes']==read(OPT/'result/routes_ramp.json')['routes'],'O0 archive')
    for seed in SEEDS:
        samples={}
        for src,root,stages in [('red',RF,'D0 D1 D2 D3 D4'),('09',UF,'Z_C3 D0 D1 D2 D3 R1 R2 R3 P2 P3 fresh/D4 fresh/D5 fresh/D5t fresh/D6 fresh/D7')]:
            for step in stages.split():
                p=root/str(seed)/step
                stage=src+'_'+step.replace('/','_')
                if (p/'task.json').exists():budget.append(budgets(stage,seed,p))
                if step in ('P2','P3'):continue
                if step.startswith('fresh/'):
                    z=read(p/'solver.json')
                    steps.append(dict(seed=seed,stage=stage,n_options=z['n_options'],n_edges=z['n_edges'],runtime_s=z['runtime_s'],objective=z['stages'][-1]['stage'],optimal=z['optimal']))
                samples[stage]=add(stage,seed,p/'routes.json',p)
                compare(stage,seed,samples[stage],historical,'1778')
        for name,base in (('red_D0','09_Z_C3'),('red_D4','09_D3'),('red_D4','red_D0'),('red_D4','red_D2'),('09_D3','09_Z_C3'),('09_R1','09_D3'),('09_R2','09_R1'),('09_R3','09_R2'),('09_fresh_D4','09_R3'),('09_fresh_D5','09_R3')):
            compare(name,seed,samples[name],samples[base],base)
        for y,r in zip(historical,samples['red_D4']):
            routes.append(dict(seed=seed,**r,old_lifts=y['lifts'],old_length_mm=y['length_mm'],old_xy_mm=y['xy_mm'],old_zero=y['zero'],old_excess=y['excess'],delta_lifts=r['lifts']-y['lifts'],delta_length_mm=r['length_mm']-y['length_mm']))
        print('audited',seed,flush=True)
    for label,rows,by in [('stages',entries,['stage','group']),('budgets',budget,['stage']),('gap',delta,['stage','reference','group']),('distribution',hist,['stage','group']),('library09',steps,['stage'])]:
        dump(label+'_seeds',rows);dump(label+'_means',avg(rows,by))
    dump('matched_D4_1778',routes);dump('inputs',proof)

def lineage():
    import collections
    allfiles=[p for d in ('runs','master','finish','merge') for p in (OPT/d).glob('*/validation.json')]+[OPT/'result/validation.json']
    stats={p.parent.relative_to(OPT).as_posix():read(p) for p in allfiles}
    def idem(s):
        return hashlib.sha256(json.dumps(s['parts'],sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
    parents=defaultdict(list)
    for loc,v in stats.items():parents[v['board_sha256']].append(loc)
    boards={};layout={};axes=[];nodes=[];sources=[];special=defaultdict(list)
    ref=read(OPT/'result/routes_ramp.json')['routes']
    refhash=[idem(z) for z in ref]
    laws={i for i,r in enumerate(ref) if any(t['kind'] not in ('flat','transition') for t in r['parts'])}
    def board(loc):
        if loc in boards:return
        v=stats[loc];p=OPT/loc
        ck(v['experimental_geometry_pass'] and v['routes']==1024 and v['same_plane_crossings']==0 and v['clearance']['pass_'],loc)
        file=next(p.glob('routes_*.json'))
        ck(sha(file)==v['board_sha256'],(loc,'sha'))
        rr=read(file)['routes']
        m=[measures(r) for r in rr];q=aggregate(m)
        ck(len(rr)==1024 and all(r['route_id']==i+1 for i,r in enumerate(rr)) and v['lifts']==q['lifts'] and close(q['length_m'],v['length_mm']/1000),loc)
        h=[idem(z) for z in rr]
        boards[loc]=m;layout[loc]=h
        node=dict(path=loc,sha256=v['board_sha256'],**q,identical_to_result=sum(a==b for a,b in zip(h,refhash)))
        if (p/'proof.json').exists():
            cert=read(p/'proof.json')
            ck(sha(p/'proof.json')==v['proof_sha256'],loc)
            ins=[(p/d['directory']).resolve().relative_to(OPT).as_posix() for d in cert['inputs']]
            for k,(name,meta) in enumerate(zip(ins,cert['inputs'])):
                board(name)
                ck(stats[name]['board_sha256']==meta['board_sha256'] and stats[name]['lifts']==meta['lifts'],name)
                match=sum(1 for i in range(1024) if layout[name][i]==h[i])
                chosen=sum(k==min(a[b]['sources']) for a,b in zip(cert['domains'],cert['selected_indices']))
                axes.append(dict(parent=name,child=loc,kind='MILP',index=k,parent_lifts=stats[name]['lifts'],child_lifts=v['lifts'],delta=v['lifts']-stats[name]['lifts'],exact_matches=match,attributed_to_first_source=chosen))
            for i,(dom,j) in enumerate(zip(cert['domains'],cert['selected_indices'])):
                ck(set(dom[j]['sources'])=={k for k,name in enumerate(ins) if layout[name][i]==h[i]},(loc,i,'selection'))
                if loc=='result':
                    src=dom[j]['sources']
                    sources.append(dict(route_id=i+1,group=cohort(i+1),num_sources=len(src),sources='|'.join(ins[k] for k in src),first_src=ins[min(src)],
                                from_first_board=int(0 in src),route_min=min(o['lifts'] for o in dom),**{k:m[i][k] for k in ('lifts','length_mm','through_tilt','through_straight','skew')},
                                delta_lifts=m[i]['lifts']-boards[ins[0]][i]['lifts'],delta_mm=m[i]['length_mm']-boards[ins[0]][i]['length_mm']))
            best=min(stats[name]['lifts'] for name in ins)
            node.update(inputs=len(ins),variants=cert['unique_routes'],witnesses=v['witnessed_conflicts'],unconstrained_route_min=cert['routewise_lower_bound'],best_input=best,
                        gained_from_best=best-v['lifts'],first_input=ins[0],diff_from_first=sum(a!=b for a,b in zip(h,layout[ins[0]])),exact=v['exact_library_optimum'])
        elif v.get('source_sha256'):
            ps=[a for a in parents[v['source_sha256']] if a!=loc]
            if ps:
                parent=ps[0];board(parent)
                node.update(parent=parent,parent_lifts=stats[parent]['lifts'],from_parent=stats[parent]['lifts']-v['lifts'])
                axes.append(dict(parent=parent,child=loc,kind=loc.split('/')[0],index='',parent_lifts=stats[parent]['lifts'],child_lifts=v['lifts'],delta=v['lifts']-stats[parent]['lifts'],exact_matches=sum(a==b for a,b in zip(h,layout[parent]))))
                if loc.startswith(('finish/','merge/')):
                    if (p/'patches.json').exists():
                        node.update({'patch_'+key:val for key,val in read(p/'patches.json')['counts'].items()})
                    for i in laws:
                        if h[i]==refhash[i] and layout[parent][i]!=h[i]:
                            special[i].append((loc,parent))
        nodes.append(node)
    for n in ('result','runs/s1','runs/s2','runs/s2c','runs/epsilon','runs/p1','runs/p3','merge/s2','merge/epsilon','merge/fin2'):board(n)
    dump('lineage',nodes);dump('lineage_edges',axes);dump('selected_sources',sources)
    ck(set(special)==laws,(set(special),laws))
    options={};evidence=[]
    for i in sorted(laws):
        alts=special[i]
        ck(len({layout[source][i] for _,source in alts})==1,(i,alts))
        child,parent=alts[0]
        initial=read(next((OPT/parent).glob('routes_*.json')))['routes'][i]
        old=boards[parent][i];final=boards['result'][i]
        ck(old['skew']+old['through_tilt']+old['through_straight']==0,'not an ordinary parent')
        typ='tilted' if final['through_tilt'] else ('skew' if final['skew'] else 'straight')
        options[i]=(typ,initial)
        evidence.append(dict(route_id=i+1,group=cohort(i+1),kind=typ,parent=parent,child=child,equal_sources='|'.join(b+'->'+a for a,b in alts),
            old_lifts=old['lifts'],lifts=final['lifts'],delta_lifts=final['lifts']-old['lifts'],delta_length_mm=final['length_mm']-old['length_mm'],parent_parts=layout[parent][i],result_parts=refhash[i]))
    dump('patches_1778',evidence)
    return options

def replay(options):
    """Restore unchanged full parent routes. No geometry generation or search."""
    sys.path.insert(0,str(RED))
    import wg,verify
    wg.BASE=OUT
    original=read(OPT/'result/routes_ramp.json')
    summaries=[]
    for name,kinds in [('original',set()),('restore_tilt_skew',{'tilted','skew'}),('restore_straight',{'straight'}),('restore_all',{'tilted','straight','skew'})]:
        rows=original['routes'].copy();codes=[]
        for i,(typ,rep) in options.items():
            if typ in kinds:
                rows[i]=rep;codes.append(i+1)
        d=OUT/'replay'/name
        board=d/'routes.json'
        wg.write(board,{**original,'routes':rows},True)
        result=verify.check_file(board,d,False)
        measured=aggregate([measures(r) for r in rows]);raw=result if result['passed'] else result['subset_only']
        ck(measured['lifts']==raw['transitions'] and close(measured['length_m'],raw['length_m']),name)
        summaries.append(dict(test=name,restored=len(codes),ids='|'.join(map(str,codes)),passed=result['passed'],routed=result['routed'],crossings=result['crossings'],
                              violations=result['violations'],unresolved=result['unresolved'],min_clearance_um=result['min_clearance_um'],min_radius_mm=result['min_radius_mm'],max_step_um=result['max_step_um'],
                              mean_loss_db=raw.get('mean_loss_db'),unpriced=result['unpriced_routes'],**measured,sha256=result['geometry_sha256']))
        print(name,result['passed'],raw['transitions'],raw['length_m'],result['violations'],flush=True)
    dump('replay',summaries)

def logs():
    code=(OPT/'rebuild.py').read_text(encoding='utf-8-sig')
    configs=ast.literal_eval(next(a for a in ast.parse(code).body if isinstance(a,ast.Assign) and a.targets[0].id=='DATA').value)
    log=[];opts=[];partial=[]
    for name,(parent,quantity,exe,param) in configs.items():
        p=OPT/'runs'/name
        v=read(p/'validation.json')
        if parent:ck(v['source_sha256']==read(OPT/parent/'validation.json')['board_sha256'],name)
        ck(sha(p/'moves.txt')==v['moves_sha256'],(name,'moves'))
        seed,ds,passes,width,z,length,t,*mode=param.split()
        cfg=dict(run=name,parent=parent or 'ten_ideas_1024/corridor/narrow',catalog_parameter=quantity,exe=exe,seed=seed,dp_step_mm=ds,rounds=int(passes),width_or_repair_cap=width,feeZ=z,feeL=length,temp=t,mode=mode[0] if mode else '')
        records={}
        for line in (p/'run.log').read_text().splitlines():
            if line.startswith('init '):
                p0=line.split()
                partial.append(dict(run=name,pass_id=int(p0[1]),lifts_while_partial=int(p0[3]),direct=int(p0[5]),missing=int(p0[7]),ejected=int(p0[9]),failed=int(p0[11])))
            elif ' changes ' in line:
                it,_,count,_,n,_,worst,_,direct,_,dz,_,mm=line.split()
                item=dict(run=name,completed_rounds=int(it)+1,changes=int(count),lifts=int(n),max_lifts=int(worst),zero=int(direct),vertical_mm=float(dz),length_m=float(mm)/1000)
                log.append(item);records[int(it)]=item
        ck(records and min(x['lifts'] for x in records.values())==v['lifts'],name)
        for fp in [p/'moves.txt',*sorted(p.glob('iter*.txt'))]:
            data=[r.split() for r in fp.read_text().splitlines()]
            keys=[int(r[1]) for r in data];lock={int(r[0]) for r in data if r[1]=='-2'}
            nmoves=sum((len(r)-2)//3 for r in data)
            rids={int(r[0]) for r in data}
            ck(len(rids)==len(data) and all((len(r)-2)%3==0 for r in data),name)
            if exe=='seed':
                ck(1024==len(rids) and (lock==FIX if name=='s2' else len(lock)==215),(name,'preinstalled'))
                ck(nmoves==(v['lifts'] if fp.name=='moves.txt' else records[int(fp.stem[4:])]['lifts']),name)
            opts.append(dict(**cfg,snapshot=fp.name,completed_rounds=max(records)+1 if fp.name=='moves.txt' else int(fp.stem[4:])+1,preinstalled=len(lock),omitted_unchanged=1024-len(rids),
                        inherited_xy0=keys.count(0),offset1_16=sum(1<=k<=16 for k in keys),random17_224=sum(17<=k<=224 for k in keys),
                        radius_or_pairedS225_plus=sum(225<=k for k in keys),recorded_lifts=nmoves,sha256=sha(fp)))
    dump('history_convergence',log);dump('history_partial',partial);dump('history_schedule',opts)
    files=[OPT/k for k in ['seed.cpp','chain.cpp','duo.cpp','search.cpp','pivot.cpp','geometry.py','rebuild.py','verify.py','master/solve.py','master/fast.py','master/check.py','finish/solve.py','merge/merge.py','proof/direct.json','result/proof.json','result/validation.json']]
    files += [q/f for q in (UN,RED) for f in ('02_Router/netlist.py','02_Router/kernel.cpp','02_Router/advanced.hpp','03_Geometry/catalogue.py','06_Validation/verify.py','01_Inputs/connections.csv')]
    files+= [PAPER,UN/'03_Geometry/enrich.py',RED/'03_Geometry/orthogonal.py',RED/'run.py',RED/'study.py']
    dump('source_files',(dict(source=rel(f),sha256=sha(f)) for f in files))

def certificate():
    with (OUT/'certificate.log').open('w',encoding='utf-8') as out:
        subprocess.run([sys.executable,'-B','-u',str(OPT/'verify.py')],cwd=OPT,stdout=out,stderr=subprocess.STDOUT,check=True)
if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--certificate',action='store_true')
    arg.add_argument('--skip-replay',action='store_true')
    args=arg.parse_args()
    if args.certificate:certificate()
    logs()
    options=lineage()
    if not args.skip_replay:replay(options)
    studies()

