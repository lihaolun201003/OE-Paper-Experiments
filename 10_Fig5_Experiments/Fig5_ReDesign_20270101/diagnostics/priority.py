from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import *
from priority_solver import allowed
root=RESULTS/sys.argv[1];other=BASE/'diagnostics'/sys.argv[1]/'priority'
ensure(other)
arms=['B0','B1','B2','B3','A2','C1','C2','C3','C4off','C5']
allres=[];pending=[]
write(other/'settings.json',dict(cap=10240,rule='all qualifying placements for missing routes before single-channel improvements',solver=sha(BASE/'diagnostics/priority_solver.py'),source=sha(root/'permitted_lock.json')))
for s in CFG['seeds']:
    for arm in arms:
        p=root/str(s)/arm
        if not (p/'done.json').exists():pending.append((s,arm));continue
        v=read(p/'validation.json');n0=next(int(r['routed'])for r in rows(p/'progress.csv')if r['stage']=='initial')
        if n0==1024:
            q=p;a=v;calls=0
        else:
            q=other/str(s)/arm
            if not (q/'done.json').exists():
                b=CFG['banks'][arm];m=CFG['methods'].get(arm,'sa')
                shutil.copytree(root/'shared'/b,other/'shared'/b,dirs_exist_ok=True)
                shutil.copytree(p.parent/m,q.parent/m,dirs_exist_ok=True)
                res=allowed(other,s,arm)
                require(sha(p/'initial.json')==sha(q/'initial.json'),'initial mismatch')
                k=next(int(r['calls']) for r in rows(p/'progress.csv')if r['stage']=='initial')
                require(rows(p/'evaluations.csv')[:k]==rows(q/'evaluations.csv')[:k],'different prefix')
                write(q/'done.json',dict(result=res,files={f.name:sha(f) for f in q.glob('*')if f.is_file()}))
                print(s,arm,res,flush=True)
            a=read(q/'validation.json');log=rows(q/'evaluations.csv');require(len(log)==10240,'budget')
            calls=sum(r['stage']=='priority' for r in log)
        allres.append(dict(arm=arm,seed=s,initial_routed=n0,original_routed=v['routed'],priority_routed=a['routed'],original_passed=int(v['passed']),priority_passed=int(a['passed']),extra_rescue_calls=calls,**{k:a.get(k) if a['passed'] else None for k in ['crossings','transitions','length_m','mean_loss_db']},source=rel(q)))
if not pending:table((DATA if root.name=='formal' else ensure(RESULTS/(root.name+'_tables')))/'Priority_Sensitivity.csv',allres)
else:print('Pending',pending)
