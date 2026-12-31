#ifndef SP6_CALIBRATION_HPP
#define SP6_CALIBRATION_HPP
#include "PanelTouch.hpp"
#include <cmath>
namespace sp6 {
inline double mm(Point a,Point b) {
    return std::hypot((a.x-b.x)*260.0/Full,(a.y-b.y)*173.33/Full);
}
inline bool calibrated(const Config& cfg) {
    for(auto p:cfg.offset) if(p.x || p.y) return true;
    return false;
}
class Calibration {
    Config active;
    Point raw[13]={};
    int total=0;
    void estimate() {
        trial=active;
        Point delta[9]={};
        for(int i=0;i<9;i++) {
            auto p=target(i);
            delta[i]={p.x-raw[i].x,p.y-raw[i].y};
        }
        // Two residual passes improve a bilinear fit at displaced knots.
        // A small neighbourhood average damps fingertip placement noise.
        for(int i=0;i<9;i++) {
            int n=0,x=0,y=0;
            for(int j=0;j<9;j++) {
                if(mag(i/3-j/3)+mag(i%3-j%3)!=1) continue;
                ++n; x+=delta[j].x; y+=delta[j].y;
            }
            trial.offset[i]={(delta[i].x*5+x/n)/6,(delta[i].y*5+y/n)/6};
        }
        Point aim[9];
        for(int i=0;i<9;i++) aim[i]=trial.offset[i];
        for(int pass=0;pass<2;pass++) for(int i=0;i<9;i++) {
            auto q=shifted(trial,raw[i]); auto& d=trial.offset[i];
            d={cap(d.x+raw[i].x+aim[i].x-q.x,-2400,2400),
               cap(d.y+raw[i].y+aim[i].y-q.y,-3600,3600)};
        }
    }
public:
    Config trial;
    explicit Calibration(const Config& cfg):active(cfg),trial(cfg){}
    int count() const {return total;}
    bool complete() const {return total==13;}
    Point next() const {
        // Snake order, four held-out targets. None are on window controls.
        const int sequence[9]={0,1,2,5,4,3,6,7,8};
        const Point check[4]={{13762,17694},{48496,13107},{53739,47841},{18350,50462}};
        return total<9 ? target(sequence[total]) : total<13?check[total-9]:Point{0,0};
    }
    void undo() { if(total) --total; }
    void reset() {total=0;trial=active;}
    bool collect(Point observed) {
        if(complete()) return false;
        const int sequence[9]={0,1,2,5,4,3,6,7,8};
        Point wanted=next();
        Point r=unfix(active,observed);
        if(mm(r,wanted)>9.2 || mag(r.x-wanted.x)>2400 || mag(r.y-wanted.y)>3600) return false;
        raw[total<9?sequence[total]:total]=r;
        if(++total==9) estimate();
        return true;
    }
    struct Result {double oldMean,newMean,worst; bool ok;};
    Result evaluate() const {
        Result z={};
        if(!complete() || !valid(trial)) return z;
        for(int n=9;n<13;n++) {
            auto probe=*this; probe.total=n;
            auto p=probe.next();
            z.oldMean+=mm(fix(active,raw[n]),p)/4;
            double d=mm(fix(trial,raw[n]),p);
            z.newMean+=d/4;
            if(d>z.worst) z.worst=d;
        }
        z.ok=z.worst<=4.5 && z.newMean<=2.8 && z.newMean<=z.oldMean+0.15;
        return z;
    }
};
}
#endif
