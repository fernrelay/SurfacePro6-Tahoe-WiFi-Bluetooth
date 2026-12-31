// P1. Freestanding shared wire format and single-contact recognizer.
// Surface Pro 6 3:2 panel. All arithmetic uses fixed-point display coordinates.
#ifndef SP6_PANEL_TOUCH_HPP
#define SP6_PANEL_TOUCH_HPP
namespace sp6 {
using U32 = unsigned int;
using U64 = unsigned long long;
struct Point { int x, y; };
enum { Full=65535, Edge=5243, Middle=32768, Far=60292,
       Magic=0x53503631, SingleScroll=1, Flip=2, RightClick=4, LockAxis=8 };
struct Config {
    U32 magic, flags, threshold, hold, speed;
    Point offset[9];
};
static_assert(sizeof(Config) == 92, "P1 settings wire format changed");
inline int cap(int x,int a,int b) { return x < a ? a : (x>b ? b:x); }
inline int mag(int x) { return x<0?-x:x; }
inline int maxOf(int x,int y) { return x>y?x:y; }
inline Config defaults() {
    return {Magic, SingleScroll | RightClick | LockAxis, 20, 330, 100, {}};
}
inline bool valid(const Config& c) {
    if (c.magic != Magic || (c.flags & ~15U) || c.threshold<10 || c.threshold>45 ||
        c.hold<200 || c.hold>600 || c.speed<35 || c.speed>200) return false;
    for (auto p:c.offset)
        if (p.x < -2400 || p.x > 2400 || p.y < -3600 || p.y > 3600) return false;
    return true;
}
inline int node(int i) { return i==0?Edge:i==1?Middle:Far; }
inline Point target(int n) { return {node(n%3),node(n/3)}; }
inline int fraction(int v,int i) {
    return cap((v-node(i))*4096 / (node(i+1)-node(i)),0,4096);
}
inline int blend(int a,int b,int t) {
    int k=a*(4096-t)+b*t;
    return (k+(k>=0?2048:-2048))/4096;
}
inline Point interp(Point a, Point b, int t) {
    return {blend(a.x,b.x,t),blend(a.y,b.y,t)};
}
inline Point shifted(const Config& c, Point p) {
    int i=p.x>Middle, j=p.y>Middle;
    int k=i+3*j, x=fraction(p.x,i), y=fraction(p.y,j);
    Point d=interp(interp(c.offset[k],c.offset[k+1],x),
                   interp(c.offset[k+3],c.offset[k+4],x),y);
    return {p.x+d.x,p.y+d.y};
}
inline Point fix(const Config& c, Point p) {
    Point q=shifted(c,p);
    return {cap(q.x,0,Full),cap(q.y,0,Full)};
}
inline Point unfix(const Config& c, Point q) {
    // Used by the app at interior targets. Does not change live settings.
    Point p=q;
    for(int n=0;n<8;n++) {
        Point v=shifted(c,p);
        p={cap(p.x+q.x-v.x,0,Full),cap(p.y+q.y-v.y,0,Full)};
    }
    return p;
}
inline int axis(long long x,long long m) {
    if (m<=0 || x<=0) return 0;
    if (x>=m) return Full;
    return (int)((x*Full + m/2)/m);
}
enum Kind { Hover, Down, Up, Menu, BeginScroll, Scroll, EndScroll };
struct Action { Kind kind; int x, y; };
struct Actions {
    Action a[4];
    int count;
    void put(Kind k,Point p) { if(count<4) a[count++]={k,p.x,p.y}; }
};
class Finger {
    enum State { Idle, Pending, Dragging, Scrolling, Suppressed };
    State state=Idle;
    U64 since=0, lastReport=0;
    unsigned samples=0;
    Point first={},tap={},last={},candidate={};
    int lock=0;
    bool over=false;
    Config cfg={};
    void scroll(Actions& o, Point p, bool start) {
        // Axis 1 is vertical. One unit represents approx. ten logical pixels.
        int dx=p.x-last.x, dy=p.y-last.y;
        if(start && (cfg.flags&LockAxis)){
            if(mag(dy)>3*mag(dx)) lock=1;
            else if(3*mag(dx)>4*mag(dy)) lock=2;
        }
        int s=(cfg.flags&Flip) ? -(int)cfg.speed : (int)cfg.speed;
        // A full traversal maps to 1368 x 912 points at the default scale.
        int x=lock==1 ? 0 : (int)((long long)dx*1368*s/1000);
        int y=lock==2 ? 0 : (int)((long long)dy*912*s/1000);
        if(start || x || y) o.put(start?BeginScroll:Scroll,{x,y});
        last=p;
    }
    void finish(Actions& o) {
        if(state==Dragging) o.put(Up,last);
        if(state==Scrolling) o.put(EndScroll,{0,0});
    }
public:
    bool idle() const {return state==Idle;}
    bool stale(U64 now) const {
        return state!=Idle && (now<lastReport || now-lastReport>1500);
    }
    Actions cancel(bool suppress=false) {
        Actions o={};
        finish(o); state=suppress?Suppressed:Idle;
        return o;
    }
    Actions lift(U64 now) {
        Actions o={};
        if(state==Pending && now>=since && !stale(now)) {
            // A very fast, deliberate flick may have only one moving sample.
            if(over && (cfg.flags&SingleScroll) && now-since<cfg.hold &&
               maxOf(mag(candidate.x-first.x),mag(candidate.y-first.y)*2/3) > (int)cfg.threshold*40) {
                state=Scrolling;
                scroll(o,candidate,true);
            } else if(now-since<12000) {
                o.put(Hover,tap);
                o.put((cfg.flags & RightClick) && now-since>=700 ? Menu:Down,tap);
                o.put(Up,tap);
            }
        }
        finish(o); state=Idle;
        return o;
    }
    Actions update(Point raw, U64 now, const Config& c) {
        Actions o={};
        if(stale(now)) return cancel(true);
        lastReport=now;
        if(state==Suppressed) return o;
        if(state==Idle) {
            cfg=valid(c)?c:defaults();
            tap=last=first=raw; samples=1; over=false;
            since=now; lock=0; state=Pending;
            o.put(Hover,first);
            return o;
        }
        if(now<since) return cancel(true);
        if(state==Scrolling) { scroll(o,raw,false); return o; }
        if(state==Dragging) {
            if(mag(raw.x-last.x)+mag(raw.y-last.y)>20) {
                o.put(Down,raw); last=raw;
            }
            return o;
        }
        int dx=raw.x-first.x, dy=(raw.y-first.y)*2/3;
        int r=(int)cfg.threshold*25; // 25 horizontal units per 0.1 mm
        long long d=(long long)dx*dx+(long long)dy*dy;
        if(d<=(long long)r*r) {
            over=false;
            // Average early stable contact samples. Never use the lift coordinates.
            if(samples<7 && now-since<85 && d*4<=3LL*r*r) {
                tap={(int)(tap.x*samples+raw.x)/(int)(samples+1),
                     (int)(tap.y*samples+raw.y)/(int)(samples+1)};
                samples++;
            }
            return o;
        }
        if(!over && d<4LL*r*r) { over=true; candidate=raw; return o; }
        if(!(cfg.flags&SingleScroll) || now-since>=cfg.hold) {
            state=Dragging; last=raw; o.put(Down,tap); o.put(Down,raw);
        } else {
            state=Scrolling; scroll(o,raw,true);
        }
        return o;
    }
};
}
#endif
