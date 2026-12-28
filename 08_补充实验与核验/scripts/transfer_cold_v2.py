"""Build a separate 512 copy with a cardinality and empty-lock-list adaptation. Route 3 preset replicates without imported geometry."""
from transfer import *
def prepare512():
 confirm()
 src=a/'P0';dest=folder/'router_v2'
 dest.mkdir(exist_ok=True)
 (dest/'input').mkdir(exist_ok=True)
 shutil.copy2(mapped,dest/'input/connectivity_real512_mapped.csv')
 shutil.copytree(src/'code',dest/'code',dirs_exist_ok=True)
 cfg=j(src/'protocol.json')
 cfg.update(protocol='Real CAD topology migrated to 20 levels. Cold construction. Allow zero locking entries for a purely opposite-side netlist. Original configuration and seeds. Previous run failed in input validation before any search.',ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),runs=cfg['runs'][:3],source=ref(mapped),sha256=sha(mapped),inputs='512 mapped ordered pairs, east/west. No U or prior geometry. Same interface coordinates, 20 levels, clearance, seed order, fees, 35 attempts, no postprocessing as on 1024.',unit='One topology repeated three times, not three independent designs. No cross-topology cost comparison. Not a test on the physical CAD substrate.')
 dump(dest/'protocol.json',cfg)
 files=['raw.py','check.py','run.py','code/ten_ideas_1024/corridor/bands.cpp','code/direct_8204/router.cpp']
 import difflib
 diff=''
 for f in files:
  orig=r(src/f)
  new=orig.replace('input/connectivity_1024.csv','input/connectivity_real512_mapped.csv').replace('len(used)==2048 and len(data)==1024','len(used)==1024 and len(data)==512').replace('len(result)==1024','len(result)==512').replace('len(rs)==1024','len(rs)==512').replace('if(!f||m<=0||m>N)','if(!f||m<0||m>N)').replace('constexpr int N=1024;','constexpr int N=512;')
  (dest/f).write_text(new,encoding='utf8')
  diff+=''.join(difflib.unified_diff(orig.splitlines(keepends=True),new.splitlines(keepends=True),'P0/'+f,'Transfer/router/'+f))
 (folder/'adaptation_v2.diff').write_text(diff,encoding='utf8')
if __name__=='__main__':
 run_log('transfer_cold_v2')
 out=P(sys.argv[1]).resolve();assert not out.exists()
 prepare512()
 cmd=[sys.executable,'-B','-u',str(folder/'router_v2/run.py'),'--out',str(out),'--zig',sys.argv[2]]
 with (folder/'driver_v2.log').open('wb') as fp:rc=subprocess.call(cmd,cwd=root,stdout=fp,stderr=subprocess.STDOUT)
 dump(folder/'driver_v2.json',dict(cmd=cmd,rc=rc))
 print(r(folder/'driver_v2.log')[-1090:],flush=True)
 shutil.copytree(out,folder/'cold_v2',ignore=shutil.ignore_patterns('*.exe','*.lib','*.pdb','*.obj'))
 if not rc:checkall()
