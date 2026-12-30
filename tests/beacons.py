# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the patched C++ with synthetic records, no physical radio needed."""

import subprocess
import sys
from pathlib import Path


def main(t):
    code = (t / "AirportMarvell/WCL/WCL.cpp").read_text()
    fn = "void AirportMarvellSkywalkInterface::publishWCLBeacon"
    block = code[code.index(fn) : code.index("\n}", code.index(fn)) + 2]
    unit = (
        r"""
#include <cassert>
#include <cstdlib>
#include <array>
#include <vector>
#include <iostream>
#include "AirportMarvell/WCL/WCL.hpp"
using namespace std;
static bool oom=false;
static size_t balance=0,bytes=0;
void* IOMalloc(size_t n){if(oom)return nullptr;balance++;bytes+=n;return malloc(n);}
void IOFree(void* p,size_t n){assert(balance==1&&bytes==n);balance--;bytes-=n;free(p);}
struct Channel{uint32_t ch;bool is5;};
struct ieee80211com{};
struct ieee80211_node {
  uint8_t ni_essid[32],ni_bssid[6];
  unsigned ni_esslen,ni_rssi;
  uint16_t ni_intval,ni_capinfo;
  Channel* ni_chan;
};
#define MW8897_MIN_DBM (-100)
#define IEEE80211_ADDR_EQ(a,b) (memcmp(a,b,6)==0)
#define IEEE80211_CHAN_ANYC ((Channel*)-1)
#define IEEE80211_IS_CHAN_5GHZ(a) ((a)->is5)
unsigned ieee80211_chan2ieee(ieee80211com* ic,Channel* c){assert(ic);return c->ch;}
struct dev {
  ieee80211com ic{};
  ieee80211com* get80211Controller(){return &ic;}
  vector<vector<uint8_t>> list;
  void postMessage(void* caller,int type,void *data,size_t len,bool copy){
    assert(caller&&data&&len>=0x44&&copy&&type==AirportWCL::ScanResult);
    auto* p=(uint8_t*)data;
    list.emplace_back(p,p+len);
  }
};
struct AirportMarvellSkywalkInterface {
 dev* fHalService;
 dev* instance;
 unsigned sp6Results=0;
 bool assocNotified=false,wclBssValid=false;
 uint8_t joinBSSID[6]{},wclBssInfo[0x900]{};
 void publishWCLBeacon(const ieee80211_node*,const uint8_t*,size_t);
};
"""
        + block
        + r"""
int main(){
 dev radio;
 AirportMarvellSkywalkInterface f{&radio,&radio};
 ieee80211_node node{};
 node.ni_bssid[0]=2;
 node.ni_rssi=45;
 node.ni_intval=100;
 node.ni_capinfo=0x11;
 Channel chan{};
 node.ni_chan=&chan;
 for(unsigned n=0;n<31;n++){
  chan.ch=n%2?36:6;
  chan.is5=n%2;
  node.ni_esslen=3;
  node.ni_essid[0]='T';
  node.ni_essid[1]='0'+n/10;
  node.ni_essid[2]='0'+n%10;
  node.ni_bssid[5]=n;
  vector<uint8_t> ie={0,3,'T',node.ni_essid[1],node.ni_essid[2],1,1,0x82,3,1,uint8_t(chan.ch)};
  f.publishWCLBeacon(&node,ie.data(),ie.size());
  assert(balance==0 && bytes==0 && f.sp6Results==n+1);
  assert(radio.list.size()==n+1);
  const auto &out=radio.list.back();
  AirportWCL::BeaconMetadata rx{};
  memcpy(&rx,out.data(),sizeof(rx));
  assert(rx.channel==chan.ch&&rx.channelSpec==(chan.ch|(chan.is5?0xd000:0x1000)));
  assert(rx.rssi==-55&&rx.ssidLength==3&&rx.interval==100&&rx.capability==0x11);
  assert(rx.flags==(AirportWCL::SSIDPresent|AirportWCL::RSSIValid));
  assert(memcmp(rx.ssid,node.ni_essid,3)==0&&memcmp(rx.bssid,node.ni_bssid,6)==0);
  assert(out.size()==sizeof(rx)+ie.size()&&rx.ieLength==ie.size());
  assert(memcmp(out.data()+sizeof(rx),ie.data(),ie.size())==0);
 }
 assert(!f.wclBssValid);
 // Exercise cached record for join notification. It must be an independent copy.
 f.assocNotified=true;memcpy(f.joinBSSID,node.ni_bssid,6);
 const uint8_t normal[]={0,3,'T','3','0',3,1,6};
 f.publishWCLBeacon(&node,normal,sizeof(normal));
 assert(f.wclBssValid&&memcmp(radio.list.back().data(),f.wclBssInfo,radio.list.back().size())==0);
 node.ni_chan=nullptr; f.publishWCLBeacon(&node,normal,sizeof(normal));
 node.ni_chan=&chan;chan.ch=0; f.publishWCLBeacon(&node,normal,sizeof(normal));
 chan.ch=6;oom=true;f.publishWCLBeacon(&node,normal,sizeof(normal));oom=false;
 assert(!balance&&!bytes&&f.sp6Results==32&&radio.list.size()==32);
 cout<<"S2 posted 31/31 synthetic 2.4 and 5 GHz entries, retained associated record, and handled absent channel and allocation failure."<<endl;
}
"""
    )
    (t / "case.cpp").write_text(unit)
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O2",
            "-fsanitize=address,undefined",
            "-fno-sanitize-recover=all",
            "-no-pie",
            "case.cpp",
            "-o",
            "case",
        ],
        cwd=t,
        check=True,
        timeout=50,
    )
    subprocess.run(["./case"], cwd=t, check=True, timeout=12)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
