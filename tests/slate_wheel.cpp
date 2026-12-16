#include "gameplay/street_game.hpp"
#include <cassert>
#include <cstdio>
#include <chrono>
using G=aether::StreetGame;
int main(){
    G g;
    for(int i=0;i<G::choices;i++){
        G::Input b{}; b.wheel=true; g.navigate(b);
        b.x=std::cos(G::angle(i)); b.y=std::sin(G::angle(i));
        g.navigate(b);assert(g.hover==i);g.navigate({});
        assert(g.choice()==i&&g.slot>=0&&g.slot<4);
        g.navigate(b);assert(g.hover==i);
        b.cancel=true;g.navigate(b);assert(g.choice()==i);
    }
    G::Input b{};b.wheel=true;g.navigate(b);
    b.dx=1;g.navigate(b);assert(g.hover==5);
    b.dx=50;g.navigate(b);assert(g.hover==1);
    b.cancel=true;g.navigate(b);assert(g.choice()==5);
    g.equip(1);assert(!g.art);g.equip(12);assert(g.choice()==1);
    g.equip(0);b={};b.direct=4;g.navigate(b);assert(g.art==1&&g.slot==1);
    b.direct=5;g.navigate(b);assert(g.art==2&&g.slot==1);
    b.direct=4;g.navigate(b);assert(g.choice()==4&&g.art==1);
    for(int i=0;i<4;i++)assert(G::direction(float(i==1)-float(i==3),float(i==2)-float(i==0))==i);
    // Independent angular bins using degrees clockwise from east, screen Y down.
    unsigned counts[6]={};
    for(int i=0;i<3600;i++){
        double d=(i+.5)/10.,r=d*3.141592653589793/180.;
        int k=G::direction(float(cos(r)),float(sin(r)));
        assert(k==(d<15?1:d<65?5:d<115?2:d<165?4:d<225?3:d<315?0:1));counts[k]++;
    }
    for(int i=0;i<6;i++)assert(counts[i]==(i==0?900:(i==1||i==3)?600:500));
    puts("3600 directions, 6 sectors, cancel, dead zone, mouse, direct and stick OK");
}
