"""Archive the source, frozen catalogues and inputs required for a clean run."""
from replay import *
import zipfile
def ship(archive):
    included={}
    def add(item,name):
        if name in included:return
        archive.write(item,name);included[name]=sha(item)
    def ref(item):
        add(item,item.relative_to(PROJ).as_posix())
    for f in sorted(BASE.glob('*')):
        if f.is_file() and (f.suffix=='.py' or f.name in ('config.json','README.md','requirements.txt')):
            add(f,'audit/swap/'+f.name)
    for folder in ('01_Inputs','02_Router','03_Geometry','05_Optical_Model','06_Validation','results/shared'):
        for f in sorted((BASE/folder).rglob('*')):
            if not f.is_file() or any(t in ('build','__pycache__') for t in f.parts) or f.suffix in ('.exe','.obj','.pdb','.dll','.lib'): continue
            if folder=='02_Router' and f.suffix!='.py':continue
            add(f,'audit/swap/'+f.relative_to(BASE).as_posix())
    for module in ['wg.py','config.json','02_Router/permitted.py','02_Router/netlist.py','06_Validation/verify.py','03_Geometry/catalogue.py','audit/historical_boards.csv']:
        ref(PREV/module)
    for seed in SEEDS:
        ref(PRE/str(seed)/'sa/labels.in')
        for arm in ('B3','C1'):
            for f in ('validation.json','channels.csv','routes.json','routes_choices.csv','label_retention.csv','events.csv','task.json','evaluations.csv'):
                ref(PRE/str(seed)/arm/f)
    for r in rows(PREV/'audit/historical_boards.csv'):
        if r['board'] not in OLD.values(): continue
        ref(PROJ/r['file'])
        if r['board']=='Cold_ON':ref((PROJ/r['file']).parent/'run.log')
        for f in ('validation.json','channels.csv','events.csv'):
            ref(PREV/'audit/revalidation'/r['board']/f)
    archive.writestr('input_sha256.json',json.dumps(included,indent=2))
    archive.writestr('START_HERE.txt','Extract at a short path, e.g. C:/wg. Keep the full extracted tree. See audit/swap/README.md. Only the frozen inputs and prior references are included. No newly computed geometries are in this archive.\n')
if __name__=='__main__':
    path=BASE/'portable_replay.zip'
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as archive:ship(archive)
    with zipfile.ZipFile(path) as archive:
        require(archive.testzip() is None,'corrupt zip file')
        for f,expected in json.loads(archive.read('input_sha256.json')).items():
            require(hashlib.sha256(archive.read(f)).hexdigest()==expected,f)
        print(len(archive.namelist()),path.stat().st_size,sha(path))

