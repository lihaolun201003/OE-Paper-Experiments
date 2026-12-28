"""A second proof of the post hoc removal result. Uses the F bound, plus 28 analytic exclusions.
Geometric inputs are original primitives, with no calls to the router or the master collision kernel.
Read-only inputs. Python 3.10 standard library."""
from verify import here,canonical,digest,j,unpack,dump,csvout
from pathlib import Path
import json,datetime,sys,argparse,tempfile,zipfile,traceback,math,itertools
def diff(u,v):return tuple(x-y for x,y in zip(u,v))
def dot(u,v):return sum(x*y for x,y in zip(u,v))
def cross(u,v):return u[0]*v[1]-u[1]*v[0]
def xy(obj,t):
 if obj['kind']=='line':return tuple(x+(y-x)*t for x,y in zip(obj['p0'],obj['p1']))
 assert obj['kind']=='arc'
 phi=obj['start_angle']+t*obj['sweep']
 return tuple(x+obj['radius']*y for x,y in zip(obj['center'],[math.cos(phi),math.sin(phi)]))
def roots(p,q):
 # Line q against either an arc or a line p. Return dimensionless parameters, not lengths.
 assert q['kind']=='line'
 d=diff(q['p1'],q['p0'])
 if p['kind']=='line':
  u=diff(p['p1'],p['p0']);h=diff(q['p0'],p['p0'])
  if abs(cross(u,d))>1e-12:yield cross(h,d)/cross(u,d),cross(h,u)/cross(u,d)
  return
 assert p['kind']=='arc'
 v=diff(q['p0'],p['center'])
 aa=dot(d,d);bb=dot(v,d);cc=dot(v,v)-p['radius']**2
 rad=bb*bb-aa*cc
 if rad<=0:return
 for sign in (-1,1):
  t=(-bb+sign*math.sqrt(rad))/aa
  if not 0<t<1: continue
  x,y=diff(xy(q,t),p['center']);alpha=math.atan2(y,x)
  for turn in range(-3,4):yield (alpha+2*math.pi*turn-p['start_angle'])/p['sweep'],t
def checkpair(r,s):
 a,b=r['parts'][2],s['parts'][2]
 assert a['kind']==b['kind']=='flat'and a['z_mm']==b['z_mm']==.375
 q=b['primitives'][2];assert q['kind']=='line'
 trials=a['primitives']
 for x in [*trials,q]:
  assert max(math.dist(xy(x,i),x['p'+str(i)])for i in (0,1))<1e-8
 def observation(i,u,v,tag):
  x=xy(trials[i],u);y=xy(q,v)
  return dict(kind=tag,height_mm=.375,part713=2,part741=2,primitive713=i,primitive741=2,kind713=trials[i]['kind'],kind741=q['kind'],fraction713=u,fraction741=v,x713=x[0],y713=x[1],x741=y[0],y741=y[1],residual_mm=math.dist(x,y),limit_mm=.08)
 for i,p in enumerate(trials):
  for u,v in roots(p,q):
   if min(u,1-u,v,1-v)>1e-10 and math.dist(xy(p,u),xy(q,v))<1e-8:return observation(i,u,v,'intersection')
 d=diff(q['p1'],q['p0'])
 best=(float('inf'),)
 for i,p in enumerate(trials):
  for k in range(4097):
   u=k/4096;pos=xy(p,u)
   v=max(0,min(1,dot(diff(pos,q['p0']),d)/dot(d,d)))
   best=min(best,(math.dist(pos,xy(q,v)),i,u,v))
 return observation(*best[1:],'clearance' if best[0]<.08-1e-8 else 'unresolved')
def main(dest):
 cfg=j(here/'clique_protocol.json')
 for k,h in cfg['inputs'].items():assert digest(here/k)==h
 removed=j(here/'check/result.json')['removed_route_sha']
 with tempfile.TemporaryDirectory(prefix='two_nets_')as t:
  tmp=Path(t)
  with zipfile.ZipFile(here/'inputs.zip')as z:unpack(z,tmp)
  d=tmp/'experiments/optimize_1024/result'
  proof=j(d/'proof.json');domains=proof['domains']
  groups=proof['rounds'][0];scale=groups['scale'];raw=groups['tree']['positive_prices']
  records={}
  for v in proof['inputs']:
   path=d/v['directory']/v['file']
   assert digest(path)==v['board_sha256']
   for route in j(path)['routes']:
    if route['route_id'] in (713,741):records[canonical(route)]=route
 cost=[[x['lifts'] for x in g]for g in domains]
 ix=next(k for k,x in enumerate(domains[740])if x['sha256']==removed)
 allowed=[[k for k,x in enumerate(row)if x['sha256']!=removed]for row in domains]
 assert sum(map(len,allowed))==9426 and len(allowed[740])==11
 nets=(712,740)
 x,y=[[k for k in allowed[i]if cost[i][k]==2]for i in nets]
 assert (len(x),len(y))==(7,4)and all(min(cost[i])==2 for i in nets)
 assert all(i not in nets for group,price in raw for i,k in group)
 geom={}
 for i in nets:
  for k,item in enumerate(domains[i]):
   z=item['sha256'];route=records[z]
   assert route['route_id']==i+1 and sum(p['kind']=='flat'for p in route['parts'])-1==cost[i][k]
   geom[i,k]=route
 dump(dest/'local_options.json',{k:v for k,v in records.items()})
 pairs=[]
 for k,s in itertools.product(x,y):
  p,q=geom[712,k],geom[740,s]
  pairs.append(dict(index713=k,index741=s,sha713=canonical(p),sha741=canonical(q),**checkpair(p,q)))
 csvout(dest/'exclusions.csv',pairs)
 assert len(pairs)==28 and all(t['residual_mm']<.08-1e-8 for t in pairs)
 edges={(i,k,j0,l)for i,k,j0,l,*_ in groups['witnesses']}
 def certificate(prices,sets):
  confirmed=set();adj=[[scale*z for z in v]for v in cost];debit=0
  for g,price in prices:
   assert isinstance(price,int)and price>0 and len(g)==len(set(map(tuple,g)))
   for (i,k),(j0,l) in itertools.combinations(sorted(g),2):
    if i!=j0:
     assert (i,k,j0,l)in edges
     confirmed.add((i,k,j0,l))
   for i,k in g:adj[i][k]+=price
   debit+=price
  minima=[min(adj[i][k]for k in group)for i,group in enumerate(sets)]
  numerator=sum(minima)-debit
  assert numerator%scale==0
  return dict(priced=len(prices),conflicts=len(confirmed),minima_sum=sum(minima),debit=debit,scale=scale,lower=numerator//scale),minima
 new=[[712,k]for k in x]+[[740,s]for s in y]
 before,m0=certificate(raw,[list(range(len(row)))for row in domains])
 after,m1=certificate(raw+[[new,scale]],allowed)
 assert [i for i in range(1024)if m0[i]!=m1[i]]==list(nets)
 assert before['lower']==1778 and after['lower']==1779==j(here/'check/C/validation.json')['lifts']
 csvout(dest/'minima.csv',[dict(route=i+1,original=v,removed=m1[i],scale=scale)for i,v in enumerate(m0)])
 record=dict(protocol=digest(here/'clique_protocol.json'),script=digest(Path(__file__)),python=sys.version,command=[sys.executable,'-B',*sys.argv],cwd=str(Path.cwd()),timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),indices='All index columns zero based, original connection IDs 713 and 741 are one based.',A713=x,A741=y,forbidden741=ix,added_clique=new,added_price=scale,F=before,C=after,geometric_intersections=sum(t['kind']=='intersection' for t in pairs),total_exclusions=len(pairs),largest_residual_mm=max(t['residual_mm']for t in pairs),scope='One intersection witness or centerline proximity per incompatible pair of alternatives, not events on any selected board. The 77 original cliques rely on the separately verified F certificate.')
 dump(dest/'result.json',record);print(before,after,record['geometric_intersections'],record['largest_residual_mm'])
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',required=True,type=Path)
 dest=ap.parse_args().out.resolve();dest.mkdir(parents=True,exist_ok=False)
 try:main(dest)
 except Exception:
  (dest/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
