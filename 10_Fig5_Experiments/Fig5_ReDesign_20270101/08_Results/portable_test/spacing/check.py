"""Supplementary certificates for geometry minima on verified 1,024-route boards.

The strict D56/continuous validator supplies a lower bound. This module independently
finds attaining witnesses on the exported routes, including per-relation witnesses.
The module never imports the router, and never treats a constraint as an observation.
Only Python's standard library is needed.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import os
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
NET_SHA = "a4c9333742e46dbd3531b35ede0aa411c493515a2e57c33f8c30af06224f5dd1"
TYPES = ("opposite", "adjacent", "same")
GROUPS = ("all", *TYPES)


def check(test, message):
    if not test:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def netlist():
    p = ROOT / "01_Inputs" / "connections.csv"
    check(digest(p.read_bytes()) == NET_SHA, "netlist digest")
    rows = {int(r["route_id"]): r["relation"] for r in csv_rows(p)}
    check(Counter(rows.values()) == {"opposite":256, "adjacent":400, "same":368},
          "unexpected relation count")
    return rows


def classes(a, b):
    return ("all", a, b) if a != b else ("all", a)


def minus(a, b):
    return a[0]-b[0], a[1]-b[1]


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


class Line(NamedTuple):
    route: int
    relation: str
    part: int
    primitive: int
    p: tuple
    q: tuple

    def descriptor(self):
        return [self.route, self.part, self.primitive]


def line_meet(a, b):
    # Test cheaply in binary floating point, then solve using the decimal
    # coordinates as rationals. Both parameters must be strictly internal.
    u, v = minus(a.q, a.p), minus(b.q, b.p)
    det = cross(u, v)
    if not det:
        return None
    w = minus(b.p, a.p)
    if not (1e-7 < cross(w, v)/det < 1-1e-7 and
            1e-7 < cross(w, u)/det < 1-1e-7):
        return None
    p, q, r, s = [tuple(Fraction(str(x)) for x in z) for z in (a.p, a.q, b.p, b.q)]
    u, v, w = minus(q, p), minus(s, r), minus(r, p)
    det = cross(u, v)
    if not det:
        return None
    a1, b1 = cross(w, v)/det, cross(w, u)/det
    if not (0 < a1 < 1 and 0 < b1 < 1):
        return None
    xy = [x+a1*y for x,y in zip(p, u)]
    check(xy == [x+b1*y for x,y in zip(r, v)], "rational intersection mismatch")
    return dict(lines=[a.descriptor(), b.descriptor()],
                parameters_exact=[str(a1), str(b1)], xy_mm=[float(z) for z in xy])


def adjacent_witnesses(lines, groups):
    todo, out = set(groups), {}
    for h in sorted(lines):
        top = lines.get(h+50)
        if not top:
            continue
        for a in lines[h]:
            for b in top:
                if a.route == b.route:
                    continue
                keys = classes(a.relation, b.relation)
                if todo.isdisjoint(keys):
                    continue
                hit = line_meet(a, b)
                if hit:
                    hit["z_um"] = [h, h+50]
                    for key in todo.intersection(keys):
                        out[key] = hit
                        todo.remove(key)
                    if not todo:
                        return out
    return out


def route_info(r, lines):
    """Recover each nominal radius and check it from the exported geometry."""
    i, k = r["route_id"], r["relation"]
    best = None
    for j, p in enumerate(r["parts"]):
        kind = p["kind"]
        if kind == "transition":
            # A symmetric vertical S consists of two equal arcs. Projected
            # run l and rise d give l^2 = 4 R d - d^2.
            run, rise = math.dist(p["start"], p["end"]), abs(p["z1"]-p["z0"])
            calc = (run*run+rise*rise)/(4*rise)
            rad = p["radius_mm"]
            check(abs(calc-rad) < 1e-7, ("vertical S radius", i, j))
            if best is None or rad < best["radius_mm"]:
                best = dict(route=i, part=j, primitive=0, kind=kind, radius_mm=rad,
                            derived_radius_mm=calc)
            continue
        if kind == "flat":
            seq = p["primitives"]
            h = round(p["z_mm"]*1000)
            check(h in range(-325,626,50) and p["z_mm"] == h/1000, ("grid",i,j))
        else:
            check(kind in ("skew_turn","through_ramp","long_ramp"), ("kind", kind))
            seq = p["pieces"]
        for a, s in enumerate(seq):
            if s["kind"] == "line":
                lines[h].append(Line(i,k,j,a,tuple(s["p0"]),tuple(s["p1"])))
                continue
            if s["kind"] == "line3":
                continue
            if kind == "flat":
                u, v, rad = s["p0"], s["p1"], s["radius"]
            else:
                u, v, rad = s["start"], s["end"], s["radius_mm"]
            calc = math.dist(u, s["center"])
            check(abs(calc-rad)<1e-7 and abs(math.dist(v,s["center"])-rad)<1e-7,
                  ("circle radius",i,j,a))
            if best is None or rad < best["radius_mm"]:
                best = dict(route=i, part=j, primitive=a, kind=s["kind"], radius_mm=rad,
                            derived_radius_mm=calc)
    return best


def flat_position(route, h, xy):
    """Locate a reported analytic crossing on an actual finite primitive."""
    for j, p in enumerate(route["parts"]):
        if p["kind"] != "flat" or round(p["z_mm"]*1000) != h:
            continue
        for k, s in enumerate(p["primitives"]):
            if s["kind"] == "line":
                x,y = minus(xy, s["p0"])
                u,v = minus(s["p1"],s["p0"])
                L = math.hypot(u,v)
                pos = (x*u+y*v)/L
                if abs(x*v-y*u)/L < 1e-7 and -1e-7 <= pos <= L+1e-7:
                    return [route["route_id"], j, k]
            else:
                if abs(math.dist(xy,s["center"])-s["radius"]) > 1e-7:
                    continue
                u,v = minus(s["p0"],s["center"]), minus(xy,s["center"])
                phi = math.atan2(cross(u,v),u[0]*v[0]+u[1]*v[1])
                lo,hi = sorted((0.,s["sweep"]))
                if any(lo-1e-8 <= angle <= hi+1e-8 for angle in (phi,phi+math.tau,phi-math.tau)):
                    return [route["route_id"], j, k]
    raise ValueError(("invalid crossing witness", route["route_id"],h,xy))


def inspect_board(directory, validation_dir=None):
    """Read one verified directory or routes.json, with optional separate validator output."""
    p = Path(directory)
    p = p/"routes.json" if p.is_dir() else p
    val = Path(validation_dir) if validation_dir is not None else p.parent
    content, report = p.read_bytes(), (val/"validation.json").read_bytes()
    v = json.loads(report)
    check(v["geometry_sha256"] == digest(content), "validation refers to different geometry")
    check(v["source_sha256"] == NET_SHA, "wrong netlist in validation")
    rr = json.loads(content)["routes"]
    lookup = {r["route_id"]:r for r in rr}
    net = netlist()
    check(v["routed"] == len(lookup) == len(rr) <= len(net), "coverage mismatch")
    check(all(net[i] == r["relation"] for i,r in lookup.items()), "relation mismatch")
    check(v["complete"] == (len(rr) == len(net)), "coverage flag")
    ok = bool(v["geometry_valid"] and not v["violations"] and not v["unresolved"]
              and v["crossings"] == v["verified_strict_events"])
    check(not v["passed"] or (ok and v["complete"]), "inconsistent acceptance status")
    report_data = dict(geometry_sha256=digest(content), validation_sha256=digest(report),
                       scope="complete" if v["complete"] else "partial",
                       passed=v["passed"], geometry_valid=ok, groups={})
    channels = {int(x["route_id"]):x for x in csv_rows(val/"channels.csv")}
    check(channels.keys() == lookup.keys(), "channels mismatch")
    lines, radii = defaultdict(list), {}
    for i, r in lookup.items():
        ch = channels[i]
        check(ch["geometry_id"] == digest(json.dumps(
            r, sort_keys=True, separators=(",",":"),allow_nan=False).encode()), ("channel hash",i))
        rad = route_info(r, lines)
        if rad is None:
            check(ch["min_radius_mm"] == "", ("straight radius", i))
            continue
        check(rad["radius_mm"] == float(ch["min_radius_mm"]), ("radius mismatch",i))
        for k in ("all", net[i]):
            if k not in radii or rad["radius_mm"] < radii[k]["radius_mm"]:
                radii[k] = rad
    check(radii.get("all",{}).get("radius_mm") == v["min_radius_mm"], "board radius mismatch")
    cc, arms, raw = Counter(), Counter(), {}
    pairs = set()
    for row in csv_rows(val/"events.csv"):
        i, j = int(row["route_a"]), int(row["route_b"])
        check(i in lookup and j in lookup and i != j, "event IDs")
        pairs.add(tuple(sorted((i,j))))
        arms.update((i,j))
        keys = classes(net[i], net[j])
        cc.update(keys)
        if not all(k in raw for k in keys):
            h = int(row["z_um"])
            xy = [float(row["x_mm"]), float(row["y_mm"])]
            tags = [flat_position(lookup[q],h,xy) for q in (i,j)]
            for k in keys:
                raw.setdefault(k, dict(primitives=tags, z_um=[h,h], xy_mm=xy))
    check(cc["all"] == v["crossings"] and len(pairs)==v["crossing_pairs"], "event summary")
    if ok:
        check(all(arms[i] == int(channels[i]["crossing_incidence"]) for i in channels), "arm counts")
    counts = Counter(r["relation"] for r in rr)
    counts["all"] = len(rr)
    witnesses = adjacent_witnesses(lines, counts) if ok else {}
    for k in GROUPS:
        witness, radius = witnesses.get(k), radii.get(k)
        clearance = witness["z_um"][1] - witness["z_um"][0] if witness else None
        raw_value = 0 if k in raw else clearance
        report_data["groups"][k] = dict(
            routed=counts[k], crossing_events_incident=cc[k],
            min_radius_mm=radius["radius_mm"] if radius else None, radius_witness=radius,
            min_clearance_um=clearance, clearance_witness=witness,
            global_min_including_crossings_um=raw_value, raw_witness=raw.get(k,witness),
            clearance_status="attained" if witness else "lower_bound_only" if ok and counts[k]
            else "empty" if not counts[k] else "invalid_geometry")
    if ok:
        for key in ("min_clearance_um","global_min_including_crossings_um"):
            if v[key] is not None:
                check(v[key] == report_data["groups"]["all"][key], ("minimum mismatch",key))
    return report_data


def relative(path):
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix+".tmp")
    temp.write_bytes(content)
    os.replace(temp,path)


def run_one(path):
    try:
        return inspect_board(path)
    except Exception as e:
        return {"error":repr(e)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("inputs", nargs="+", type=Path, help="routes.json or directory tree")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--skip-unvalidated", action="store_true",
                    help="Ignore routes.json missing a sibling validation.json")
    ap.add_argument("--exclude-initial",action="store_true",
                    help="Skip the 'initial' subfolder of a routing run")
    args = ap.parse_args()
    out = args.out.resolve()
    paths = set()
    for folder in args.inputs:
        check(folder.exists(), f"input missing: {folder}")
        paths.update(q.resolve() for q in
                     ([folder] if folder.is_file() else folder.rglob("routes.json")))
    if args.skip_unvalidated:
        paths = {p for p in paths if p.with_name("validation.json").exists()}
    if args.exclude_initial:
        paths = {p for p in paths if p.parent.name != "initial"}
    paths = sorted(paths)
    check(paths, "no routes.json")
    check(out.is_relative_to(ROOT/"spacing"), "choose an output inside the new spacing directory")
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for path, report in zip(paths, pool.map(run_one, paths)):
            src = relative(path)
            if "error" in report:
                rows.append(dict(source=src,error=report["error"]))
                print(src, report["error"], flush=True)
                continue
            filename = out/"witnesses"/(report["geometry_sha256"]+"_"+report["validation_sha256"][:16]+".json")
            save(filename, json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2).encode())
            for kind, data in report["groups"].items():
                row = dict(source=src, relation=kind, scope=report["scope"], passed=report["passed"],
                           geometry_valid=report["geometry_valid"])
                row.update((k,v) for k,v in data.items() if not k.endswith("_witness"))
                rows.append(dict(row, witness_file=relative(filename),error=""))
    out.mkdir(parents=True, exist_ok=True)
    with (out/"spacing.csv.tmp").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)
    os.replace(out/"spacing.csv.tmp",out/"spacing.csv")
    print(f"{len(paths)} route files; {len(rows)} rows; "
          f"{Counter(x.get('clearance_status','error') for x in rows)}")
    if any(x["error"] or x.get("clearance_status")!="attained" or not x.get("passed") for x in rows):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
