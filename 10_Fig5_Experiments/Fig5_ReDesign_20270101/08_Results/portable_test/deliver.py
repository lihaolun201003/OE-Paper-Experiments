"""Build reproducible local deliverables. Codes and the formal evidence are kept together."""
from wg import *
from zipfile import ZipFile, ZIP_DEFLATED
import re,xml.etree.ElementTree as ET
out=ensure(BASE/'outputs'/'01a2cede-1c0e-7703-ac8b-84fb928d8152')
# Keep the compiler cache, development traces and workbook rendering checks out of portable archives.
src=[p for p in BASE.glob('*')if p.suffix in ('.py','.json','.txt','.md')]
for name in ['01_Inputs','02_Router','03_Geometry','05_Optical_Model','06_Validation']:
    for p in (BASE/name).rglob('*'):
        if not p.is_file()or '__pycache__'in p.parts:continue
        if 'build' in p.parts and p.name not in ('kernel.exe','build.json'):continue
        src.append(p)
for f in ['audit','diagnostics','spacing','workbook']:
    src.extend(p for p in (BASE/f).glob('*') if p.suffix in ('.py','.cpp','.mjs','.ps1','.md'))
book=next(out.glob('*.xlsx'))
with ZipFile(book)as z:
    assert z.testzip()is None
    assert not [n for n in z.namelist() if n.startswith(('xl/charts/','xl/drawings/'))]
    sheets=[n for n in z.namelist() if re.match(r'xl/worksheets/sheet[0-9]+\.xml$',n)]
    assert len(sheets)==14
    for s in sheets:assert not re.search(br'<(?:\w+:)?c\b[^>]*\bt="e"',z.read(s)),s
formal=RESULTS/'formal'
for lock in ('core_lock.json','permitted_lock.json'):
    manifest=read(formal/lock)
    for k,h in {**manifest['files'],**manifest['inputs']}.items():require(sha(BASE/k)==h,k)
    require(manifest['config']==read(BASE/'config.json'),'configuration')
for marker in formal.rglob('done.json'):
    for f,h in read(marker)['files'].items():require(sha(marker.parent/f)==h,(marker,f))
for line in rows(DATA/'Validation_Index.csv'):
    fold=BASE/line['raw_directory']
    require(sha(fold/'routes.json')==line['geometry_sha256'] and sha(fold/'validation.json')==line['validation_sha256'],'digest')
for a,n in zip('abcd',(40,40,400,50)):
    lines=rows(next(DATA.glob('Fig5'+a+'_*.csv')))
    require(len(lines)==n and all(not x['crossings'] and not x['length_m'] and not x['mean_loss_db'] for x in lines if not int(x['passed'])),'invalid subset')
assert len(rows(DATA/'Priority_Sensitivity.csv'))==100 and all(int(x['priority_passed'])for x in rows(DATA/'Priority_Sensitivity.csv'))
assert len(rows(DATA/'Validation_Index.csv'))==150
checks=read(BASE/'audit/gates_formal/with_D_board_check.json')
assert checks['verified']==150 and checks['passed']==148 and not checks['missing']
def pack(name,files):
    files=sorted(set(files));p=out/name
    with ZipFile(p,'w',ZIP_DEFLATED,compresslevel=1)as z:
        for q in files:z.write(q,rel(q))
    with ZipFile(p)as z:require(z.testzip()is None,'CRC')
    print(name,len(files),p.stat().st_size,sha(p),flush=True)
pack('Fig5_Router_Source.zip',src)
allfiles=src+[book]
for sub in ['08_Results/formal','09_Origin_Data','audit','diagnostics/formal','spacing/D_checks','logs']:
    for p in (BASE/sub).rglob('*'):
        if not p.is_file() or '__pycache__'in p.parts or p.name.startswith('partial_'):continue
        allfiles.append(p)
table(out/'SHA256_index.csv',[dict(path=rel(f),bytes=f.stat().st_size,sha256=sha(f))for f in sorted(set(allfiles))])
pack('Fig5_Experiment_Package.zip',allfiles+[out/'SHA256_index.csv'])
print('ALL CHECKS PASSED')
