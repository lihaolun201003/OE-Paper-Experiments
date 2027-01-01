"""One body height and interface ramps. Strict historical line/arc windows.
No unrestricted height-sequence DP or multi-route changes on this branch.
"""
from wg import *
import math, random, collections
import continuous as g, engine, catalogue, netlist, verify
from strict.d56.index import prepare,D56Index
from primitives import index,length
from study import flags,CFG

def cells(a,b,c,d):
    for x in range(math.floor(a/5),math.floor(c/5)+1):
        for y in range(math.floor(b/5),math.floor(d/5)+1):
            yield x*1000+y
def schedule(ps,z,h):
    # Single body at h. With a turn-ramp, h is on one side of the turn.
    dz=next((p['dz']for p in ps if p['kind']=='device'),0)
    def span(a):return math.sqrt(.05*abs(a)*(60-.05*abs(a)))
    for a,b in sorted(set([(h,h+dz),(h-dz,h)]),key=lambda q:(sum(int(t!=z) for t in q),sum(abs(t-z)for t in q),q)):
        if min(a,b)<0 or max(a,b)>19 or max(abs(z-a),abs(z-b))>9:continue
        u,w=length(ps[0]),length(ps[-1])
        if (a!=z and u<span(a-z)+.2) or (b!=z and w<span(b-z)+.2):continue
        if len(ps)==1 and u<2*span(a-z)+.4:continue
        out=[]
        if z!=a:out.append((0,.1,a))
        if z!=b:out.append((len(ps)-1,w-.1-span(b-z),z))
        return out

class MutableIndex(D56Index):
    # D56 caches a cell once per primitive. Its old remove() shortcut drops
    # the final unrelated entry on a second visit. Erase each key only once.
    def remove(self, route_id):
        old=self.routes.pop(route_id,None)
        if old is not None:
            for k in set(self._route_cells.pop(route_id)):
                keep=[e for e in self._cells[k] if e[0]!=route_id]
                if keep:self._cells[k]=keep
                else:del self._cells[k]
        return old

class World:
    def __init__(self):
        self.grids=[collections.defaultdict(dict)for i in range(2)]
        self.layers=collections.defaultdict(lambda:MutableIndex(width=.007,gap=.073,crossing_policy='strict',min_cross_angle_deg=5,cell=5))
        self.installed={};self.near=collections.defaultdict(list)
        self.counts=collections.Counter()
    def test(self,r):
        i=r['route_id'];flats=[];contacts=[];spans=[]
        for j,p in enumerate(r['parts']):
            if p['kind']!='flat':continue
            z=index(p['z_mm']);f=prepare(p['primitives'])
            t=self.layers[z].evaluate(f)
            if not t.valid:return None,t.reason
            contacts.extend(x['other']//10 for x in t.crossings)
            flats.append((z,i*10+j,f))
        total=0.
        for k,s in enumerate(g.expand(r)):
            tag=int(r['parts'][s.tag[1]]['kind']!='flat')
            a,b,c,d=g.bounds(s)
            if s.arc.center:total+=s.arc.angle*s.arc.radius
            else:total+=math.dist(s.arc.p,s.arc.q)
            spans.append((tag,(i,k),(a,b,c,d,s)))
            a-=.080001;b-=.080001;c+=.080001;d+=.080001
            seen=set()
            for cell in cells(a,b,c,d):
                for ix in range(1-tag,2):
                    for ident,(x,y,u,v,t)in self.grids[ix].get(cell,{}).items():
                        if u<a or x>c or v<b or y>d or s.lo-t.hi>=100 or t.lo-s.hi>=100 or ident in seen:continue
                        seen.add(ident)
                        if g.compare(s.arc,t.arc,.08 if s.lo==s.hi==t.lo==t.hi else .05,self.counts):return None,'clearance'
        return (flats,spans,contacts,total),'ok'
    def put(self,i,c):
        self.installed[i]=c
        flats,ss,peers,_=c['checked']
        for z,k,f in flats:self.layers[z].add(k,f)
        for tag,k,e in ss:
            for cell in cells(*e[:4]):self.grids[tag][cell][k]=e
        self.near[i]=peers.copy()
        for j in peers:self.near[j].append(i)
    def remove(self,i):
        c=self.installed.pop(i)
        flats,ss,_,_=c['checked']
        for z,k,f in flats:self.layers[z].remove(k)
        for tag,k,e in ss:
            for cell in cells(*e[:4]):del self.grids[tag][cell][k]
        c['checked']=(flats,ss,self.near.pop(i),c['checked'][3])
        for j in c['checked'][2]:self.near[j].remove(i)
        return c

def allowed(root,seed,arm):
    d=ensure(root/str(seed)/arm);bank=CFG['banks'][arm]
    method=CFG['methods'].get(arm,'sa');lb=d.parent/method/'labels.in'
    cfg=flags(bank);cache=root/'shared'/bank;cap=CFG['allow_dp']
    rec=dict(seed=seed,arm=arm,mode='single_body',allow_crossings=True,flags=cfg,budget=cap,start=timestamp(),input_sha256=sha(NET),catalog=read(cache/'catalog.json'),labels_sha256=sha(lb))
    write(d/'task.json',rec)
    start=time.perf_counter()
    reader=catalogue.Reader(cache,cfg);rr=reader.rr
    labels=dict(tuple(map(int,s.split()))for s in lb.read_text().splitlines())
    w=World();evaluations=[];trials=[];progress=[];actions=[];pools={}
    def pool(i):
        if i not in pools:
            opts=json.loads(reader.raw[i-1]);by=collections.defaultdict(list)
            for k,(f,_) in enumerate(opts):by[f].append(k)
            pools[i]=(opts,by)
        return pools[i]
    def trial(i,key,h,stage,slot):
        r=rr[i-1];src=index(r['start_z_mm'])
        fam,ps=pool(i)[0][key];moves=schedule(ps,src,h)
        requested=key;request_family=fam
        # Geometric eligibility from the candidate family is decided before
        # board evaluation. This process never queries any obstacle.
        rejected=0
        if moves is None:
            opts,by=pool(i)
            domain=by[fam];offset=domain.index(key)
            for key in domain[offset+1:]+domain[:offset]+[0]:
                rejected+=1
                fam,ps=opts[key];moves=schedule(ps,src,h)
                if moves is not None:break
        require(moves is not None,('no eligible template',i,h))
        why='lead_or_height';check=None
        if moves is not None:
            q=dict(r,parts=catalogue.lift(ps,src,moves))
            check,why=w.test(q)
        n=len(evaluations)+1
        evaluations.append((n,stage,i,slot,key,fam,labels[i],h,int(bool(check)),why,len(check[2]) if check else None,len(q['parts'])//2 if check else None,check[3] if check else None,requested,request_family,rejected))
        if check:
            return dict(key=key,family=fam,level=h,moves=moves,r=q,checked=check,call=n)
    def score(i,c):
        return (int(c['level']!=labels[i]),len(c['checked'][2]),len(c['r']['parts'])//2,c['checked'][3])
    def snap(phase):
        progress.append(dict(stage=phase,calls=len(evaluations),routed=len(w.installed),crossings=sum(map(len,w.near.values()))//2,transitions=sum(len(c['r']['parts'])//2 for c in w.installed.values()),length_mm=math.fsum(c['checked'][3]for c in w.installed.values()),changed=len(actions),elapsed_s=time.perf_counter()-start))
        table(d/'progress.csv',progress)
    def write_state(title):
        cs=sorted(w.installed.items())
        board(d/(title+'.json'),[c['r']for i,c in cs])
        atomic(d/(title+'.moves'),''.join(' '.join(map(str,[i,c['key'],*(t for move in c['moves']for t in move)]))+'\n' for i,c in cs).encode())
        table(d/(title+'_choices.csv'),[dict(route_id=i,assigned=labels[i],used=c['level'],key=c['key'],family=c['family'],call=c['call'])for i,c in cs])
    ids=list(range(1,1025));random.Random(seed).shuffle(ids)
    def pick(i,j,f):
        opts,by=pool(i)
        ks=by[f] or by[0]
        if f==0 and j==0:return 0
        return ks[(seed*71+i*589+j*13+j//5)%len(ks)]
    if arm=='W':
        from extra_windows import windows
        return windows(w,pool,trial,d,seed,rec,start,rr,labels,evaluations,reader)
    missing=[]
    for m,i in enumerate(ids):
        # Every route first sees the same two conventional slots.
        cs=[];h=labels[i];src=index(rr[i-1]['start_z_mm'])
        for j,f in enumerate([0,0,1,4,2,3]):
            k=pick(i,j,f);c=trial(i,k,h,'pack',j)
            if c:cs.append(c)
        if not cs:
            heights=[t for t in range(20)if abs(t-src)<=9 and t!=h]
            random.Random(seed*1025+i).shuffle(heights)
            for j in range(4*len(heights)):
                f=[0,4,0,1][j%4];k=pick(i,6+j,f)
                c=trial(i,k,heights[j//4],'rescue',6+j)
                if c:cs.append(c);break
        if cs:w.put(i,min(cs,key=lambda c:score(i,c)))
        else:missing.append(i)
        if (m+1)%128==0:snap('pack')
    write_state('initial');snap('initial')
    require(len(evaluations)<=cap,('budget exceeded',len(evaluations)))
    # Prespecified sensitivity branch. Spend the remaining original budget
    # on absent routes first, before any improvements. No rip-up or extra calls.
    for i in missing:
        src=index(rr[i-1]['start_z_mm'])
        opts,by=pool(i)
        hs=[j for j in range(20) if abs(j-src)<=9]
        valid=[(a,k) for k,(f,ps) in enumerate(opts) for a in hs if schedule(ps,src,a) is not None]
        rng=random.Random(492319+seed*1025+i);rng.shuffle(valid)
        valid.sort(key=lambda v:v[0]!=labels[i])
        seen={(e[7],e[4])for e in evaluations if e[2]==i}
        for j,(h,k) in enumerate(valid):
            if len(evaluations)>=cap:break
            if (h,k) in seen:continue
            c=trial(i,k,h,'priority',j)
            if c:
                w.put(i,c);break
    if missing:snap('priority')
    for lap in range(100):
        order=ids.copy();random.Random(seed+38219+lap*5683).shuffle(order)
        for i in order:
            if len(evaluations)>=cap:break
            old=w.remove(i) if i in w.installed else None
            h=labels[i] if old is None or lap%2==0 else old['level']
            j=lap+6;family=[0,4,1,0,2,3][(i+lap)%6]
            k=pick(i,j,family);c=trial(i,k,h,'improve',j)
            if c and (not old or score(i,c)<score(i,old)):
                w.put(i,c);actions.append(dict(call=c['call'],route_id=i,old_key=old['key'] if old else None,new_key=c['key']))
            elif old:w.put(i,old)
        snap('improve')
        if len(evaluations)>=cap:break
    require(len(evaluations)==cap,'budget shortfall')
    rec.update(elapsed_s=time.perf_counter()-start,finish=timestamp(),calls=len(evaluations))
    write(d/'task.json',rec)
    write_state('routes');snap('final');table(d/'transactions.csv',actions,['call','route_id','old_key','new_key'])
    save_ledger(d,evaluations)
    v=verify.check_file(d/'routes.json',d,True,cfg)
    if v['passed']:
        require(v['crossings']==progress[-1]['crossings'] and abs(v['length_m']*1000-progress[-1]['length_mm'])<1e-6,'reconciliation')
        write(d/'retention.json',engine.retention(d,lb))
    return [v['passed'],v['routed'],v['crossings'],v.get('length_m'),v.get('transitions'),v['problem_examples'],rec['elapsed_s']]
def save_ledger(d,evaluations):
    fields='call stage route_id slot key family assigned level feasible reason crossings lifts length_mm requested_key requested_family prefilter_skips'.split()
    table(d/'evaluations.csv',(dict(zip(fields,e))for e in evaluations),fields)


