"""Single entry point from any working directory."""
from wg import *
from design import *
import argparse

def main():
    p=argparse.ArgumentParser(description='Unified 3D waveguide router | 1024x20')
    p.add_argument('command',choices=['build','freeze','pilot','run','route','status','audit','tables','reports','verify','custom'])
    p.add_argument('--campaign',default='formal')
    p.add_argument('--group',default='all',help='A, B, C, L, W, Z, TRANSFER, DI, DII, frozen, raw, B1, ...')
    p.add_argument('--seeds','--seed',nargs='+',type=int)
    p.add_argument('--workers',type=int)
    p.add_argument('--protocol',type=Path,default=PROTOCOL)
    p.add_argument('--config',type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    import campaign
    root=location(args.campaign);cmd=args.command
    if cmd=='build':
        import engine
        print(engine.build(force=True));return
    if cmd=='custom':
        import custom
        require(args.config is not None and args.out is not None,'--config JSON --out new_directory')
        return custom.run(args.config,args.out)
    if cmd in ('freeze','pilot'):
        campaign.freeze(args.campaign,args.protocol,pilot=cmd=='pilot')
        if cmd=='freeze':return
    if cmd in ('run','pilot','route'):
        if not (root/'locked.json').exists():campaign.freeze(args.campaign,args.protocol)
        group='A3' if cmd=='route'else args.group
        seeds=args.seeds or ([read(root/'protocol.json')['seeds'][0]]if cmd=='route'else None)
        ok=campaign.run(args.campaign,group,seeds,args.workers)
        if not ok:raise SystemExit(2)
        if cmd=='route':
            for seed in seeds:print(root/str(seed)/'fresh/D6/routes.json')
    elif cmd in ('status','audit'):
        campaign.check_lock(root,cmd=='audit')
        campaign.status(root,cmd=='audit')
    elif cmd=='verify':
        import replay
        replay.run(root,args.out,args.workers)
    elif cmd=='tables':
        import analysis
        analysis.run(root,args.out)
    elif cmd=='reports':
        import reporting
        reporting.run(root,args.out)
if __name__=='__main__':main()
