"""Recompile all 74 library designs, terminal stress and additional exact coverage tests."""
from reprice import *
from transfer import confirm
def library_result():
 cp=sp/'11_loss_aware_milp'
 whole=df(cp/'selection_map.csv.gz');catalog=df(b/'library_costs.csv.gz')
 assert catalog.route_hash.nunique()==9427
 plus=df(cp/'robust32/R4/per_route_loss.csv').query('scope=="fund"')
 whole=pd.concat([whole[['board','route_id','route_hash']],plus[['board','route_id','route_hash']]],ignore_index=True)
 combined=whole.merge(catalog,on=['route_id','route_hash'],validate='many_to_one')
 assert combined.shape[0]==74*1024 and not combined.duplicated(['board','route_id']).any()
 stored=pd.concat([df(cp/'all_statistics.csv'),df(cp/'robust32/comparison.csv').query("board=='R4'")]).set_index(['board','scope'])
 cert=j(sp/'optimality_certificate.json')['groups'];stats=[]
 for who,group in combined.groupby('board',sort=False):
  rec=cert[who]['result']
  assert len(group)==1024 and not rec['gap'] and rec['integer_lower']==rec['integer_upper'] and rec['geometry_pass']
  for scope in ['fund','guided']:
   y=group[scope+'_db'];ref0=stored.loc[(who,scope)]
   assert abs(y.mean()-ref0.mean_db)<1.e-10 and abs(y.quantile(.95)-ref0.p95_db)<1e-10 and abs(y.quantile(.99)-ref0.p99_db)<1e-10 and abs(y.max()-ref0.max_db)<1e-10
   stats.append(dict(board=who,scope=scope,objective=rec['objective'],verified_unit=rec['unit'],library=rec['catalogue_size'],lifts=int(group.lifts.sum()),crossings=ref0.crossings,mean_db=y.mean(),median_db=y.median(),P95_db=y.quantile(.95),P99_db=y.quantile(.99),peak_db=y.max(),worst_id=group.loc[y.idxmax(),'route_id'],ge_1=(y>=1).sum(),ge_1_4=(y>=1.4).sum(),ge_1_5=(y>=1.5).sum(),ge_2=(y>=2).sum(),length_mm=group.length_mm.sum(),guarded_routes=(group.guarded_blocks>0).sum(),changed=1024-group.O0_selected.astype(int).sum(),objective_lower=rec['integer_lower'],objective_upper=rec['integer_upper'],objective_scale=rec['integer_denominator'],geometry_pass=rec['geometry_pass'],board_sha=rec['board_sha256']))
 table('library_74.csv',stats)
 table('library_75776.csv.gz',combined.to_dict('records'))
 groups=df(b/'library_lineage.csv').groupby('output',sort=False)
 data=[]
 for k,g in groups:
  row=dict(master=k,boards=len(g),options=g.unique_routes.iloc[0],input_min=g.input_lifts.min(),output=g.output_lifts.iloc[0])
  row['improvement']=row['input_min']-row['output']
  data.append(row)
 table('library_lineage_steps.csv',data)
 print('Certified 74, changed',[(v['board'],v['changed']) for v in stats if v['scope']=='fund' and v['board'] in ['O0','O1','O2','R4']],flush=True)
def other():
 p=confirm();reports=[];dis=[]
 for kind,records in [('raw and factorial',c(q/'double_geometry.csv')),('transfer',c(q/'transfer_recount.csv')),('20 height assignment', [u for u in c(q/'topology.csv') if u['height']=='H20' and u.get('whole_board_eligible')=='True']),('20 height arcs',[u for u in c(q/'arc_runs.csv') if u['levels']=='20'])]:
  for row in records:
   code,rel=row['geometry'].split('/',1);source={'ROOT':root,'NEW':a,'GH1217':R3}[code]/rel
   assert sha(source)==row['sha256']
   rr=geom(source);cnt=len(rr);assert cnt in (1024,512)
   v,stats,events=board_metrics(rr,p if cnt==512 else ports)
   assert v['routed']==cnt
   rec=dict(group=kind,board=row.get('run',row.get('stage',row.get('case',str(row.get('group',''))+'_'+str(row.get('arm',''))+'_'+str(row.get('seed',''))))),n=cnt,events=len(events),geometry=row['geometry'],sha256=row['sha256'])
   try:
    detail,charge=charging(rr,stats,events,'fund')
    for t in detail:dis.append(dict(group=kind,board=rec['board'],**t))
    loss=[t['total_db'] for t in detail if t['total_db'] is not None]
    rec.update(priced=len(loss),missing=cnt-len(loss),nominal_mean_db=np.mean(loss) if len(loss)==cnt else None,nominal_peak_db=max(loss) if len(loss)==cnt else None)
   except Exception as ex:rec.update(error=repr(ex),traceback=traceback.format_exc()[-340:])
   reports.append(rec)
 table('coverage_additional.csv',reports);table('coverage_by_channel.csv.gz',dis)
 print(pd.DataFrame(reports).groupby('group').agg(N=('board','size'),min=('priced','min'),max=('priced','max'),complete=('nominal_mean_db','count')).to_string())
if __name__=='__main__':
 run_log('more_boards');library_result();other()
