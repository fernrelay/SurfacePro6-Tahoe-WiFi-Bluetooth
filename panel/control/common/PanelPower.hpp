// Fixed surface_aggregator TMP performance profile protocol, P1.
// Independent state machine. Called only inside the serial hub's work loop gate.
#ifndef SP6_PANEL_POWER_HPP
#define SP6_PANEL_POWER_HPP
namespace sp6 {
enum Mode : unsigned { Query=0, Ordinary=1, Saver=2, Fast=4, Renew=5 };
enum Step : unsigned { Rest=0, Read=1, Settle=2, Verify=3, Reverting=4 };
enum Fault : unsigned { OK=0, Transport=1, Malformed=2, Mismatch=3, Offline=4, Expired=5, Unknown=6 };
struct Power {
    unsigned observed=0, original=0, target=0, command=0, ticket=0, changes=0;
    Step phase=Rest;
    Fault fault=OK;
    bool altered=false, online=false;
    unsigned short request=0;
    unsigned long long last=0, deadline=0;
    static bool legal(unsigned op) {
        return op==Query || op==Ordinary || op==Saver || op==Fast || op==Renew;
    }
    static bool known(unsigned v) { return v>=1 && v<=4; }
    static unsigned parse(const unsigned char* b, unsigned len) {
        return b && len==8 && !b[1] && !b[2] && !b[3] && known(b[0]) ? b[0] : 0;
    }
    template<class Bus>
    void done(Bus& bus, Fault f) {
        phase=Rest; request=0; fault=f; deadline=0;
        if(altered) {
            deadline=bus.now()+60000;
            bus.arm(60000);
        } else bus.arm(0);
        ++ticket; bus.publish();
    }
    template<class Bus>
    void fail(Bus& bus, Fault f) {
        request=0; observed=0;
        if(altered && known(original) && phase!=Reverting) {
            fault=f; target=original; phase=Reverting;
            if(bus.write(original)) {
                deadline=bus.now()+220; bus.arm(220); bus.publish(); return;
            }
        }
        done(bus,f);
    }
    template<class Bus>
    void ask(Bus& bus) {
        request=bus.read();
        if(!request) { fail(bus,Transport); return; }
        deadline=bus.now()+650; bus.arm(650); bus.publish();
    }
    template<class Bus>
    bool begin(Bus& bus, unsigned op) {
        if(!online || !legal(op) || phase!=Rest) return false;
        const auto t=bus.now();
        if(op==Renew) {
            if(!altered || !observed || observed!=target || fault!=OK) return false;
            if(t>=deadline) return false;
            deadline=t+60000; bus.arm(60000); return true;
        }
        if(op!=Ordinary && last && (t<last || t-last<350)) return false;
        if(op==Ordinary && !altered && last && t-last<350) return false;
        last=t;
        command=op; target=0; fault=OK; phase=Read; ask(bus);
        return true;
    }
    template<class Bus>
    void reply(Bus& bus, unsigned short id, const unsigned char* bytes, unsigned len) {
        if(!online || !request || request!=id) return;
        request=0;
        const unsigned value=parse(bytes,len);
        if(!value) { fail(bus,Malformed); return; }
        observed=value;
        if(!original) original=value;
        if(phase==Read) {
            if(command==Query) {
                if(value==original) altered=false;
                if(altered) target=value;
                done(bus,OK); return;
            }
            target=command==Ordinary?original:command;
            if(target==value) {
                altered=value!=original;
                done(bus,OK); return;
            }
            if(!bus.write(target)) { fail(bus,Transport); return; }
            ++changes; altered=true; observed=0; phase=Settle;
            deadline=bus.now()+220; bus.arm(220); bus.publish();
        } else if(phase==Verify || phase==Reverting) {
            if(value==original) altered=false;
            if(value!=target) {
                if(phase==Reverting || !altered) done(bus,Mismatch);
                else fail(bus,Mismatch);
                return;
            }
            done(bus,phase==Reverting?fault:OK);
        }
    }
    template<class Bus>
    void fire(Bus& bus) {
        if(!online || !deadline) return;
        const auto t=bus.now();
        if(t<deadline) { bus.arm((unsigned)(deadline-t)); return; }
        if(phase==Rest) {
            if(altered) fail(bus,Expired);
            return;
        }
        if(phase==Settle) {phase=Verify; ask(bus); return;}
        if(phase==Reverting && !request) { ask(bus); return; }
        fail(bus,Transport);
    }
    template<class Bus>
    void suspend(Bus& bus) {
        if(!online) return;
        request=0; bus.arm(0);
        if(altered && known(original)) bus.write(original);
        deadline=0; online=false; observed=0; phase=Rest;
        last=0; target=0; fault=Offline;
        bus.publish();
    }
    template<class Bus>
    void resume(Bus& bus) {
        online=true; fault=Unknown;
        if(altered && original) begin(bus,Ordinary);
        else bus.publish();
    }
};
}
#endif
