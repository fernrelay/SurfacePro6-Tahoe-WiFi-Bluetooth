#include "../common/Calibration.hpp"
#include "../common/PanelPower.hpp"
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>
using namespace sp6;
static auto cfg=defaults();
static Point center{Middle,Middle};
static void gestures() {
    assert(axis(32768,32767)==65535 && axis(18,0)==0 && axis(-1,100)==0);
    assert(valid(cfg) && !calibrated(cfg));
    Config other=cfg;
    other.magic=0; assert(!valid(other));
    other=cfg; other.offset[6].y=-3601; assert(!valid(other));
    Finger f;
    auto start=[&](){auto a=f.update(center,100,cfg); assert(a.count==1 && a.a[0].kind==Hover);};
    start();
    for(int k=0;k<5;k++) assert(!f.update({Middle+k*9,Middle-k*5},110+10*k,cfg).count);
    auto o=f.lift(200); assert(o.count==3 && o.a[1].kind==Down && o.a[2].kind==Up);
    assert(o.a[1].x==o.a[2].x && o.a[1].x>Middle && o.a[1].x<Middle+25);
    assert(f.lift(300).count==0);
    start(); o=f.lift(900);assert(o.count==3 && o.a[1].kind==Menu);
    start();assert(f.stale(1601) && !f.lift(1601).count);
    start();o=f.update({Middle+1650,Middle},460,cfg);assert(o.count==2);
    assert(!f.stale(1960) && f.stale(1961));
    o=f.update(center,1961,cfg);assert(o.count==1 && o.a[0].kind==Up);
    assert(!f.lift(1970).count);
    start();assert(!f.stale(300)); o=f.lift(300);assert(o.a[1].kind==Down);
    start();
    assert(!f.update({Middle,Middle+800},130,cfg).count);
    o=f.update({Middle-20,Middle+1010},144,cfg);
    assert(o.count==1 && o.a[0].kind==BeginScroll && o.a[0].x==0 && o.a[0].y>0);
    o=f.update({Middle-300,Middle+1250},159,cfg);
    assert(o.count==1 && o.a[0].kind==Scroll && o.a[0].x==0);
    o=f.lift(177); assert(o.count==1 && o.a[0].kind==EndScroll);
    start(); o=f.update({Middle+1900,Middle},500,cfg);
    assert(o.count==2 && o.a[0].kind==Down && o.a[0].x==Middle && o.a[1].kind==Down);
    o=f.cancel(true); assert(o.count==1 && o.a[0].kind==Up);
    assert(!f.update(center,600,cfg).count && !f.lift(850).count);
    start(); assert(!f.cancel(true).count && !f.lift(120).count);
    cfg.flags^=SingleScroll;start();o=f.update({Middle,Middle-2000},125,cfg);
    assert(o.count==2 && o.a[0].kind==Down); assert(f.lift(130).a[0].kind==Up);cfg=defaults();
    cfg.flags|=Flip; start();o=f.update({Middle+1900,Middle},180,cfg);assert(o.a[0].x<0 && !o.a[0].y);
    assert(f.cancel().a[0].kind==EndScroll);cfg=defaults();
    start();assert(f.update(center,40,cfg).count==0); assert(!f.lift(60).count);
    start();assert(!f.lift(18000).count);
    puts("tap, jitter, long press, drag, scroll phases, invert, multitouch cancellation: PASS");
}
static void randomized() {
    std::mt19937 rng(0x8897);
    for(int i=0;i<25000;i++) {
        Config c=cfg;
        for(auto& p:c.offset) p={(int)(rng()%4801)-2400,(int)(rng()%7201)-3600};
        c.hold=200+rng()%401; c.flags=rng()%16; c.threshold=10+rng()%36; c.speed=35+rng()%166;
        assert(valid(c));
        Finger f;
        bool pressed=false,scroll=false;
        auto inspect=[&](Actions v) {
            assert(v.count>=0&&v.count<=4);
            for(int j=0;j<v.count;j++) {
                auto a=v.a[j];
                if(a.kind<BeginScroll) {
                    assert(a.x>=0 && a.y>=0 && a.x<=Full && a.y<=Full && !scroll);
                    if(a.kind==Down || a.kind==Menu) pressed=true;
                    if(a.kind==Up) {assert(pressed);pressed=false;}
                } else {
                    assert(!pressed);
                    if(a.kind==BeginScroll) { assert(!scroll);scroll=true; }
                    else assert(scroll);
                    if(a.kind==EndScroll) scroll=false;
                }
            }
        };
        for(unsigned n=0;n<34;n++) {
            Point p{(int)(rng()%65536),(int)(rng()%65536)};
            Point v=fix(c,p);
            if(v.x>0&&v.y>0&&v.x<Full&&v.y<Full) {
                auto q=unfix(c,v);
                assert(mag(p.x-q.x)<=4 && mag(p.y-q.y)<=4);
            }
            if(n%10==8) inspect(f.cancel((rng()&1)!=0));
            else if(n%12==9) inspect(f.lift(n*100));
            else inspect(f.update(v,100ULL*n,c));
        }
        inspect(f.lift(4400)); assert(!pressed && !scroll && f.idle());
    }
    puts("850000 contact samples with extreme settings and calibration inversion: PASS");
}
static void calibration() {
    for(int variant=0;variant<3;variant++) {
        Calibration m(cfg);
        assert(!m.collect({60000,30000}) && !m.count());
        for(int n=0;n<13;n++) {
            Point p=m.next();
            int x=variant==0?440:variant==1?300+(p.x-Middle)/100: n<9?1020:0;
            int y=variant==0?-730:variant==1?-420-(p.y-Middle)/60:0;
            Point raw{p.x+x,p.y+y};
            if(n==4 || n==11){ assert(m.collect(raw));m.undo(); }
            assert(m.count()==n && m.collect(raw));
        }
        auto e=m.evaluate(); assert(m.complete() && !m.collect(center));
        if(variant<2) {
            assert(e.ok && e.newMean<0.35 && e.newMean<e.oldMean);
            Calibration second(m.trial);
            for(int n=0;n<13;n++) {
                auto a=second.next();
                assert(second.collect(fix(m.trial,{a.x+110,a.y-90})));
            }
            assert(second.evaluate().ok && second.evaluate().newMean<0.04);
        } else assert(!e.ok);
        printf("calibration %d: %.2f -> %.2f mm, save %s\n",variant,e.oldMean,e.newMean,e.ok?"YES":"NO");
        m.reset(); assert(m.count()==0);
    }
}
struct Fake {
    U64 time=1000; unsigned short id=21;
    bool allow=true;
    unsigned timer=0;
    std::vector<unsigned> writes;
    U64 now() {return time;}
    unsigned short read(){return allow?++id:0;}
    bool write(unsigned v){ assert(v>=1&&v<=4); if(!allow)return false;writes.push_back(v);return true; }
    void arm(unsigned t){timer=t;}
    void publish(){}
    void answer(Power& p,unsigned value,unsigned n=8){
        unsigned char b[8]={(unsigned char)value,0,0,0,4,3,2,1};
        p.reply(*this,id,b,n);
    }
    void fire(Power& p){time+=timer;p.fire(*this);}
};
static void power() {
    Fake b; Power p;
    assert(!p.begin(b,Fast));p.resume(b);
    assert(p.online && b.writes.empty() && !p.original);
    assert(!p.begin(b,3) && !p.begin(b,100) && !p.begin(b,101) && !p.begin(b,Renew));
    assert(p.begin(b,Query));b.answer(p,3,7);
    assert(p.fault==Malformed && !p.original && b.writes.empty());
    b.time+=1000;assert(p.begin(b,Fast));b.answer(p,0);
    assert(p.fault==Malformed && !p.observed && b.writes.empty());
    b.time+=1000;assert(p.begin(b,Query));b.answer(p,3);
    assert(p.original==3 && p.observed==3 && b.writes.empty());
    b.time+=500;assert(p.begin(b,Fast)&& !p.begin(b,Query));b.answer(p,3);
    assert(p.phase==Settle && p.observed==0 && b.writes.back()==4);
    b.fire(p); assert(p.phase==Verify);
    unsigned char ok[8]={4};p.reply(b,b.id-1,ok,8);assert(!p.observed);
    b.answer(p,4);assert(p.observed==4 && p.fault==OK && p.altered);
    b.time+=20000;assert(p.begin(b,Renew));assert(b.timer==60000);
    b.fire(p);assert(p.phase==Reverting && b.writes.back()==3);b.fire(p);b.answer(p,3);
    assert(!p.altered && p.observed==3 && p.fault==Expired && !b.timer);
    assert(p.begin(b,Saver));b.answer(p,3);b.fire(p);b.answer(p,2);assert(p.altered && p.observed==2);
    assert(p.begin(b,Ordinary));b.answer(p,2);b.fire(p);b.answer(p,3);
    assert(!p.altered && p.observed==3 && b.writes.back()==3);
    b.time+=2000;assert(p.begin(b,Fast));b.answer(p,3);b.fire(p);b.fire(p);
    assert(p.phase==Reverting && b.writes.back()==3);b.fire(p);b.answer(p,3);
    assert(p.fault==Transport && !p.altered);
    b.time+=2000;assert(p.begin(b,Fast));b.answer(p,3);b.fire(p);b.answer(p,2);
    assert(p.phase==Reverting && b.writes.back()==3);b.fire(p);b.answer(p,3);
    assert(p.fault==Mismatch && !p.altered);
    b.time+=2000;assert(p.begin(b,Saver));b.answer(p,3);b.fire(p);b.answer(p,2);
    p.suspend(b);assert(!p.online && b.writes.back()==3 && !b.timer);
    p.resume(b);b.answer(p,3);assert(p.online && !p.altered && p.original==3);
    b.time+=2000;b.allow=false;assert(p.begin(b,Saver));assert(!p.observed && p.fault==Transport);
    for(unsigned def=1;def<=4;def++) {
        Power q;Fake a;q.resume(a);
        assert(q.begin(a,Fast));a.answer(q,def);
        if(def!=4){a.fire(q);a.answer(q,4);}
        assert(q.observed==4 && q.original==def);
        a.time+=660;assert(q.begin(a,Ordinary));a.answer(q,4);
        if(def!=4){assert(a.writes.back()==def);a.fire(q);a.answer(q,def);}
        assert(q.original==def && q.observed==def && q.fault==OK && !q.altered);
    }
    puts("TMP profiles 1..4, busy, invalid, stale, mismatch, timeout, watchdog, restoration, sleep: PASS");
}
int main(){gestures();calibration();randomized();power();}
