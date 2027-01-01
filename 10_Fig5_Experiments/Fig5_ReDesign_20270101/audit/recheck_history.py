"""Recompute historical boards only. This script never supplies inputs to new campaigns.
python -B Fig5_ReDesign_20270101/audit/recheck_history.py [--workers 3]
Reads sibling projects of Fig5_ReDesign_20270101. Existing verified files are reused
when geometry and verifier digests agree. Remove nothing in any historical folder.
"""
from pathlib import Path
import sys, json, csv, math, statistics, argparse, hashlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

OUT=Path(__file__).resolve().parent
P=OUT.parents[1]
U=P/'Unified_3D_Waveguide_Router'
O=P/'OpticalWaveguideRouter2D'
F=O/'four_side_1024/fanout1024'
W=P/'work/1130-report-materials/experiments'
C=O/'experiments/COLD_START_20_HEIGHT_1024'
G=O/'experiments/20H_G4_MULTI_ARC_ABLATION_FINAL_1024'
ARC=P/'OE-Paper-Experiments/08_补充实验与核验/ArcCut'
R=P/'experiments'
ON=C/'03_fanout_and_xy/run_initial_20h'
OFF=C/'09_multi_arc_ablation/cold_start_off'
SA=C/'04_initial_3d_and_e5_repair/nonc4_programme'
UA=U/'08_Results/formal'
sys.path.insert(0,str(U))
import wg,verify
# All writer paths are constrained to this new audit folder. The reference
# inputs, loss model and analytic validators stay at their original paths.
wg.BASE=OUT
load=wg.read
sha=wg.sha
def path(p):return p.relative_to(P).as_posix()
def parts(p):return {r['route_id']:r['parts'] for r in load(p)['routes']}
def source_registry():
    a=[U/'wg.py',U/'01_Inputs/physics.json',wg.NET,UA/'protocol.json',UA/'shared/c0/catalog.json',
      U/'03_Geometry/catalogue.py',U/'03_Geometry/tangents.py',U/'02_Router/netlist.py',
      F/'layer2d.py',F/'xyzrouter/local_reroute.py',F/'xyzrouter/g4/run_g4_engine.py',
      F/'xyzrouter/g4/joint_world.py', F/'nonc4/assign_opt.py',
      W/C.name/'code_snapshot/coldstart20/run_nonc4.py',W/C.name/'code_snapshot/coldstart20/run_initial.py',
      ON/'process_rules.json',ON/'assignment_1024.csv',OFF/'assignment_1024.csv',SA/'selection.json',
      G/'tools/normalize_costs.py',G/'tools/run_final.py',G/'common_start_off/conversion_report.json',
      G/'EXPERIMENT_REPORT.md',G/'PROTOCOL.md',C/'09_multi_arc_ablation/ABLATION_REPORT.md',
      C/'12_reports/EXPERIMENT_REPORT.md',ARC/'check.py',ARC/'recover.py',ARC/'run1/replay.json',
      *[R/'zero_crossing_1024'/f for f in ('README.md','reproduce.py','weave.cpp','paths.py')],
      *[R/'optimize_1024'/f for f in ('README.md','master/solve.py','result/proof.json','search.cpp','chain.cpp')]]
    for root in [U/'06_Validation',U/'05_Optical_Model']:
        a.extend(sorted(p for p in root.rglob('*') if p.is_file() and p.suffix in ('.py','.json','.gz','.csv')))
    return [dict(file=path(p),sha256=sha(p),bytes=p.stat().st_size) for p in a]
def targets():
    assert sha(ON/'assignment_1024.csv')==sha(OFF/'assignment_1024.csv')
    assert parts(SA/'E3_family_pure_sa_seed11/routes_l3d.json')==parts(SA/'E5_joint_repair_final/routes_l3d.json')
    boards=[];hist=[]
    for label,d in [('Cold_OFF',OFF),('Cold_ON',ON),('E5_seed11',SA/'E5_joint_repair_final')]:
        boards.append((label,d/'routes_l3d.json',d/'validation.json',True))
    base=G/'common_start_off/routes_l3d.json'
    boards.append(('G4_common',base,G/'common_start_off/validation_xyz/validation.json',True))
    for seed in (20261104,20261116,20261130):
        for arm in ['off','on']:
            d=G/'runs'/arm/f'c1_{arm}_{seed}'
            m=load(d/'run_meta.json')
            assert (m['start_routes_sha256'],m['budget']['counted_d56_budget'],m['budget']['counted_checks_guard'])==(sha(base),24000,9000)
            assert m['g4_enable_multi_arc']==str(int(arm=='on')) and m['plane_count']==20
            log=d/'strategy_stats.json'; h=load(log)['extra']['history_records']
            assert all(i['d56']<=j['d56'] for i,j in zip(h,h[1:]))
            eligible=[i for i in h if i['d56']<=24000];end=eligible[-1]
            assert end==h[-2] and h[-1]['d56']>24000
            accepted=sum(bool(i['accepted']) for i in eligible)
            total=sum(bool(i['accepted']) for i in h)
            terminal=d/'best_valid/routes_l3d.json'; proof=d/'validation_final/validation.json'
            assert parts(terminal)==parts(d/f'checkpoints/step_{total:05d}/routes_l3d.json')
            assert load(proof)['routes_file_sha256']==sha(terminal)
            assert load(proof)['counts']['same_plane_crossings']==h[-1]['total']
            board=terminal
            if accepted!=total:
                assert (seed,arm,accepted,total)==(20261116,'on',139,140)
                assert parts(ARC/'run1/140/routes_l3d.json')==parts(terminal)
                boards.append(('G4_overrun_on_20261116',terminal,proof,True))
                board=ARC/'run1/139/routes_l3d.json';proof=ARC/'run1/validate139/validation.json'
            label=f'G4_cut_{arm}_{seed}'
            boards.append((label,board,proof,True))
            assert load(proof)['counts']['same_plane_crossings']==end['total']
            hist.append(dict(board=label,seed=seed,arm=arm,cap_d56=24000,d56_completed=end['d56'],
                unused_d56=24000-end['d56'],r3d_completed=end['r3d'],wall_s=end['wall'],
                accepted=accepted,events_at_cut=end['total'],d56_terminal=h[-1]['d56'],terminal_overrun=h[-1]['d56']-24000,
                terminal_commits=total,events_terminal=h[-1]['total'],r3d_terminal=h[-1]['r3d'],start_sha256=sha(base),
                history=path(log),log_sha256=sha(log),config_sha256=sha(d/'run_meta.json'),terminal_sha256=sha(terminal)))
    for label,folder,file in [('Zero_8204','zero_crossing_1024','routes_l3d.json'),('Zero_1778','optimize_1024','routes_ramp.json')]:
        b=R/folder/'result'
        boards.append((label,b/file,b/'validation.json',False))
    for seed in load(UA/'protocol.json')['seeds']:
        b=UA/str(seed)/'B0'
        boards.append((f'Unified_A0_{seed}',b/'routes.json',b/'validation.json',True))
    return boards,hist

def audit(item):
    label,f,p,allow,stamp=item
    h=load(p);digest=sha(f)
    old_hash=h.get('routes_file_sha256') or h.get('geometry_sha256') or h['board_sha256']
    assert old_hash==digest,(label,old_hash,digest)
    assert h.get('validation_pass',h.get('passed',h.get('experimental_geometry_pass')))
    if f.is_relative_to(O/'experiments'):
        alt=W/f.relative_to(O/'experiments')
        mirror=sha(alt)==digest
        assert mirror
    else:mirror=''
    out=OUT/'revalidation'/label
    if (out/'verifier.sha256').exists() and (out/'verifier.sha256').read_text()==stamp:
        v=load(out/'validation.json')
        assert v['geometry_sha256']==digest
    else:
        v=verify.check_file(f,out,allow)
        (out/'verifier.sha256').write_text(stamp)
    ch=wg.rows(out/'channels.csv'); ev=wg.rows(out/'events.csv')
    routes=sorted(load(f)['routes'],key=lambda r:r['route_id'])
    assert len(ch)==len(routes)==v['routed']==1024
    assert len(ev)==v['crossings']==h.get('counts',h).get('same_plane_crossings',h.get('crossings'))
    if 'counts' in h:
        assert v['crossing_pairs']==h['counts']['same_plane_crossing_pairs']
    if not v['passed']:print(label,'WARNING',v['problem_examples'],flush=True)
    diag={}; arc={}; dep={}; rel={}; ux={}
    for r in routes:
        i=r['route_id'];rel[i]=r['relation']
        prim=[q for b in r['parts'] for q in b.get('primitives',[])]
        diag[i]=any(q['kind']=='line' and min(abs(a-b) for a,b in zip(q['p0'],q['p1']))>1e-7 for q in prim)
        arc[i]=any(q['kind']=='arc' and abs(abs(q['sweep'])-math.pi/2)>1e-7 for q in prim)
        # For orthogonal two-bend U paths use the line spacing from the edge to
        # the two quarter turns. General spatial paths do not get a U depth.
        bends=[q for q in prim if q['kind']=='arc']
        if r['relation']=='same' and len(bends)==2 and not arc[i] and not diag[i]:
            side=r['source_side'];k=int(side in 'NS');origin=150 if side in 'NE' else 0
            dep[i]=abs(bends[0]['p1'][k]-origin)
    ag=v if v['passed'] else v['subset_only']
    old=h.get('counts',h)
    data=dict(board=label,original_pass=True,new_pass=v['passed'],routed=len(routes),same_layer_crossings=len(ev),
        crossing_pairs=v['crossing_pairs'],max_per_channel=max(int(t['crossing_incidence']) for t in ch),
        mean_per_channel=2*len(ev)/len(routes),lifts=ag['transitions'],max_lifts=max(int(t['transitions']) for t in ch),
        length_m=ag['length_m'],min_radius_mm=v['min_radius_mm'],max_step_um=v['max_step_um'],
        min_angle_deg=v['min_angle_deg'],min_excluding_crossings_um=v['min_clearance_um'],physical_min_um=v['global_min_including_crossings_um'],
        old_scan_mm=old.get('min_3d_clearance_mm'),levels_used=len(v['levels_um']),short_s_regions=ag['short_s'],diag_flat_lines_routes=sum(diag.values()),
        inclined=ag['inclined'],through=ag['through'],violations=v['violations'],unresolved=v['unresolved'],
        unpriced=v['unpriced_routes'],mean_loss_db=ag.get('mean_loss_db'),file=path(f),sha256=digest,
        mirror_1130_equal=mirror,old_validation=path(p),old_validation_sha256=sha(p),
        new_validation=(out/'validation.json').relative_to(OUT).as_posix())
    type_rows=[]
    for tag in ('opposite','adjacent','same'):
        lines=[t for t in ch if rel[int(t['route_id'])]==tag]
        ids={int(t['route_id']) for t in lines}
        depths=[dep[i] for i in ids if i in dep]
        type_rows.append(dict(board=label,relation=tag,n=len(lines),total_m=math.fsum(float(t['length_mm']) for t in lines)/1000,
            mean_mm=statistics.mean(float(t['length_mm']) for t in lines),incident_crossing_arms=sum(int(t['crossing_incidence']) for t in lines),
            lifts=sum(int(t['transitions']) for t in lines),same_height_routes=sum(int(t['transitions'])==0 for t in lines),
            short_s_routes=sum(int(t['short_s'])>0 for t in lines),diagonal_flat_routes=sum(diag[i] for i in ids),
            non_quarter_arc_routes=sum(arc[i] for i in ids),quarter_U_count=len(depths),mean_U_depth_mm=statistics.mean(depths) if depths else None,
            unpriced=sum(not t['loss_db'] for t in lines)))
    print(label,len(ev),data['length_m'],data['lifts'],v['passed'],v['unpriced_routes'],flush=True)
    return data,type_rows

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--workers',type=int,default=3)
    opts=ap.parse_args()
    registry=source_registry()
    wg.table(OUT/'source_hashes.csv',registry)
    stamp=wg.key(registry)
    jobs,hist=targets()
    wg.table(OUT/'G4_cutoff.csv',hist)
    with ProcessPoolExecutor(opts.workers) as pool:
        audited=list(pool.map(audit,[(*q,stamp) for q in jobs]))
    wg.table(OUT/'historical_boards.csv',[r for r,_ in audited])
    wg.table(OUT/'historical_relations.csv',[z for _,g in audited for z in g])
    assert all(r['new_pass'] for r,_ in audited)
if __name__=='__main__':main()
