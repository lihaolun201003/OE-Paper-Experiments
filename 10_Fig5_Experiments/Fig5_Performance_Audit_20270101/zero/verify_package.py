from experiment import *
import zipfile
def bank_checks():
    rd={}
    for cell in ['F0','F1','K0','K1']:
        cache=BANKS/cell
        rd[cell]=catalogue.Reader(cache,F)
        require(sha(cache/'catalog.bin')==rd[cell].meta['sha256'],'candidate checksum')
    fixed=set(netlist.nesting_templates(netlist.load()))
    checks=[]
    for i in range(1,1025):
        same=[rd[b+'0'].raw[i-1]==rd[b+'1'].raw[i-1]for b in ('F','K')]
        pin=i in fixed
        require(same==[not pin]*2 and ((not pin)or(rd['F1'].raw[i-1]==rd['K1'].raw[i-1])),'transfer')
        checks.append(dict(route_id=i,anchored=int(pin),F_identical=int(same[0]),K_identical=int(same[1])))
    table(BASE/'summary/bank_check.csv',checks)
    require(sha(U/'shared/c3/catalog.bin')==rd['K1'].meta['sha256'] and sha(PREV/'shared/F/catalog.bin')==rd['F0'].meta['sha256'],'bank mismatch')
    refs={}
    for p in [BASE/'02_Router/kernel.cpp',BASE/'02_Router/advanced.hpp',BASE/'02_Router/primitives.hpp',BASE/'02_Router/permitted.py',BASE/'02_Router/build/kernel.exe',BASE/'06_Validation/verify.py',BASE/'05_Optical_Model/model.py',NET]:
        require(sha(PREV.parent.parent/rel(p))==sha(p),p)
        refs[rel(p)]=sha(p)
    write(BASE/'summary/source_check.json',refs)
def kit():
    tops='config.json requirements.txt study.py wg.py experiment.py family_v2.py port_u.py from_ports.py project_xy.py README.md'.split()
    source=[BASE/f for f in tops]+[p for d in ('01_Inputs','02_Router','03_Geometry','05_Optical_Model','06_Validation') for p in (BASE/d).rglob('*') if p.is_file() and '__pycache__'not in p.parts]
    p=BASE/'Fig5_cold_start.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5)as z:
        for f in source:z.write(f,rel(f))
        z.writestr('checksums.sha256',''.join(sha(f)+'  '+rel(f)+'\n'for f in source))
    with zipfile.ZipFile(p)as z:
        require(z.testzip()==None and all(hashlib.sha256(z.read(rel(f))).hexdigest()==sha(f)for f in source),'package')
    print('Kit:',len(source),sha(p))
def replay():
    fresh=BASE/'reproduce/cleancheck/8854'
    refs={'Q':BASE.parent/'layer/08_Results/8854/Q'}
    for stage in ('D0','D4','R0'):refs['K1/'+stage]=BASE/'formal/8854/K1'/stage
    report=[]
    for arm,path in refs.items():
        for file in ('routes.json','evaluations.csv','routes.moves' if arm=='Q'else 'final.moves'):
            x=sha(fresh/arm/file);y=sha(path/file)
            require(x==y,(arm,file))
            report.append(dict(arm=arm,file=file,seed=8854,cold=x,formal=y))
        require(read(fresh/arm/'validation.json')['passed'],'validation')
    table(BASE/'summary/from_ports_replay.csv',report)
    print('Cold check:',len(report))
if __name__=='__main__':
    for mode in sys.argv[1:]:{'bank':bank_checks,'kit':kit,'replay':replay}[mode]()

