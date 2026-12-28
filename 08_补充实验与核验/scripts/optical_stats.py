"""Count receiver scopes separately, deduplicate repeated geometries explicitly, and reconstruct event and channel statistics."""
from oe_data import *
rd=R/'07_COMPLETE_ROUTE_PROPAGATION'
def optics():
 lib=df(b/'device_library.csv.gz');rows=[]
 for sc in ['fund','guided']:
  for (k,g),grp in lib.groupby(['kind',sc+'_status']):
   rows.append(dict(mechanism=k,scope=sc,state=g,n=len(grp),min_db=grp[sc+'_db'].min(),max_db=grp[sc+'_db'].max()))
 table('device_status.csv',rows)
 d=df(rd/'continuous_observations.csv')
 assert len(d)==44 and (d.measurement_status=='PARTIALLY_VALIDATED').all()
 assert (abs(d.native_plus_propagation_db-d.nominal_sum_db-d.native_minus_nominal_db)<1e-10).all()
 d['abs_db']=d.native_minus_nominal_db.abs()
 d['mesh_rank']=d.tier.map({'M':1,'F':2,'U':3})
 assert d.mesh_rank.notna().all()
 unique=d.sort_values(['mesh_rank','version']).drop_duplicates(['geometry_sha256','scope'],keep='last')
 assert len(unique)==30
 stats=[]
 for k,v in [('all observations',d),('finest recorded per geometry; newest release breaks ties',unique),('pre-2026',d[d.version<2026]),('2026',d[d.version==2026])]:
  for sc,z in v.groupby('scope'):
   stats.append(dict(subset=k,scope=sc,records=len(z),geometries=z.geometry_sha256.nunique(),within_original_range=z.inside_pressure_range.sum(),bias_db=z.native_minus_nominal_db.mean(),mae_db=z.abs_db.mean(),rmse_db=math.sqrt((z.abs_db**2).mean()),max_abs_db=z.abs_db.max(),le_005=(z.abs_db<=.005).sum(),le_020=(z.abs_db<=.020).sum(),le_050=(z.abs_db<=.050).sum()))
 table('whole_path_summary.csv',stats)
 table('whole_path_records.csv',d.drop(columns=['native_path','trace']).to_dict('records'))
 print(pd.DataFrame(stats).iloc[:4,:10].round(6).to_string(index=False))
 cross=df(f/'crossing_fdtd.csv');x=cross.sort_values('grid_um').groupby('angle_deg').first().reset_index()
 assert set(x.grid_um)=={.12}
 ce=df(f/'crossing_v3.csv');assert len(ce)==75 and ce.angle_deg.min()==5 and ce.angle_deg.max()==90
 table('cross_solver.csv',x.to_dict('records'))
 modes=df(f/'mode_indices.csv')
 assert modes.groupby('solve').size().eq(6).all() and modes.neff.min()>1.5
 comp=df(f/'matched_local_11.csv')
 summary=[]
 for nm,ss in [('all registered replacements',comp),('both pass the stored grid rule',comp[(comp.control_state=='converged_tested_grids')&(comp.installed_state=='converged_tested_grids')])]:
  for sc,z in ss.groupby('scope'):
   summary.append(dict(subset=nm,scope=sc,n=len(z),control_db=z.control_db.mean(),installed_db=z.installed_db.mean(),mean_change_db=z.change_db.mean(),mean_with_propagation_db=z.total_change_db.mean(),median_change_db=z.change_db.median(),better=(z.change_db<0).sum(),worse=(z.change_db>0).sum(),best_db=z.change_db.min(),worst_db=z.change_db.max()))
 table('optical_matched.csv',summary)
 print(pd.DataFrame(summary)[['scope','n','better','worse','mean_change_db']].to_string(index=False))
 d610=d[(d.route_id==610)&(d.version==2026)]
 diff=[]
 for (ti,sc),z in d610.groupby(['tier','scope']):
  z=z.set_index('board')
  a0=z.loc['Z1778'];a2=z.loc['O2'];k='fund' if sc=='fund' else 'guided'
  delta=a2.native_plus_propagation_db-a0.native_plus_propagation_db
  expected=df(f/'route610_delta.csv').set_index('tier').loc[ti,k+'_total_db']
  assert abs(delta-expected)<2.e-8
  diff.append(dict(tier=ti,scope=sc,ref_native_db=a0.native_plus_propagation_db,peak_native_db=a2.native_plus_propagation_db,mean_opt_native_db=(z.loc['O1'].native_plus_propagation_db if 'O1' in z.index else None),delta_native_db=delta,delta_v3_db=a2.nominal_sum_db-a0.nominal_sum_db))
 table('route610_checks.csv',diff)
 print(pd.DataFrame(diff).round(7).to_string(index=False))
 angles=df(b/'crossing_events.csv.gz').replace({'scheme':{'variable_radius':'V'}})
 repaired=df(q/'repaired_events.csv.gz').query('scope=="fund"')
 totals=df(q/'boards.csv').query('scope=="fund"').set_index('board')
 angrows=[]
 for m,n in [(angles,'scheme'),(repaired,'board')]:
  for board,s in m.groupby(n):
   if board not in totals.index:continue
   ac=s.angle_deg.to_numpy();cost=np.interp(ac,ce.angle_deg,ce.fund_db)
   assert abs(2*sum(cost)/1024-totals.loc[board,'crossing_db'])<1e-8
   for threshold in [10,15,20,30,45,60,90.00001]:
    mask=ac<threshold
    angrows.append(dict(board=board,threshold_exclusive_deg=threshold,events=mask.sum(),fraction=mask.mean(),mean_add_db=2*cost[mask].sum()/1024,loss_fraction=cost[mask].sum()/cost.sum()))
 table('angle_replay.csv',angrows)
 # Signed channels excluding IDs 986 and 995. No other geometry is modified, no claim that their optical coupling vanishes.
 z=df(q/'channels.csv.gz').query('scope=="fund"')
 res=[]
 for after in ['G5r','G6r','G7r']:
  u=z[z.board=='G4'].set_index('route_id')
  v=z[z.board==after].set_index('route_id')
  for ex in [[],[986,995]]:
   di=v.total_db.drop(ex)-u.total_db.drop(ex)
   res.append(dict(before='G4',after=after,excluded_ids=' '.join(map(str,ex)),N=len(di),delta_db=di.mean(),better=(di< -1e-9).sum(),worse=(di>1e-9).sum()))
 table('repair_leave_two_out.csv',res)
 xt=df(R/'CROSSTALK_COVERAGE.csv')
 assert len(xt)==11 and xt.native_absolute_valid.sum()==0 and xt.ordered_off_diagonal.sum()==11523072
 tx=df(T/'CROSSTALK_ONLY_1024_20261219/串扰结果汇总.csv')
 table('xt_counts.csv',tx.groupby(['问题','证据层','有效性'],dropna=False).size().reset_index(name='N').to_dict('records'))
 v4=df(R/'BOARD_COMPARISON.csv')
 for sc in ['fund','guided']:
  assert not (v4['v4_engineering_'+sc+'_replaced_terms']!=0).any()
  assert np.max(abs(v4['v3_'+sc+'_mean_db']-v4['v4_engineering_'+sc+'_mean_db']))<1e-10
 print('excluded pairs',res[-1])
def map_prior():
 # Historical paths include multiple references to the same geometry. They are never counted as replications.
 v=df(b/'source_manifest.csv'); assert len(v)==159
 z=df(q/'frozen_sources.csv');assert z.match.all()
 history=df(q/'optical_status.csv')
 print(history.groupby('family').n.sum().to_dict())
if __name__=='__main__':
 run_log('optical_stats');optics();map_prior()
