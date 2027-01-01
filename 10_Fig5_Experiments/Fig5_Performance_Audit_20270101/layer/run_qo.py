"""Exploratory extra arm. Keep Q and add a single preference for fewer O planar arcs."""
from run_priority import *
import opriority
def solve(seed):
    root=RESULTS/'pilot' if seed==20270101 else RESULTS
    d=root/str(seed)
    require((d/'Q/validation.json').is_file() and read(d/'Q/validation.json')['passed'],'Q reference')
    require(sha(d/'labels_K/labels.in')==read(d/'Q/task.json')['labels_sha256'],'same labels')
    CFG['catalogues']['US']=CFG['catalogues']['S']
    CFG['banks']['QO']='US';CFG['methods']['QO']='labels_K'
    if (d/'QO/validation.json').exists():return 'existing',seed
    return seed,opriority.allowed(root,seed,'QO')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--pilot',action='store_true')
    ap.add_argument('--workers',type=int,choices=(1,2,3,4),default=4)
    args=ap.parse_args()
    q=(BASE/'02_Router/priority.py').read_text(encoding='utf-8-sig')
    qo=(BASE/'02_Router/opriority.py').read_text(encoding='utf-8-sig')
    require(qo[:qo.index('    def score')]==q[:q.index('    def score')] and qo[qo.index('    def snap'):]==q[q.index('    def snap'):],'change beyond score')
    if args.pilot:print(solve(20270101),flush=True)
    else:
        v=read(RESULTS/'pilot/20270101/QO/validation.json')
        require(v['passed'] and v['routed']==1024,'pilot validity')
        with ProcessPoolExecutor(max_workers=args.workers)as pool:
            for x in pool.map(solve,CFG['seeds']):print(x,flush=True)

