"""Independent integer lower bound checker for the four finite-domain replays.
Standard library only. Run audit.py --certificate beforehand to verify the
underlying archived geometry witnesses with their original analytic checker.
"""
import csv,hashlib,json
from pathlib import Path
from itertools import combinations
from collections import Counter

OUT=Path(__file__).resolve().parent
OLD=OUT.parents[1]/'experiments/optimize_1024/result'
def ok(x,m):
    if not x:raise ValueError(m)
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def key(r):return hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def csvrows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def traits(r):
    t=s=False
    count=0
    for x in r['parts']:
        k=x['kind']
        if k=='flat':continue
        count+=1
        if k=='skew_turn':t=True
        elif k in {'long_ramp','through_ramp'}:
            if any(g['kind']=='tilted_arc' for g in x['pieces']):t=True
            else:s=True
        else:ok(k=='transition','stage')
    return t,s,count
def check():
    proof=read(OLD/'proof.json')
    h=sha(OLD/'proof.json')
    ok(h==read(OLD/'validation.json')['proof_sha256'],'historical proof')
    ok('Verified 24 boards, 9427 variants, 62871 witnesses.' in (OUT/'certificate.log').read_text(),'historical checker')
    H={}
    for ref in proof['inputs']:
        path=OLD/ref['directory']/ref['file']
        ok(sha(path)==ref['board_sha256'],'archive')
        for r in read(path)['routes']:
            H[key(r)]=(r['route_id']-1,*traits(r))
    edges={tuple(w[:4]) for turn in proof['rounds'] for w in turn['witnesses']}
    dom=proof['domains']
    ok(len(H)==sum(map(len,dom))==9427 and len(edges)==62871,'sets')
    for i,row in enumerate(dom):
        for a in row:
            rid,t,s,n=H[a['sha256']]
            ok((i,a['lifts'])==(rid,n),'domain')
    for arm,allowT,allowS in [('neither',0,0),('straight_only',0,1),('turn_only',1,0),('both',1,1)]:
        d=OUT/'frozen'/arm
        p=read(d/'bound.json');q=p['scale']
        ok(type(q)==int and q>0 and p['archive']==h,'proof provenance')
        permitted=[]
        for i,row in enumerate(dom):
            good=[]
            for j,e in enumerate(row):
                _,t,s,n=H[e['sha256']]
                if (allowT or not t) and (allowS or not s):good.append(j)
            ok(good,(i,'empty'))
            permitted.append(good)
        ok(sum(map(len,permitted))==p['allowed'],'column count')
        # Prices attached to any witnessed incompatibility clique yield a valid
        # lower bound after subtracting each price only once. Arithmetic is integer.
        adj=Counter();paid=0
        for price,group in p['prices']:
            ok(type(price)==int and price>0,'price')
            items=sorted(tuple(z) for z in group)
            ok(len(items)==len(set(items)) and items,'clique')
            for (i,a),(j,b) in combinations(items,2):
                ok(i==j or (i,a,j,b) in edges,'unwitnessed pair')
            for i,a in items:
                ok(0<=i<len(dom) and 0<=a<len(dom[i]),'index')
                adj[i,a]+=price
            paid+=price
        raw=sum(min(dom[i][j]['lifts']*q+adj[i,j] for j in ids) for i,ids in enumerate(permitted))-paid
        lower=(raw+q-1)//q
        chosen=csvrows(d/'chosen.csv');board=read(d/'routes.json')['routes'];v=read(d/'validation.json')
        ok(len(chosen)==len(board)==len(dom)==1024,'coverage')
        ok(v['passed'] and v['geometry_sha256']==sha(d/'routes.json') and not (v['violations'] or v['crossings'] or v['unresolved']),'physical check')
        picks=set()
        for i,(record,r) in enumerate(zip(chosen,board)):
            j=int(record['index'])
            ok(j in permitted[i] and dom[i][j]['sha256']==key(r)==record['digest'],'selection')
            picks.add((i,j))
        ok(not any((i,j) in picks and (k,l) in picks for i,j,k,l in edges),'witness')
        upper=sum(dom[i][j]['lifts'] for i,j in picks)
        ok(upper==lower==p['integer_lower']==v['transitions']==p['count'],'bounds')
        print(arm,'options',p['allowed'],'integer LB = verified UB =',lower,'prices',len(p['prices']))
if __name__=='__main__':check()

