#pragma once
// User-space decisions only. The USB P1 drivers keep their original ABI.
#include "PanelPower.hpp"
namespace p11 {
enum class Lamp {None, Set, Low, Manual, Denied, Waiting, Restored};
struct LockRelay {
    unsigned count=0;
    double last=0, due=0, settle=0;
    bool seeded=false;
    void pause(double now,double seconds=0.75) {
        last=now; due=0; settle=now+seconds; seeded=false;
    }
    // Do not replay events at launch, on reconnect, after a long scheduling gap,
    // on session transitions or when already in the lock UI.
    bool sample(double now, bool valid, unsigned current,bool awake) {
        if(!valid||!awake) {seeded=false; due=0;return false;}
        if(!seeded || now<last || now-last>1.25 || current<count) {
            seeded=true;count=current;last=now;due=0;return false;
        }
        last=now;
        if(current!=count) {
            unsigned delta=current-count;count=current;
            due=(delta==1 && now>=settle)?now+0.11:0;
            return false;
        }
        if(!due||now<due)return false;
        bool fresh=now-due<=0.85 && now>=settle;
        due=0;
        if(fresh)settle=now+1.85;
        return fresh;
    }
};
// Shared between a manual switch to Saver and a temporary lock transition.
// Restore only if the brightness still agrees with our write. Never raise
// a low starting value, revisit a different display, or undo a manual change.
struct Shade {
    unsigned display=0;
    float original=-1, target=-1;
    bool active=false;
    static bool valid(float x){return x>=0.f && x<=1.f;}
    static float dimmed(float x) {
        if(!valid(x))return -1;
        if(x<=.32f)return x;
        float y=x*.80f;
        return y<.32f?.32f:y;
    }
    static bool close(float x,float y) {
        return valid(x)&&valid(y)&&x-y<.022f&&y-x<.022f;
    }
    bool save(unsigned id,float from,float to) {
        if(!id||!valid(from)||!valid(to)||from-to<.025f||active)return false;
        display=id;original=from;target=to;active=true;return true;
    }
    bool ours(unsigned id,float x)const{return active&&display==id&&close(x,target);}
    void forget(){*this=Shade{};}
};
enum Source : unsigned {Unknown=0, AC=1, Battery=2};
enum Cause : unsigned {Manual=0, Idle=1, Restore=2, Protect=3, Fallback=4, Follow=5};
struct Plan {
    bool manual=false, away=false, refused=false, rejected=false;
    unsigned restore=0;
    Source source=Unknown;
    bool wantsSaver()const {return manual||away;}
    bool soft()const{return wantsSaver() && (source!=Battery || refused);}
    unsigned goal() const {return soft()?sp6::Ordinary:sp6::Saver;}
    void supply(Source now) {
        if(source!=now) {
            if(now==AC)refused=false;
            source=now;rejected=false;
        }
    }
    void select(unsigned mode) {
        restore=0;away=false;manual=(mode==sp6::Saver);
        rejected=false;
    }
    void rejectedSaver() {if(source==Battery)refused=true;}
    void clear() {manual=false;away=false;restore=0;rejected=false;}
    // A user-selected saver remains selected across locking and unlocking.
    void transition(bool idle, unsigned base, unsigned actual) {
        if(idle && !away && !manual && base && actual) {
            if(!restore)restore=(actual==sp6::Fast && actual!=base)?sp6::Fast:
                (actual==sp6::Saver && actual!=base)?sp6::Saver:sp6::Ordinary;
            away=true;rejected=false;
        } else if(!idle&&away) {
            away=false;rejected=false;
        }
    }
    unsigned back(bool hot) const{
        if(restore==sp6::Fast && hot)return sp6::Ordinary;
        if(restore==sp6::Saver && (source!=Battery||refused))return sp6::Ordinary;
        return restore;
    }
    static bool at(unsigned goal,unsigned base,unsigned current) {
        return base && current && goal && (goal==sp6::Ordinary?base:goal)==current;
    }
};
#include "LightSession.inc"
}
