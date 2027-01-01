"""Historical controls only. The cold entry point never imports this module."""
from wg import *
import posixpath, zipfile, math
from collections import Counter
import continuous as g

def extract(dest,verify_edges=True):
    from select_routes import make_option
    dest=ensure(dest);src=INP/'frozen/inputs.zip'
    archive=zipfile.ZipFile(src)
    directory='experiments/optimize_1024/result'
    obj=json.loads(archive.read(directory+'/proof.json'))
    groups=obj['domains']
    lookup={};paths=[]
    # Only the original 24 source boards, route-domain order and conflict
    # witnesses enter the MILP. No archived choice, bound or objective cutoff.
    for rec in obj['inputs']:
        name=posixpath.normpath(posixpath.join(directory,rec['directory'],rec['file']))
        b=archive.read(name)
        require(hashlib.sha256(b).hexdigest()==rec['board_sha256'],'source archive changed')
        rs=json.loads(b)['routes'];require(len(rs)==1024,'source size')
        for r in rs:lookup.setdefault(key(r),r)
        paths.append(dict(file=name,sha256=rec['board_sha256']))
    require(len(lookup)==9427 and len(paths)==24,'frozen size')
    table(dest/'sources.csv',paths)
    cols=[];ids={};expected={x['route_hash']:x for x in rows(INP/'frozen/check_prices.csv.gz')}
    max_loss=max_length=0
    for i,group in enumerate(groups):
        for j,entry in enumerate(group):
            ids[i,j]=len(cols);r=lookup[entry['sha256']]
            v=make_option(r,j,entry['sources'])
            check=expected[v['sha256']]
            require(v['route_id']==i+1 and v['transitions']==entry['lifts'] and int(check['variant'])==j,'domain')
            max_loss=max(max_loss,abs(float(check['fund_db'])-v['loss_db']))
            max_length=max(max_length,abs(float(check['length_mm'])-v['length_mm']))
            cols.append(v)
    del lookup,expected
    require(max_loss<1e-9 and max_length<1e-7,'frozen price regression')
    edges=[];seen=set();stats=Counter()
    pieces=[list(g.expand(v['route'])) for v in cols] if verify_edges else None
    for i,j,m,n,a,b in obj['rounds'][0]['witnesses']:
        k,h=ids[i,j],ids[m,n]
        require(i<m and (k,h) not in seen,'duplicate or invalid edge');seen.add((k,h))
        if verify_edges:
            u,v=pieces[k][a],pieces[h][b]
            lim=.08 if u.lo==u.hi==v.lo==v.hi else .05
            bad=g.compare(u.arc,v.arc,lim,stats)
            require(bad and bad['status']=='violation',('unconfirmed exclusion',k,h,a,b))
        edges.append((k,h,a,b))
    require(len(edges)==62871,'witness count')
    write(dest/'extraction.json',dict(domain='frozen',archive_sha256=sha(src),sources=len(paths),variants=len(cols),verified_edges=len(seen) if verify_edges else None,tests=stats,max_abs_loss_error_db=max_loss,max_abs_length_error_mm=max_length))
    return cols,edges

