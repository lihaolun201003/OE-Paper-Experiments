"""Audit provenance, layer changes, archived budgets and replay limits.
Run after recheck_history.py. This file reads historical files, never modifies them.
"""
from recheck_history import *
import itertools, collections
S=P/'OE_Paper/Revision_03/03_Supplementary/Supporting_Data'
E=P/'OE-Paper-Experiments/08_补充实验与核验'
Q=R/'optimize_1024/result'
def row(p):return wg.rows(p)
def save(name,rs):wg.table(OUT/name,rs)
def gitblob(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\x00'+data).hexdigest()

def crosswalk():
    cross=[]
    for r in row(U/'00_Audit/git_blob_checks.csv'):
        file=P/r['local_path']
        if not file.is_file():status='archived_path_missing'
        elif not r['blob']:status='no_archived_remote_blob'
        else:
            buf=file.read_bytes()
            status=('same' if gitblob(buf)==r['blob'] else 'same_LF' if gitblob(buf.replace(b'\r\n',b'\n'))==r['blob'] else 'different')
        cross.append(dict(repo=r['repo'],revision=r['revision'],archived_blob=r['blob'],local_file=r['local_path'],
            current_sha256=sha(file) if file.is_file() else None,status=status))
    save('archived_blob_comparison.csv',cross)
    manifest=U/'_github_delivery/repo/09_Unified_3D_Waveguide_Router/FILE_MANIFEST.csv'
    reg={r['path']:r['sha256'] for r in row(manifest)}
    src=[wg.NET,UA/'protocol.json',U/'03_Geometry/catalogue.py',U/'03_Geometry/tangents.py',U/'02_Router/netlist.py',
         U/'02_Router/layers.py',U/'07_Experiments/design.py',U/'06_Validation/verify.py',U/'05_Optical_Model/model.py',
         *(UA/str(seed)/'B0/routes.json' for seed in load(UA/'protocol.json')['seeds'])]
    checks=[]
    for p in src:
        match=reg[p.relative_to(U).as_posix()]==sha(p)
        checks.append(dict(local=path(p),match_to=path(manifest),method='sha256_in_manifest',match=match,sha256=sha(p)))
    for p,q in [(wg.NET,S/'connections.csv'),(wg.NET,E/'P0/input/connectivity_1024.csv'),(U/'06_Validation/curve_metrics.py',S/'curve_metrics.py'),
                (U/'05_Optical_Model/crossing_nodes.csv',S/'crossing_nodes.csv'),(U/'05_Optical_Model/devices.csv.gz',S/'device_library.csv.gz')]:
        checks.append(dict(local=path(p),match_to=path(q),method='sha256',match=sha(p)==sha(q),sha256=sha(p)))
    for p,q in [(R/'zero_crossing_1024/result/routes_l3d.json',S/'Z8204.json.gz'),(Q/'routes_ramp.json',S/'O0.json.gz')]:
        checks.append(dict(local=path(p),match_to=path(q),method='all_route_parts',match=parts(p)==parts(q),sha256=sha(p)))
    save('archived_paper_match.csv',checks)
    assert all(x['match'] for x in checks)
    vv=load(Q/'validation.json'); proof=load(Q/'proof.json')
    assert sha(Q/'proof.json')==vv['proof_sha256']
    assert proof['board_sha256']==sha(Q/'routes_ramp.json')
    assert len(proof['domains'])==1024 and sum(map(len,proof['domains']))==9427
    assert proof['lower_bound']==proof['upper_bound']==1778
    metrics={t['board']:t for t in row(S/'board_metrics.csv') if t['scope']=='fund'}
    for t in row(OUT/'historical_boards.csv'):
        if t['board'] in ('Zero_8204','Zero_1778'):
            hist=metrics['Z8204' if t['board']=='Zero_8204' else 'O0']
            assert abs(float(t['length_m'])-float(hist['total_length_m']))<1e-9
            assert abs(float(t['mean_loss_db'])-float(hist['mean_db']))<1e-9
    extra=[F/'xyzrouter/g4/alns.py',F/'xyzrouter/g4/run_g4c.py',U/'07_Experiments/design.py',U/'02_Router/layers.py',
           *[d/name for d in (ON,OFF) for name in ('experiment_C/summary.json','final_stats.json','run.log')],
           SA/'E3_summary_seed11.json',SA/'E3_family_pure_sa_seed11/routes_l3d.json',SA/'E5_joint_repair_final/assignment_1024.csv',
           S/'board_metrics.csv',manifest,U/'00_Audit/git_blob_checks.csv']
    save('supplementary_hashes.csv',[dict(file=path(p),sha256=sha(p)) for p in extra])

def layers():
    def point(x,k):
        a,b=float(x[k+'_x_mm']),float(x[k+'_y_mm'])
        return a if b==0 else 150+b if a==150 else 450-a if b==150 else 600-b
    def pair(x):return sorted(point(x,k) for k in ('source','target'))
    a=[];trace=[]
    for tag,d in [('Cold_OFF',OFF),('Cold_ON',ON),('E5_seed11',SA/'E5_joint_repair_final')]:
        assignment=row(d/'assignment_1024.csv')
        cold=tag.startswith('Cold_')
        if cold:
            exp=load(d/'experiment_C/summary.json')
            calls=sum(t['stats']['d56_evaluations'] for t in exp['per_plane'].values())
            rr=load(d/'final_stats.json')['joint_repair_iterations']
            trace.append(dict(board=tag,source=path(d/'experiment_C/summary.json'),source_sha256=sha(d/'experiment_C/summary.json'),
                assignment_sha256=sha(d/'assignment_1024.csv'),stage_C_routed=exp['routed'],stage_C_failed=exp['failed'],stage_C_d56=calls,stage_E_iterations=rr))
        hh=collections.defaultdict(list)
        for r in assignment:hh[int(round(float(r['target_z_mm'])*1000))].append(pair(r))
        for h,v in sorted(hh.items()):
            n=sum((p<q<r<s or q<p<s<r) for (p,r),(q,s) in itertools.combinations(v,2))
            a.append(dict(board=tag,z_um=h,load=len(v),strict_perimeter_interleavings=n))
    save('historical_layers.csv',a)
    save('cold_budget.csv',trace)
    assert sum(t['strict_perimeter_interleavings'] for t in a if t['board']=='E5_seed11')==load(SA/'E3_summary_seed11.json')['plan_predicted_crossings']
    assert sum(t['load'] for t in a)==3072
    ss=load(SA/'selection.json')
    save('historical_selection.csv',[dict(name=t['name'],routed=t['routes'],failed=t['failed'],events=t['crossings'],pairs=t['crossing_pairs']) for t in ss['candidates']])

def audit_g4():
    logs={}
    for t in row(OUT/'G4_cutoff.csv'):
        h=load(P/t['history'])['extra']
        assert h['manual_frozen']==False
        logs[t['board']]={i['d56']:i for i in h['history_records'] if i['d56']<=24000}
    # Use every common transaction counter, chosen by the counter alone.
    shared=sorted(set.intersection(*(set(m) for m in logs.values())))
    save('G4_equal_logged_points.csv',[dict(d56=d,board=name,events=hist[d]['total'],r3d=hist[d]['r3d'],
        xy=hist[d]['xy'],stage=hist[d]['stage'],wall_s=hist[d]['wall']) for d in shared for name,hist in logs.items()])
    def routes(file):
        return {r['route_id']:r for r in load(file)['routes']}
    base=routes(G/'common_start_off/routes_l3d.json')
    diff=[]
    for t in row(OUT/'historical_boards.csv'):
        if not t['board'].startswith('G4_cut_'):continue
        other=routes(P/t['file'])
        for rel in ('opposite','adjacent','same'):
            ids=[k for k,r in base.items() if r['relation']==rel]
            changed=lambda p:sum(p(base[k])!=p(other[k]) for k in ids)
            diff.append(dict(board=t['board'],relation=rel,n=len(ids),changed_main_z=changed(lambda r:r['target_z_mm']),
                changed_geometry=changed(lambda r:r['parts']),changed_height_sequence=changed(lambda r:[q['z_mm'] for q in r['parts'] if q['kind']=='flat'])))
    save('G4_reassignments.csv',diff)
    data=row(OUT/'historical_boards.csv')
    groups=['G4_cut_off','G4_cut_on','Unified_A0']
    summary=[]
    for key in groups:
        rows=[q for q in data if q['board'].startswith(key)]
        result={k:statistics.mean(float(q[k]) for q in rows) for k in ('same_layer_crossings','crossing_pairs','length_m','lifts','short_s_regions','max_per_channel','mean_per_channel','diag_flat_lines_routes')}
        summary.append(dict(group=key,n=len(rows),**result))
    save('historical_means.csv',summary)
if __name__=='__main__':
    crosswalk()
    layers()
    audit_g4()
