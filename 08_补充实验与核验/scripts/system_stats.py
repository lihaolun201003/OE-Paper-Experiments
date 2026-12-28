"""Complete case analysis. No missing devices are assigned a loss. Deltas always after minus before."""
from oe_data import *
def system():
 d=df(q/'channels.csv.gz')
 h=df(q/'geometry_ids.csv.gz').set_index(['board','route_id'])
 z=d.merge(h.reset_index(),how='left',on=['board','route_id'],validate='many_to_one')
 names=['G4','G5','G6','G7','G5r','G6r','G7r','V','Z8204','O0','O1','O2','O3','E2','R0']
 pairs=[('G4','G5r'),('G4','G6r'),('G4','G7r'),('G5r','G6r'),('G6r','G7r'),('G4','V'),('V','Z8204'),('V','O0'),('V','O1'),('V','O2'),('Z8204','O0'),('O0','O1'),('O0','O2'),('O1','O2'),('O1','O3'),('O2','E2'),('O2','R0'),('G5','G5r'),('G6','G6r'),('G7','G7r')]
 changes=[];paired=[];hist=[];thresholds=[]
 for (board,sc),vals in d.groupby(['board','scope']):
  y=vals.total_db
  assert len(y)==1024 and y.notna().all()
  for t in [1.,1.4,1.5,2.]:
   thresholds.append(dict(board=board,scope=sc,threshold_db=t,count_ge=(y>=t).sum(),fraction_ge=(y>=t).mean()))
  for i,v in enumerate(sorted(y)):hist.append(dict(board=board,scope=sc,db=v,rank=i+1,cdf=(i+1)/1024))
 for sc in ['fund','guided']:
  t={i:k.set_index('route_id').sort_index() for i,k in z[z.scope==sc].groupby('board')}
  for i,k in pairs:
   x=t[i];y=t[k];diff=y.total_db-x.total_db
   assert list(x.index)==list(y.index)==list(range(1,1025))
   row=dict(before=i,after=k,scope=sc,parts_changed=(x.geometry!=y.geometry).sum(),full_hash_changed=(x.full_route!=y.full_route).sum(),improved=(diff< -1e-9).sum(),unchanged=(diff.abs()<=1.e-9).sum(),worse=(diff>1.e-9).sum(),improved_gt_01=(diff<-.01).sum(),worse_gt_01=(diff>.01).sum(),mean_delta_db=diff.mean(),mean_relative_pct=100*diff.mean()/x.total_db.mean(),median_delta_db=diff.median(),p05_delta_db=diff.quantile(.05),p95_delta_db=diff.quantile(.95),delta_p95_db=y.total_db.quantile(.95)-x.total_db.quantile(.95),delta_p99_db=y.total_db.quantile(.99)-x.total_db.quantile(.99),delta_peak_db=y.total_db.max()-x.total_db.max(),max_gain_db=-min(diff),max_gain_id=diff.idxmin(),max_harm_db=max(diff),max_harm_id=diff.idxmax())
   cc=['prop_db','planar_db','vertical_db','spatial_db','crossing_db']
   for u in cc:row['delta_'+u]=y[u].mean()-x[u].mean()
   assert abs(sum(row['delta_'+u] for u in cc)-diff.mean())<1e-11
   changes.append(row)
   px=pd.DataFrame(dict(before=i,after=k,scope=sc,geometry_changed=x.geometry!=y.geometry,before_db=x.total_db,after_db=y.total_db,delta_db=diff,delta_events=y.events-x.events,delta_lifts=y.transitions-x.transitions,delta_mm=y.length_mm-x.length_mm,**{'delta_'+u:y[u]-x[u] for u in cc}))
   paired+=px.reset_index().to_dict('records')
 table('loss_ecdf.csv.gz',hist);table('loss_thresholds.csv',thresholds)
 table('paired_channels.csv.gz',paired);table('paired_summary.csv',changes)
 print(pd.DataFrame(changes).query('scope=="fund"')[['before','after','parts_changed','improved','unchanged','worse','mean_delta_db','delta_peak_db']].round(7).to_string(index=False))
 costs=df(b/'profile_costs.csv.gz');ref0=df(b/'sensitivity.csv').set_index('profile')
 assert set(costs.columns[3:])==set(ref0.index)
 alts=['O0','O1','O2','O3','E2','R0']
 compare=[];wide=[]
 for nm in alts:
  tt=h.loc[nm].reset_index().sort_values('route_id')
  tt=tt.merge(costs.rename(columns={'route_hash':'full_route'}),on=['route_id','full_route'],validate='one_to_one')
  assert len(tt)==1024
  for profile in ref0.index:
   vals=tt.set_index('route_id')[profile].astype(float)/1.e9
   assert vals.notna().all()
   if nm in ('O0','O2'):
    for fun,agg in [('mean',vals.mean()),('peak',vals.max())]:
     assert abs(ref0.loc[profile,fun+'_'+nm]-agg)<1.e-9
   compare.append(dict(board=nm,profile=profile,mean_db=vals.mean(),P95_db=vals.quantile(.95),P99_db=vals.quantile(.99),peak_db=vals.max(),peak_id=vals.idxmax(),ge_1_4=(vals>=1.4).sum()))
 d=pd.DataFrame(compare)
 for v in ['mean_db','peak_db','P95_db','P99_db']:
  for key in ['O0','O1']:
   d['delta_'+v+'_vs_'+key]=d[v]-d.profile.map(d[d.board==key].set_index('profile')[v])
 table('sensitivity_expanded.csv',d.to_dict('records'))
 print(d.groupby('board').agg(dm0=('delta_mean_db_vs_O0','min'),dm1=('delta_mean_db_vs_O0','max'),dpk0=('delta_peak_db_vs_O0','min'),dpk1=('delta_peak_db_vs_O0','max'),peak_up=('delta_peak_db_vs_O0',lambda z:(z>1e-9).sum()),mean_up=('delta_mean_db_vs_O0',lambda z:(z>1e-9).sum())).round(7).to_string())
def campaign_checks():
 sc=df(q/'historical_objectives.csv')
 assert len(sc)==210 and sc.archived_validation.all() and sc.archived_hash_match.all() and (sc.archived_events==sc.same_height_events).all()
 sc['usable']=sc.eligible_v3.astype(int)
 sc['step_fail']=(sc.over_450>0).astype(int)
 sc['missing_v3']=(sc.unpriced_routes>0).astype(int)
 sc['both']=sc.step_fail*sc.missing_v3
 assert (sc.usable+sc.step_fail+sc.missing_v3-sc.both==1).all()
 summary=sc.groupby(['stage','mode']).agg(N=('run','size'),unique_files=('sha256','nunique'),seeds=('seed','nunique'),steps_above_450=('step_fail','sum'),missing_v3=('missing_v3','sum'),both=('both','sum'),eligible=('usable','sum')).reset_index()
 table('objective_screen.csv',summary.to_dict('records'))
 print('screen',sc[['step_fail','missing_v3','both','usable']].sum().to_dict())
 budget=df(L/'10_reports/search_budget.csv')
 d=sc[(sc.stage=='matched')&(sc['mode']!='scan')].set_index(['start','mode','seed']).sort_index();assert d.index.is_unique
 outputs=[]
 for source in ['G4','variable_radius','G6','G7']:
  for first,last in [('A','B'),('B','D'),('B','C'),('B','tail95'),('B','tailmax'),('decoded_E0','decoded_E1'),('decoded_E0','decoded_E2'),('P0','P1'),('P0','P2')]:
   for seed in [17,41,83]:
    if any((source,k,seed) not in d.index for k in (first,last)):continue
    x,y=[d.loc[(source,k,seed)] for k in [first,last]]
    ok=x.eligible_v3 and y.eligible_v3
    both=budget[budget.run.isin([x.run,y.run])]
    if first=='A' and last=='B':assert len(both)==2 and both.steps.nunique()==1 and both.option_count.nunique()==1 and both.steps.iloc[0]==768
    row=dict(start=source,seed=seed,before=first,after=last,before_run=x.run,after_run=y.run,eligible=ok,reason='OK' if ok else ('dz>450 um' if x.over_450+y.over_450 else 'unpriced'),steps_per_arm=both.steps.iloc[0] if len(both)==2 and both.steps.nunique()==1 else '',options=both.option_count.iloc[0] if len(both)==2 and both.option_count.nunique()==1 else '',events_before=x.archived_events,events_after=y.archived_events,delta_events=y.archived_events-x.archived_events,old_before_db=x.old_model_mean_db,old_after_db=y.old_model_mean_db,old_delta_db=y.old_model_mean_db-x.old_model_mean_db,mean_before_db=x.mean_db if x.eligible_v3 else None,mean_after_db=y.mean_db if y.eligible_v3 else None)
    if ok:
     for k in ['mean_db','P95_db','max_db','crossing_db','prop_db','planar_db','vertical_db']:
      row['delta_'+k]=y[k]-x[k]
    if not x.over_450 and y.eligible_v3 and x.unpriced_routes>0:
     row.update(missing_in_control=x.missing_ids,control_lower_db=x.geometric_lower_db,conditional_delta_upper_db=y.mean_db-x.geometric_lower_db)
    outputs.append(row)
 allpairs=pd.DataFrame(outputs)
 table('objective_pairs.csv',outputs)
 avg=allpairs[allpairs.eligible].groupby(['start','before','after']).agg(n=('seed','size'),better=('delta_mean_db',lambda v:(v<-1e-9).sum()),dc=('delta_events','mean'),mean_delta_db=('delta_mean_db','mean'),best_delta_db=('delta_mean_db','min'),worst_delta_db=('delta_mean_db','max'),delta_peak_db=('delta_max_db','mean')).reset_index()
 table('objective_groups.csv',avg.to_dict('records'))
 print(avg.to_string(index=False))
 fails=df(L/'10_reports/infeasible_runs.csv');assert len(fails)==48
 table('infeasible_controls.csv',fails.to_dict('records'))
if __name__=='__main__':
 run_log('system_stats');system();campaign_checks()
