"""Test whether family assignment transfers to 3-D. No geometry import."""
from experiment import *
from family_v2 import LAY
import psutil
def taskK(s):
    while psutil.virtual_memory().available<1200*1024**2:time.sleep(4)
    return run((s,'K1','D0,R0',20480,'grouped','K'))
if __name__=='__main__':
    seeds=CFG['seeds']
    for s in seeds:
        x=LAY/str(s)/'labels_K/labels.in'
        lab=BASE/'labels/K'/str(s)/'labels.in'
        if not lab.exists():atomic(lab,x.read_bytes())
        require(sha(x)==sha(lab)==read(LAY/str(s)/'K/task.json')['labels_sha256'],'transfer identity')
    if '--pilot' in sys.argv:
        run((8854,'K1','D0,R0',1024,'grouped_pilot','K'))
    else:
        with ProcessPoolExecutor(max_workers=5)as ex:
            for v in ex.map(taskK,seeds):print(v,flush=True)




