"""Standalone runs without any dependency on the campaign or the frozen input archive."""
from wg import *
from design import PROTOCOL
import engine,catalogue,verify,traceback
def run(config,dest):
    dest=ensure(dest)
    require(not any(dest.iterdir()),'choose a new custom output directory')
    x=read(config);write(dest/'request.json',x)
    require(x['mode'] in ('zero','allowed','fixed'),'mode = zero, allowed or fixed')
    seed=x['seed'];cfg=read(PROTOCOL)['kernel'].copy()
    require(set(x['geometry'])<=set(cfg),'unexpected switch')
    cfg.update(x['geometry'])
    dp=x.get('post_dp',0);group=x.get('joint',False);move=x.get('move_xy',True)
    allow=x['mode']!='zero';loss=x.get('loss_aware',False)
    require(not allow or (not group and not loss),'crossing-permitted controls support geometric single-route search')
    require(not loss or (cfg['calibrated'] and move),'optical library continuation requires calibrated variable projections')
    require(not cfg['calibrated'] or x.get('raw_only')!=True,'raw-only generation and an optical catalogue are mutually exclusive')
    if x.get('raw_only'):
        require(not any(cfg[k]for k in ('short_s','inclined','through','variable_radius')),'raw-only test disables all optional families')
    write(dest/'settings.json',dict(geometry=cfg,request=x,protocol_defaults=sha(PROTOCOL),netlist=sha(NET)))
    engine.build()
    lab,z=engine.labels_for(dest/'assignment',cfg,seed,x.get('assignment','sa'))
    cache=dest/'bank'
    # In the geometry-only test, any accidental device lookup aborts generation.
    import model
    saved=model.db,model.local
    def forbid(*a,**kw):raise RuntimeError('unexpected optical input in raw-only generation')
    if x.get('raw_only'):model.db=model.local=forbid
    try:catalogue.generate(cache,cfg)
    finally:model.db,model.local=saved
    reader=catalogue.Reader(cache,cfg);base=dest/'construction'
    first=2 if x['mode']=='fixed' else (3 if allow else (0 if x.get('raw_only') else 4))
    engine.run_kernel(base,cache,lab,seed,cfg,'allowed' if allow else 'zero',dp if allow else 0,move,False,allow,None,first)
    if allow:
        engine.export_plan(reader,base/'initial.moves',base/'initial',cfg,allow)
    v=engine.export_plan(reader,base/'final.moves',base,cfg,allow);engine.reconcile(base,v)
    print('Construction',v['routed'],v['passed'],v['crossings'],v.get('transitions'),flush=True)
    if not v['passed']:
        write(dest/'result.json',dict(complete=v['complete'],accepted=False,verification=rel(base/'validation.json')))
        raise SystemExit(2)
    boards={'start':base};chosen=base
    if not allow and dp:
        d=dest/'joint'
        engine.run_kernel(d,cache,lab,seed+1000000,cfg,'factorial',dp,move,group,False,base/'final.moves')
        v=engine.export_plan(reader,d/'final.moves',d,cfg);engine.reconcile(d,v)
        require(v['passed'],'joint acceptance')
        boards['optimized']=d;chosen=d
    if x.get('refine_dp'):
        require(not allow,'refine only operates on zero-crossing boards')
        d=dest/'refine'
        engine.run_kernel(d,cache,lab,seed+3000000,cfg,'refine',x['refine_dp'],move,group,False,chosen/'final.moves')
        v=engine.export_plan(reader,d/'final.moves',d,cfg);engine.reconcile(d,v)
        require(v['passed'],'refinement acceptance')
        boards['refine']=d;chosen=d
    if loss:
        import fresh,select_routes as sr
        d=dest/'stationary';per=x.get('pool_slots',24)
        require(per>0 and per%2==0,'positive even pool_slots')
        engine.run_kernel(d,cache,lab,seed+7000000,cfg,'pool',per*z['movable'],True,False,False,chosen/'final.moves')
        sel=dest/'objectives'
        cols,edges,info=fresh.make(sel,cfg,boards,[('stationary',d,reader)],relax=True)
        results=sr.Selector(sel,cols,edges,'custom_new',x.get('milp_seconds',1800),cfg).run()
        arm=x.get('objective','D6')
        require(arm in results,'select D4, D5, D5t, D6 or D7')
        v=results[arm];chosen=sel/arm
    write(dest/'result.json',dict(accepted=True,route_file=rel(chosen/'routes.json'),verification=rel(chosen/'validation.json'),routed=v['routed'],crossings=v['crossings'],transitions=v['transitions'],mean_loss_db=v.get('mean_loss_db'),unpriced_routes=v['unpriced_routes']))
    print((dest/'result.json').read_text('utf8'),flush=True)
