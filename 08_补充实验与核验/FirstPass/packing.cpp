#include <tuple>
#define CHAIN_LIBRARY
#include "../P0/code/optimize_1024/chain.cpp"
bool locked[N+1];
int removed[N+1];
void checkpoint(string path){
    ofstream out(path);out<<setprecision(16);
    for(int id=1;id<=N;id++){
        if(nets[id].keys.empty())throw runtime_error("incomplete");
        auto &p=nets[id].now;if(p.key<0)continue;
        out<<id<<" "<<(p.key==K?-2:p.key);
        for(auto &j:p.js)out<<" "<<j.seg<<" "<<j.u<<" "<<j.to;
        out<<"\n";
    }
    if(!out)throw runtime_error("write");
}
int main(int argc,char**argv){
    if(argc!=11)return 1;
    removeOuter=atoi(argv[10]); if(removeOuter<0 || removeOuter>2)return 1;
    ios::sync_with_stdio(false);cin.tie(nullptr);
    string path=argv[1];
    gen.seed(atoi(argv[2]));step=atof(argv[3]);int rounds=atoi(argv[4]),attempts=atoi(argv[5]);
    feeZ=atof(argv[6]);feeLen=atof(argv[7]);double temp=atof(argv[8]);int threshold=atoi(argv[9]);
    init();readfile();
    int initial=0;
    for(int i=1;i<=N;i++){initial+=nets[i].start.n;eraseNet(i);}
    cout<<"baseline lifts "<<initial<<endl;
    ifstream f("work/locks.in");int m;f>>m;
    if(!f||m<=0||m>N)throw runtime_error("locks");
    for(int t=0;t<m;t++){
        int id,n;f>>id>>n;Net &r=nets[id];
        XY xy;xy.s.resize(n);
        for(auto &s:xy.s){
            f>>s.p.x>>s.p.y>>s.p.z>>s.q.x>>s.q.y>>s.q.z>>s.c.x>>s.c.y>>s.c.z>>s.angle;
            P d=s.angle?s.p-s.c:s.p-s.q;s.len=sqrt(d.sq())*(s.angle?s.angle:1.);
            xy.len+=s.len;
        }
        if(!f)throw runtime_error("truncated");
        r.bank.push_back(xy);Plan p;p.key=K;p.len=xy.len;install(id,p);locked[id]=true;
    }
    vector<int> order;
    for(int id=1;id<=N;id++)if(!locked[id])order.push_back(id);
    shuffle(order.begin(), order.end(),gen);
    if(m!=208||int(order.size())!=816||threshold<=0)throw runtime_error("lock");
    ofstream o(path+"/evaluations.csv");
    o<<"id,key,feasible,lifts,travel,len,admitted\n";
    ofstream missing(path+"/missing.txt");
    vector<int> miss;
    for(int id:order){
        vector<int> keys;
        Net&r=nets[id];
        for(int k=1;k<K;k++)if(!r.bank[k].s.empty())keys.push_back(k);
        shuffle(keys.begin(),keys.end(),gen);
        if(keys.size()>3)keys.resize(3);
        if(!r.bank[0].s.empty())keys.insert(keys.begin(),0);
        if(keys.empty())throw runtime_error("empty bank");
        bool found=false; Plan best;
        auto rank=[](Plan &g){return make_tuple(g.n,feeZ*g.travel+feeLen*g.len,g.key);};
        for(int k:keys){
            Plan g;vector<int> hit;
            bool ok=propose(id,k,g,hit,0,13.+feeLen*r.bank[k].len);
            if(ok&&(!hit.empty()||g.n>12))throw runtime_error("hard DP");
            bool accept=ok&&g.n<=threshold;
            o<<id<<","<<k<<","<<ok<<","<<(ok?g.n:-1)<<","<<(ok?g.travel:-1)<<","<<setprecision(14)<<(ok?g.len:-1)<<","<<accept<<"\n";
            if(accept&&(!found||rank(g)<rank(best))){found=true;best=g;}
        }
        if(found)install(id,best);
        else{miss.push_back(id);missing<<id<<" ";}
    }
    if(miss.empty()){checkpoint(path+"/moves.txt");return 0;}
    ofstream partial(path+"/partial_moves.txt");partial<<setprecision(16);
    for(int id=1;id<=N;id++)if(!nets[id].keys.empty()){
        auto &p=nets[id].now;
        partial<<id<<" "<<(p.key==K?-2:p.key);
        for(auto &j:p.js)partial<<" "<<j.seg<<" "<<j.u<<" "<<j.to;
        partial<<"\n";
    }
    cout<<"Missing "<<miss.size()<<endl;
    return 2;
}
