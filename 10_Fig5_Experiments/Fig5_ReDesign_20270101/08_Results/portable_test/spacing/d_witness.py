"""Find one physical height-separation witness per predicted same-label graph edge.
Use only exported D0, D4 curves and the independent graph builder from check_d.
"""
from __future__ import annotations
import math
from check_d import (BASE, OUT, SEEDS, check_done, chk, graph_and_orbits, load,
                     read_labels, save, sha)


class Curve:
    """A 3D line or circular arc. Parameter in [0,1], no height interpolation on arcs."""
    def __init__(self,tag,p,q,c=None,phi=0,planar=False):
        self.tag=tag
        self.phi=abs(phi)
        self.a=complex(*p[:2])
        self.z=p[2]
        d=complex(*q[:2])-self.a
        dz=q[2]-p[2]
        if c is None:
            self.d=d;self.dz=dz
        else:
            self.u=self.a-complex(*c[:2]);self.uz=p[2]-c[2]
            f=1-math.cos(self.phi)
            self.w=(d+self.u*f)/math.sin(self.phi) if not planar else self.u*(1j if phi>0 else -1j)
            self.wz=(dz+self.uz*f)/math.sin(self.phi) if not planar else 0.
        xy,zz,_=self.at(1.)
        chk(abs(xy-complex(*q[:2]))<1e-7 and abs(zz-q[2])<1e-7, "arc reconstruction",tag)
        self.resample(32)

    def resample(self,resolution):
        n=max(1,math.ceil(self.phi*resolution/math.pi))
        self.samples=[self.at(k/n)[0] for k in range(n+1)]
        xx=[t.real for t in self.samples]; yy=[t.imag for t in self.samples]
        self.box=(min(xx),min(yy),max(xx),max(yy))

    def at(self,t):
        if not self.phi:
            return self.a+self.d*t,self.z+self.dz*t,self.d
        co,si=math.cos(self.phi*t),math.sin(self.phi*t)
        return (self.a+self.u*(co-1)+self.w*si, self.z+self.uz*(co-1)+self.wz*si,
                self.phi*(self.w*co-self.u*si))


def curves(r):
    for j,part in enumerate(r["parts"]):
        kind=part["kind"]
        if kind=="flat":
            h=part["z_mm"]
            for k,s in enumerate(part["primitives"]):
                yield Curve((j,k,s["kind"]),(*s["p0"],h),(*s["p1"],h),
                     (*s["center"],h) if "center" in s else None, s.get("sweep",0),True)
        elif kind=="transition":
            a=(*part["start"],part["z0"]); b=(*part["end"],part["z1"])
            m=tuple(.5*(x+y) for x,y in zip(a,b))
            rad=math.copysign(part["radius_mm"],b[2]-a[2])
            phi=math.acos(1-abs((b[2]-a[2])/(2*rad)))
            yield Curve((j,0,kind),a,m,(*a[:2],a[2]+rad),phi)
            yield Curve((j,1,kind),m,b,(*b[:2],b[2]-rad),phi)
        else:
            for k,s in enumerate(part["pieces"]):
                yield Curve((j,k,s["kind"]),s["start"],s["end"],s.get("center"),s.get("sweep_rad",0))


def det(x,y):
    return x.real*y.imag-x.imag*y.real


def intersect(a,b):
    # Sampled chords only provide initial guesses. Accept after solving on the original curves.
    ax,ay,bx,by=a.box; cx,cy,dx,dy=b.box
    if bx<cx-1e-9 or dx<ax-1e-9 or by<cy-1e-9 or dy<ay-1e-9:
        return
    for i,p in enumerate(a.samples[:-1]):
        u=a.samples[i+1]-p
        for j,q in enumerate(b.samples[:-1]):
            v=b.samples[j+1]-q
            den=det(u,v)
            if abs(den)<1e-14:
                continue
            sa=det(q-p,v)/den; sb=det(q-p,u)/den
            if not(-1e-8<=sa<=1+1e-8 and -1e-8<=sb<=1+1e-8):
                continue
            t=(i+sa)/(len(a.samples)-1); r=(j+sb)/(len(b.samples)-1)
            for _ in range(20):
                pa,za,da=a.at(t);pb,zb,db=b.at(r)
                if abs(pb-pa)<1e-10:
                    break
                den=det(da,db)
                if abs(den)<1e-14:
                    break
                t+=det(pb-pa,db)/den
                r+=det(pb-pa,da)/den
            if not(-1e-8<=t<=1+1e-8 and -1e-8<=r<=1+1e-8):
                continue
            t=max(0.,min(1.,t)); r=max(0.,min(1.,r))
            pa,za,da=a.at(t); pb,zb,db=b.at(r)
            if abs(pa-pb)>1e-8:
                continue
            xy=(pa+pb)/2
            chk(abs(za-zb)>=.05-1e-8,"insufficient separation",a.tag,b.tag,za,zb)
            return dict(part_a=a.tag[0],primitive_a=a.tag[1],kind_a=a.tag[2],parameter_a=t,
                        part_b=b.tag[0],primitive_b=b.tag[1],kind_b=b.tag[2],parameter_b=r,
                        x_mm=xy.real,y_mm=xy.imag,z_a_um=za*1000,z_b_um=zb*1000,
                        abs_dz_um=abs(za-zb)*1000,xy_residual_mm=abs(pa-pb),
                        flat_pair=int(a.tag[-1] in ("line","arc") and b.tag[-1] in ("line","arc")))


def witness(a,b):
    for resolution in (32,256,1024):
        if resolution>32:
            for component in a+b:
                component.resample(resolution)
        for x in a:
            for y in b:
                hit=intersect(x,y)
                if hit:
                    return hit
    return {}


def board(seed,arm,graph):
    d=BASE/str(seed)/arm
    check_done(d)
    val=load(d/"validation.json")
    labels=read_labels(d.parent/"sa"/"labels.in")
    chk(val["passed"] and val["crossings"]==0 and val["geometry_sha256"]==sha(d/"routes.json")
        and load(d/"task.json")["labels_sha256"]==sha(d.parent/"sa"/"labels.in"),"acceptance",d)
    interest=[(i,j) for i,adj in graph.items() for j in range(i+1,1025)
              if labels[i]==labels[j] and ((adj>>j)&1)]
    chk(len(interest)==load(d.parent/"sa"/"assignment.json")["final_score"],"edge count",seed)
    relevant={i for pair in interest for i in pair}
    curves_by_id={r["route_id"]:list(curves(r)) for r in load(d/"routes.json")["routes"]
                  if r["route_id"] in relevant}
    for i,j in interest:
        hit=witness(curves_by_id[i],curves_by_id[j])
        yield dict(seed=seed,arm=arm,route_a=i,route_b=j,assigned_um=labels[i]*50-325,
                   found=int(bool(hit)),**hit)


def run():
    OUT.mkdir(exist_ok=True)
    graph,_,_=graph_and_orbits()
    detail=[]; summary=[]
    for arm in ("D0","D4"):
        for seed in SEEDS:
            rr=list(board(seed,arm,graph));detail.extend(rr)
            good=[x for x in rr if x["found"]]
            summary.append(dict(seed=seed,arm=arm,sa_edges=len(rr),witnessed_pairs=len(good),
              unresolved_here=len(rr)-len(good),both_flat=sum(x["flat_pair"] for x in good),
              max_xy_residual_mm=max(x["xy_residual_mm"] for x in good),
              min_abs_dz_um=min(x["abs_dz_um"] for x in good),
              max_abs_dz_um=max(x["abs_dz_um"] for x in good)))
    save("D_vertical_witnesses.csv",detail)
    save("D_vertical_checks.csv",summary)
    n=sum(x["witnessed_pairs"] for x in summary)
    total=sum(x["sa_edges"] for x in summary)
    note=f"""# 同标签交错对如何在三维分离

选择 D0 与 D4 的全部 10 个正式种子，分别检验同一 SA 层标签下边界端点严格交错的所有无序通道对。每对仅寻找一个 XY 投影交点。先用弦交点产生初值，再在原始直线或三维圆弧方程上迭代求解，核对两参数位于有限段内，且 XY 残差至多 10⁻⁸ mm。普通垂向过渡按双圆弧分别反算高度。求解器只找见证，不依赖初值穷尽交点。

D0 和 D4 各覆盖 {total//2:,} 个同标签交错对次，共取得 {n:,} 个三维分离见证。最大 XY 残差为 {max(x["max_xy_residual_mm"] for x in summary):.3g} mm，见证中最小的高度差为 {min(x["min_abs_dz_um"] for x in summary):.9f} μm。这说明即使两个通道具有相同的 SA 标签，在投影交点处仍可沿路径分配不同高度。结果仅为端点交错子集的一对一几何见证，不统计全部投影交点，也不能用作关闭 DP 后的实际交叉数。完整间距、违规和实际同层交叉数以正式独立验证器为准。

D_vertical_witnesses.csv 使用原通道号，part 和 primitive 均从 0 起算。普通垂向过渡的 primitive 0、1 对应前后半圆弧。parameter 为各段从 0 到 1 的局部参数，圆弧按圆心角归一化。D_vertical_checks.csv 按板汇总。复核命令为 python -B spacing/d_witness.py。
"""
    (OUT/"D_高度分离见证.md").write_text(note,encoding="utf-8")
    print(f"Projected XY witnesses: {n}/{total}")


if __name__=="__main__":
    run()

