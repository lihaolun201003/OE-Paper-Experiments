from study import *
from concurrent.futures import ThreadPoolExecutor
import traceback
root=ensure(RESULTS/sys.argv[1])
seed=1909;ensure(root/"shared");ensure(root/str(seed))
def trial(arm):
    try: print(task(root,seed,arm,True),flush=True)
    except Exception:traceback.print_exc()
with ThreadPoolExecutor(4) as pool:
    jobs=[pool.submit(catalogue.generate,root/'shared'/b,flags(b))for b in ['T','F']]
    for m in ['symmetric','sa']:engine.labels_for(root/str(seed)/m,CFG['kernel'],seed,m)
    for j in jobs:print(j.result(),flush=True)
    while not engine.EXE.exists():time.sleep(1)
    list(pool.map(trial,['B0','B3','A2','D0']))
    if read(root/str(seed)/'D0'/'validation.json')['passed']:list(pool.map(trial,['D1','D2','D3','D4']))


