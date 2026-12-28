#define SEARCH_LIBRARY
#include <tuple>
#include "../P0/code/optimize_1024/search.cpp"
int main(int argc,char**argv){
    if(argc!=5)return 1;
    string path=argv[1];gen.seed(atoi(argv[2]));
    bool xy=atoi(argv[3]),unlock=atoi(argv[4]);step=.286;feeZ=.003;feeLen=.008;
    init();readfile();
    ifstream f("work/returns.in");
    int ret[N+1];
    vector<int> seq;
    for(int i=1;i<=N;i++){seq.push_back(i);f>>ret[i];}
    if(!f)throw runtime_error("returns");
    shuffle(seq.begin(),seq.end(),gen);
    ofstream o(path+"/calls.csv");
    o<<"id,return_route,key,eligible,feasible,lifts,length_mm,travel_steps\n";
    auto score=[](Plan &z){return make_pair(z.n,feeZ*z.travel+feeLen*z.len);};
    for(int id:seq){
        auto &net=nets[id];Plan best=net.now;
        for(int k=0;k<2;k++){
            if(net.bank.at(k).s.empty())throw runtime_error("incomplete choices");
            Plan y;vector<int> hits;
            bool ok=propose(id,k,y,hits,0,33.+feeLen*net.bank[k].len);
            bool admit=(!k||xy)&&(!ret[id]||unlock);
            if(ok&&!hits.empty())throw runtime_error("DP returned blocked proposal");
            o<<id<<","<<ret[id]<<","<<k<<","<<admit<<","<<ok<<","<<(ok?y.n:-1)<<","<<setprecision(16)<<(ok?y.len:-1)<<","<<(ok?y.travel:-1)<<"\n";
            if(ok&&admit&&score(y)<score(best))best=y;
        }
        if(best.key!=-1){eraseNet(id);install(id,best);}
    }
    ofstream m(path+"/choices.txt");m<<setprecision(16);
    for(int i=1;i<=N;i++){
        auto&p=nets[i].now;
        m<<i<<" "<<p.key<<" "<<p.n;
        for(auto &j:p.js)m<<" "<<j.seg<<" "<<j.u<<" "<<j.to;
        m<<"\n";
    }
    return !m;
}
