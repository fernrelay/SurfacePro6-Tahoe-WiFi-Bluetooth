/*
 * App disappearance from every P1 power request phase. This uses the exact
 * pre-existing driver header. No platform APIs, privilege or hardware I/O.
 */
#include "../common/PanelPower.hpp"
#include <cassert>
#include <cstdio>
#include <initializer_list>
using namespace sp6;
struct Bus {
    unsigned long long stamp=1000;
    unsigned initial=1,value=1,writeCount=0,timer=0;
    bool dropWrites=false;
    unsigned long long restoredAt=0;
    unsigned short id=7;
    unsigned long long now(){return stamp;}
    unsigned short read(){return ++id;}
    bool write(unsigned v){assert(Power::known(v));if(dropWrites)return false;value=v;++writeCount;
        if(v==initial&&!restoredAt)restoredAt=stamp;
        return true;}
    void arm(unsigned t){timer=t;}
    void publish(){}
    void reply(Power& p){
        unsigned char data[8]={static_cast<unsigned char>(value),0,0,0,0,0,0,0};
        assert(p.request==id && timer);
        stamp+=2;p.reply(*this,id,data,8);
    }
    void fire(Power& p){
        assert(timer&&p.deadline);stamp+=timer;p.fire(*this);
    }
    void setup(Power& p,unsigned base){
        value=initial=base;p.resume(*this);assert(p.begin(*this,Query));reply(p);
        assert(p.original==base && p.observed==value && !p.altered && !timer);
        stamp+=800;
    }
    void arrive(Power& p,Step location,unsigned mode){
        if(location==Rest) {
            assert(p.begin(*this,mode));reply(p);fire(p);reply(p);
            assert(p.altered&&timer==60000&&p.phase==Rest);
            stamp+=4000;assert(p.begin(*this,Renew));
            return;
        }
        assert(p.begin(*this,mode));
        if(location==Read)return;
        reply(p);if(location==Settle)return;
        fire(p);if(location==Verify)return;
        assert(location==Reverting);fire(p);assert(p.phase==Reverting);
    }
    // No more calls from an application; only hardware completions/timeouts.
    void drain(Power& p,unsigned loss){
        unsigned limit=0;
        auto start=stamp;
        while(timer&&limit<20){
            ++limit;
            if(p.request){
                if(loss&1)fire(p);else reply(p);
                loss>>=1;
            }else fire(p);
        }
        // The first restore must not be postponed for lost confirmations.
        // A lost readback of the restore, however, leaves altered true:
        // the driver reissues the same value at the next lease expiry.
        assert(limit>0&&limit<20);
        if(writeCount)assert(restoredAt && restoredAt<=start+61500);
        assert(stamp-start<310000);
        assert(p.phase==Rest && !timer && !p.request && !p.altered);
        assert(value==initial && writeCount<=6);
    }
};
int main(){
    unsigned checks=0,offline=0, retried=0,failed=0;
    for(unsigned base:{1u,2u,3u,4u})for(unsigned mode:{2u,4u}){
        if(mode==base)continue;
        for(Step where:{Rest,Read,Settle,Verify,Reverting}){
            for(unsigned loss=0;loss<16;++loss){
                Bus b;Power p;b.setup(p,base);b.arrive(p,where,mode);
                assert(p.phase==where);b.drain(p,loss);++checks;
                retried+=b.writeCount>2;
            }
            Bus b;Power p;b.setup(p,base);b.arrive(p,where,mode);
            auto stale=b.id;
            p.suspend(b);assert(!p.online&&!p.request&&!b.timer&&b.value==base);
            unsigned char old[8]={static_cast<unsigned char>(mode)};
            p.reply(b,stale,old,8);assert(!p.observed&&!b.timer&&b.value==base);
            p.resume(b);
            if(p.request)b.reply(p);
            assert(p.online&&!p.altered&&b.value==base);++offline;
        }
        // Unavailable bus is a separate limit: there is no claim of a
        // successful reset without readback. No application callback is used.
        Bus broken;Power q;broken.setup(q,base);broken.arrive(q,Rest,mode);
        broken.dropWrites=true;
        for(int i=0;i<10;++i){
            assert(broken.timer==60000);
            broken.fire(q);
            assert(q.phase==Rest && q.altered && q.observed==0 && q.fault!=OK);
            assert(broken.value==mode && broken.timer==60000);
        }
        broken.dropWrites=false;broken.fire(q);broken.fire(q);broken.reply(q);
        assert(!q.altered&&q.observed==base&&broken.value==base&&!broken.timer);++failed;
    }
    printf("P1 driver without app, mock handles writes and drops some replies: %u timeout paths, %u suspend/wake paths, %u retried after missing restore readback, all reached initial simulated hardware value.\n",checks,offline,retried);
    printf("Unresponsive writes: %u combinations, 10 spaced failures each, no false readback, recovery after bus available.\n",failed);
}
