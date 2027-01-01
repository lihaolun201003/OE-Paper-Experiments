// Use the frozen kernel unchanged, with a separate read-only entry point.
#define main original_solver_main
#include "../02_Router/kernel.cpp"
#undef main
int main(int argc,char**argv){
    using namespace unified;
    if(argc!=5)return 2;
    step=.286;permit=false;canLift=true;grouped=false;moveXY=false;init();
    read_bank(argv[1],argv[2],31);restore(argv[3]);
    ofstream f(argv[4]);
    f<<"route_id,key,initial_lifts,basic_feasible,basic_lifts,sequence_feasible,sequence_lifts\n";
    for(int id=1;id<=N;id++){
        const auto& original=nets[id].now;
        Plan first,second; vector<int> hit;
        // The proposals never modify occupancy. Both self-exclude route id.
        bool a=propose(id,original.key,first,hit,0.,1000.,3,0.);
        bool b=propose(id,original.key,second,hit,0.,1000.,0,0.);
        ensure(!a||first.n<=2,"restricted mode");
        ensure(!a||(b&&second.n<=2),"non-nested space");
        f<<id<<","<<original.key<<","<<original.n<<","<<a<<","<<(a?first.n:-1)<<","<<b<<","<<(b?second.n:-1)<<"\n";
    }
    ensure(calls==2048,"calls");return 0;
}
