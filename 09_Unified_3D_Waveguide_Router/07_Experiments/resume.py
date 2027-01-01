"""Restart the original queue. Retry Windows sharing conflicts on progress.json only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
import campaign,run
def progress_write(p,*args,**kwargs):
    if Path(p).name!='progress.json':return write(p,*args,**kwargs)
    for i in range(25):
        try:return write(p,*args,**kwargs)
        except PermissionError as e:
            if getattr(e,'winerror',0)not in (5,32)or i==24:raise
            time.sleep(0.04*(i+1))
if __name__=='__main__':
    campaign.write=progress_write
    run.main()
