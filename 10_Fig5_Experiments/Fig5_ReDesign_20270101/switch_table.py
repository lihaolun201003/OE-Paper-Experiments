from study import *
from summarize import ARMS
def generate():
    out=[]
    for panel,labels in zip('abcd',ARMS):
        for label in labels:
            a=CFG['aliases'].get(label,label);lib=CFG['banks'][a];cfg=flags(lib);z=a.startswith('D');child=z and a!='D0'
            out.append(dict(panel=panel,arm=label,source_arm=a,bank=lib,layer_method=CFG['methods'].get(a,'sa'),ordinary=1,basic_vertical=1,planar_short_s=int(cfg['short_s']),adjacent_tangent=int(cfg['diagonal']),compact_U=int(cfg['compact']),opposite_tangent=int(cfg['opposite_tangent']),inclined=int(cfg['inclined']),through=int(cfg['through']),locked_routes=0,loss_objective=0,hard_zero=int(z),height_sequence_DP=int(z),move_XY_after_D0=int(a in ('D3','D4')) if child else None,joint_commit=int(a in ('D2','D4')),initial='D0.final.moves' if child else 'empty',inherited='full validated geometry + labels + bank' if child else 'labels + bank',budget_unit='DP' if z else 'eligible whole-route',budget=CFG['factorial_dp'] if child else 'to first complete board, <=100 passes' if z else CFG['allow_dp'],paired_seeds=len(CFG['seeds'])))
    table(DATA/'Module_Switches.csv',out)
if __name__=='__main__':generate()
