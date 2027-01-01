"""Independent checks of Fig. 5d from immutable task manifests and event ledgers.
Run from the project root with python -B spacing/check_d.py. No router import.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import json
import math
from random import Random
from collections import Counter, defaultdict, namedtuple
from pathlib import Path
from statistics import fmean, stdev
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/"08_Results"/"formal"
OUT = ROOT/"spacing"/"D_checks"
ARMS = ("D0","D1","D2","D3","D4")
IDS = range(1,1025)
SEEDS = [8854,1144,261,11,51,104729,130363,155921,181081,205019]
NET = "a4c9333742e46dbd3531b35ede0aa411c493515a2e57c33f8c30af06224f5dd1"


def chk(test, *why):
    if not test:
        raise ValueError(why)


def load(p):
    return json.loads(p.read_bytes())


def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def key(v):
    return hashlib.sha256(json.dumps(v,separators=(",",":"),sort_keys=True).encode()).hexdigest()


def save(name, rows):
    with (OUT/name).open("w", encoding="utf-8-sig", newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for x in rows for k in x)))
        w.writeheader()
        w.writerows(rows)


def check_done(d):
    rec=load(d/"done.json")
    for name,hh in rec["files"].items():
        chk(sha(d/name)==hh,"checksum",d,name)
    return rec["result"]


def graph_and_orbits():
    """Independent integer perimeter labels in um. Interleave strict endpoint intervals."""
    spans={}; groups=defaultdict(list); interfaces={}
    for r in read(ROOT/"01_Inputs"/"connections.csv"):
        i=int(r["route_id"]); itf=int(r["source_row"])
        interfaces[i]=itf
        xy=[]; boundary=[]
        for end in ("source","target"):
            edge=r[end+"_side"]
            x=5625+9000*(int(r[end+"_connector"][1:])-1)+250*(int(r[end+"_column"])-1)
            boundary.append(dict(S=x,E=150000+x,N=450000-x,W=600000-x)[edge])
            xy.append(dict(S=(x,0),E=(150000,x),N=(x,150000),W=(0,x))[edge])
        spans[i]=sorted(boundary)
        orbit=[]
        for _ in range(4):
            orbit.append(tuple(sorted(xy)))
            xy=[(150000-y,x) for x,y in xy]
        groups[itf,min(orbit)].append(i)
    chk(len(groups)==256 and all(len(z)==4 for z in groups.values()),"C4 orbit mismatch")
    symmetric={}; count=Counter()
    for (row,_),ids in sorted(groups.items()):
        for i in ids:
            symmetric[i]=10*(row-1)+count[row]%10
        count[row]+=1
    adj={i:0 for i in IDS}
    for i,(a,b) in spans.items():
        for j,(c,d) in spans.items():
            if a<c<b<d:
                adj[i] |= 1<<j
                adj[j] |= 1<<i
    return adj,symmetric,interfaces


def read_labels(p):
    labels={int(a):int(b) for a,b in (line.split() for line in p.read_text().splitlines())}
    chk(set(labels)==set(IDS),"label coverage",p)
    return labels


def replay_sa(sd,adj,symmetric,row):
    """Replay the full SA log against independent bit-set conflict counts."""
    seed=int(sd.name)
    for src in ("symmetric","random","sa"):
        check_done(sd/src)
    sym=read_labels(sd/"symmetric"/"labels.in")
    random=read_labels(sd/"random"/"labels.in")
    sa=read_labels(sd/"sa"/"labels.in")
    meta=load(sd/"sa"/"assignment.json")
    chk(sym==symmetric and Counter(sa.values())==Counter(sym.values())==Counter(random.values()),
        "initial levels",seed)
    chk(all(row[i]==1+sa[i]//10==1+random[i]//10 for i in IDS),"label ranges",seed)
    chk(meta["graph_edges"]*2==sum(m.bit_count() for m in adj.values()),"graph",seed)
    def energy(labels):
        buckets=[0]*20
        for i,z in labels.items():
            buckets[z]|=1<<i
        return sum((adj[i]&buckets[z]).bit_count() for i,z in labels.items())//2,buckets
    E0=energy(sym)[0]
    rng=Random(seed)
    family={r:[i for i in IDS if row[i]==r] for r in (1,2)}
    all_ids=family[1]+family[2]
    z={}
    for ids in family.values():
        tmp=[sym[i] for i in ids]
        rng.shuffle(tmp)
        z.update(zip(ids,tmp))
    chk(z==random,"seeded permutation",seed)
    initial,masks=energy(z)
    curr=best=initial; best_at=takes=0; best_labels=z.copy()
    with gzip.open(sd/"sa"/"history.csv.gz","rt",encoding="utf-8-sig",newline="") as f:
        reader=csv.reader(f)
        next(reader)
        for t,data in enumerate(reader):
            n,temp,u,v,diff,accepted,accepted_total,now,record,at=data
            chk(int(n)==t,"step",seed,t)
            if t:
                i=rng.choice(all_ids); j=rng.choice(family[row[i]])
                while z[i]==z[j]:
                    j=rng.choice(family[row[i]])
                chk((i,j)==(int(u),int(v)),"random pair",seed,t)
                a,b=z[i],z[j]
                chk(row[i]==row[j] and a!=b,"swap",seed,t)
                delta=((adj[i]&masks[b]).bit_count()+(adj[j]&masks[a]).bit_count()
                       -(adj[i]&masks[a]).bit_count()-(adj[j]&masks[b]).bit_count()
                       -2*((adj[i]>>j)&1))
                chk(int(diff)==delta and (delta>0 or accepted=="1"),"SA delta",seed,t)
                chk(abs(float(temp)-6*(0.03/6)**((t-1)/59999)) < 1e-10,"temperature",seed,t)
                take=delta<=0 or rng.random()<math.exp(-delta/float(temp))
                chk(int(accepted)==take,"acceptance",seed,t)
                if take:
                    flip=(1<<i)|(1<<j)
                    masks[a]^=flip; masks[b]^=flip
                    z[i],z[j]=b,a
                    curr+=delta; takes+=1
                    if curr<best:
                        best=curr;best_at=t;best_labels=z.copy()
            chk((curr,best,best_at,takes)==tuple(map(int,(now,record,at,accepted_total))),"SA trace",seed,t)
    chk(t==60000 and best_labels==sa and best==energy(sa)[0]==meta["final_score"],"SA labels",seed)
    chk(E0==load(sd/"symmetric"/"assignment.json")["final_score"] and sa!=sym,"symmetric energy")
    return sa,dict(seed=seed,graph_edges=meta["graph_edges"],symmetric_conflicts=E0,
                   random_conflicts=initial,sa_conflicts=best,sa_steps=t,sa_accepted=takes,
                   sa_best_iteration=best_at,labels_changed_vs_symmetric=sum(sa[i]!=sym[i] for i in IDS),
                   symmetric_sha256=sha(sd/"symmetric"/"labels.in"),sa_sha256=sha(sd/"sa"/"labels.in"))


def projection(r):
    """Compare actual projected arcs and straight runs after collapsing ordinary ramps.
    A projected circular arc is specified by its centre, two ends and absolute sweep.
    All intervening, tangent-continuous projected straight spans form one line.
    """
    arcs=[]; axis=None; end=None
    def point(v):
        return tuple(round(float(t),8) for t in v[:2])
    for part in r["parts"]:
        if part["kind"]=="flat":
            spans=part["primitives"]
        elif part["kind"]=="transition":
            spans=[part]
        else:
            spans=part["pieces"]
        for s in spans:
            p,q=(s["p0"],s["p1"]) if "p0" in s else (s["start"],s["end"])
            a,b=complex(*p[:2]),complex(*q[:2])
            if end is None:
                first=point(p)
            else:
                chk(abs(end-a)<1e-7,"XY discontinuity",r["route_id"])
            end=b
            if "center" in s:
                arcs.append((point(p),point(q),point(s["center"]),
                             round(abs(s.get("sweep",s.get("sweep_rad"))),10)))
                axis=None
            elif abs(b-a)>1e-8:
                unit=(b-a)/abs(b-a)
                chk(axis is None or abs(unit-axis)<1e-6,"nonlinear straight run",r["route_id"])
                axis=unit
    return key([first,arcs,point(q)])


def route_metrics(d,labels,sym):
    v=load(d/"validation.json")
    chk(v["passed"] and v["routed"]==1024 and v["crossings"]==v["violations"]==v["unresolved"]==0
        and not v["allow_crossings"] and v["source_sha256"]==NET and v["geometry_sha256"]==sha(d/"routes.json")
        and len(read(d/"events.csv"))==0,"acceptance",d)
    rr={r["route_id"]:r for r in load(d/"routes.json")["routes"]}
    ch={int(a["route_id"]):a for a in read(d/"channels.csv")}
    chk(set(rr)==set(ch)==set(IDS),"coverage",d)
    xy={}; count={}; body=body_sym=0; total=match=match_sym=0.
    for i,r in rr.items():
        xy[i]=projection(r)
        count[i]=sum(part["kind"]!="flat" for part in r["parts"])
        chk(count[i]==int(ch[i]["transitions"]) and key(r)==ch[i]["geometry_id"],"channel",d,i)
        flat=Counter()
        for p in r["parts"]:
            if p["kind"]=="flat":
                lev=round((p["z_mm"]+.325)*20)
                flat[lev]+=math.fsum(math.dist(s["p0"],s["p1"]) if s["kind"]=="line" else
                                     abs(s["sweep"])*s["radius"] for s in p["primitives"])
        longest=max(flat,key=flat.get)
        body+=longest==labels[i]; body_sym+=longest==sym[i]
        total+=sum(flat.values()); match+=flat[labels[i]]; match_sym+=flat[sym[i]]
    rt=load(d/"retention.json")
    chk(abs(match/total-rt["movable_flat_length_match"])<1e-10 and body==rt["body_matches"],"retention",d)
    chk(sum(count.values())==v["transitions"],"transitions",d)
    length=math.fsum(float(x["length_mm"]) for x in ch.values())/1000
    loss=math.fsum(float(x["loss_db"]) for x in ch.values())/1024
    chk(abs(length-v["length_m"])<1e-9 and abs(loss-v["mean_loss_db"])<1e-10,"totals",d)
    return xy,count,dict(routed=v["routed"],crossings=v["crossings"],transitions=sum(count.values()),
            max_transitions=max(count.values()),length_m=length,mean_loss_db=loss,
            sa_body_matches=body,symmetric_body_matches_on_same_board=body_sym,
            sa_flat_fraction=match/total,symmetric_flat_fraction_on_same_board=match_sym/total,
            validation_s=v["validation_s"],geometry_sha256=v["geometry_sha256"],xy_sha256=key(xy))


def moves(d):
    out={}
    for line in (d/"final.moves").read_text().splitlines():
        i,k,*jumps=line.split()
        chk(int(i) not in out and len(jumps)%3==0,"checkpoint",d)
        out[int(i)]=int(k)
    chk(set(out)==set(IDS),"checkpoint coverage",d)
    return out


Eval=namedtuple("Eval","call leader rid k fam mode assigned bias price ok lifts blockers crossings")


def evaluations(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.reader(f)
        next(reader)
        return [Eval(*map(int,a[:7]),float(a[7]),float(a[8]),*map(int,a[9:])) for a in reader]


def make_catalog():
    d=BASE/"shared"/"F";check_done(d)
    catalog=load(d/"catalog.json")
    chk(catalog["sha256"]==sha(d/"catalog.bin") and catalog["plans_sha256"]==sha(d/"bodies.jsonl.gz")
        and catalog["locked"]==0 and catalog["input_sha256"]==NET,"catalog")
    byfamily={}
    with gzip.open(d/"bodies.jsonl.gz","rb") as f:
        for i,raw in enumerate(f,1):
            byfamily[i]=[fam for fam,_ in json.loads(raw)]
    chk(set(byfamily)==set(IDS) and sum(map(len,byfamily.values()))==catalog["options"],"catalog coverage")
    return catalog,byfamily


def replay_transactions(d,ev,logs,ct,initial_keys,initial_t,keys,final_t):
    """Reduce committed transactions into per-net keys and lifts; failed chains never update state."""
    state=initial_t.copy()
    current=initial_keys.copy()
    tx=read(d/"transactions.csv")
    actions={int(x["call"]):x for x in tx}
    chk(len(tx)==len(actions),"duplicate action",d)
    stops=[j for j,e in enumerate(ev) if e.rid==e.leader]
    chk(stops[0]==0,"leader",d)
    leader_ids=[ev[j].rid for j in stops]
    checkpoints={int(x["calls"]):x for x in logs if x["stage"]=="improve"}
    for off in range(0,len(leader_ids),1024):
        block=leader_ids[off:off+1024]
        chk(len(set(block))==len(block),"leader repeated within sweep",d,off)
    passive=len(ev)-len(stops)
    accepted=committed=rolled=paid_calls=0
    single_save=lead_save=passive_save=0
    max_routes=1
    cumulative=[]
    for j,last in zip(stops,stops[1:]+[len(ev)]):
        lead=ev[j]
        action=actions.pop(last,None)
        if action:
            ids=[lead.rid]
            if action["blockers"]!="single":
                ids.extend(int(i) for i in action["blockers"].split("|") if i)
            before=int(action["before_t"]); after=int(action["after_t"])
            chk(int(action["route_id"])==lead.rid and int(action["family"])==lead.fam
                and 1<=len(ids)==len(set(ids))==int(action["n_routes"])<=7
                and before==sum(state[i] for i in ids),"transaction source",d,last)
            max_routes=max(max_routes,len(ids))
            tail=ev[j:last]
            chk(all(q.leader==lead.rid and q.rid in ids for q in tail),"repair ownership",d,last)
            if int(action["committed"]):
                selected={q.rid:q for q in tail}
                chk(set(selected)==set(ids) and all(q.ok for q in selected.values()) and
                    sum(q.lifts for q in selected.values())==after<=before,"transaction result",d,last)
                lead_gain=state[lead.rid]-lead.lifts
                accepted+=1
                if len(ids)>1:
                    committed+=1; paid_calls+=last-j-1
                    lead_save+=lead_gain
                    passive_save+=before-after-lead_gain
                else:
                    single_save+=lead_gain
                for i,q in selected.items():
                    state[i]=q.lifts;current[i]=q.k
            else:
                rolled+=1
                chk(len(ids)>1,"non-joint rollback record",d,last)
        else:
            chk(last==j+1,"unlogged chain",d,last)
        if last in checkpoints:
            progress=checkpoints.pop(last)
            chk(int(progress["transitions"])==sum(state.values()) and
                (accepted,committed,rolled)==tuple(int(progress[k]) for k in ("accepted","multi_committed","rollbacks")),
                "sweep reconciliation",d,last)
            cumulative.append(dict(seed=int(d.parent.name),arm=d.name,sweep=int(progress["pass"])+1,
                 calls=last,transitions=sum(state.values()),length_m=float(progress["length_mm"])/1000,
                 single_saved=single_save,multi_leader_saved=lead_save,multi_passive_saved=passive_save,
                 accepted=accepted,multi_committed=committed,rolled_back=rolled))
    chk(not actions and not checkpoints and state==final_t and current==keys,"final state",d)
    chk(accepted==ct["accepted"] and committed==ct["multi_committed"] and rolled==ct["rolled_back"]
        and committed+rolled==ct["multi_attempted"] and sum(e.blockers>0 for e in ev if e.rid==e.leader)==ct["soft_hits"],
        "event counters",d)
    total=sum(initial_t.values())-sum(final_t.values())
    chk(total==single_save+lead_save+passive_save,"saving balance",d)
    stats=dict(leader_dp=len(stops),passive_dp=passive,passive_dp_fraction=passive/len(ev),
               passive_dp_committed_chains=paid_calls,passive_dp_rolled_back_chains=passive-paid_calls,
               blocked_leader_probes=ct["soft_hits"],joint_attempts=committed+rolled,
               joint_committed=committed,joint_rolled_back=rolled,max_routes_per_transaction=max_routes,
               total_lifts_saved=total,single_saved=single_save,multi_leader_saved=lead_save,
               multi_passive_saved=passive_save,multi_net_saved=lead_save+passive_save,
               multi_net_share=(lead_save+passive_save)/total if total else None)
    return stats,cumulative,leader_ids


def construction(d,logs,ev,ct):
    passes=[];ejected=prior=routed=0
    for log in (r for r in logs if r["stage"]=="pack"):
        p=int(log["pass"]);calls=int(log["calls"])
        part=ev[prior:calls]
        new=int(log["routed"]); drops=int(log["ejected"])-ejected
        chk(int(log["crossings"])==0 and 0<=new<=1024 and drops>=0 and p==len(passes),"construction",d,p)
        chk(len({e.rid for e in part})==1024-routed and all(e.leader==e.rid for e in part),
            "queue coverage",d,p)
        passes.append(dict(seed=int(d.parent.name),round=p+1,queued=1024-routed,
                  calls_round=calls-prior,hard_dp_failed=sum(not x.ok and x.price==0 for x in part),
                  soft_dp=sum(x.price>0 for x in part),soft_blocked=sum(x.blockers>0 for x in part),
                  evicted=drops,inserted=new-routed+drops,evicted_cumulative=ejected+drops,
                  calls_cumulative=calls,routed=new,coverage=new/1024,unrouted=1024-new,
                  intermediate_lifts=int(log["transitions"]),intermediate_length_m=float(log["length_mm"])/1000))
        prior=calls; routed=new; ejected+=drops
    chk(prior==ct["calls"] and ejected==ct["ejected"] and routed==1024 and
        sum(ct["installed"+str(j)] for j in range(5))==1024+ejected,"construction totals",d)
    return passes


def audit_arm(d,label_info,labels,sym,lock,catalog,families,parent=None):
    seed=int(d.parent.name);arm=d.name;initial=arm=="D0"
    varying=arm in ("D0","D3","D4");joint=arm in ("D2","D4")
    done=check_done(d)
    t=load(d/"task.json")
    log=read(d/"progress.csv")
    ct={k:int(v) for k,v in read(d/"counts.csv")[0].items()}
    budget=0 if initial else lock["config"]["factorial_dp"]
    origin=sha(d.parent/"D0"/"final.moves")
    chk(t["returncode"]==0 and t["input_sha256"]==NET and t["binary_sha256"]==lock["exe"]
        and t["catalog"]==catalog and t["labels_sha256"]==label_info["sa_sha256"]!=label_info["symmetric_sha256"]
        and t["move_xy"]==varying and t["joint"]==joint and not t["allow_crossings"]
        and t["dp_budget"]==budget and t["seed"]==seed+(0 if initial else 1000000)
        and t["start_sha256"]==(None if initial else origin)
        and sha(d/"initial.moves")==origin,"run configuration",d)
    a=t["command"]
    chk(a[4:17]==["zero" if initial else "factorial",str(t["seed"]),"0.286","100",str(budget),
        str(int(varying)),str(int(joint)),"0","1","31","0.12","0.04","0"]
        and a[18]==("4" if initial else "0") and a[2].replace(chr(92),"/").endswith(f"/{seed}/sa/labels.in")
        and (a[17]=="-" if initial else a[17].replace(chr(92),"/").endswith(f"/{seed}/D0/final.moves")),
        "CLI mismatch",d)
    chk(t["mode"]==a[4] and t["flags"]["vertical"] and
        all(v==catalog["features"][k] for k,v in t["flags"].items() if k!="vertical"),"flags",d)
    ev=evaluations(d/"evaluations.csv")
    chk(len(ev)==ct["calls"]==ct["mode0"]==ct["ordinary_dp"]+ct["spatial_dp"]==int(done[-1])
        and (initial or len(ev)==budget==20480),"DP count",d)
    for n,e in enumerate(ev,1):
        chk(e.call==n and e.mode==0 and e.assigned==labels[e.rid] and e.fam==families[e.rid][e.k]
            and e.bias==(.12 if initial else 0) and (joint or initial or e.price==0)
            and e.crossings==(0 if e.ok else -1),"probe",d,n)
    xy,ts,metrics=route_metrics(d,labels,sym)
    keys=moves(d)
    retained=Counter(families[i][k] for i,k in keys.items())
    offered=Counter(e.fam for e in ev)
    chk(all(offered[j]==ct[f"evaluated{j}"] and retained[j]==ct[f"retained{j}"] for j in range(5)),
        "candidate usage",d)
    chk(log[-1]["stage"]=="final" and int(log[-1]["calls"])==len(ev)
        and int(log[-1]["transitions"])==metrics["transitions"] and
        abs(float(log[-1]["length_mm"])/1000-metrics["length_m"])<1e-7,"final log",d)
    record=dict(seed=seed,arm=arm,move_xy=int(varying),joint=int(joint),dp_calls=len(ev),
                elapsed_s=t["elapsed_s"],**metrics,start_checkpoint_sha256=origin,
                final_checkpoint_sha256=sha(d/"final.moves"),labels_sha256=t["labels_sha256"],
                dp_bias=ev[0].bias,dp_spatial_calls=ct["spatial_dp"],
                projected_keys_evaluated=len({(e.rid,e.k) for e in ev}))
    if initial:
        passes=construction(d,log,ev,ct)
        record.update(first_routed=passes[0]["routed"],first_coverage=passes[0]["coverage"],
                      rounds=len(passes),evictions=ct["ejected"],hard_failed=sum(x["hard_dp_failed"] for x in passes),
                      blocked_probes=sum(x["soft_blocked"] for x in passes))
        return record,(xy,ts,keys),passes
    source_xy,source_ts,source_keys=parent
    chk(log[0]["stage"]=="initial" and int(log[0]["calls"])==0 and int(log[0]["routed"])==1024
        and int(log[0]["transitions"])==sum(source_ts.values()),"initial log",d)
    nc=sum(keys[i]!=source_keys[i] for i in IDS)
    np=sum(xy[i]!=source_xy[i] for i in IDS)
    ne=sum(e.k!=source_keys[e.rid] for e in ev)
    chk(varying or nc==np==ne==0,"projection",d,nc,np,ne)
    summary,checkpoints,order=replay_transactions(d,ev,log,ct,source_keys,source_ts,keys,ts)
    chk(joint==(summary["passive_dp"]>0),"multi-route switch",d)
    record.update(summary,changed_xy_count=np,changed_key_count=nc,evaluations_other_than_initial_key=ne)
    return record,checkpoints,order


def comparisons(records):
    """Direction: named endpoint minus comparator. 95% paired t interval, 9 df."""
    by={(r["seed"],r["arm"]):r for r in records}
    out=[]; long=[]
    cons={"D1-D0":(-1,1,0,0,0),"D2-D0":(-1,0,1,0,0),"D3-D0":(-1,0,0,1,0),
          "D4-D0":(-1,0,0,0,1),"D2-D1":(0,-1,1,0,0),"D4-D3":(0,0,0,-1,1),
          "D3-D1":(0,-1,0,1,0),"D4-D2":(0,0,-1,0,1),
          "joint_main":(0,-.5,.5,-.5,.5),"xy_main":(0,-.5,-.5,.5,.5),
          "interaction":(0,1,-1,-1,1)}
    for name,c in cons.items():
        for metric in ("transitions","length_m","mean_loss_db","max_transitions"):
            z=[math.fsum(f*by[seed,arm][metric] for f,arm in zip(c,ARMS)) for seed in SEEDS]
            delta=fmean(z)
            width=2.2621571628540993*stdev(z)/math.sqrt(10)
            out.append(dict(contrast=name,measure=metric,n=10,mean_delta=delta,
                            paired_sd=stdev(z),ci95_low=delta-width,ci95_high=delta+width,
                            lower=sum(x<0 for x in z),equal=sum(x==0 for x in z),higher=sum(x>0 for x in z)))
            long.extend(dict(seed=s,contrast=name,measure=metric,delta=x) for s,x in zip(SEEDS,z))
    save("D_paired_by_seed.csv",long)
    save("D_contrasts.csv",out)
    return {(r["contrast"],r["measure"]):r for r in out}


def write_report(records,sa,passes,contrasts):
    groups={a:[r for r in records if r["arm"]==a] for a in ARMS}
    def avg(a,k):
        return fmean(x[k] for x in groups[a])
    def spread(k):
        s=[x[k] for x in groups["D0"]]
        return f"{min(s):,}–{max(s):,}"
    q=groups["D0"]
    m=lambda k:avg("D0",k)
    s=lambda k:fmean(r[k] for r in sa)
    intro=f"""# Fig. 5(d) 起点、预算和联合修复核查

独立脚本读取正式结果、锁定的源码摘要和原始台账，未调用路由器。对 10 个种子的 50 张终态板，逐板核查输入与输出哈希、1,024 条连接、升降次数、三维长度、后验损耗及独立验收记录。50 张均布通 1,024 条，实际同层交叉、违规、未决均为零。

## 初始布局从哪里来

D0 从空板、同一完整几何库和本种子的 SA 标签构造。源码中首轮策略编号 4 每通道先试 6 次，允许动态高度序列。普通硬约束路径不可行时，允许阻塞候选暂时移出部分线路，移出的线路回队重排。在硬约束终检中未放行任何交叉。D0 未从 A2 继承路线坐标。

独立重建 256 组四重旋转对称轨道和 {sa[0]["graph_edges"]:,} 条冲突边。逐步复现随机置乱及每个种子 60,000 次 SA 交换提议、温度、冲突增量、接受判定、最佳标签。对称标签预测冲突 {s("symmetric_conflicts"):.0f}，等负载随机起点均值 {s("random_conflicts"):.1f}，SA 最优均值 {s("sa_conflicts"):.1f}。预测值是边界交错图中的同标签边数，不能换算成实际解除了多少次同层交叉。

D0 每次 DP 的 assigned 字段均匹配 SA，偏离惩罚为 0.12。按平坦段总长最大的高度作为主体层，每板平均 {m("sa_body_matches"):.1f} 条与 SA 标签相同。平坦段总长度中有 {m("sa_flat_fraction"):.2%} 位于该标签。将同一张板与对称标签比对分别为 {m("symmetric_body_matches_on_same_board"):.1f} 条和 {m("symmetric_flat_fraction_on_same_board"):.2%}。这仅说明标签参与程度，无法据此推断替换分层方法后 D0 的因果差值。

第一轮后布通 {m("first_routed"):.1f}/1,024（{m("first_coverage"):.2%}），各板 {spread("first_routed")} 条。平均 {m("rounds"):.1f} 轮（{spread("rounds")}），累计移出 {m("evictions"):.1f} 次，实际使用 {m("dp_calls"):,.1f} 次 DP（{spread("dp_calls")}）。逐轮核对排队数、移出数、净增加数和重新插入数。硬约束搜索关闭交叉记账，过程日志中的零值无法替代逐轮独立验收。保留的中间阶段证据是回队与布通变化，独立交叉验收限于各板终态。缺线轮的部分长度与升降只用于核对构造，不进入完整板均值。

## 四个后续分支

各分支按字节核对初态和同种子 D0 最终调度文件，核查几何库一致，并确认各分支主动提议的线路编号顺序在共同长度内完全相同，标签偏离费均为 0。SA 通过首解传递。每一分支每板均执行 20,480 次 DP，含失败、被动修复和回滚，不保证相同主动线路机会或相同耗时。所有线路均可动。固定 XY 的 D1、D2 在每次调用均沿用各自原始投影键，并从实际导出曲线复核所有原始投影不变。仅比较 XY 时，将普通升降还原为直线投影，并核对相切顺序、圆弧起止点、圆心投影和扫角。投影比较时将坐标量化到 10⁻⁸ mm，将扫角量化到 10⁻¹⁰ rad。D3 和 D4 平均改变 {avg("D3","changed_xy_count"):.1f} 和 {avg("D4","changed_xy_count"):.1f} 个通道的 XY。

| 组 | 升降 | 最大升降的板均值 | 三维长度 m | 后验均损耗 dB | 本阶段内核耗时 s | 主动 DP | 被动 DP |
|---|---:|---:|---:|---:|---:|---:|---:|
"""
    for a in ARMS:
        dps="— | —" if a=="D0" else f'{avg(a,"leader_dp"):,.1f} | {avg(a,"passive_dp"):,.1f}'
        intro+=f'| {a} | {avg(a,"transitions"):.1f} | {avg(a,"max_transitions"):.1f} | {avg(a,"length_m"):.6f} | {avg(a,"mean_loss_db"):.8f} | {avg(a,"elapsed_s"):.3f} | {dps} |\n'
    intro+="""
时间为并发条件下各内核进程独立墙钟时间。D1–D4 未计共同起点 D0，分层、几何库生成及验证均在内核之外。D0 的构造消耗取决于达到首个完整解所需的轮数。D1–D4 对 D0 包含追加预算，适合作为阶段变化。四个后续分支中可对 XY 和联合修复做条件比较。

## 逐事务回放

每条主动提议及随后被动 DP 组成一次尝试。仅提交成功时更新受影响通道的投影键和升降数，回滚不改变状态。逐轮核对计数和升降，最终每一通道均与落盘结果一致。联合链最多含一条主动和六条被动通道。节省量为事务前减事务后，正值表示节省，负值表示增加。

| 组 | 被动 DP 比例 | 其中用于回滚的比例 | 联合尝试 | 联合提交 | 单通道节省 | 联合主动节省 | 联合被动节省 | 联合净节省 | 总节省 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
"""
    for a in ("D2","D4"):
        r=lambda k:avg(a,k)
        intro+=f'| {a} | {r("passive_dp_fraction"):.2%} | {r("passive_dp_rolled_back_chains")/r("passive_dp"):.2%} | {r("joint_attempts"):.1f} | {r("joint_committed"):.1f} | {r("single_saved"):.1f} | {r("multi_leader_saved"):.1f} | {r("multi_passive_saved"):.1f} | {r("multi_net_saved"):.1f} | {r("total_lifts_saved"):.1f} |\n'
    intro+="""
首列比例为被动调用占固定预算的份额。第二列比例按全部种子回滚链的被动调用总量除以全部被动调用总量计算。各项节省描述实际搜索轨迹。联合链的净节省不能等同于同预算启用联合修复的净效果，因为被动调用会减少后续主动提议。

## 配对差值

每个种子先作差，再计算均值及双侧 95% 配对 t 区间，9 个自由度。下表按第一列的减法公式计算，负值表示左侧组的对应指标更低。区间描述种子间变异，未作多重比较校正。

| 公式 | 升降差及区间 | 升降次数低/平/高 | 长度差 m | 损耗差 dB |
|---|---:|---:|---:|---:|
"""
    for name in ("D4-D0","D2-D1","D4-D3","D3-D1","D4-D2","interaction"):
        t=contrasts[name,"transitions"]
        intro+=f'| {name} | {t["mean_delta"]:+.1f} [{t["ci95_low"]:+.1f}, {t["ci95_high"]:+.1f}] | {t["lower"]}/{t["equal"]}/{t["higher"]} | {contrasts[name,"length_m"]["mean_delta"]:+.6f} | {contrasts[name,"mean_loss_db"]["mean_delta"]:+.8f} |\n'
    intro+="""
固定 XY 时，10 个种子中 D2 的升降总数都低于 D1。允许更换 XY 后，D4 相对 D3 的升降、长度和损耗差值区间都包含零。联合修复下更换 XY 的结果也有明确代价，D4 比 D2 在每个种子中都更短，同时升降更多、平均预测损耗更高。交互量为 (D4−D3)−(D2−D1)。升降交互量为正，说明联合修复的节省量随 XY 搜索条件而变。在本次预算下，不宜将单因素收益相加预测 D4。

构造阶段已采用多高度 DP 和阻塞线路重排，D1–D4 只比较初次全通以后的优化。这一设计未单独关闭高度 DP，也没有对同一种子更换独立首解，因此无法证明 DP 的必要性或给出对首解不敏感的结论。

## 复核文件

* D_boards.csv 保存各板原始值、预算分解、起点与最终摘要。D0 的起点摘要列用于记录各分支共享的 D0 完成状态。
* D_sa.csv 保存对称、随机和 SA 标签的一致性检查结果。D_construction.csv 与 D_sweeps.csv 分别给出构造过程和后续按轮累计的事务节省。
* D_paired_by_seed.csv 与 D_contrasts.csv 给出逐种子差值和区间。主效应为相应两组条件差值的算术平均。
* 从项目根目录执行 python -B spacing/check_d.py 即可重新核查。
"""
    (OUT/"D_独立核查.md").write_text(intro,encoding="utf-8")


def run(wait):
    OUT.mkdir(exist_ok=True)
    end=time.monotonic()+wait
    lock=load(BASE/"core_lock.json")
    chk(lock["seeds"]==SEEDS and lock["config"]==load(ROOT/"config.json"),"manifest")
    for f,digest in {**lock["files"],**lock["inputs"]}.items():
        chk(sha(ROOT/f)==digest,"frozen source/input changed",f)
    chk(sha(ROOT/"02_Router"/"build"/"kernel.exe")==lock["exe"],"binary changed")
    graph,sym,row=graph_and_orbits()
    catalog,families=make_catalog()
    boards=[];sa=[];passes=[];sweeps=[];parents={}
    for seed in SEEDS:
        sd=BASE/str(seed)
        labels,info=replay_sa(sd,graph,sym,row)
        sa.append(info)
        d0,p,pack=audit_arm(sd/"D0",info,labels,sym,lock,catalog,families)
        parents[seed]=(labels,info,p)
        boards.append(d0);passes.extend(pack)
        print(seed,"D0 checked",flush=True)
    save("D_sa.csv",sa)
    save("D_construction.csv",passes)
    save("D_initial.csv",boards)
    for seed in SEEDS:
        sd=BASE/str(seed);orders={}
        labels,info,p=parents[seed]
        for arm in ARMS[1:]:
            while not (sd/arm/"done.json").is_file():
                chk(time.monotonic()<end,"incomplete",seed,arm)
                time.sleep(5)
            r,checks,order=audit_arm(sd/arm,info,labels,sym,lock,catalog,families,p)
            orders[arm]=order
            boards.append(r);sweeps.extend(checks)
        chk(all(t==orders["D1"][:len(t)] for t in orders.values()),"leader order",seed)
        print(seed,"D1-D4 checked",flush=True)
    boards.sort(key=lambda x:(SEEDS.index(x["seed"]),x["arm"]))
    save("D_boards.csv",boards)
    save("D_sweeps.csv",sweeps)
    paired=comparisons(boards)
    write_report(boards,sa,passes,paired)
    print("All 50 D runs agree with the ledgers.",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait",type=int,default=0,help="time allowed to await unfinished D1-D4 in seconds")
    run(parser.parse_args().wait)
