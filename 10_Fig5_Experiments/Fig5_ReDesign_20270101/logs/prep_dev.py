from pathlib import Path
def change(filename, edits):
    p=Path(filename)
    s=(Path('../Unified_3D_Waveguide_Router')/p).read_text(encoding='utf8')
    for a,b in edits:
        assert s.count(a)==1, (filename,a,s.count(a))
        s=s.replace(a,b)
    p.write_text(s,encoding='utf8')
change('02_Router/layers.py',[('# Nine reachable body levels for each of the two interfaces; reserve interfaces for the 208 direct returns.','# All guides free. Ten levels per interface, including its own.'),
 ('{1:[0,1,2,3,4,5,6,8,9],2:[10,11,12,13,14,15,16,18,19]}','{1:list(range(10)),2:list(range(10,20))}'),('count[row]%9','count[row]%10')])
change('02_Router/netlist.py',[('def locks(rr):','def locks(rr):return {}\ndef nesting_templates(rr):')])
change('02_Router/engine.py',[("pinned=r['relation']=='same' and t in (7,17)","pinned=False"),("['conventional','short_s','inclined','through','variable_radius']","['conventional','short_s','inclined','through','extra_planar']"),("'calibrated','conventional']","'calibrated','conventional','diagonal','compact','opposite_tangent','extra_planar']")])
change('02_Router/kernel.cpp',[
('ensure(!permit,"zero-start only");','ensure(!permit||stage=="window","restore scope");'),
('j<=3*replicas','j<=5*replicas'),
('int fam=j?(1+(j-1)%3):0;','int fam=j%5;'),
('window_key(id,fam,(j-1)/3)','window_key(id,fam,j)'),
('int mode=fixed?(j?3:1):0;', 'int mode=fixed?((fam==2||fam==3)?3:1):0;'),
('double bias=fixed?.55:labelFee;', 'double bias=fixed?2.6:labelFee;'),
('int k=ordinary(id,t,pass);','int k=ordinary(id,t,pass);') if False else ('if(!pass&&early&&initial_slots','if(!pass&&early&&initial_slots'),
('int k=ordinary(id,t,pass);\n                double cap=permit','int k=(t%3==1?window_key(id,4,pass*32+t):t%3==2?window_key(id,1,pass*32+t):ordinary(id,t,pass));\n                double cap=permit'),
('int k=ordinary(id,t,pass);\n                if(!probe','int k=(t%3==1?window_key(id,4,pass*32+t+101):t%3==2?window_key(id,1,pass*32+t+101):ordinary(id,t,pass));\n                if(!probe'),
('family=coin<58?0:coin<72?1:coin<84?2:coin<96?3:4;', 'family=coin<39?0:coin<51?1:coin<62?2:coin<73?3:4;'),
('int mode=fam==2||fam==3?3:2;', 'int mode=3;'),
('1000.,mode,0.,id','1000.,mode,.55,id'),
('const int types[]={0,1,2,3,0,1,3,2,4,0};','const int types[]={0,4,1,2,3,0,4,1,2,3};'),
('if(ok&&iterations>0){','''if(stage=="window"){
        // Immutable obstacles. Contact counts belong to the tested route only.
        ofstream out(dir+"/window.csv");out<<setprecision(17);
        out<<"route_id,slot,key,family,feasible,crossings,lifts,length_mm,layer_steps\\n";
        for(int i=1;i<=N;i++){
            for(int j=0;j<iterations;j++){
                int f=j<16?0:(j<24?1:(j<32?4:(j<36?2:3)));
                auto& v=nets[i].by[f].empty()?nets[i].by[0]:nets[i].by[f];
                int k=v[(j+uint32_t(i)*589u+uint32_t(seed)*71u)%v.size()];
                Plan p;vector<int>h;
                bool good=probe(i,k,p,h,0,1000.,3,.55,i);
                out<<i<<","<<j<<","<<k<<","<<nets[i].paths[k].family<<","<<good<<","<<p.contacts.size()<<","<<p.n<<","<<p.length<<","<<p.dz<<"\\n";
            }
        }
        report();return 0;
    }
    if(permit&&iterations>0){ensure(calls<iterations,"construction exceeded budget");iterations-=int(calls);}
    if(ok&&iterations>0){'''),
('if(permit)single(id,k);','if(permit)single(id,k);')])

