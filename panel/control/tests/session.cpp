#include "../common/SessionPolicy.hpp"
#include "../common/LockKey.hpp"
#include <cassert>
#include <climits>
#include <cmath>
#include <cstdio>
#include <random>
using namespace p11;

static void keySession(){
    sp6::LockKey key;
    for(unsigned i=1;i<=9;i++){
        assert(!key.press(1,1000*i));assert(key.press(1,1000*i+100));
    }
    assert(key.irq==18 && key.taps==9);
    LockRelay r;
    r.pause(10,.2);
    assert(!r.sample(10,true,key.taps,true));
    assert(!r.sample(10.16,true,key.taps,true));
    assert(!key.press(1,10300));assert(key.press(1,10400));
    assert(!r.sample(10.48,true,key.taps,true));
    assert(!r.sample(10.53,true,key.taps,true));
    assert(r.sample(10.64,true,key.taps,true));
    assert(!r.sample(10.80,true,key.taps,true));
    assert(!r.sample(10.96,true,11,true)); // debounce
    assert(!r.sample(11.12,true,11,true));
    assert(!r.sample(11.28,true,12,false));
    assert(!r.sample(11.44,true,12,true));
    assert(!r.sample(11.6,true,12,true));
    assert(!r.sample(15,true,13,true)); // suspended runloop
    assert(!r.sample(15.16,true,13,true));
    assert(!r.sample(15.32,true,14,true));
    assert(!r.sample(15.48,false,0,true));
    assert(!r.sample(15.64,true,14,true));
    assert(!r.sample(15.8,true,16,true)); // >1 event
    assert(!r.sample(15.96,true,16,true));
    assert(!r.sample(16.12,true,17,true));
    assert(!r.sample(16.28,true,17,false)); // already locked
    assert(!r.sample(16.44,true,17,true));
    assert(!r.sample(16.60,true,UINT_MAX,true));
    assert(!r.sample(16.76,true,0,true));
    assert(!r.sample(16.92,true,1,true));
    assert(!r.sample(18.1,true,1,true)); // stale pending
    assert(!r.sample(18.26,true,2,true));r.pause(18.27);
    assert(!r.sample(18.42,true,2,true));
    assert(!r.sample(18.58,true,3,true));
    assert(!r.sample(18.74,true,3,true));
    assert(!r.sample(19.20,true,4,true));
    assert(r.sample(19.36,true,4,true));
    assert(!r.sample(1,true,1,true));
    unsigned events=0;
    std::mt19937 rnd(211);
    for(unsigned n=0;n<10000;n++){
        double now=10+n*3;
        r.pause(now,.2); unsigned c=rnd() & 0xffff;
        bool send=rnd()&1;
        assert(!r.sample(now,true,c,true));
        assert(!r.sample(now+.45,true,c+1,true));
        bool sent=r.sample(now+.61,send,c+1,send);
        assert(sent==send);events+=sent;
        assert(!r.sample(now+.77,true,c+1,true));
    }
    assert(events>4000 && events<6000);
    std::printf("Lock relay: 18 edges / 9 historical taps ignored, new press once, 10000 cycles OK (%u relayed)\n",events);
}

struct IO {
    static inline bool available=true,accept=true,defer=false;
    static inline float x=0,queued=-1;
    static inline unsigned device=42,writes=0;
    unsigned id=0;
    bool open(float& v){id=device;return available&&id&&read(v);}
    bool read(float& v){v=x;return available&&Shade::valid(v);}
    bool write(float v){
        assert(available&&id==device&&Shade::valid(v));
        ++writes;if(!accept)return false;
        if(defer)queued=v;else x=v;return true;
    }
    static void reset(float v){
        device=42;writes=0;available=accept=true;defer=false;x=v;queued=-1;
    }
};
struct Store {
    static inline Shade record;
    static void load(Shade& s){s=record;}
    static void store(const Shade& s){record=s;}
};
using LampControl=LightSession<IO,Store>;
static void lampSession(){
    IO::reset(.75f);LampControl l;
    l.step(true,false,1);assert(IO::writes==0);
    l.step(true,true,2);assert(l.state==Lamp::Waiting && Store::record.active);
    assert(Shade::close(IO::x,.6f));
    l.step(true,true,2.8);assert(l.state==Lamp::Set);
    l.step(true,true,10);assert(IO::writes==1);
    l.step(false,false,11);assert(IO::writes==1);
    l.step(false,true,12);assert(l.state==Lamp::Restored&&IO::writes==2);
    assert(IO::x==.75f&&!Store::record.active);
    l.step(true,true,13);IO::x=.51f;l.leave(13.2);
    assert(l.state==Lamp::Manual&&IO::x==.51f&&!Store::record.active);
    l.step(true,true,14);l.step(true,true,15);
    IO::x=.95f;l.step(true,true,18);assert(l.state==Lamp::Manual);
    l.leave(19);assert(IO::x==.95f);
    l.step(true,true,20);assert(Store::record.active);
    // A logout does no synchronous brightness I/O. Next launch owns the receipt.
    LampControl fresh;fresh.load();IO::device=77;const unsigned count=IO::writes;
    fresh.step(false,true,21);assert(IO::writes==count&&Store::record.active);
    IO::device=42;fresh.step(false,true,28);assert(!Store::record.active&&IO::x==.95f);
    IO::reset(.2f);fresh.step(true,true,29);assert(fresh.state==Lamp::Low&&!IO::writes);
    fresh.leave(30);
    IO::reset(.72f);IO::available=false;
    fresh.step(true,true,31);assert(fresh.state==Lamp::Denied&&!IO::writes);
    fresh.leave(32);IO::available=true;IO::accept=false;
    fresh.step(true,true,33);assert(fresh.state==Lamp::Denied&&!Store::record.active&&IO::x==.72f);
    fresh.leave(34);IO::accept=true;IO::defer=true;
    fresh.step(true,true,35);fresh.step(true,true,35.7);assert(fresh.state==Lamp::Waiting);
    IO::x=IO::queued;fresh.step(true,true,36.5);assert(fresh.state==Lamp::Set);
    fresh.leave(36.6);assert(fresh.state==Lamp::Waiting);
    IO::x=IO::queued;fresh.step(false,true,37.6);assert(fresh.state==Lamp::Restored&&IO::x==.72f);
    IO::reset(.81f);fresh.step(true,true,39);IO::accept=false;
    for(int k=0;k<80;++k)fresh.step(false,true,40+k);
    assert(IO::writes==3&&fresh.state==Lamp::Denied&&Store::record.active);
    IO::accept=true;LampControl again;again.load();again.leave(121);
    assert(IO::x==.81f&&!Store::record.active);
    assert(!Shade::valid(NAN) && Shade::dimmed(-1)<0 && Shade::dimmed(1.2f)<0);
    for(unsigned i=0;i<=10000;++i){
        float start=i*.0001f;IO::reset(start);LampControl c;
        c.step(true,true,0);c.step(true,true,1);
        assert(IO::x<=start && (IO::x>=.32f || IO::x==start));
        assert(IO::writes<=1);c.leave(2);assert(IO::x==start);
        assert(!Store::record.active&&IO::writes<=2);
    }
    puts("Backlight: 10001 levels, manual changes, different screen, denied/deferred I/O, relaunch OK");
}
static void powerSession(){
    for(auto source:{AC,Unknown,Battery})for(unsigned base=1;base<=4;++base){
        Plan p;p.supply(source);p.select(sp6::Saver);
        assert(p.manual && p.wantsSaver() && p.soft()==(source!=Battery));
        assert(p.goal()==(source==Battery?sp6::Saver:sp6::Ordinary));
        p.transition(true,base,4);p.transition(false,base,1);
        assert(!p.away&&!p.restore&&p.manual);
        p.rejectedSaver();assert(p.goal()==sp6::Ordinary);
        assert(Plan::at(p.goal(),base,base));
        p.supply(AC);assert(p.soft());p.supply(Battery);assert(!p.soft());
        p.select(sp6::Ordinary);assert(!p.wantsSaver()&&!p.restore);
        p.supply(AC);p.transition(true,base,4);assert(p.soft() && p.away);
        p.transition(true,base,base);p.transition(false,base,base);
        assert(!p.wantsSaver()&&p.back(true)==sp6::Ordinary);
        assert(p.back(false)==(base==4?sp6::Ordinary:sp6::Fast));
        p.clear();assert(!p.back(false));p.transition(true,0,0);assert(!p.wantsSaver());
    }
    Plan p;p.supply(Battery);p.transition(true,1,4);
    assert(p.goal()==sp6::Saver);p.rejectedSaver();assert(p.goal()==sp6::Ordinary);
    p.transition(false,1,1);assert(p.back(false)==sp6::Fast);
    p.clear();p.supply(AC);p.select(sp6::Saver);p.supply(Battery);
    assert(!p.soft());p.supply(AC);assert(p.soft());
    assert(!Plan::at(0,1,1)&&!Plan::at(1,0,1)&&!Plan::at(2,1,0));
    puts("Supply, fallback, lock restoration, heat guards and mode matrix OK");
}
int main(){keySession();powerSession();lampSession();}
