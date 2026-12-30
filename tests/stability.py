# SPDX-License-Identifier: GPL-2.0-only
"""Execute selected S3 code with mock IOKit callbacks and a controlled clock."""

import subprocess
import sys
from pathlib import Path


def cut(src, begin, end):
    p = src.index(begin)
    return src[p : src.index(end, p)]


def function(src, begin):
    p = src.index(begin)
    return src[p : src.index("\n}", p) + 2]


def main(root):
    hal = root / "include/HAL"
    sky = root / "AirportMarvell"
    w = (sky / "WCL/WCL.cpp").read_text()
    m = (hal / "Marvell8897.cpp").read_text()
    h = (hal / "Marvell8897.hpp").read_text()
    s = (hal / "scan.cpp").read_text()
    e = (hal / "sta_event.cpp").read_text()
    l = (hal / "link.cpp").read_text()
    tx = (hal / "sta_tx.cpp").read_text()
    rx = (hal / "sta_rx.cpp").read_text()
    q = (hal / "11n_rxreorder.cpp").read_text()
    # Statically check hot path locations, not only the unit-test doubles.
    assert "mwRxDispatch(slot.data, slot.len, slot.amsdu != 0, tid);" in q
    assert "mwRxDispatch(frame, len, amsdu, tid);" in q
    assert "hwRxDeliver(frame, sub, true, tid);" in q
    assert "mwRxDispatch(fr, pktLen, rxType == 0xE6, rxTid);" in rx
    assert "if (fSoftc.scanKeepLink && !connected) return false;" in s
    assert "ieee80211_end_scan(" not in function(s, "Marvell8897::hwRefreshTask()")
    svc = function(l, "Marvell8897::mwLinkService()")
    assert svc.rindex("IOLockUnlock(") < svc.rindex("mwChipPut(") < svc.rindex("ic_event_handler(")
    assert svc.count("hwSendCommand(") == 1
    assert "if (valid && q == MwGetLog)" in svc
    assert w.count("AirportWCL::makeBeaconUpdate(") == 1
    assert w.count("sp6ClockMs() + 30000;") == 2
    assert w.count("case 3:\n            self->sp6Record(1,") == 1
    assert "self->sp6Record(1," in cut(w, "case 3:\n            self->sp6Record(", "case 6:")
    assert w.count("return self->leaveWCLNetwork();") == 1

    test = r"""
#include <cassert>
#include <cstdio>
#include <map>
#include <string>
#include <cstring>
#include <cstdint>
#include "AirportMarvell/WCL/WCL.hpp"
using UInt32 = uint32_t;
using UInt64 = uint64_t;
using UInt8 = uint8_t;
using OSObject = void;
using IOReturn = int;
using apple80211ScanRequest = uint8_t;
#define OSDynamicCast(T, x) static_cast<T*>(x)
#define IEEE80211_ADDR_EQ(x, y) (!memcmp((x), (y), 6))
#define MWLOG(...) ((void)0)
static uint64_t clockMs = 1000;
static uint64_t sp6ClockMs(){ return clockMs; }
static uint64_t mwAbsMs(){ return clockMs; }
static uint64_t mach_absolute_time(){ return clockMs * 1000000; }
static void absolutetime_to_nanoseconds(uint64_t stamp, uint64_t* o){ *o=stamp; }
static unsigned mwStaLE16(const uint8_t *b){ return b[0] | unsigned(b[1])<<8; }
static void mwTrace(const char*) {}
enum {
 kIOReturnSuccess=0, kIOReturnNotReady=1, kIOReturnBadArgument=2, kIOReturnTimeout=3,
 kIOReturnAborted=4, kIOReturnError=5, kIOReturnBusy=6, kIOReturnUnsupported=7,
 IEEE80211_S_SCAN=1, IEEE80211_S_AUTH=2, IEEE80211_S_ASSOC=3, IEEE80211_S_RUN=4,
 IEEE80211_CHAN_MAX=255, IEEE80211_F_PSK=4, IEEE80211_F_BGSCAN=8,
 IEEE80211_F_DESBSSID=16, IEEE80211_REASON_AUTH_LEAVE=3, IFF_RUNNING=64,
 IEEE80211_F_DISABLE_BG_AUTO_CONNECT=32, IEEE80211_F_ASCAN=64, IEEE80211_EVT_SCAN_DONE=5,
 MW8897_MIN_DBM=-100, MW8897_EVT_BUF_SIZE=2048, MW_GATE_REFRESH=1, MW_GATE_TXBA=2
};
struct IOTimerEventSource {
 int ms=-1;
 void cancelTimeout(){ms=-1;}
 void setTimeoutMS(unsigned n){ms=int(n);}
};
struct BSS{bool ni_port_valid=true; unsigned char ni_rssi=52, ni_bssid[6]={4};};
struct Chan{unsigned ic_flags=0;};
struct ieee80211com {
 int ic_state=IEEE80211_S_RUN,ic_des_esslen=5,ic_flags=0,ic_deauth_reason=0;
 bool ic_wcl_join_requested=true,ic_wcl_enterprise=false;
 unsigned char ic_psk[32]={},ic_des_essid[32]={};
 bool ic_wcl_scan_requested=false,ic_wcl_scan_active=false,ic_wcl_scan_restricted=false;
 unsigned ic_wcl_scan_ssid_length=0;
 uint8_t ic_wcl_scan_ssid[32]={},ic_wcl_scan_channels[32]={};
 BSS store;
 BSS* ic_bss=&store;
 Chan ic_channels[256];
 struct {unsigned short if_flags=IFF_RUNNING;}ic_if;
 void (*ic_event_handler)(ieee80211com*,int,void*)=nullptr;
};
static void ieee80211_new_state(ieee80211com *ic, int state, int){ ic->ic_state=state; }
static void ieee80211_disable_rsn(ieee80211com*){}
static void ieee80211_disable_wep(ieee80211com*){}
struct Adapter {
 unsigned epoch=1;
 bool load=false,scan=false,closing=false;
 unsigned session()const{return epoch;}
 bool active(unsigned x)const{return x==epoch && !closing;}
 bool underLoad(uint64_t)const{return load;}
};
struct Marvell8897{
 struct {
  ieee80211com ic;
  Adapter sta;
  bool enabled=true,assocAid=true,linkLostPending=false,serviceStop=false,scanStop=false;
  bool radioDegraded=false,scanRefreshOff=false,extScanOn=true,joinPending=false;
  bool assocPending=false,refreshPending=false,scanKeepLink=false,bgScanPending=false;
  unsigned gateOwner=0,refreshWanted=0,scanDeferrals=0,bgScans=0,scanAps=0;
  unsigned retireEpoch=0, linkEvent=0, linkLostEid=0;
  uint64_t extScanHoldUntil=0;
"""
    test += cut(h, "    uint64_t sp6Tx[4]", "\n};")
    test += r"""
 } fSoftc{};
 bool lock=false, scanOK=true, blocked=false;
 unsigned cancels=0,wakes=0,sweeps=0;
 bool sp6HardwareReady()const{return fSoftc.enabled;}
 bool sp6RequestScan(){return false;}
 void mwSignalWork(){++wakes;}
 bool mwRefreshBlocked(){return blocked;}
 void mwCancelAssociation(){++cancels;}
 ieee80211com *get80211Controller(){return &fSoftc.ic;}
 unsigned mwChipTake(void*, int,int,const char*){assert(!lock);lock=true;return 1;}
 void mwChipPut(void*, unsigned){assert(lock);lock=false;}
 void hwRefreshTask();
 bool hwScan(bool){
   assert(lock && fSoftc.scanKeepLink && fSoftc.assocAid);
   fSoftc.ic.ic_flags |= IEEE80211_F_BGSCAN | IEEE80211_F_DISABLE_BG_AUTO_CONNECT;
   if(!scanOK) fSoftc.ic.ic_flags=0;
   ++sweeps;
   return scanOK;
 }
"""
    test += cut(h, "    enum { SP6_PORT_OPEN_CODE", "    void     sp6Ready();")
    test += "\n" + function((hal / "wmm.cpp").read_text(), "UInt8\nmwAc(UInt8 tid)")
    test += "\n void add(unsigned priority, unsigned frames, unsigned tid) {\n"
    test += cut(tx, "    __atomic_fetch_add(&fSoftc.sp6Tx[", "\n")
    test += cut(rx, "        __atomic_fetch_add(&fSoftc.sp6Rx[", "\n")
    test += "\n }\n void fw(unsigned eid, unsigned len, uint8_t* buf){\n"
    test += cut(e, "        if (eid == 0x031) {", "        /*\n         * Extended scan results")
    test += " }\n};\n"
    test += function(m, "bool Marvell8897::sp6BeginRefresh") + "\n"
    test += function(m, "void Marvell8897::sp6EndRefresh") + "\n"
    test += function(s, "void\nMarvell8897::hwRefreshTask()") + "\n"
    test += r"""
struct Controller {
 Marvell8897 *hw;
 Marvell8897* marvell(){return hw;}
 std::map<std::string,uint64_t> stat;
 unsigned lqm=0, aborts=0, completed=0, connect=0;
 uint64_t beacons=0;
 void setProperty(const char *k,uint64_t v,unsigned){stat[k]=v;}
 void postMessage(void*, unsigned code, const void* data, size_t n,bool){
   if(code==AirportWCL::LqmUpdate){
     assert(n==sizeof(AirportWCL::LqmBeaconUpdate));
     auto u=static_cast<const AirportWCL::LqmBeaconUpdate *>(data);
     assert(u->receivedDelta && u->beaconValid && u->snapshotValid && u->countersValid);
     ++lqm;beacons+=u->receivedDelta;
   } else if(code==AirportWCL::JoinAbortComplete) ++aborts;
   else if(code==AirportWCL::ScanDone) ++completed;
   else if(code==AirportWCL::ConnectComplete) ++connect;
   else assert(code==AirportWCL::LinkStatus);
 }
};
struct AirportMarvellSkywalkInterface {
 Controller *instance;
 Marvell8897 *fHalService;
 IOTimerEventSource st,jt,*joinTimer=&jt,*scanSource=&st;
 uint8_t joinBSSID[6]={4}, deferredJoin[4]={},wclBssInfo[256]={};
 bool joinPending=false, joinDeferred=false, scanPending=false, scanCompleted=false;
 bool scanSkipCompletion=false, wclStopping=false, portAuthorized=true, firstBeaconNotified=true;
 bool disassocIsVoluntary=false, wclLinkIndicated=true, wclBssValid=true;
 unsigned wclAssociatedBeacons=0;
 void updateWCLLinkQuality(bool=false){}
 void clearWCLPMKSA(){}
 IOReturn abortWCLJoin();
 IOReturn leaveWCLNetwork();
 void finishWCLJoin(uint16_t,uint16_t,IOReturn);
 void wclJoinTimeout(OSObject*,IOTimerEventSource*);
 void handleWCLLink(bool);
 IOReturn copyWCLTrafficCounters(void*);
 IOReturn beginWCLScan(apple80211ScanRequest *);
 void finishWCLScan(IOReturn);
 void completeWCLScan();
"""
    hdr = (sky / "AirportMarvellSkywalkInterface.hpp").read_text()
    test += cut(hdr, "    uint32_t sp6Requests =", "    void sp6HandleGated")
    test += "\n void event(int code,void *data){auto ic=fHalService->get80211Controller();switch(code){\n"
    test += cut(
        w,
        "        case Marvell8897::SP6_REFRESH_DONE:",
        "        case IEEE80211_EVT_COUNTRY_CODE_UPDATE:",
    )
    test += cut(
        w, "        case IEEE80211_EVT_SCAN_DONE:", "        case IEEE80211_EVT_STA_ASSOC_DONE:"
    )
    test += " } }\n};\n"
    for name in (
        "void sp6Record",
        "void finishWCLJoin",
        "void wclJoinTimeout",
        "IOReturn leaveWCLNetwork",
        "IOReturn abortWCLJoin",
        "void handleWCLLink",
        "IOReturn copyWCLTrafficCounters",
        "IOReturn beginWCLScan",
        "void finishWCLScan",
        "void completeWCLScan",
    ):
        ret, func = name.split()
        test += function(w, ret + " AirportMarvellSkywalkInterface::" + func + "(") + "\n"
    test += r"""
AirportMarvellSkywalkInterface* front;
void handler(ieee80211com*,int id,void* data){
 assert(!front->fHalService->lock);
 front->event(id,data);
}
int main(){
 Marvell8897 hw;
 auto &sc=hw.fSoftc;
 auto &ic=sc.ic;
 Controller owner{&hw};
 AirportMarvellSkywalkInterface f{&owner,&hw};
 front=&f;
 ic.ic_event_handler=handler;
 uint8_t req[0x1550]={}; req[0x40]=1;
 uint32_t stamp=0, expected=0;
 for(unsigned j=0;j<600;j++){
    clockMs+=2000;
    stamp+=20;
    Marvell8897::SP6Sample z={1,stamp,clockMs};
    f.event(Marvell8897::SP6_LINK_SAMPLE,&z);
    if(j) expected+=20;
    assert(owner.beacons==expected);
    f.wclJoinTimeout(&f,nullptr);
    f.abortWCLJoin();
    assert(!hw.cancels && ic.ic_state==IEEE80211_S_RUN);
    hw.add(j%8,2,j%8);
    if(j%16==0) {
       assert(f.beginWCLScan(req)==0);
       auto id=f.sp6ScanId;
       Marvell8897::SP6Refresh stale={id+1,1,true};
       f.event(Marvell8897::SP6_REFRESH_DONE,&stale);
       f.event(IEEE80211_EVT_SCAN_DONE,nullptr);
       assert(f.scanPending && !f.scanCompleted && sc.sp6RefreshTicket);
       hw.sp6EndRefresh(id+1);
       assert(sc.sp6RefreshTicket);
       hw.scanOK=(j%32==0);
       hw.hwRefreshTask();
       if(hw.scanOK) {
          assert(f.scanCompleted);
          f.completeWCLScan();
       }
       assert(!sc.sp6RefreshTicket && !f.scanPending && !hw.lock);
       assert(!(ic.ic_flags & (IEEE80211_F_BGSCAN|IEEE80211_F_DISABLE_BG_AUTO_CONNECT)));
       assert(f.beginWCLScan(req)==kIOReturnBusy);
       assert(!f.scanPending && !hw.cancels && ic.ic_wcl_join_requested);
    }
 }
 assert(owner.lqm==599 && owner.aborts==600 && f.sp6Late==600);
 assert(sc.sp6BgDone==19 && sc.sp6BgFail==19 && hw.sweeps==38);
 AirportWCL::TrafficCounters counters{};
 assert(f.copyWCLTrafficCounters(&counters)==0);
 assert(counters.infraTx==1200 && counters.infraRx==600);
 assert(counters.realtimeInfraTx==600 && counters.realtimeInfraRx==300);
 assert(counters.timestampNanoseconds==mach_absolute_time());
 hw.add(0,8,255);
 assert(f.copyWCLTrafficCounters(&counters)==0 && counters.infraRx==601 && counters.realtimeInfraRx==300);
 auto sample=[&](unsigned epoch,unsigned n,unsigned elapsed){
    clockMs+=elapsed;
    Marvell8897::SP6Sample z={epoch,n,clockMs};
    f.event(Marvell8897::SP6_LINK_SAMPLE,&z);
 };
 sample(1,stamp,2000);
 sample(1,3,2000);
 sample(1,500000,2000);
 sample(1,500010,50000);
 sample(2,500020,2000);
 assert(owner.lqm==599);
 sc.sta.epoch=2;
 sample(2,500020,2000);
 ic.ic_bss->ni_port_valid=false;
 sample(2,500040,2000);
 ic.ic_bss->ni_port_valid=true;
 ic.ic_bss->ni_bssid[0]=7;
 sample(2,500060,2000);
 assert(owner.lqm==599);
 ic.ic_bss->ni_bssid[0]=4;
 sample(2,500080,2000);
 assert(owner.lqm==600);
 sc.sta.load=true;
 assert(f.beginWCLScan(req)==kIOReturnBusy && !sc.sp6RefreshTicket);
 sc.sta.load=false;
 assert(f.beginWCLScan(req)==0);
 sc.sta.epoch=3;
 hw.hwRefreshTask();
 assert(!hw.lock && !sc.scanKeepLink && hw.sweeps==38);
 f.completeWCLScan();
 assert(!sc.sp6RefreshTicket && !f.scanPending);
 assert(f.beginWCLScan(req)==0);
 f.handleWCLLink(false);
 assert(!sc.sp6RefreshTicket && !f.scanPending && !f.wclLinkIndicated);
 assert(!hw.cancels);
 f.joinPending=true; f.sp6DeadlineMs=clockMs+30000;
 f.wclJoinTimeout(&f,nullptr);
 assert(f.joinPending && f.jt.ms==30000);
 clockMs+=29999; f.wclJoinTimeout(&f,nullptr);
 assert(f.joinPending && f.jt.ms==1);
 ++clockMs; f.wclJoinTimeout(&f,nullptr); f.wclJoinTimeout(&f,nullptr);
 assert(!f.joinPending && hw.cancels==1 && f.sp6Timeouts==1);
 assert(!ic.ic_wcl_join_requested && !ic.ic_des_esslen);
 f.joinPending=true; f.abortWCLJoin(); f.abortWCLJoin();
 assert(hw.cancels==2 && f.sp6Aborts==1);
 f.joinPending=true; f.finishWCLJoin(0,0,0); f.abortWCLJoin();
 assert(hw.cancels==2 && f.sp6Links==1);
 f.leaveWCLNetwork(); assert(hw.cancels==3);
 f.joinPending=true; f.finishWCLJoin(1,0,kIOReturnError);
 assert(hw.cancels==4 && f.sp6Failures==1 && owner.connect==3);
 uint8_t payload[10]={}; payload[8]=4;
 hw.fw(0x31,0,nullptr); assert(sc.linkEvent==1 && !sc.linkLostPending && sc.sp6PreLost==1);
 hw.fw(8,10,payload); assert(sc.linkLostPending && sc.sp6Reason==4);
 hw.fw(0x31,0,nullptr); assert(sc.linkLostPending && sc.linkLostEid==8);
 hw.fw(9,9,nullptr); assert(sc.sp6Reason==0 && sc.linkLostEid==9);
 hw.fw(3,8,nullptr); assert(sc.linkLostEid==3 && sc.sp6FwLoss==3);
 puts("S3: 600 simulated windows, 38 connected scans, cancellation, switching, firmware events and counters passed.");
}
"""
    (root / "stability.cpp").write_text(test)
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O2",
            "-fsanitize=address,undefined",
            "-fno-sanitize-recover=all",
            "-no-pie",
            "-g",
            "stability.cpp",
            "-o",
            "stability",
        ],
        cwd=root,
        check=True,
        timeout=90,
    )
    subprocess.run(["./stability"], cwd=root, check=True, timeout=10)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
