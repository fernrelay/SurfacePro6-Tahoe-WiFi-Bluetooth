# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the patched C++ with synthetic records, no physical radio needed."""

import subprocess
import sys
from pathlib import Path


def f(src, signature):
    i = src.index(signature)
    return src[i : src.index("\n}", i) + 2]


def main(p):
    a = (p / "AirportMarvell/WCL/WCL.cpp").read_text()
    b = (p / "include/HAL/Marvell8897.cpp").read_text()
    ctrl = "AirportMarvellSkywalkInterface"
    test = (
        r"""
#include <cassert>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>
#include <iostream>
#include "AirportMarvell/WCL/WCL.hpp"
using namespace std;
using IOReturn=int;
using apple80211ScanRequest=uint8_t;
enum {kIOReturnSuccess=0,kIOReturnBadArgument=1,kIOReturnNotReady=2,kIOReturnBusy=3,kIOReturnUnsupported=4,kIOReturnError=5,kIOReturnTimeout=6,kIOReturnAborted=7,
      IEEE80211_CHAN_MAX=255,IEEE80211_S_INIT=0,IEEE80211_S_SCAN=1,IEEE80211_S_AUTH=2,IEEE80211_S_ASSOC=3,IEEE80211_S_RUN=4,
      IEEE80211_F_BGSCAN=1,IFF_UP=1,IFF_RUNNING=64,IEEE80211_EVT_DRIVER_READY=6,IEEE80211_EVT_SCAN_DONE=4};
struct _ifnet { unsigned short if_flags=0; };
struct chan {unsigned ic_flags=0;};
struct ieee80211com {
 _ifnet ic_if;
 void (*ic_event_handler)(ieee80211com*,int,void*)=nullptr;
 unsigned ic_flags=0,ic_des_esslen=0,ic_state=IEEE80211_S_SCAN;
 chan ic_channels[256]={};
 bool ic_wcl_scan_active=false,ic_wcl_scan_restricted=false,ic_wcl_scan_requested=false;
 unsigned ic_wcl_scan_ssid_length=0;
 uint8_t ic_wcl_scan_ssid[32],ic_wcl_scan_channels[32];
};
void ieee80211_begin_cache_bgscan(_ifnet *){}
struct Marvell8897;
struct controller {
 Marvell8897* hw;
 Marvell8897* marvell(){return hw;}
 map<string,unsigned> stats;
 void setProperty(const char* name,uint64_t n,int){stats[name]=n;}
 int done=0;
 void postMessage(void*,int id,void*,size_t,bool){assert(id==AirportWCL::ScanDone);++done;}
};
struct Marvell8897 {
 struct {
  bool attached=true,radioUp=true,scanDone=true,serviceThread=true,radioDegraded=false,scanStop=false,serviceStop=false,macValid=true,bsdMacReady=true,enabled=true,scanRefreshOff=false;
  unsigned assocAid=0,joinPending=0,assocPending=0,scanWanted=0;
  ieee80211com ic;
  controller* dev=nullptr;
 }fSoftc;
 unsigned runs=0;
 void mwSignalWork(){++runs;}
 ieee80211com *get80211Controller(){return &fSoftc.ic;}
 bool sp6HardwareReady()const;
 bool sp6RequestScan();
 bool sp6BeginRefresh(unsigned) {return false;}
 void sp6EndRefresh(unsigned) {}
 void sp6Ready();
};
struct timer{
 int ms=-1;
 void setTimeoutMS(int v){ms=v;}
 void cancelTimeout(){ms=-1;}
};
struct AirportMarvellSkywalkInterface {
 controller* instance;
 Marvell8897 *fHalService;
 timer* scanSource;
 unsigned sp6Requests=0,sp6Sweeps=0,sp6Results=0,sp6Done=0,sp6Dropped=0;
 unsigned sp6ScanId=0,sp6ScanSeq=0,sp6Background=0;
 bool scanPending=false,scanCompleted=false,scanSkipCompletion=false,joinPending=false,wclStopping=false;
 IOReturn beginWCLScan(apple80211ScanRequest*);
 void finishWCLScan(IOReturn);
 void completeWCLScan();
 void doneEvent(int code, void *data){
  switch(code){
"""
        + a[
            a.index("        case IEEE80211_EVT_SCAN_DONE:") : a.index(
                "        case IEEE80211_EVT_STA_ASSOC_DONE:"
            )
        ]
        + r"""
  }
 }
};
"""
        + "\n".join(
            f(b, x)
            for x in (
                "bool Marvell8897::sp6HardwareReady",
                "bool Marvell8897::sp6RequestScan",
                "void Marvell8897::sp6Ready",
            )
        )
        + "\n"
        + "\n".join(
            f(a, x)
            for x in [
                "IOReturn " + ctrl + "::beginWCLScan",
                "void " + ctrl + "::finishWCLScan",
                "void " + ctrl + "::completeWCLScan",
            ]
        )
        + r"""
int ready=0;
void handler(ieee80211com *,int op,void*){assert(op==IEEE80211_EVT_DRIVER_READY);++ready;}
int main(){
 Marvell8897 m;
 controller c{&m};
 timer t;
 AirportMarvellSkywalkInterface u{&c,&m,&t};
 auto &h=m.fSoftc; auto &ic=h.ic; h.dev=&c;
 uint8_t req[0x1550]={};
 req[0x40]=1;
 ic.ic_event_handler=handler;
 m.sp6Ready();assert(ready==0);
 ic.ic_if.if_flags=IFF_UP;
 h.scanDone=false;m.sp6Ready();assert(ready==0);
 assert(u.beginWCLScan(req)==kIOReturnNotReady);
 h.scanDone=true;h.serviceThread=false;m.sp6Ready();assert(!ready);
 h.serviceThread=true;h.radioDegraded=true;m.sp6Ready();assert(!ready);
 h.radioDegraded=false;m.sp6Ready();m.sp6Ready();assert(ready==1);
 assert(ic.ic_if.if_flags==(IFF_RUNNING|IFF_UP));
 assert(u.beginWCLScan(req)==0 && m.runs==1 && t.ms==20000);
 assert(u.beginWCLScan(req)==kIOReturnBusy && m.runs==1);
 bool ok=true;
 u.sp6Results=31;
 u.doneEvent(4,&ok);assert(u.scanCompleted && t.ms==0);u.completeWCLScan();
 assert(!u.scanPending && !ic.ic_wcl_scan_requested && t.ms==-1 && c.done==1 && c.stats["SP6.WCL.results"]==31);
 u.doneEvent(4,&ok);u.completeWCLScan();assert(c.done==1);
 assert(u.beginWCLScan(req)==0 && m.runs==2);
 u.completeWCLScan();assert(c.done==2 && c.stats["SP6.WCL.completion"]==kIOReturnTimeout);
 assert(u.beginWCLScan(req)==0);ok=false;u.doneEvent(4,&ok);
 assert(c.done==3 && c.stats["SP6.WCL.completion"]==kIOReturnError && !u.scanPending);
 assert(u.beginWCLScan(req)==0);u.finishWCLScan(kIOReturnAborted);assert(c.done==4);
 req[0x1c]=33;assert(u.beginWCLScan(req)==kIOReturnBadArgument);req[0x1c]=0;
 req[0x54]=1;req[0x5c]=44;assert(u.beginWCLScan(req)==kIOReturnUnsupported);
 ic.ic_channels[44].ic_flags=1;assert(u.beginWCLScan(req)==0);u.finishWCLScan(kIOReturnAborted);
 ic.ic_state=IEEE80211_S_AUTH;assert(u.beginWCLScan(req)==kIOReturnBusy);
 ic.ic_state=IEEE80211_S_RUN;assert(u.beginWCLScan(req)==kIOReturnBusy);
 ic.ic_state=IEEE80211_S_SCAN;h.assocPending=1;assert(u.beginWCLScan(req)!=0 && !u.scanPending);
 h.assocPending=0;h.scanStop=true;assert(u.beginWCLScan(req)!=0 && !u.scanPending);
 h.scanStop=false;ic.ic_if.if_flags=0;m.sp6Ready();assert(ready==1);
 ic.ic_if.if_flags=IFF_UP;m.sp6Ready();assert(ready==2);
 for(unsigned i=0;i<500;i++){
  assert(u.beginWCLScan(req)==0);
  u.doneEvent(4,nullptr);u.completeWCLScan();
 }
 assert(c.done==505 && u.sp6Done==501);
 cout<<"WCL prepared, busy, no service, failed, late, repeated, aborted, timed-out and restricted scan paths passed. 500 scan cycles completed."<<endl;
}
"""
    )
    (p / "check.cpp").write_text(test)
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O2",
            "-fsanitize=address,undefined",
            "-fno-sanitize-recover=all",
            "-no-pie",
            "-g",
            "check.cpp",
            "-o",
            "check",
        ],
        cwd=p,
        check=True,
    )
    subprocess.run(["./check"], cwd=p, check=True, timeout=7)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
