from oe_data import *
def angles():
 summary=[];cycles=[];local=[]
 for label in ['G5','G6','G7']:
  base=next((R2/'experiments').glob(label+'_*'))
  if label=='G5':
   for p in sorted(base.glob('**/*summary.json')):
    if not (p.name in ('local_repair_summary.json','g5_summary.json')):continue
    v=j(p)
    t=v.get('final',v)
    if type(t)!=dict:t={}
    local.append(dict(id=ref(p.relative_to('.') if False else p),sha256=sha(p),stage=p.parent.name,seed=v.get('seed'),g5legal=t.get('legal'),events=t.get('crossings'),residual=t.get('violations',t.get('unfixed')),resolved=t.get('fixed'),seconds=v.get('seconds'),target=45,label=v.get('label'),args=str(v.get('args','')),note='Do not mix partial endpoints, older versions and isolated repair tests'))
   continue
  for p in sorted(base.rglob('summary.json')):
   v=j(p)
   if v.get('schema')!=label.lower()+'_run_v1':continue
   tag=p.parent.relative_to(base).as_posix();isG6=label=='G6'
   k=v['best_key'];summ=v['summaries']
   t=dict(policy=label,stage=tag,arm=v.get('profile'),seed=v.get('seed'),cycles=len(summ),nominal_s_per_cycle=v.get('cycle_seconds'),total_s=round(sum(g.get('elapsed_seconds',0) for g in summ),3),moves=sum(g.get('moves',0) for g in summ),accepted=sum(g.get('accepted',0) for g in summ),failed_proposals=sum(g.get('failed_proposals',0) for g in summ),reported_bad=k[0] if isG6 else None,reported_events=k[2] if isG6 else k[0],logged_key=str(k),source=ref(p),sha256=sha(p),initial=v.get('start'))
   t['bucket']=tag.rsplit('/',1)[0]
   t['scope']='iteration output only, not admitted as a complete validated board'
   summary.append(t)
   for i,row in enumerate(summ):
    cycles.append({**{k:t[k] for k in ('policy','stage','arm','seed','bucket','source','sha256')},'cycle':i+1,**{k:row.get(k) for k in ['elapsed_seconds','moves','accepted','rejected','failed_proposals','commit_failures','illegal_rollbacks','reconcile_mismatch','n_bad','crossings','deficit','best_move','success']},'internal_key':str(row.get('best_key',''))})
 table('policy_runs.csv',summary);table('policy_cycles.csv',cycles);table('local_angle_history.csv',local)
 print(len(summary),len(cycles),len(local))
 d=pd.DataFrame(summary);sub=d[d.stage.str.contains('ablations')]
 print(sub[['arm','seed','moves','reported_bad']].to_string(index=False))
 print(d.groupby(['policy','bucket']).agg(n=('stage','size'),events=('reported_events','min'),bad=('reported_bad','min')).to_string())
if __name__=='__main__':run_log('policy_seeds');angles()
