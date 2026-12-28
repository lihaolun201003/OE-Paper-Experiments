"""Invoke the released, independent 74-layout and dual certificate tests on the materialized repository. --record is not used."""
from oe_data import *
from check_archives import check
import concurrent.futures
jobs=[('reconstruct_74',sp.resolve(),['scripts/export_design.py','--check']),('acceptance_74',sp.resolve(),['scripts/acceptance.py','--full'])]
if __name__=='__main__':
 run_log('optical_certificates')
 with concurrent.futures.ThreadPoolExecutor(2) as pool:results=list(pool.map(check,jobs))
 dump(a/'checks/optical_certificate_results.json',results)
 for v in results:print(v['name'],r(a/'checks'/(v['name']+'.log'))[-340:])
 assert all(not k['rc'] for k in results)
