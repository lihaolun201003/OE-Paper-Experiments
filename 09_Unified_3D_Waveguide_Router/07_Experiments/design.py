"""Preregistered experiment DAG. A aliases are references, never extra observations."""
from wg import *
from collections import OrderedDict, Counter
import re
ROOT=BASE/'07_Experiments'
PROTOCOL=ROOT/'protocol.json'
PERMITTED=['B0','B1','B2','B3','C1','C2','C3']
METHODS=['symmetric','random','greedy','sa']
COLD=['Z_'+x for x in PERMITTED]
TRANSFER=['X_'+x for x in PERMITTED[:-1]]+['D3']
ISOLATED=['L'+str(i) for i in range(4)]
WINDOWS=['W'+str(i)for i in range(4)]
SHARED=['A0','A1','A2','A3']
DI=['D'+str(i)for i in range(4)]
DII=['D4','D5','D6','D7','D5t']
A_REF={'A0':'B0','A1':'B3','A2':'C3','A3':'fresh/D6'}
C_REF={'C0':'B3','C1':'C1','C2':'C2','C3':'C3'}
def location(name):
    require(bool(re.fullmatch(r'[a-zA-Z0-9_-]{1,30}',name)) and name.lower()!='smoke','campaign name')
    return RESULTS/name
def preset(tag):
    if tag in ('raw','raw_bank'):return 'raw'
    if tag.startswith(('Z_','X_')):tag=tag[2:]
    if tag.startswith('B'):return 'c0'
    return 'c'+tag[-1] if tag[0] in 'CLW' else 'c3'
def cfg_for(config,bank):
    cfg=config['kernel'].copy()
    if bank=='raw':cfg.update(calibrated=False,short_s=False,inclined=False,through=False)
    else:
        n=int(bank[1])
        cfg.update(short_s=bool(n&1),inclined=bool(n&2),through=bool(n&2))
    return cfg
def tasks(config):
    d=OrderedDict()
    def add(k,kind,deps=(),**kw):
        require(k not in d and all(q in d for q in deps),('task graph',k,deps))
        d[k]=dict(id=k,kind=kind,parents=list(deps),**kw)
        return k
    for bank in ('c0','c1','c2','c3','raw'):
        add('shared/'+bank,'bank',bank=bank)
    add('shared/symmetric','assignment',method='symmetric',seed=0)
    add('frozen','frozen')
    b=config['budgets'];u=config['stage_seed_offset']
    for seed in config['seeds']:
        add0=add
        def task(k,kind,parents,**kw):
            return add0(str(seed)+'/'+k,kind,parents,seed=seed,tag=k,**kw)
        label={'symmetric':'shared/symmetric'}
        for m in METHODS[1:]:
            label[m]=task(m,'assignment',[],method=m)
        def route(k,parents,bank,method='sa',**kw):
            return task(k,'route',[bank,label[method]]+parents,bank=bank,method=method,label=label[method],**kw)
        f=config['freeze_conditions']
        route('raw',[],'shared/raw','symmetric',mode='raw',first=f['first_raw'],dp=0,native_seed=seed,allow=False,joint=False,move_xy=True)
        for arm in PERMITTED:
            method=METHODS[int(arm[1])] if arm.startswith('B')else 'sa'
            bank='shared/'+preset(arm)
            route(arm,[],bank,method,mode='allowed',native_seed=seed,dp=b['allowed_dp'],allow=True,joint=False,move_xy=True,first=f['first_permitted'])
            common=route('Z_'+arm,[],bank,method,mode='zero',native_seed=seed,dp=0,allow=False,joint=False,move_xy=True,first=f['first_zero'])
            controls=DI if arm=='C3' else ['X_'+arm]
            for k in controls:
                route(k,[common],bank,method,mode='factorial',native_seed=seed+u['zero_dp'],dp=b['zero_dp'],allow=False,move_xy=k not in ('D0','D1'),joint=k not in ('D0','D2'),start=common,first=0)
        base=str(seed)+'/Z_B3'
        for i in range(4):
            bank='shared/c'+str(i)
            task(ISOLATED[i],'local',[base,bank,label['sa']],bank=bank,start=base,label=label['sa'],dp=b['local_dp'],native_seed=seed+u['local'])
            task(WINDOWS[i],'windows',[base],start=base,inc=bool(i&1),through=bool(i&2),slots=b['free_window_slots'])
        d3=str(seed)+'/D3';z=str(seed)+'/Z_C3'
        stages=[z,d3];pools=[];bank='shared/c3'
        for i,amount in enumerate(b['refine_dp']):
            if i:
                bank=task('bank%d'%(i+1),'extend',[bank,stages[-1]],parent=bank,start=stages[-1],cap=b['enrich_per_route'],native_seed=seed+u['refine'][i])
            r=route('R%d'%(i+1),[stages[-1]],bank,mode='refine',native_seed=seed+u['refine'][i],dp=amount,start=stages[-1],allow=False,joint=True,move_xy=True,first=0)
            stages.append(r)
            if i:
                p=task('P%d'%(i+1),'pool',[r,bank,label['sa']],bank=bank,start=r,label=label['sa'],dp=b['pool_dp'][i-1],native_seed=seed+u['pool'][i-1])
                pools.append(p)
        library=task('library','library',stages+pools,stages=stages,pools=pools)
        for tag in ['fresh','geometric']:
            task(tag,'select',[library],source=library,subset=tag=='geometric')
    return d

def select(jobs,config,group,seeds):
    if group.upper()=='ALL':
        target=[k for k,r in jobs.items() if not r.get('seed') or r['seed'] in seeds]
    else:
        target=[]
        for label in group.split(','):
            short=label.upper()
            if short in ('FROZEN','HISTORY'):
                target.append('frozen');continue
            if short=='BANKS':
                target.extend(x for x in jobs if x.startswith('shared/'));continue
            groupmap={'A':['B0','B3','C3','fresh'],'B':PERMITTED[:4],'C':list(C_REF.values())+ISOLATED+WINDOWS,
                      'L':ISOLATED,'W':WINDOWS,'Z':COLD,'TRANSFER':TRANSFER,'RAW':['raw'],'D-I':DI,'DI':DI,
                      'D-II':['fresh'],'DII':['fresh'],'D':DI+['fresh','geometric'],'A3':['fresh'],'END':['fresh'],'PILOT':['B0','B3','C3','raw','L0','L3','W0','W3']+DI+['fresh']}
            if short in DII:tags=['fresh']
            elif short in groupmap:tags=groupmap[short]
            else:tags=[A_REF.get(short,C_REF.get(short,short))]
            for tag in tags:
                if tag in ['FRESH','GEOMETRIC','LIBRARY','SA','RANDOM','GREEDY']:tag=tag.lower()
                target.extend(f'{i}/{tag}'for i in seeds)
        if group.upper()in ('D','DII','D-II'):target.append('frozen')
    keep=set()
    def visit(x):
        require(x in jobs,('unknown task',x))
        if x in keep:return
        keep.add(x)
        for tag in jobs[x]['parents']:visit(tag)
    for k in target:visit(k)
    return OrderedDict((x,r)for x,r in jobs.items()if x in keep)
