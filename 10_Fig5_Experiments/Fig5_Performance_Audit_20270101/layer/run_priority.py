"""One-factor preference for the ordinary adjacent L in the reconstructed US arm."""
from study import *
import permitted,priority
import argparse
from concurrent.futures import ProcessPoolExecutor
REF=BASE.parent/'zero/family_fixed'
def validate_cache(root):
    source=REF/'shared/US';target=root/'shared/US'
    if not target.exists():
        ensure(target.parent)
        shutil.copytree(source,target)
    bank=read(target/'catalog.json')
    require(sha(target/'catalog.bin')==bank['sha256']==read(source/'catalog.json')['sha256'],'US mismatch')
    rd=catalogue.Reader(target,flags('S'))
    have=0
    for i,r in enumerate(rd.rr):
        if r['relation']!='adjacent':continue
        opts=json.loads(rd.raw[i])
        arcs=[sum(p['kind']=='arc'for p in ps) for _,ps in opts]
        require(arcs[0]==1 and all(a==3 for a in arcs[1:]),'not L vs triple Q')
        have+=1
    require(have==400,'adjacent')
    a=(BASE/'02_Router/permitted.py').read_text(encoding='utf-8-sig')
    b=(BASE/'02_Router/priority.py').read_text(encoding='utf-8-sig')
    def omit(s):return (s[:s.index('    def score')],s[s.index('    def snap'):].strip())
    require(omit(a)==omit(b),'backend mismatch')
    require(sha(BASE/'02_Router/permitted.py')==sha(REF.parent/'02_Router/permitted.py'),'reference backend')
    write(root/'priority_audit.json',dict(bank=bank,adjacent_L=have,source='zero/family_fixed/shared/US',before=sha(BASE/'02_Router/permitted.py'),after=sha(BASE/'02_Router/priority.py'),only_score_changed=True))
def run(t):
    root,seed,arm=t
    p=root/str(seed)
    lab=p/'labels_K'/'labels.in'
    if seed!=20270101:require(sha(lab)==sha(REF/str(seed)/'labels_K/labels.in'),'different labels')
    CFG['catalogues']['US']=CFG['catalogues']['S']
    CFG['banks'][arm]='US';CFG['methods'][arm]='labels_K'
    if (p/arm/'validation.json').exists():return 'existing',seed,arm
    solver=priority if arm=='Q' else permitted
    v=solver.allowed(root,seed,arm)
    return seed,arm,v
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--pilot',action='store_true')
    ap.add_argument('--workers',type=int,choices=(1,2),default=2)
    args=ap.parse_args()
    root=RESULTS/'pilot' if args.pilot else RESULTS
    validate_cache(root)
    jobs=[(root,20270101,'Q'),(root,20270101,'US')] if args.pilot else [(root,s,'Q')for s in CFG['seeds']]
    with ProcessPoolExecutor(max_workers=args.workers)as pool:
        for entry in pool.map(run,jobs):print(entry,flush=True)

