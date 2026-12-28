"""Reproject saved complex fields from scratch. No import of the propagation code. Units um, 1/um and dB."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from oe_data import *
here=a/'Optics'
def check():
 spec=j(here/'protocol_mesh.json');run=here/'refinement'
 cases=spec['cases'];statuses=j(run/'disposition.json')
 assert len(cases)==len(statuses)==16
 rows=[]
 for job,case in zip(statuses,cases):
  assert job['ok']
  p=run/job['tag'];v=j(p/'result.json');q0=j(p/'input.json')
  assert v['sha256']==sha(p/'raw.npz') and case==v['pair']==q0['entry']
  raw=np.load(p/'raw.npz');basis=raw['modes']
  k,rr,step,plateau=case
  n=1 if plateau==0 else 2
  pos=np.zeros(2);phi=0
  for length,kx,ky in q0['seq']:
   assert kx==0 and (not ky or abs(abs(1/ky)-rr*1000.)<1e-6)
   if ky:
    a1=phi+length*ky
    pos+=[(math.sin(a1)-math.sin(phi))/ky,(math.cos(phi)-math.cos(a1))/ky]
    phi=a1
   else:pos+=[length*math.cos(phi),length*math.sin(phi)]
  assert abs(phi)<1e-8 and abs(pos[1]-n*step)<1e-6
  assert abs(pos[0]-n*math.sqrt(4*rr*1000*abs(step)-step**2)-plateau*1000)<1e-6
  assert np.max(abs(np.einsum('ijk,ljk->il',basis,basis)-np.eye(3)))<1e-9
  powers={}
  row=dict(tag=job['tag'],tier=k,R_mm=rr,h_um=step,L_mm=plateau,projected_x_um=pos[0],offset_um=pos[1],dx_um=q0['settings']['dx'],ds_um=q0['settings']['ds'],half_width_um=q0['settings']['half'],arc_and_straight_um=sum(x[0] for x in q0['seq']),raw=ref(p/'raw.npz'),sha256=v['sha256'])
  for side in ['sample','reference']:
   arr=raw[side+'_field'];trace=raw[side+'_trace']
   power=np.abs(np.einsum('ijk,jk->i',np.conjugate(basis),arr,optimize=False))**2
   p0=power[0];pg=sum(power);pw=np.sum(np.abs(arr)**2)
   assert 0<p0<=pg<=pw+1e-10<1+1e-7 and abs(trace[0,2]-1)<1e-8
   assert max(abs(power-trace[-1,2:5]))<1e-9 and abs(trace[-1,0]-row['arc_and_straight_um']-200)<1.e-6
   assert abs(p0-v[side]['fund'])<1e-9 and abs(pg-v[side]['guided'])<1e-9
   powers[side]=[p0,pg,pw]
   for name,pow_ in zip(['p0','p3','pwin'],powers[side]):row[side+'_'+name]=pow_
  for ix,name in enumerate(['fund','guided','window']):
   y=10*math.log10(powers['reference'][ix]/powers['sample'][ix])
   assert abs(y-v[name+'_db'])<1e-8
   row[name+'_db']=y
  rows.append(row)
 table('mesh_checks.csv',rows)
 dw=pd.DataFrame(rows).set_index(['tier','R_mm','h_um','L_mm']).sort_index()
 contrast=[]
 for name in ['fund_db','guided_db']:
  for d in [2,4.75]:
   for grid in ['F28','T28','U28','X28']:
    both=dw.loc[(grid,15,350,d),name];add=2*dw.loc[(grid,15,350,0),name]
    contrast.append(dict(scope=name,tier=grid,L_mm=d,continuous_db=both,isolated_twice_db=add,interaction_db=both-add,board_mean_effect_mdb_if_only_this_leg_pair=(both-add)*2000/1024))
 table('mesh_pair_contrasts.csv',contrast)
 compare=pd.DataFrame(contrast).pivot_table(index=['scope','L_mm'],columns='tier',values='interaction_db').reset_index()
 compare['T_minus_F']=compare.T28-compare.F28
 compare['U_minus_F']=compare.U28-compare.F28
 compare['X_minus_U']=compare.X28-compare.U28
 compare['within_005']=compare.X_minus_U.abs()<=.005
 table('mesh_mesh.csv',compare.to_dict('records'))
 print(compare.round(7).to_string(index=False))
 for t in [986,995]:
  for board in ['G5','G6','G7']:
   u=next(v for v in geom(a/'Angle/runs'/board/'routes_l3d.json') if v['route_id']==t)
   assert [v['kind'] for v in u['parts']]==['flat','transition']*4+['flat']
   assert all(abs(abs((v['z1']-v['z0'])*1e3)-350)<1e-6 and v['radius_mm']==15 for v in u['parts'] if v['kind']=='transition')
   for zz in [2,6]:
    z=u['parts'][zz]['primitives'];assert len(z)==1 and z[0]['kind']=='line'
    assert abs(math.dist(z[0]['p0'],z[0]['p1'])-({986:2,995:4.75}[t]))<1e-8
 print(dw[['fund_db','guided_db']].round(7).to_string())
if __name__=='__main__':run_log('check_mesh');check()