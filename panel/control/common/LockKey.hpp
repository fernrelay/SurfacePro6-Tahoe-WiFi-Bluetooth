#ifndef SP6_LOCK_KEY_HPP
#define SP6_LOCK_KEY_HPP
namespace sp6 {
// MSHW0040 pin 0x70 reports both edges. The GPIO state read is unreliable.
// An even interrupt count can contain both edges of a single short tap.
struct LockKey {
    using Time=unsigned long long;
    Time down=0,sent=0;
    bool active=false;
    unsigned irq=0,taps=0,holds=0;
    void reset(){active=false;down=0;sent=0;}
    bool press(unsigned count,Time now) {
        if(!count)return false;
        irq+=count;
        if(sent && now>=sent && now-sent<260){ active=false; return false; }
        if(active && (now<down || now-down>6000)) active=false;
        if(!active && count%2) {down=now;active=true;return false;}
        if(active && !(count%2))return false;
        active=false;
        if(count%2 && now-down>=900) {++holds;return false;}
        if(count%2 && now-down<14)return false;
        sent=now;++taps;
        return true;
    }
};
// Settle outstanding requests before switching on screen transitions.
// A display wake takes precedence over a same-session lock event.
struct Standby {
    bool enabled=true, dim=false, sleeping=false, locked=false, lowered=false, returning=false;
    unsigned restore=1;
    bool want()const{return enabled&&(dim||locked);}
    void sleepScreen(){dim=true;}
    void lock(){locked=true;}
    void wakeScreen(){dim=false;locked=false;}
    void unlock(){locked=false;dim=false;}
    void sleep(){sleeping=true;}
    void wake(){sleeping=false;wakeScreen();}
    void abandon(){lowered=false;returning=false;restore=1;}
    unsigned next(unsigned base,unsigned observed,bool hotter,bool busy) {
        if(busy||!base||!observed||sleeping)return 0;
        if(want()){
            if(observed==2) return 0;
            if(!lowered) {
                restore=observed==base?1:observed==4?4:1;
                lowered=true;
            }
            returning=false;
            return 2;
        }
        if(lowered) {
            if(hotter && restore==4)restore=1;
            if(observed==(restore==1?base:restore)){abandon();return 0;}
            returning=true;
            return restore;
        }
        if(hotter && observed==4 && observed!=base)return 1;
        return 0;
    }
};
}
#endif
