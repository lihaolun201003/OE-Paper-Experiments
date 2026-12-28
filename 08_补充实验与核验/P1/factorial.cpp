// Two-factor equal-DP-budget control. This driver only reads primitive lists and schedules.
#define CHAIN_LIBRARY
#include "../P0/code/optimize_1024/chain.cpp"
#include <sstream>
#include <tuple>
int calls=0,capDP,moveXY,grouped;
bool pinned[N+1];
ofstream ledger;
void load(const string&start){
    int m;
    ifstream f("work/locks.in");f>>m;
    if(!f||m!=208)throw runtime_error("locks");
    for(int t=0;t<m;t++){
        int id,n;f>>id>>n;Net &r=nets[id];
        XY xy;xy.s.resize(n);
        for(auto &s:xy.s){
            f>>s.p.x>>s.p.y>>s.p.z>>s.q.x>>s.q.y>>s.q.z>>s.c.x>>s.c.y>>s.c.z>>s.angle;
            P d=s.angle?s.p-s.c:s.p-s.q;s.len=sqrt(d.sq())*(s.angle?s.angle:1.);
            xy.len+=s.len;
        }
        if(!f)throw runtime_error("missing locks");
        r.bank.push_back(xy);pinned[id]=true;
    }
    ifstream j(start);string line;int expects=0;
    while(getline(j,line)){
        istringstream in(line);int id,k;in>>id>>k;
        if(id!=++expects||pinned[id]!=(k==-2))throw runtime_error("start");
        auto &r=nets[id];Plan p;p.key=k==-2?K:k;p.len=r.bank.at(p.key).len;
        int s,z,h=r.src;double u;
        while(in>>s>>u>>z){p.js.push_back({s,z,u});p.n++;p.len+=ramp[9+z-h].extra;p.travel+=abs(z-h);h=z;}
        if(h!=r.src)throw runtime_error("bad z");
        install(id,p);
    }
    if(expects!=N)throw runtime_error("incomplete input");
}
void saveArm(const string&path){
    ofstream o(path+"/moves.txt");o<<setprecision(16);
    for(int i=1;i<=N;i++){
        auto&p=nets[i].now;if(nets[i].keys.empty())throw runtime_error("incomplete output");
        o<<i<<" "<<(p.key==K?-2:p.key);
        for(auto &j:p.js)o<<" "<<j.seg<<" "<<j.u<<" "<<j.to;
        o<<"\n";
    }
    if(!o)throw runtime_error("write");
}
struct Score{
    int n=0;double aux=0;
    void add(const Plan&p){n+=p.n;aux+=feeZ*p.travel+feeLen*p.len;}
    bool beats(Score x){return n<x.n||(n==x.n&&aux<x.aux-1.e-7);}
};
int option(int i,int ticket){
    int k=nets[i].now.key;
    if(!moveXY||ticket%10<2)return k;
    int trial=ticket%10<7?1+(ticket/10)%16:(ticket/10)%K;
    if(nets[i].bank[trial].s.empty())return k;
    return trial;
}
bool test(int i,int k,float price,Plan&p,vector<int>&hit,int leader){
    if(calls>=capDP||nets[i].bank[k].s.empty())throw runtime_error("bad budget");
    calls++;
    // Fixed high cap: every counted evaluation enters the vertical DP.
    bool ok=propose(i,k,p,hit,price,16.+feeLen*nets[i].bank[k].len);
    ledger<<calls<<","<<leader<<","<<i<<","<<k<<","<<price<<","<<ok<<","<<(ok?p.n:-1)<<","<<(ok?int(hit.size()):-1)<<"\n";
    return ok;
}
int accepted=0,coops=0,tentative=0,blocked=0;
void transaction(int i,int ticket,double value,int alt){
    int k=option(i,ticket);
    float price=grouped&&value<.5?.025+.27*value:0;
    vector<int> hit;Plan prop;
    if(!test(i,k,price,prop,hit,i))return;
    if(!hit.empty()){
        if(!grouped)throw runtime_error("forbidden");
        blocked++;
        if(hit.size()>3||calls+(int)hit.size()>capDP)return;
        if(any_of(hit.begin(),hit.end(),[](int j){return pinned[j];}))return;
        sort(hit.begin(),hit.end());tentative++;
    }
    vector<int> ids={i};ids.insert(ids.end(),hit.begin(),hit.end());
    vector<Plan> old;Score before,after;
    for(int j:ids){old.push_back(nets[j].now);before.add(nets[j].now);eraseNet(j);}
    install(i,prop);after.add(prop);
    bool ok=true;
    for(int j:hit){
        vector<int> none;Plan repair;
        if(!test(j,option(j,alt),0,repair,none,i)){ok=false;break;}
        install(j,repair);after.add(repair);
    }
    if(ok&&after.beats(before)){accepted++;coops+=!hit.empty();return;}
    for(int j:ids)eraseNet(j);
    for(int p=0;p<(int)ids.size();p++)install(ids[p],old[p]);
}
int lifts(){int n=0;for(int i=1;i<=N;i++)n+=nets[i].now.n;return n;}
int main(int argc,char**argv){
    if(argc!=7)return 1;
    string path=argv[1];gen.seed(atoi(argv[2]));moveXY=atoi(argv[3]);grouped=atoi(argv[4]);capDP=atoi(argv[5]);
    step=.286;feeZ=.003;feeLen=.008;init();readfile();load(argv[6]);
    vector<int> order;for(int i=1;i<=N;i++)if(!pinned[i])order.push_back(i);
    ledger.open(path+"/evaluations.csv");ledger<<"evaluation,focus,route,key,price,feasible_or_soft,lifts,blockers\n";
    int start=lifts();
    while(calls<capDP){
        shuffle(order.begin(),order.end(),gen);
        for(int i:order){
            int t=gen()%1000000;double z=rnd();int a=gen()%1000000;
            transaction(i,t,z,a);if(calls==capDP)break;
        }
        cout<<calls<<" "<<lifts()<<" "<<accepted<<" "<<coops<<endl;
    }
    saveArm(path);
    ofstream out(path+"/counts.csv");
    out<<"start_lifts,calls,accepted,soft_with_hits,multi_attempted,multi_committed,final_lifts\n"
       <<start<<","<<calls<<","<<accepted<<","<<blocked<<","<<tentative<<","<<coops<<","<<lifts()<<"\n";
}


