"""Verify the numerical examples in the current method and geometry panels."""
from catalogue import *
from algorithm_stats import actual,route_metrics,ports
run_log('figure_witnesses')
stats=[];pairs=[]
def obs(panel,example,metric,value,unit,key):
 p=source[key]
 stats.append(dict(panel=panel,case=example,metric=metric,value=value,unit=unit,key=key,path=ref(p),sha256=sha(p)))
z=j(source['quartetFile'])
assert len(z['chords'])==4 and len(z['events'])==8 and len(set((k['a'],k['b'])for k in z['events']))==6
for field in ['initial','reassigned']:
 p=P(z['board'][field]['geometry']);ids=set(map(int,z[field]))
 assert ids==set(range(741,745))
 orig={k['route_id']:k for k in geom(p)}
 assert all(orig[i]['parts']==z[field][str(i)]['parts'] for i in ids)
 met,hist=actual(p,20)
 xx={pair:t for pair,t in hist.items() if all(i in ids for i in pair)}
 assert met['events']==z['board'][field]['crossings'] and sum(xx.values())==(8 if field=='initial' else 0)
 for k,v in [('alternating end pairs',4),('same-level pairs',len(xx)),('same-level events',sum(xx.values())),('board events',met['events'])]:
  obs('3b-c',field,k,v,'count','quartetFile')
dp=j(source['dp742'])
single=sum(1+.003*abs(v[1]-k[1])/50 for k,v in zip(dp['selected'],dp['selected'][1:]) if v[1]!=k[1])
double=sum(1+.003*abs(v[3]-v[1])/50 for v in dp['alternative'])
assert abs(single-dp['selected_cost'])<1e-9 and abs(double-dp['alternative_cost'])<1e-9 and len(dp['tied_direct'])==3
obs('3d',742,'selected cost',single,'score','dp742');obs('3d',742,'alternative cost',double,'score','dp742')
for k in dp['witnesses']:
 v=abs(k['trial_z_um']-k['obstacle_z_um'])
 assert abs(v-k['trial_vertical_gap_um'])<1e-7 and v<50
 obs('3d',k['channel'],'rejected vertical gap',v,'um','dp742')
v=j(source['case741']);m=geom(source['parentBoard']);n=geom(source['mergedBoard'])
current=j(source['fig4routes'])
assert [x['route_id']for x,y in zip(m,n) if x['parts']!=y['parts']]==[741]
assert all(z['route_id']==741 and z['parts']==current[k]['parts'] for z,k in [(m[740],'Parent'),(n[740],'O0')])
assert v['low_is_posthoc'] and v['high_is_posthoc'] and v['high_crossings']==8
obs('3e-f',741,'other routes unchanged',1023,'routes','mergedBoard')
obs('3e-f',741,'peak lateral difference at equal u',v['max_delta'][3],'um','case741')
obs('3e',741,'post hoc high profile events',v['high_crossings'],'events','case741')
obs('3e',741,'post hoc low profile witness',v['low_intersection']['channel'],'ID','case741')
provenance=j(source['noteGeom'])
for u in c(q/'arc_runs.csv'):
 if u['levels']!='20' or u['group']!='primary':continue
 p=resolve(u['geometry']);rr={k['route_id']:k for k in geom(p)}
 for i in [128,10]:
  nominal=current[u['arm'].upper()] if i==128 else j(source['short'+u['arm'].capitalize()])
  match=nominal['parts']==rr[i]['parts']
  length=route_metrics(rr[i],ports,defaultdict(list))['length_mm']
  assert i!=128 or match
  pairs.append(dict(route=i,example='current panel' if i==128 else 'earlier extract',arm=u['arm'],seed=u['seed'],exact_parts=match,length_mm=length,geometry=u['geometry'],sha256=u['sha256']))
table('figure4_pairs.csv',pairs)
for k in ['ON','OFF','G4','V','O0','Parent']:
 t=current[k];p=provenance['routes'][k];met=route_metrics(t,ports,defaultdict(list))
 assert int(t['route_id'])==p['channel'] and abs(met['length_mm']-p['length_mm'])<1.e-7
 if k in ['G4','V','O0']:
  orig=geom(source[{'G4':'orig4','V':'vGeom','O0':'o0geo'}[k]])
  assert next(t0['parts']for t0 in orig if t0['route_id']==741)==t['parts']
 obs('4a' if k in ('ON','OFF')else '4b' if k in ('G4','V')else '4c-e',k,'path length',met['length_mm'],'mm','fig4routes')
z=provenance['a'];R0=z['radius_mm'];d=z['offset_mm']
span=math.sqrt(4*R0*d-d*d);assert abs(span-z['forward_span_mm'])<1e-8
obs('4a',128,'span',span,'mm','noteGeom')
z=provenance['b'];length=(math.pi/2-2)*(z['radii_mm'][1]-z['radii_mm'][0])
assert abs(length-z['length_change_mm'])<1e-7
obs('4b',741,'length change',length,'mm','noteGeom')
pieces=current['O0']['parts'][1]['pieces'];arc=pieces[3]
for k,vv in [('inclined_drop_um',1000*(arc['start'][2]-arc['end'][2])),('device_drop_um',1000*(pieces[0]['start'][2]-pieces[-1]['end'][2])),('inclined_arc_mm',arc['radius_mm']*arc['sweep_rad'])]:
 assert abs(vv-provenance['cde'][k])<1e-7
 obs('4c-e',741,k,vv,k.split('_')[-1],'fig4routes')
obs('4c-e',741,'sweep',math.degrees(arc['sweep_rad']),'deg','fig4routes')
obs('4c-e',741,'curvature',1/arc['radius_mm'],'1/mm','fig4routes')
table('figure_witnesses.csv',stats)
print(len(stats),len(pairs),pd.DataFrame(pairs).groupby(['route','arm']).exact_parts.sum())

