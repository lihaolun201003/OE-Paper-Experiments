"""Read-only checks for this release. Only the Python standard library is needed.
   Use --sources in the original workspace to include pre-audit and ROOT sources.
   Nothing is written except a manifest if --seal is explicitly requested once.
"""
from restore_snapshots import A,O,ROOT,ARCH,citations,check,digest,records
import argparse,hashlib,json,zipfile,math,statistics,gzip,csv,re,collections,functools
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from pathlib import Path
Q=A/'tables'
SEAL=A/'SHA256SUMS.txt'
def read(path):return path.read_text('utf-8-sig')
def js(p):return json.loads(p.read_bytes())
def single(stem):
    files=[x for x in O.glob(stem+'_*') if x.is_file()]
    assert len(files)==1,(stem,files)
    return files[0]
def table(n):return records(Q/(n+'.csv'))
def gz(n):
    with gzip.open(Q/(n+'.csv.gz'),'rt',encoding='utf-8-sig',newline='')as f:yield from csv.DictReader(f)
def verify_files(roots):
    files=[single('%02d'%i)for i in range(1,8)]
    assert len([t for t in O.iterdir() if t.is_file()and not t.name.startswith('~$')])==7
    assert len(records(A/'audit/repositories.csv'))==13
    ev=records(single('06'))
    hashes={}
    used={}
    for d in ev:
        for x,y in [('路径（前缀见 08 README）','文件 SHA-256'),('核验记录','核验记录 SHA-256')]:
            if not d[x]:continue
            assert hashes.setdefault(d[x],d[y])==d[y],d[x]
            assert re.fullmatch('[a-f0-9]{64}',d[y])
        if d['来源表及行号（含表头）']:
            p,i=d['来源表及行号（含表头）'].rsplit(' #',1)
            assert p.startswith('NEW/')
            if p not in used:used[p]=len(records(A/p[4:]))
            assert 2<=int(i)<=1+used[p],(p,i)
    check(citations())
    for ref,h in sorted(hashes.items()):
        kind,rel=ref.split('/',1)
        if kind in ['GH119','GH1217']:continue
        if kind=='ROOT'and not roots:continue
        p=({'ROOT':ROOT,'NEW':A}[kind]/rel).resolve()
        assert p.is_relative_to({'ROOT':ROOT,'NEW':A}[kind]) and digest(p)==h,ref
    print('Source links, unique files and detailed tables:',len(ev),len(hashes),len(used),collections.Counter(x.split('/')[0]for x in hashes))
    links=0
    for p in [single('01'),single('04'),single('05'),single('07'),A/'实验定义明细_双语.md',A/'README.md',A/'Library/README.md']:
        if p.suffix!='.md':continue
        body=read(p)
        assert '{{' not in body and '\ufffd'not in body,p
        for match in re.findall(r'\]\(([^)\n]+)\)',body):
            if match.startswith(('https://','http://','#','mailto:')):continue
            dest=(p.parent/unquote(match.split('#')[0])).resolve()
            if dest==SEAL and not SEAL.exists() and (opt.seal or opt.preflight):continue
            if dest.is_relative_to(O) or roots:assert dest.exists(),(p.name,match)
            links+=1
    print('Checked local Markdown references:',links)
    cf=js(A/'P0/protocol.json')
    assert digest(A/'P0/input/connectivity_1024.csv')==cf['sha256']
    if roots:
        pre=read(A/'audit/pre.sha').splitlines()
        for line in pre:
            h,rel=line.split(' ',1)
            assert digest(ROOT/rel)==h,rel
        assert digest(ROOT/cf['source'])==cf['sha256']
        print('Protected files unchanged:',len(pre),'plus original primary CSV',cf['sha256'])
    else:print('ROOT and pre-audit comparison skipped. Use --sources in the project tree.')
def expand_slots(value):
    if value=='—':return set()
    found=set()
    for s in value.split(', '):
        if '–'in s:
            a,b=s.split('–')
            for c in range(ord(a[-1]),ord(b)+1):found.add(a[:-1]+chr(c))
        else:found.add(s)
    return found
def registry():
    defs=js(A/'registry/definitions.json')
    index={v['id']:v for v in defs}
    panels=table('figure_panels')
    e=records(single('06'))
    aliases=records(single('03'))
    assert len(index)==len(defs)==66 and len(panels)==63
    assert len(aliases)==430 and len(e)==1805
    assert set(d['Experiment ID'] for d in e)==set(index)
    lookup={(d['Experiment ID'],d['证据键'])for d in e if d['类型']in ('定义来源','词典补充')}
    assert len(set(z[1]for z in lookup))==545
    for d in defs:
        assert all(d[k+s]for s in ('','_en')for k in 'question mechanism control test iv fixed budget metric result conclusion limit'.split())
        assert all(d[k]for k in 'zh en short label status type progress role'.split())
        assert all((d['id'],k)in lookup for k in d['keys'])
        assert expand_slots(d['fig'])==set(u['slot']for u in panels if d['id'] in u['ids'].split()),(d['id'],d['fig'])
    for t in aliases:
        row=index[t['Experiment ID']]
        assert t['实验中文正式名称']==row['zh']and t['Official experiment name']==row['en']and t['状态']==row['status'],t['历史代号']
        assert t['上下文（同码须分辨）'] and t['Figure label (EN)'] and t['图内短标签（中）']
    print('Bilingual records, proposed panels, aliases:',len(defs),len(panels),len(aliases))
def xlsx():
    xml='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(single('02'))as z:
        assert z.testzip()is None
        bk=ET.fromstring(z.read('xl/workbook.xml'))
        tabs=[x.get('name')for x in bk.iter(xml+'sheet')]
        assert len(tabs)==18 and tabs[0]=='实验总览'
        assert any(x.get('name')=='ExperimentIDs' for x in bk.iter(xml+'definedName'))
        files=[p for p in z.namelist() if re.fullmatch(r'xl/tables/table\d+\.xml',p)]
        assert len(files)==15 and all(ET.fromstring(z.read(p)).find(xml+'autoFilter')is not None for p in files)
        for i,name in enumerate(tabs,1):
            page=ET.fromstring(z.read('xl/worksheets/sheet%d.xml'%i))
            if i>1:assert any(1 for x in page.iter(xml+'pane')),name
            cells={v.get('r'):v for v in page.iter(xml+'c')}
            if i==2:assert any(v.get('sqref')=='B6'for v in page.iter(xml+'dataValidation'))
            for code,d in cells.items():
                assert d.get('t')!='e',(name,code,d.findtext(xml+'v'))
                e=d.find(xml+'f')
                if e is not None:assert d.find(xml+'v')is not None and '#REF!'not in(e.text or ''),(name,code)
            if name=='输入与光学选路':
                def number(k):return float(cells[k].findtext(xml+'v'))
                assert [number(s)for s in ['E6','E7','E35','E36']]==[1778,1817,1779,1778]
                assert number('I7')==number('I10')==number('I35')==number('I36')
            if name=='候选库核对':
                def number(k):return float(cells[k].findtext(xml+'v'))
                assert all(number('J'+str(i))==0 for i in range(6,23))
                assert sum(number('I'+str(i))<0 for i in range(6,23))==12
                assert [number(k) for k in ['C26','C27','G26','G27','H26','H27','I26','I27']]==[9427,9426,1778,1779,1778,1779,1778,1779]
            if i==1:
                def num(k):return float(cells[k].findtext(xml+'v'))
                assert num('E21')==66 and num('H13')==num('I13')==11 and num('J13')==22
                assert abs(num('H10')-1.3944207920416585)<1e-10
                assert all(num('J'+str(k))==1024 for k in range(6,11))
        print('Workbook ZIP, metadata, cached outputs, filters and validation OK:',len(tabs),'sheets')
def check_replays():
    for meta,count in [('archive_checks',12),('optical_certificate_results',2)]:
        states=js(A/'checks'/(meta+'.json'))
        assert len(states)>=count and all(x['rc']==0 for x in states)
    for t in ['P0','P1']:
        with zipfile.ZipFile(A/'checks/repetition'/(t+'_repetition.zip'))as z:
            for row in table('repeat_hashes'):
                if row['experiment']!=t:continue
                p=t+('/cold/' if t=='P0' else '/runs/')+row['run']+'/'+row['file']
                assert digest(A/p)==row['sha256_source']==row['sha256_repeat']==hashlib.sha256(z.read(p)).hexdigest(),p
    assert len(table('repeat_hashes'))==63
    full=js(A/'checks/clean_run/reproduction.json')
    assert full['complete'] and full['identical'] and len(full['matches'])==200
    assert full['driver_sha256']==digest(A/'scripts/reexecute.py')
    with zipfile.ZipFile(A/'checks/clean_run/outputs.zip')as z:
        assert z.testzip()is None
        for entry in full['matches']:
            assert entry['archive']==entry['fresh']==digest(A/entry['file'])==hashlib.sha256(z.read(entry['file'])).hexdigest()
    print('Fresh compiled run: 200 archived outputs matched')

    assert all(x['match']=='True'for x in table('frozen_sources'))
    assert all(x['result']in ('identical','numerically equal')for x in table('derived_readback'))
    assert sum(int(t['matched']) for t in table('optical_files_by_source'))==54590
    print('Archived validators, independent repeats, input and optical file audits OK')

def physics():
    boards={(d['scope'],d['board']):d for d in table('boards')}
    cost=collections.defaultdict(dict)
    for row in gz('channels'):
        key=(row['scope'],row['board'])
        if key not in boards:continue
        i=int(row['route_id'])
        assert i not in cost[key]
        y=sum(float(row[v+'_db'])for v in ['prop','planar','vertical','spatial','crossing'])
        x=float(row['total_db'])
        assert abs(x-y)<1.e-8
        cost[key][i]=x
    assert set(cost)==set(boards)
    for key,x in cost.items():
        d=boards[key]
        assert set(x)==set(range(1,1025))
        vals=sorted(x.values())
        def quant(p):
            i=(len(vals)-1)*p
            return vals[int(i)]+(i-int(i))*(vals[math.ceil(i)]-vals[int(i)])
        for col,amount in [('mean_db',statistics.fmean(vals)),('median_db',statistics.median(vals)),('max_db',max(vals)),('P95_db',quant(.95)),('P99_db',quant(.99)),('ge_1_4',sum(t>=1.4 for t in vals)),('ge_1_5',sum(t>=1.5 for t in vals)),('ge_2',sum(t>=2 for t in vals))]:
            assert abs(float(d[col])-amount)<=1.e-9,(key,col,d[col],amount)
        assert x[int(d['worst_id'])]==max(vals)
    for d in table('paired_summary'):
        a0=cost[d['scope'],d['before']]
        a1=cost[d['scope'],d['after']]
        ds=[a1[i]-a0[i] for i in a0]
        assert [sum(t< -1.e-9 for t in ds),sum(abs(t)<=1.e-9 for t in ds),sum(t>1.e-9 for t in ds)]==[int(d[k])for k in ['improved','unchanged','worse']]
        assert abs(statistics.fmean(ds)-float(d['mean_delta_db']))<1.e-9
    for d in table('loss_thresholds'):
        assert int(d['count_ge'])==sum(value>=float(d['threshold_db'])for value in cost[d['scope'],d['board']].values())
    scenario=[d for d in table('sensitivity_expanded')if d['board']=='O2']
    assert len(scenario)==len(set(d['profile']for d in scenario))==22
    assert sum(float(d['delta_mean_db_vs_O0'])<0 for d in scenario)==22
    assert sum(float(d['delta_peak_db_vs_O0'])<0 for d in scenario)==11
    for arm in ('G5','G6','G7'):
        old,new=[boards['fund',x] for x in (arm,arm+'r')]
        assert old['over_450']=='4' and new['over_450']=='0'
        assert int(new['same_height_events'])-int(old['same_height_events'])==-27
    changes=table('selector_deltas')
    assert len(changes)==6
    for v in changes:
        assert float(v['delta_same_height_events'])>0
        assert (float(v['delta_mean_db'])<0)==v['after'].endswith('_M')
    assert len(table('scalar_checks'))==17 and len(table('mesh_checks'))==16
    print('Recomputed component sums, quantiles, tails and paired changes for',len(cost),'board-receiver pairs')
def geometric():
    checks=js(A/'checks/fresh_validation.json')
    assert checks['ok']==len(checks['rows'])==38
    assert sum(x['complete'] for x in checks['rows'])==32
    assert all(all(x['checks'].values()) and digest(A/x['script'])==x['script_hash'] for x in checks['rows'])
    for sub,n,goal in [('P0/cold',5,1024),('P1/runs',12,1024),('FirstPass/runs',6,1024),('Warm/runs',12,1024),('Transfer/cold_v2',3,512)]:
        rows=table('warm_results') if sub=='Warm/runs' else records(A/sub/'runs.csv')
        assert len(rows)==n
        for row in rows:
            path=A/sub/row['run']
            partial=sub.startswith('First')
            v=js(path/'validation.json')
            assert digest(path/('partial.json'if partial else 'routes.json'))==v['geometry_sha256']==row['geometry_sha256']
            assert v['passed']==(not partial) and v['clearance']['pass_']and not v['unresolved']and not v['violations']
            assert v['routed']+v['missing']==goal and v['matched_port_poses']==2*v['routed']
            assert v['lifts']==int(row['lifts'])and v['crossings']==0
            if sub=='P1/runs':assert row['calls']=='4800'
    t=table('transfer_pairs')
    assert len(t)==512 and all(x['pair_preserved']=='True' for x in t)
    for v in table('arc_cutoff'):assert float(v['used'])<=float(v['cap'])
    p=table('alignment_paired')
    assert len(p)==4 and all(int(x['intact_events'])<int(x['shuffled_events'])for x in p)
    assert len(table('turns_20_arms'))==20
    unique=collections.defaultdict(set)
    for row in gz('library_75776'):unique[row['board']].add(int(row['route_id']))
    assert len(unique)==74 and all(x==set(range(1,1025))for x in unique.values())
    certificates=table('library_74')
    assert len(certificates)==148 and all(x['objective_lower']==x['objective_upper']and x['geometry_pass']=='True'for x in certificates)
    assert [int(x['output']) for x in table('library_lineage_steps')][-1]==1778
    print('Cold starts, paired controls, 512 transfer, 74 selections and recorded integer bounds OK')
def library():
    pools=table('finite_library_pools')
    inputs=table('finite_library_inputs')
    assert len(inputs)==222 and len({u['sha256'] for u in inputs})==108
    assert all(u['verified']=='True'for u in inputs)
    keys={t['pool']:t for t in pools}
    distinct=[t for t in pools if t['domain_representative']==t['pool']]
    assert len(pools)==17 and len(distinct)==len({t['domains_sha256']for t in pools})==16
    assert sum(int(u['savings'])>0 for u in distinct)==12
    assert max(int(u['savings'])for u in distinct)==19
    for t in pools:
        group=[x for x in inputs if x['pool']==t['pool']]
        assert len(group)==int(t['boards'])
        assert min(int(u['lifts'])for u in group)==int(t['best_input'])
        assert int(t['best_input'])-int(t['selected'])==int(t['savings'])>=0
        assert t['lower']==t['upper']==t['selected'] and int(t['rc'])==0
        assert t['domains_sha256']==keys[t['domain_representative']]['domains_sha256']
        assert js((A/t['log'][4:]).with_suffix('.json'))['rc']==0
    assert js(A/'checks/finite_libraries/small_exhaustive.json')['rc']==0
    l=A/'Library'
    archive=js(l/'archive.json')
    assert archive['input']==digest(l/'inputs.zip')and archive['manifest']==digest(l/'files.csv')
    with zipfile.ZipFile(l/'inputs.zip')as z:
        assert len(z.namelist())==len(records(l/'files.csv'))==66
        for x in records(l/'files.csv'):
            assert hashlib.sha256(z.read(x['file'])).hexdigest()==x['sha256']
    for m,src,config in [('check/invocation.json','verify.py','protocol.json'),('clique/result.json','local_proof.py','clique_protocol.json'),('replay/result.json','replay.py','replay_protocol.json')]:
        assert js(l/m)['script']==digest(l/src)and js(l/m)['protocol']==digest(l/config)
    D=js(l/'check/result.json')
    with gzip.open(l/'check/candidate_membership.csv.gz','rt',encoding='utf-8-sig',newline='') as file:members=list(csv.DictReader(file))
    ID=lambda x:(int(x['route_id']),x['route_sha256'])
    F,W,C=[{ID(x)for x in members if x['in_'+k]=='True'} for k in ('F','W','C')]
    assert C==F&W and F-C=={(741,D['removed_route_sha'])}and len(W-F)==1623
    assert [len(t)for t in (F,W,C)]==[9427,11049,9426]
    assert [sum(k[0]==741 for k in t)for t in (F,C)]==[12,11]
    for key,dom in [('result',F),('master/wide',W)]:
        assert hashlib.sha256('\n'.join('%d,%s'%x for x in sorted(dom)).encode()).hexdigest()==keys[key]['domains_sha256']
    h=lambda obj:hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    prices={ID(v):int(v['lifts'])for v in members}
    allboards={}
    for work,arm in [('check','C'),('check','F'),('check','selected'),('replay','F'),('replay','C')]:
        p=l/work/arm
        g=js(p/'validation.json')
        assert g['passed']and g['matched_port_poses']==2048 and g['geometry_sha256']==digest(p/'routes.json')
        assert g['max_height_change_um']<=450+1e-7 and g['min_3d_radius_mm']>=15-1e-7
        assert g['crossings']==g['violations']==g['unresolved']==0
        options={(x['route_id'],h(x))for x in js(p/'routes.json')['routes']}
        assert len(options)==1024 and options<=(C if arm=='C'else F)
        assert sum(prices[choice]for choice in options)==g['lifts']==(1779 if arm=='C'else 1778)
        allboards[work,arm]=options
    assert allboards['check','F']-allboards['check','C']==F-C
    assert len(allboards['check','selected']-allboards['check','F'])==204
    assert len(allboards['replay','F']-allboards['replay','C'])==390
    assert all(js(l/'replay'/k/'solver.json')['relative_gap']==0 for k in ('F','C'))
    assert js(l/'replay/result.json')['agrees_with_certificates']
    geo=js(l/'clique/local_options.json')
    assert len(geo)==25 and all(h(v)==k for k,v in geo.items())
    def point(key,part,piece,t):
        raw=geo[key]['parts'][int(part)]
        assert raw['z_mm']==.375 and 0<t<1
        p=raw['primitives'][int(piece)]
        if p['kind']=='line':return [u*(1-t)+v*t for u,v in zip(p['p0'],p['p1'])]
        a=p['start_angle']+p['sweep']*t
        return [p['center'][0]+math.cos(a)*p['radius'],p['center'][1]+math.sin(a)*p['radius']]
    alternatives=[[tag for rid,tag in C if rid==i and prices[i,tag]==2]for i in (713,741)]
    actual=set()
    for t in records(l/'clique/exclusions.csv'):
        assert t['kind']=='intersection' and abs(float(t['residual_mm']))<1e-13
        a,b=[point(t['sha'+k],t['part'+k],t['primitive'+k],float(t['fraction'+k]))for k in ('713','741')]
        assert math.dist(a,b)<1e-12
        actual.add((t['sha713'],t['sha741']))
    assert len(actual)==28 and actual=={(u,v)for u in alternatives[0]for v in alternatives[1]}
    minima=records(l/'clique/minima.csv')
    assert [int(t['route'])for t in minima if t['original']!=t['removed']]==[713,741]
    for key,field,expect in [('F','original',1778),('C','removed',1779)]:
        v=js(l/'clique/result.json')[key]
        assert sum(int(t[field])for t in minima)==v['minima_sum']
        assert v['minima_sum']-v['debit']==expect*v['scale']
    report=js(l/'repeat/receipt.json')
    assert report['all_identical'] and report['solver_agrees']and report['entry']==digest(A/'scripts/repeat_library.py')
    assert all(x['rc']==0 for x in report['processes'])and len(report['processes'])==3
    for rel,hash0 in report['inputs'].items():assert digest(A/rel)==hash0
    for d in report['comparisons']:
        path=l/d['file']
        code=hashlib.sha256(gzip.open(path).read()).hexdigest() if d['uncompressed']else digest(path)
        assert d['reference']==d['replay']==code
    print('Library optima: 17 proofs, 16 sets, 28 analytic intersections, 5 boards, bounds and portable repeats passed')
def optical_selection():
    lib=A/'Library';p=lib/'pricing';s=lib/'compensation'
    for script,run,key in [('price_sources.py',p/'run.json','pricing_protocol.json'),('compensation.py',s/'summary.json','compensation_protocol.json')]:
        assert js(run)['script']==digest(lib/script) and js(run)['protocol']==digest(lib/key)
    assert digest(lib/'attempt1/price_sources.py')==js(lib/'attempt1/run.json')['script']
    assert (lib/'attempt1/failure.log').exists()
    assert digest(lib/'pricing_inputs.zip')==js(lib/'pricing_protocol.json')['inputs']['pricing_inputs.zip']
    assert digest(lib/'devices.zip')==js(lib/'devices.json')['archive']
    repeat=js(lib/'selection_repeat/receipt.json')
    assert repeat['script']==digest(A/'scripts/repeat_selection.py')and repeat['identical']and len(repeat['checks'])==136
    assert len(repeat['stages'])==3 and all(v['rc']==0 for v in repeat['stages'])
    for file,h in repeat['inputs'].items():assert digest(A/file)==h,file
    for v in repeat['checks']:
        file=lib/v['file']
        head=hashlib.sha256(gzip.open(file).read()).hexdigest() if file.suffix=='.gz'else digest(file)
        assert v['reference']==v['repeat']==head and v['identical']
    def readgz(filename):
        with gzip.open(filename,'rt',encoding='utf-8-sig',newline='')as z:return list(csv.DictReader(z))
    costs={u['hash']:u for u in readgz(lib/'selection_check/component_check.csv.gz')}
    assert len(costs)==9427 and all(abs(float(t[k+'_residual_db']))<1.e-14 for k in ('fund','guided')for t in costs.values())
    report=js(lib/'selection_check/verified.json')
    assert report['script']==digest(lib/'check_selection.py')
    assert report['largest_cost_error_db']<1.e-14
    prices=collections.defaultdict(dict)
    for u in readgz(p/'channels.csv.gz'):
        assert u['route_hash'] in costs
        i=int(u['route_id'])
        assert i not in prices[u['board']]
        prices[u['board']][i]=u
    cases=records(p/'boards.csv')
    assert len(prices)==29 and len(cases)==58 and len(records(p/'admission.csv'))==29
    assert {x['route_hash']for k in prices.values()for x in k.values()}==set(costs)
    assert len(records(p/'paired.csv'))==20
    for u in cases:
        scope=u['scope'];arm=u['board'];base=p/arm
        g=js(base/'validation.json')
        assert g['passed']and g['crossings']==g['violations']==g['unresolved']==0
        assert g['geometry_sha256']==u['sha256']==digest(base/'routes.json')
        obs=prices[arm]
        assert set(obs)==set(range(1,1025)) and sum(int(x['lifts'])for x in obs.values())==int(u['lifts'])==g['lifts']
        vals=sorted(float(x[scope+'_db'])for x in obs.values())
        assert abs(float(u['mean_db'])-statistics.fmean(vals))<1.e-10 and float(u['max_db'])==vals[-1]
    all24=[v for v in cases if v['group']=='source'and v['scope']=='fund']
    assert len(all24)==24 and min(all24,key=lambda t:float(t['mean_db']))['board']=='Input00'
    assert min(all24,key=lambda t:float(t['max_db']))['board']=='Input12'
    assert prices['Input12'][610]['route_hash']==prices['O2'][610]['route_hash']
    trials=records(s/'results.csv')
    assert len(trials)==12 and sum(t['geometry_pass']=='True'for t in trials)==3
    assert [t['arm']for t in trials if t['eligible']=='True']==['Edit3_000']
    for t in trials:
        d=s/t['arm'];val=js(d/'validation.json')
        assert digest(d/'routes.json')==val['geometry_sha256']==t['sha256']
        assert val['passed']==(t['geometry_pass']=='True')
        if val['passed']:
            assert val['crossings']==val['violations']==val['unresolved']==0
            assert int(t['check_rc'])==0 and t['fund_mean_db'] and t['guided_max_db']
        else:
            assert val['violations']>0 and int(t['check_rc'])!=0 and not t['fund_mean_db']
    excluded=readgz(s/'all_two_edit_trials.csv.gz')
    assert len(excluded)==8393
    affordable=[k for k in excluded if k['lift_delta']=='-1' and k['inside_ceiling']=='True']
    assert len(affordable)==185 and all(v['blocking_ids']for v in affordable)
    blockers=records(lib/'selection_check/exclusions185.csv')
    assert {v['changed_hash']for v in blockers}=={v['sha256']for v in affordable}
    assert len(blockers)==185 and all(float(v['witness_upper_mm'])<float(v['limit_mm'])for v in blockers)
    assert len(readgz(s/'surviving_3.csv.gz'))==2
    witnesses=records(s/'changed_routes.csv')
    assert sum(int(v['O2_lifts'])-int(v['O1_lifts'])for v in witnesses)==0
    assert len(witnesses)==12 and [int(v['route_id'])for v in witnesses if v['Sparse_hash']!=v['O1_hash']]==[610,614,615]
    assert [int(v['Sparse_lifts'])-int(v['O1_lifts'])for v in witnesses if v['Sparse_hash']!=v['O1_hash']]==[1,0,-1]
    assert max(float(v['fund_min_db'])for v in records(s/'floor.csv'))==float(prices['O2'][610]['fund_db'])
    print('Optical source pricing, 9427 device sums, 185 exclusions, 3-route solution and 136 repeat files OK')
def matched_levels():
    base=A/'Levels'
    meta=js(base/'repeat/receipt.json')
    assert meta['driver']==digest(A/'scripts/repeat_levels.py')
    assert meta['returncode']==0 and len(meta['outputs'])==meta['matched']==16
    for rel,h in meta['inputs'].items():
        assert digest(base/rel)==h
        if rel!='protocol.json':assert digest(A/'P0'/rel)==h
    assert meta['generation']==js(base/'runs/generated.json')['inputs']==js(A/'P0/cold/generated.json')['inputs']
    with zipfile.ZipFile(base/'repeat/raw.zip')as z:
        for v in meta['outputs']:
            assert hashlib.sha256(z.read(v['file'])).hexdigest()==v['sha256']==digest(base/'runs'/v['file'])
    fresh=js(A/'checks/fresh_levels.json')
    assert fresh['ok']==len(fresh['rows'])==4
    assert all(x['complete']and all(x['checks'].values())and digest(A/x['script'])==x['script_hash']for x in fresh['rows'])
    rows=table('levels_9')
    assert {x['input']for x in fresh['rows']}=={t['geometry'][4:]for t in rows if t['geometry'].startswith('NEW/Levels/')}
    prices=list(gz('levels_pricing'))
    assert len({(x['run'],x['route_id'])for x in prices})==len(prices)==9216
    priced=collections.Counter(x['run']for x in prices if x['total_db'])
    assert len(rows)==9 and len(priced)==9
    matched={}
    for t in rows:
        val=js(A/t['validation'][4:])
        assert digest(A/t['geometry'][4:])==t['sha256']==val['geometry_sha256']
        assert val['passed'] and val['complete'] and val['lifts']==int(t['lifts'])
        assert val['routed']==1024 and val['matched_port_poses']==2048 and val['flat_routes']==208
        assert val['missing']==val['crossings']==val['violations']==val['unresolved']==0
        assert val['allowed_levels']==int(t['levels'])==len(val['used_levels_um'])
        assert math.isclose(val['length_mm'],float(t['length_mm'])) and math.isclose(val['total_abs_dz_mm'],float(t['travel_mm']))
        assert 457<=priced[t['run']]==int(t['priced'])<=542
        matched[int(t['levels']),int(t['seed'])]=val['lifts']
    assert [[matched[h,s] for s in (8854,1144,261)]for h in (20,18,16)]==[[2781,2792,2834],[3156,3185,3141],[3680,3840,3643]]
    print('Matched heights, 9 geometries, 9216 eligibility rows, 16 repeat files OK')
def paired_findings():
    assert [int(x['group_given_xyz'])for x in table('factor_contrasts')]==[9,18,25]
    assert [(int(x['unlock_if_z']),int(x['xy_if_free']))for x in table('warm_effects')]==[(699,13),(692,13),(691,21)]
    for filename,unit,targets in [('arc_pairs','_length_mm',[(47.68,4.69),(35.92,3.80)]),('arc_cutoff_pairs','_m',[(47.55,4.65),(35.92,3.80)])]:
        for g,p in zip(('primary','auxiliary'),targets):
            v=[x for x in table(filename) if x.get('levels','20')=='20' and x['seed']!='mean' and x['group']==g]
            assert len(v)==len(set(x['seed']for x in v))==3
            assert tuple(round(100*(1-sum(float(x['on'+u])for x in v)/sum(float(x['off'+u])for x in v)),2)for u in ('',unit))==p
    v=table('alignment_paired')
    assert len(v)==4 and [statistics.mean(int(x[u+'_events'])for x in v)for u in ('shuffled','intact')]==[4319,3364.25]
    p=next(x for x in table('paired_summary')if (x['before'],x['after'],x['scope'])==('O1','O2','fund'))
    assert p['parts_changed']==p['full_hash_changed']=='12' and [int(p[k])for k in ('improved','unchanged','worse')]==[5,1017,2]
    print('Topology, arcs, rerouting effects and paired O1/O2 counts OK')
def manifest(seal):
    if seal:
        targets=sorted(p for p in O.rglob('*') if p.is_file() and p!=SEAL and not p.name.startswith('~$') and '__pycache__' not in p.parts)
        data=''.join(digest(p)+'  '+p.relative_to(O).as_posix()+'\n'for p in targets)
        with SEAL.open('x',encoding='utf-8',newline='\n')as f:f.write(data)
    if not SEAL.exists():
        if not opt.preflight:raise FileNotFoundError(SEAL)
        print('Pre-release check, manifest not sealed yet.')
        return
    entries=read(SEAL).splitlines()
    names=[s.split('  ',1)[1]for s in entries]
    assert len(names)==len(set(names)) and all(single('%02d'%k).name in names for k in range(1,8))
    assert (__file__ and Path(__file__).resolve().relative_to(O).as_posix()in names)
    assert (A/'registry/definitions.json').relative_to(O).as_posix()in names
    for row in entries:
        h,key=row.split('  ',1)
        p=(O/key).resolve()
        if not p.is_relative_to(O)or not p.is_file()or digest(p)!=h:raise ValueError(key)
    print('SHA-256 release manifest:',len(entries),'files matched')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Use Python without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sources',action='store_true',help='Also hash protected originals and all ROOT paths in the index')
    p.add_argument('--seal',action='store_true',help='Create a manifest for a new release, refuses overwrites')
    p.add_argument('--preflight',action='store_true',help='Check evidence before initially sealing')
    opt=p.parse_args()
    registry();xlsx();check_replays();geometric();library();physics();optical_selection();matched_levels();paired_findings();verify_files(opt.sources);manifest(opt.seal)
    print('PASS')

