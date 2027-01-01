"""Independent gate and ledger audit. Does not run a router.
python -B audit/check_gates.py formal --catalogues
python -B audit/check_gates.py formal --boards
python -B audit/check_gates.py check03 --boards --available
All outputs are confined to audit/gates_<campaign>/.  Catalogue checks use the
paper's curve decoder, never the candidate generator or optimizer.
"""
import argparse, csv, gzip, json, math, hashlib, struct, sys, os, statistics
from collections import Counter, defaultdict
from pathlib import Path
from contextlib import ExitStack
OUT=Path(__file__).resolve().parent
BASE=OUT.parent
sys.path.insert(0,str(BASE/'06_Validation'))
sys.dont_write_bytecode=True
import curve_metrics as cm

NET=BASE/'01_Inputs/connections.csv'
PIN='a4c9333742e46dbd3531b35ede0aa411c493515a2e57c33f8c30af06224f5dd1'
BANKS={'T':'','S':'S','L':'L','U':'U','O':'P','P':'SLUP','F':'SLUPH'}
CODES=('T','S','L','U','P','Hs','Ht')
FAMILIES={'T':0,'S':1,'Hs':2,'Ht':3,'L':4,'P':4,'U':4}
NAMES=('ordinary','short_s','inclined','through','extra_planar')
ARMS=dict(B0='T',B1='T',B2='T',B3='T',C1='S',C2='L',C3='U',C5='O',C4off='P',A2='F')
AUX={'D'+str(k):'F' for k in range(5)}
REL=('opposite','adjacent','same')
ZMAP={'1':7,'2':17}
LEAD=.25+math.sqrt(.45*59.55)
TOL=1e-7
def need(ok,tag):
    if not ok:raise ValueError(tag)
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(p,data):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        names=list(dict.fromkeys(k for r in data for k in r))
        w=csv.DictWriter(f,names);w.writeheader();w.writerows(data)
def jwrite(p,j):p.write_text(json.dumps(j,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
def check_done(p):
    z=read(p/'done.json')['files']
    for f,h in z.items():need(sha(p/f)==h,(p,f,'file digest'))
    return z
def endpoint(row,end):
    s=row[end+'_side']
    c=int(row[end+'_connector'][1:])
    t=int(row[end+'_column'])
    u=5.625+9*(c-1)+(t-1)/4
    return dict(W=complex(0,u),E=complex(150,u),S=complex(u,0),N=complex(u,150))[s],dict(W=1,E=-1,S=1j,N=-1j)[s]
def flags(bank):
    s=BANKS[bank]
    return dict(short_s='S' in s,diagonal='L' in s,opposite_tangent='P' in s,compact='U' in s,
                through='H' in s,inclined='H' in s,extra_planar=bool(set('LUP')&set(s)),
                variable_radius=False,conventional=True,calibrated=True)
def crosscheck(root):
    core=read(root/'core_lock.json')
    cfg=core['config']
    need(cfg['catalogues']==BANKS and all(cfg['banks'][a]==b for a,b in (ARMS|AUX).items()),'bank mapping')
    need(sha(NET)==PIN,'netlist')
    for p,h in core['inputs'].items():need(sha(BASE/p)==h,('input hash',p))
    if root.name=='formal':
        for p,h in core['files'].items():need(sha(BASE/p)==h,('source hash',p))
        if (root/'permitted_lock.json').exists():
            permit=read(root/'permitted_lock.json')
            need(permit['config']==cfg and permit['seeds']==core['seeds'],'inconsistent lock')
            for p,h in permit['files'].items():need(sha(BASE/p)==h,('permitted source',p))
    return core
PORTS={int(t['route_id']):t for t in rows(NET)}
DEV=read(BASE/'05_Optical_Model/registered_local.json')
def code_of(rel,ps):
    dev=[q for q in ps if q['kind']=='device']
    flats=[p for p in ps if p['kind']=='line']
    arcs=[p for p in ps if p['kind']=='arc']
    diagonal=any(min(abs(a-b) for a,b in zip(p['p0'],p['p1']))>TOL for p in flats)
    non90=any(abs(abs(q['sweep'])-math.pi/2)>TOL for q in arcs)
    short=any(a['kind']==b['kind']=='arc' and a['sweep']*b['sweep']<0 for a,b in zip(ps,ps[1:]))
    if dev:
        need(len(dev)==1 and not short,'multi device or hidden S')
        return ('Hs' if DEV[dev[0]['id']]['kind']=='skew_turn' else 'Ht'),diagonal
    if rel=='same':
        need(not diagonal and not short and not non90 and len(arcs)==2 and arcs[0]['sweep']*arcs[1]['sweep']>0,'U syntax')
        h=math.dist(ps[0]['p0'],arcs[0]['p0'])
        return ('U' if h<LEAD-TOL else 'T'),False
    if short:
        need(not diagonal,'short S with oblique line')
        return 'S',False
    if diagonal:
        need(non90,'diagonal without turn')
        return ('L' if rel=='adjacent' else 'P'),True
    need(not non90,'orthogonal path has oblique turn')
    return 'T',False

def encode_and_check(i,ps,code):
    # Validate each nominal curve, its boundary normals and complete binary
    # payload. Spatial templates are shifted to a legal interior anchor for
    # analytic checks. All reachable body levels are tested separately below.
    r=PORTS[i];p,d=endpoint(r,'source');end,n=endpoint(r,'target')
    raw=bytearray();raw.extend(struct.pack('<ii',FAMILIES[code],len(ps)))
    dz=0;arcR=[];lines=[];spatial=False;segments=[]
    for q in ps:
        if q['kind']!='device':
            s=cm.Segment(i,q)
            need(abs(s.p-p)<TOL and abs(s.tan0-d)<TOL,(i,code,'join'))
            p,d=s.q,s.tan1
            if s.c is not None:arcR.append(s.radius)
            segments.append(s)
            if s.c is None:lines.append(s.length())
            raw.extend(struct.pack('<ii10d',0,1,*q['p0'],0.,*q['p1'],0.,*q.get('center',(0.,0.)),0.,abs(q.get('sweep',0.))))
            continue
        t=DEV[q['id']];dz=t['dz']
        need(0<abs(dz)<=9 and q['dz']==dz,(i,'step'))
        origin=complex(*q['p0']);heading=complex(*q['heading'])
        need(abs(p-origin)<TOL and abs(d-heading)<TOL,(i,'device entry'))
        raw.extend(struct.pack('<ii',dz,len(t['pieces'])))
        def mov(pt):
            u=origin+heading*complex(*pt[:2])
            return [u.real,u.imag,pt[2]]
        x=(p.real,p.imag,.125)
        slope=(d.real,d.imag,0.)
        for element in t['pieces']:
            a=mov(element['start']);b=mov(element['end']);c=mov(element['center']) if 'center' in element else (0.,0.,0.)
            raw.extend(struct.pack('<10d',*a,*b,*c,element.get('sweep_rad',0.)))
            shifted=dict(element)
            for k,pt in [('start',a),('end',b),('center',c)]:
                if k in shifted:shifted[k]=[*pt[:2],pt[2]+.125]
            need(math.dist(x,shifted['start'])<TOL,(i,'3d position'))
            new=cm.ramp_tangents(shifted,slope,i,.05*dz)
            if 'radius_mm' in element:
                need(element['radius_mm']>=15-1e-8,(i,'device radius'))
                spatial|=abs(b[2]-a[2])>TOL and abs(slope[0]*new[1]-slope[1]*new[0])>TOL
            slope=new;x=shifted['end']
        need(spatial and abs(x[2]-.125-.05*dz)<TOL and abs(slope[2])<TOL,(i,code,'turn and lift'))
        p=complex(*x[:2]);d=complex(*slope[:2])
    need(abs(p-end)<TOL and abs(d+n)<TOL,(i,'target'))
    need(ps[0]['kind']==ps[-1]['kind']=='line',(i,'body leads'))
    nested=any(v>15+TOL for v in arcR)
    if nested:
        need(code=='U' and len(set(arcR))==1 and abs(lines[0]-.01)<TOL and i in NEST,(i,'nonstandard radius'))
        rank=(arcR[0]-15.005)/.085
        need(abs(rank-round(rank))<TOL and rank>=-TOL,(i,'nest rank'))
    if not dz:
        for a,j in enumerate(segments):
            for k in segments[a+2:]:
                if not (j.box[0]<=k.box[2] and k.box[0]<=j.box[2] and j.box[1]<=k.box[3] and k.box[1]<=j.box[3]):continue
                need(not any(j.contains(pt) and k.contains(pt) for pt in cm.roots(j,k)),(i,code,'self crossing'))
    z=ZMAP[r['source_row']];u,w=lines[0],lines[-1]
    def fit(v,length):
        g=abs(z-v)*.05
        return 0<=v<20 and g<=.450000001 and (not g or length>=.2+math.sqrt(g*(60-g)))
    def available(h):
        if len(ps)==1 and u<.4+2*math.sqrt(.05*abs(h-z)*(60-.05*abs(h-z))):return False
        return (fit(h,u) and fit(h+dz,w)) or (fit(h-dz,u) and fit(h,w))
    mask=sum((1<<h) for h in range(20) if available(h))
    return bytes(raw),mask,nested

def projection(ps):
    # Normalize only contiguous straight segments. This reverses the split
    # of a straight into the platform / vertical double arc / platform.
    out=[]
    for p in ps:
        k=p['kind']
        if k=='line':
            if out and out[-1][0]=='l':out[-1][3:]=p['p1']
            else:out.append(['l',*p['p0'],*p['p1']])
        elif k=='arc':out.append(['a',*p['p0'],*p['p1'],*p['center'],p['radius'],p['sweep']])
        else:out.append(['d',p['id'],*p['p0'],*p['heading'],p['dz']])
    return digest(json.dumps([[x if isinstance(x,str) else round(x*1e7) for x in row] for row in out],separators=(',',':')).encode())
NEST={int(x['route_id']) for x in rows(BASE/'01_Inputs/reconstructed_ports.csv') if int(x['locked'])}
def catalogues(root,out):
    from contextlib import ExitStack
    core=crosscheck(root)
    own=defaultdict(list);group_rows=[];registry=[];summary=[]
    with ExitStack() as stack:
        js={};binf={};cs={};totals={};basis=defaultdict(dict)
        for b in BANKS:
            d=root/'shared'/b;check_done(d);j=read(d/'catalog.json')
            need(j['input_sha256']==PIN and j['locked']==0 and j['plans_sha256']==sha(d/'bodies.jsonl.gz') and j['sha256']==sha(d/'catalog.bin'),(b,'metadata'))
            need(all(j['features'][k]==v for k,v in flags(b).items()),(b,'feature switches'))
            js[b]=stack.enter_context(gzip.open(d/'bodies.jsonl.gz','rb'))
            binf[b]=stack.enter_context(open(d/'catalog.bin','rb'))
            need(struct.unpack('<ii',binf[b].read(8))==(24031,1024),(b,'file signature'))
            cs[b]=rows(d/'catalog.csv');totals[b]=Counter()
            registry.append(dict(bank=b,**{k:j[k] for k in ('options','locked','input_sha256','sha256','plans_sha256')},catalog_sha256=sha(d/'catalog.json'),**j['features']))
        for i,r in PORTS.items():
            rel=r['relation'];z=ZMAP[r['source_row']]
            allopts={b:json.loads(js[b].readline()) for b in BANKS}
            info=[];keys={};codes=[];candidates=[]
            for k,(fam,ps) in enumerate(allopts['F']):
                c,diag=code_of(rel,ps)
                need(fam==FAMILIES[c],(i,k,c,'family'))
                blob,mask,nested=encode_and_check(i,ps,c)
                uid=projection(ps)
                need(uid not in keys,(i,k,'duplicate'))
                keys[uid]=k
                codes.append(c)
                info.append([c,mask,uid,int(diag),int(nested)])
                candidates.append(blob)
            own['info'].append(info)
            for b in BANKS:
                # Every narrower bank must be precisely the corresponding
                # subsequence of the full catalogue, not a new random draw.
                take=[k for k,c in enumerate(codes) if c=='T' or c[0] in BANKS[b]]
                need([allopts['F'][k] for k in take]==allopts[b],(i,b,'projection collection changed'))
                need(take and take[0]==0 and codes[0]=='T',(i,b,'conventional missing'))
                own[b].append(take)
                f=binf[b]
                need(struct.unpack('<iiii',f.read(16))==(i,z,0,len(take)),(i,b,'binary metadata'))
                payload=b''.join(candidates[k] for k in take)
                need(f.read(len(payload))==payload,(i,b,'candidate binary differs'))
                cnt=Counter(NAMES[FAMILIES[codes[k]]] for k in take)
                totals[b].update(cnt)
                row=cs[b][i-1]
                need(int(row['route_id'])==i and int(row['locked'])==0 and all(cnt[t]==int(row[t]) for t in NAMES),(i,b,'count'))
                for code in set(codes[k]for k in take):
                    subset=[k for k in take if codes[k]==code]
                    ar=[info[k] for k in subset]
                    group_rows.append(dict(bank=b,route_id=i,relation=rel,shape=code,proposals=len(ar),eligible_any_level=sum(bool(t[1]) for t in ar),
                        eligible_on_interface=sum(bool(t[1]&(1<<z)) for t in ar),eligible_level_slots=sum(t[1].bit_count() for t in ar),
                        diagonal_routes=sum(t[3] for t in ar),nested=sum(t[4] for t in ar),
                        ordered_candidate_sha256=digest(b''.join(candidates[k] for k in subset))))
        for b in BANKS:
            need(not js[b].read(1) and not binf[b].read(1) and len(cs[b])==1024,(b,'end of stream'))
            j=read(root/'shared'/b/'catalog.json')
            need(totals[b].total()==j['options'] and all(totals[b][f]==j['by_family'][f] for f in NAMES),(b,'family counts'))
    for b in BANKS:
        for tag in REL:
            for c in CODES:
                a=[t for t in group_rows if (t['bank'],t['relation'],t['shape'])==(b,tag,c)]
                if not a:continue
                summary.append(dict(bank=b,relation=tag,shape=c,routes=len(a),routes_any_eligible=sum(t['eligible_any_level']>0 for t in a),
                    **{k:sum(t[k] for t in a) for k in ('proposals','eligible_any_level','eligible_on_interface','eligible_level_slots','diagonal_routes','nested')}))
    save(out/'catalogues.csv',registry)
    save(out/'candidate_routes.csv',group_rows)
    save(out/'candidate_summary.csv',summary)
    p=out/'mapping.json.gz'
    with gzip.open(p,'wt',encoding='utf-8',compresslevel=2)as z:json.dump(own,z,separators=(',',':'))
    jwrite(out/'catalogue_check.json',dict(passed=True,projection_hash_digits=7,banks=7,routes_per_bank=1024,locked_per_bank=0,
        ordered_subsets_match=True,complete_binary_match=True,eligibility_scope='Open board, one-body endpoint constraints, 0.1 mm lead on either side of a vertical S',mapping_sha256=sha(p),
        metadata_sha256={t['bank']:t['catalog_sha256'] for t in registry},core_lock=sha(root/'core_lock.json')))
    print('Catalogues verified',[(t['bank'],t['options']) for t in registry],flush=True)
def actual_ps(r):
    """Recover only the horizontal support path of ordinary ramps.
    Spatial devices keep ID, exact entry pose and signed height increment."""
    out=[]
    for b in r['parts']:
        if b['kind']=='flat':out.extend(b['primitives'])
        elif b['kind']=='transition':
            out.append(dict(kind='line',p0=b['start'],p1=b['end']))
        else:
            j=b['device_id'];t=DEV[j]
            need(t['kind']==b['kind'] and len(b['pieces'])==len(t['pieces']),'device record')
            x=out[-1];a=complex(*x['p0']);v=complex(*x['p1'])-a
            d=v/abs(v);start=b['pieces'][0]['start'];p=complex(*start[:2])
            for q,s in zip(b['pieces'],t['pieces']):
                need(q['kind']==s['kind'],'device substitution')
                for k in ('start','end','center'):
                    if k not in s:continue
                    w=p+d*complex(*s[k][:2])
                    need(math.dist(q[k],[w.real,w.imag,start[2]+s[k][2]])<TOL,'device transformation')
            out.append(dict(kind='device',id=j,p0=start[:2],heading=[d.real,d.imag],dz=t['dz']))
    return out

def moves(d):
    return {int(q[0]):int(q[1]) for q in (s.split() for s in d.read_text().splitlines())}
def intcsv(p):return {int(x['route_id']):x for x in rows(p)}
def board(root,core,data,seed,arm):
    d=root/str(seed)/arm;files=check_done(d)
    allow=arm in ARMS
    bank=(ARMS|AUX)[arm]
    labels=d.parent/core['config']['methods'].get(arm,'sa')/'labels.in'
    lbl={int(a):int(b) for a,b in (q.split() for q in labels.read_text().splitlines())}
    task=read(d/'task.json');v=read(d/'validation.json')
    need(task['input_sha256']==PIN and task['labels_sha256']==sha(labels) and task['catalog']==read(root/'shared'/bank/'catalog.json'),(d,'task provenance'))
    need(task['allow_crossings']==allow and task['catalog']['locked']==0 and all(task['flags'][k]==t for k,t in flags(bank).items()),(d,'switches'))
    need(v['source_sha256']==PIN and v['geometry_sha256']==files['routes.json'] and v['allow_crossings']==allow,(d,'reference'))
    need(v['routed']+v['missing']==1024 and v['passed']==(v['geometry_valid'] and v['complete']),(d,'inconsistent verdict'))
    aggregate=v if v['passed'] else v['subset_only']
    changed=not allow and arm!='D0'
    if allow:
        cap=core['config']['allow_dp']
        need(task['mode']=='single_body' and task['budget']==task['calls']==cap,(d,'budget'))
        chs=intcsv(d/'routes_choices.csv')
    else:
        c=rows(d/'counts.csv')[0]
        cap=int(c['calls'])
        need(task['binary_sha256']==core['exe'] and int(c['fixed_installs'])==0,(d,'kernel'))
        if changed:
            s=d.parent/'D0/final.moves';keys0=moves(s)
            need(task['start_sha256']==sha(s) and task['dp_budget']==cap and task['move_xy']==(arm in ('D3','D4')) and task['joint']==(arm in ('D2','D4')),(d,'factorial'))
            if root.name=='formal':need(cap==core['config']['factorial_dp'],(d,'DP calls'))
    abbr=dict(seed=seed,arm=arm,bank=bank,full_board_ok=int(v['passed']),missing_routes=v['missing'],missing_ids='|'.join(map(str,v['missing_ids'])))
    mapped=data[bank];info=data['info'];ledger=rows(d/'evaluations.csv')
    need(len(ledger)==cap,(d,'ledger'))
    attempts=Counter();passed=Counter();requested=Counter();eligible=Counter();stages=Counter()
    old=set();codes_per_i={};slots=defaultdict(set);preserved=[];prefilter=0;fallback=0
    used=Counter();diag=Counter();depth=defaultdict(list);arm_mm=defaultdict(list)
    for i,r in PORTS.items():
        z=lbl[i];rel=r['relation']
        for key in mapped[i-1]:
            code,mask,*_=info[i-1][key]
            if mask&(1<<z):eligible[rel,code]+=1
    frozen=arm in ('D1','D2')
    for n,t in enumerate(ledger,1):
        i=int(t['route_id']);k=int(t['key']);m=mapped[i-1];a=info[i-1]
        need(int(t['call'])==n and lbl[i]==int(t['assigned']) and 0<=k<len(m),(d,n,'identity'))
        code,mask,uid,diagonal,nested=a[m[k]]
        rel=PORTS[i]['relation'];fam=int(t['family'])
        need(fam==FAMILIES[code],(d,n,'code'))
        attempts[rel,code]+=1
        if frozen:need(k==keys0[i],(d,n,'fixed XY changed'))
        if allow:
            h=int(t['level']);req=int(t['requested_key']);rf=int(t['requested_family']);skip=int(t['prefilter_skips'])
            need(0<=req<len(m) and FAMILIES[a[m[req]][0]]==rf and (mask&(1<<h)),(d,n,'eligibility'))
            requested[rel,a[m[req]][0]]+=1
            if skip:
                domain=[j for j,x in enumerate(m) if FAMILIES[a[x][0]]==rf]
                off=domain.index(req)
                queue=domain[off:]+domain[:off]+[0]
                need(queue[skip]==k and all(not (a[m[s]][1]&(1<<h)) for s in queue[:skip]),(d,n,'prefilter ledger'))
                prefilter+=skip;fallback+=int(rf!=fam)
            else:need(k==req,(d,n,'unexplained replacement'))
            stage=t['stage'];stages[stage]+=1
            if stage=='pack':
                j=int(t['slot']);slots[i].add(j)
                if j<2:
                    need(code=='T' and h==lbl[i],(d,n,'protected slot'))
                    preserved.append([i,j,uid,h])
            ok=int(t['feasible'])
            need(ok==int(t['reason']=='ok'),(d,n,'feasibility'))
            if code=='T':old.add((i,uid,h))
        else:
            ok=int(t['feasible_or_soft']);stages['secondary_dp' if i!=int(t['leader']) else 'leader_dp']+=1
        passed[rel,code]+=ok
    if allow:
        need(len(slots)==1024 and all(x==set(range(6)) for x in slots.values()) and len(preserved)==2048 and stages['pack']==6144,(d,'pack counts'))
    else:
        need(cap==int(c['ordinary_dp'])+int(c['spatial_dp']),(d,'DP sum'))
    plan=moves(d/('routes.moves' if allow else 'final.moves'))
    ch=intcsv(d/'channels.csv')
    out=[];allroutes=read(d/'routes.json')['routes']
    need(len(allroutes)==v['routed'] and {r['route_id'] for r in allroutes}==set(PORTS)-set(v['missing_ids'])==set(plan)==set(ch),(d,'route ids'))
    for r in allroutes:
        i=r['route_id'];rel=PORTS[i]['relation'];k=plan[i]
        idx=mapped[i-1][k]
        code,mask,uid,diagonal,nested=info[i-1][idx]
        ps=actual_ps(r)
        need(projection(ps)==uid,(d,i,k,code,'wrong projection'))
        need(code_of(rel,ps)==(code,bool(diagonal)),(d,i,k,code,'classifier'))
        need(int(ch[i]['short_s'])>0 if code=='S' else int(ch[i]['short_s'])==0,(d,i,'S signature'))
        need((int(ch[i]['inclined']),int(ch[i]['through']))==(int(code=='Hs'),int(code=='Ht')),(d,i,'device signature'))
        if allow:
            choice=chs[i];call=int(choice['call']);t=ledger[call-1]
            h=int(choice['used'])
            need(t['feasible']=='1' and int(t['route_id'])==i and int(t['key'])==k==int(choice['key']) and int(choice['family'])==int(t['family']) and int(t['level'])==h,(d,i,'selection'))
            need(abs(float(t['length_mm'])-float(ch[i]['length_mm']))<1e-6 and int(t['lifts'])==int(ch[i]['transitions']),(d,i,'installed metrics'))
            levels=[round((p['z_mm']+.325)*20) for p in r['parts'] if p['kind']=='flat']
            need(h in levels and len(levels)<=4,(d,i,'body level'))
        elif frozen:need(k==keys0[i],(d,i,'final XY changed'))
        used[rel,code]+=1
        diag[rel]+=diagonal
        udepth=None;lead=None;rad=None
        if rel=='same' and code in ('U','T'):
            arc=next(t for t in ps if t['kind']=='arc')
            orig,_=endpoint(PORTS[i],'source')
            lead=abs(complex(*arc['p0'])-orig);rad=arc['radius'];udepth=lead+rad
            depth[rel].append(udepth);arm_mm[rel].append(lead)
        out.append(dict(**abbr,route_id=i,relation=rel,shape=code,key=k,full_catalogue_key=idx,diagonal_flat_line=diagonal,nested=nested,
            selected_label=lbl[i],body_level=h if allow else None,ordinary_U_arm_mm=lead,ordinary_U_depth_mm=udepth,U_radius_mm=rad,
            length_mm=ch[i]['length_mm'],lifts=ch[i]['transitions'],crossing_arms=ch[i]['crossing_incidence'],loss_db=ch[i]['loss_db']))
    grouped=[];adoption=[]
    for rel in (*REL,'all'):
        sub=[q for q in out if rel=='all' or q['relation']==rel]
        tot=len(sub);types=Counter(q['shape'] for q in sub)
        def sums(t):return math.fsum(float(q[t]) for q in sub)
        def avg(t):
            z=[q[t] for q in sub if q[t] is not None]
            return statistics.mean(z) if z else None
        def total(counter,c):return sum(counter[r,c] for r in (REL if rel=='all' else (rel,)))
        diag_count=sum(q['diagonal_flat_line'] for q in sub)
        adoption.append(dict(**abbr,relation=rel,routes=tot,**{c+'_routes':types[c] for c in CODES},**{c+'_fraction':types[c]/tot for c in CODES},
            any_diagonal=diag_count,any_diagonal_fraction=diag_count/tot,diagonal_on_spatial=diag_count-types['L']-types['P'],nested_U=sum(q['nested'] for q in sub),
            ordinary_U_n=types['U']+(types['T'] if rel=='same' else sum(q['shape']=='T' and q['relation']=='same' for q in sub)),
            mean_U_arm_mm=avg('ordinary_U_arm_mm'),mean_U_depth_mm=avg('ordinary_U_depth_mm'),mean_length_mm=sums('length_mm')/tot,
            total_m=sums('length_mm')/1000,lifts=int(sums('lifts')),crossing_arms=int(sums('crossing_arms')),all_height_unchanged=sum(int(q['lifts'])==0 for q in sub)))
        if rel!='all':
            for t in CODES:
                if not (total(attempts,t) or total(requested,t) or total(eligible,t) or types[t]):continue
                values=total(attempts,t)
                grouped.append(dict(**abbr,relation=rel,shape=t,eligible_on_label=total(eligible,t) if allow else None,
                    requested=total(requested,t) if allow else None,evaluated=values,feasible_or_soft=total(passed,t),
                    feasible_or_soft_rate=total(passed,t)/values if values else None,installed=types[t],population=tot,adoption=types[t]/tot))
    need(2*v['crossings']==adoption[-1]['crossing_arms'] and aggregate['transitions']==adoption[-1]['lifts'] and abs(aggregate['length_m']-adoption[-1]['total_m'])<1e-8,(d,'reconciliation'))
    budget=dict(**abbr,mode=task['mode'],routed=len(allroutes),validation_passed=v['passed'],calls=cap,traditional_calls=sum(attempts[r,'T'] for r in REL),
        unique_T_route_key_level=len(old) if allow else None,prefilter_skips=prefilter if allow else None,fallback_to_T=fallback if allow else None,
        **{k:stages[k] for k in ('pack','rescue','improve','leader_dp','secondary_dp')},
        protected_slot_count=len(preserved),protected_slots_sha256=digest(json.dumps(sorted(preserved)).encode()) if allow else None,
        labels_sha256=sha(labels),input_sha256=PIN,binary_catalogue_sha256=task['catalog']['sha256'],routes_sha256=files['routes.json'],
        ledger_sha256=files['evaluations.csv'],validation_sha256=files['validation.json'],initial_sha256=task.get('start_sha256'))
    return out,adoption,grouped,budget,old

def boards(root,out,available,include_d):
    core=crosscheck(root)
    if not (out/'catalogue_check.json').exists():catalogues(root,out)
    meta=read(out/'catalogue_check.json')
    need(meta['core_lock']==sha(root/'core_lock.json') and meta['mapping_sha256']==sha(out/'mapping.json.gz'),'changed mappings')
    for b in BANKS:
        check_done(root/'shared'/b)
        need(sha(root/'shared'/b/'catalog.json')==meta['metadata_sha256'][b],'changed catalogue')
    with gzip.open(out/'mapping.json.gz') as fh:data=json.load(fh)
    bytype=[];byshape=[];budgets=[];pairs=[];absent=[];expected=(ARMS|AUX) if include_d else ARMS
    prefix=('partial_' if available else '')+('with_D_' if include_d else '')
    with gzip.open(out/(prefix+'final_routes.csv.gz'),'wt',encoding='utf-8-sig',newline='') as f:
        w=None
        for seed in core['seeds']:
            kr={};old={}
            for a in expected:
                if not (root/str(seed)/a/'done.json').exists():
                    absent.append((seed,a));continue
                routes,adopt,groups,budget,old[a]=board(root,core,data,seed,a)
                if w is None:w=csv.DictWriter(f,list(routes[0]));w.writeheader()
                w.writerows(routes);bytype.extend(adopt);byshape.extend(groups);budgets.append(budget);kr[a]=budget
            for left,right in [('B3','C1'),('B3','C2'),('B3','C3'),('C4off','A2'),('B3','C5'),('B3','A2')]:
                if left not in kr or right not in kr:continue
                x,y=kr[left],kr[right]
                need(x['labels_sha256']==y['labels_sha256'] and x['protected_slots_sha256']==y['protected_slots_sha256'] and x['calls']==y['calls'],(seed,left,right,'pair'))
                pairs.append(dict(seed=seed,off=left,on=right,paired_budget=x['calls'],same_labels=True,same_first_two_pack_slots=True,paired_valid=int(x['validation_passed'] and y['validation_passed']),
                    off_T_calls=x['traditional_calls'],on_T_calls=y['traditional_calls'],delta_T_calls=y['traditional_calls']-x['traditional_calls'],
                    off_unique_T=len(old[left]),on_unique_T=len(old[right]),common_unique_T=len(old[left]&old[right]),
                    unique_T_only_off=len(old[left]-old[right]),unique_T_only_on=len(old[right]-old[left])))
            print('Checked',seed,list(kr),flush=True)
    for key,values in [('adoption_by_relation',bytype),('adoption_by_shape',byshape),('budget_audit',budgets),('paired_opportunities',pairs)]:
        if values:save(out/(prefix+key+'.csv'),values)
    jwrite(out/(prefix+'board_check.json'),dict(verified=len(budgets),passed=sum(t['full_board_ok'] for t in budgets),failed_boards=[(t['seed'],t['arm'],t['missing_ids']) for t in budgets if not t['full_board_ok']],expected=len(core['seeds'])*len(expected),missing=absent,
              geometry_digest_map=True,ledger_checked=True,paired_opportunities=len(pairs)))
    need(available or not absent,('unfinished groups',absent))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('campaign',nargs='?',default='formal')
    p.add_argument('--catalogues',action='store_true')
    p.add_argument('--boards',action='store_true')
    p.add_argument('--available',action='store_true')
    p.add_argument('--include-d',action='store_true')
    a=p.parse_args()
    need(a.campaign.isidentifier(),'campaign')
    root=BASE/'08_Results'/a.campaign;out=OUT/('gates_'+a.campaign);out.mkdir(exist_ok=True)
    if a.catalogues or not a.boards:catalogues(root,out)
    if a.boards:boards(root,out,a.available,a.include_d)
if __name__=='__main__':main()
