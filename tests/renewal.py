# SPDX-License-Identifier: GPL-2.0-only
"""Compile the real station handler with a fake transport. Synthetic OpenSSL fixtures only."""

import subprocess
import sys
import tempfile
from pathlib import Path


def common(root, head, body):
    w = root / "include/HAL/wpa"
    with tempfile.TemporaryDirectory() as scratch:
        wd = Path(scratch)
        (wd / "IOKit").mkdir()
        (wd / "IOKit/IOLib.h").write_text("#include <cstring>\n#include <cstdint>\n")
        mod = (
            (w / "WpaState.hpp")
            .read_text()
            .split("// As with wpaState")[0]
            .replace("#pragma once", "")
        )
        code = (w / "WpaNative.cpp").read_text()
        handler = (
            code[code.index("bool\nMarvell8897::mwWpaHandleEapol") :].split("\n}", 1)[0] + "\n}\n"
        )
        top = head.replace("struct Adapter {", mod + "\nstruct Adapter {")
        (wd / "test.cpp").write_text(top + "\n" + handler + "\n" + body)
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O2",
                "-fsanitize=address,undefined",
                "-fno-sanitize-recover=all",
                "-no-pie",
                "-g",
                "-I.",
                "-I" + str(w),
                "test.cpp",
                *[str(w / f"Wpa{x}.cpp") for x in ("Supp", "Handshake", "Crypto")],
                "-lcrypto",
                "-o",
                "test",
            ],
            cwd=wd,
            check=True,
            timeout=45,
        )
        subprocess.run(["./test"], cwd=wd, check=True, timeout=10)


head = r"""
// Only synthetic, local interoperability fixtures. No device I/O.
#include <cassert>
#include <initializer_list>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include "Wpa.hpp"
using UInt8 = uint8_t;
using UInt16 = uint16_t;
using UInt32 = uint32_t;
using UInt64 = uint64_t;
#define IEEE80211_NWID_LEN 32
#define IEEE80211_ADDR_EQ(a,b) (memcmp((a),(b),6)==0)
#define IEEE80211_ADDR_COPY(a,b) memcpy((a),(b),6)
#define WPA_KEYINFO_MCAST    (1u << 0)
#define WPA_KEYINFO_UNICAST  (1u << 1)
#define WPA_KEYINFO_ENABLED  (1u << 2)
static void IOSleep(int){}
static void MWLOG(const char*, ...){}
static void mwWpaSnonce(UInt8 *out, const UInt8*,const UInt8*,UInt32 seq,UInt32){
 for(int i=0;i<32;i++)out[i]=(UInt8)(0xbb+i+seq);
}
enum { MW8897_SCRATCH_15 = 0 };
struct Adapter {
 struct Sta {
  UInt32 number=81; bool closing=false; UInt8 peer[6]={0x02,2,3,4,5,6};
  UInt32 session() const {return number;}
  bool active(UInt32 s) const {return !closing && s==number;}
 } sta;
 struct Bss { bool ni_port_valid=false; } node;
 struct {Bss *ic_bss;} ic{&node};
 UInt32 assocAid=1, retireEpoch=0;
 bool linkLostPending=false, resumeReinit=false, radioDegraded=false;
} ;
struct Marvell8897 {
 MwWpaState wpaState{};
 Adapter fSoftc{};
 UInt8 out[526]{}, idx=9, key[16]{}, rsc[6]{};
 UInt32 tx=0, group=0, pair=0, txLen=0, kicks=0, portOpened=0;
 bool failTx=false, failGroup=false, failPair=false, changeSession=false;
 Marvell8897(){
  wpaState.enabled=true; wpaState.prepared=true;
  memcpy(wpaState.ap,fSoftc.sta.peer,6);
  wpaState.sta[0]=2; wpaState.sta[5]=7;
  for(int i=0;i<32;i++)wpaState.pmk[i]=UInt8(0x30+i);
 }
 void mwWpaSetPort(bool up){fSoftc.node.ni_port_valid=up;if(up)portOpened++;}
 void mwPublishStatus(){}
 void mwWpaPublishStatus(){}
 void mwTxKick(){kicks++;}
 void mwTrace(const char*){}
 UInt32 hwRead(int){return 0;}
 bool hwTxSend(const UInt8 *p,UInt32 n,UInt8,UInt32,UInt32 session,UInt8){
  if(!fSoftc.sta.active(session)||failTx)return false;
  assert(n<=sizeof(out) && n>=113); ++tx;memcpy(out,p,n);txLen=n;return true;
 }
 bool hwInstallKey(UInt16 info,UInt16 n,const UInt8 *k,UInt8 index,const UInt8 *pn=nullptr){
  assert(n==16);bool m=info&WPA_KEYINFO_MCAST;
  if(changeSession){++fSoftc.sta.number;}
  if(m){
   if(failGroup)return false;
   ++group;idx=index;memcpy(key,k,n);
   if(pn)memcpy(rsc,pn,6);
  } else {
   if(failPair)return false;
   ++pair;wpaState.keysThisAssoc=true;
  }
  wpaState.installed=true;return true;
 }
 bool mwWpaHandleEapol(const UInt8*,UInt32);
};
struct Example {
 UInt8 buf[550]{};
 UInt32 n=113;
 UInt8 *e(){return buf+14;}
 static void word(UInt8 *p, unsigned v){p[0]=v>>8;p[1]=v;}
 Example(Marvell8897 &d,UInt16 flags,UInt64 counter) {
  memcpy(buf,d.wpaState.sta,6);memcpy(buf+6,d.wpaState.ap,6);
  buf[12]=0x88;buf[13]=0x8e;
  e()[0]=2;e()[1]=3;word(e()+2,95);e()[4]=2;word(e()+5,flags);word(e()+7,16);
  for(int i=0;i<8;i++){e()[16-i]=UInt8(counter);counter>>=8;}
  if(flags&KEYINFO_PAIRWISE)for(int i=0;i<32;i++)e()[17+i]=UInt8(0x80+i);
 }
 void sign(const UInt8 *ptk){
  UInt8 digest[EVP_MAX_MD_SIZE]{}; unsigned size=0;
  memset(e()+81,0,16);
  assert(HMAC(EVP_sha1(),ptk,16,e(),n-14,digest,&size) && size==20);
  memcpy(e()+81,digest,16);
 }
 void wrap(const UInt8 *ptk,const UInt8 *bytes,int count){
  auto *ctx=EVP_CIPHER_CTX_new(); assert(ctx);
  EVP_CIPHER_CTX_set_flags(ctx,EVP_CIPHER_CTX_FLAG_WRAP_ALLOW);
  assert(EVP_EncryptInit_ex(ctx,EVP_aes_128_wrap(),nullptr,ptk+16,nullptr)==1);
  int got=0,tail=0;assert(count>=16 && count<=240 && !(count%8));
  assert(EVP_EncryptUpdate(ctx,e()+99,&got,bytes,count)==1 && got==count+8);
  assert(EVP_EncryptFinal_ex(ctx,e()+99+got,&tail)==1 && !tail);
  EVP_CIPHER_CTX_free(ctx);n=113+got;
  word(e()+97,got); word(e()+2,n-18); sign(ptk);
 }
 void renewal(Marvell8897 &d,UInt8 index=2,UInt8 seed=0x50,bool rsn=false){
  UInt8 bytes[48]{0x30,20,1,0,0,15,172,4,1,0,0,15,172,4,1,0,0,15,172,2,0,0};
  UInt8 *data=bytes+(rsn?22:0);
  UInt8 tag[8]={0xdd,22,0,15,172,1,index,0};
  memcpy(data,tag,8);
  for(int i=0;i<16;i++)data[i+8]=UInt8(seed+i);
  if(rsn)data[24]=0xdd;
  for(int i=0;i<6;i++)e()[65+i]=UInt8(i+7);
  wrap(d.wpaState.rsnKeys.pending && (e()[6]&8) ? d.wpaState.rsnKeys.candidate : d.wpaState.ptk,bytes,rsn?48:24);
 }
 bool submit(Marvell8897 &d){return d.mwWpaHandleEapol(buf,n);}
};
static void connectTest(Marvell8897 &d, UInt8 ix=1) {
 Example first(d,0x008a,1); assert(first.submit(d)); assert(d.tx==1 && !d.group && !d.pair);
 Example third(d,0x13ca,2); third.renewal(d,ix,0x30,true);
 assert(third.submit(d)); assert(d.tx==2&&d.pair==1&&d.group==1&&d.portOpened==1);
}
"""
tail = r"""
static void checkG2(Marvell8897 &d, Example &g) {
 assert(d.txLen==113 && d.out[19]==3 && d.out[20]==2);
 assert(!memcmp(d.out,d.wpaState.ap,6) && !memcmp(d.out+6,d.wpaState.sta,6));
 assert(!memcmp(d.out+14+9,g.e()+9,8));
 UInt8 data[99],hash[EVP_MAX_MD_SIZE]; unsigned len=0;
 memcpy(data,d.out+14,sizeof(data));
 for(int i=17;i<81;i++)assert(!data[i]);
 assert(!data[7]&&!data[8]&&!data[97]&&!data[98]&&data[2]==0&&data[3]==95);
 memset(data+81,0,16);
 assert(HMAC(EVP_sha1(),d.wpaState.ptk,16,data,99,hash,&len)&&len==20);
 assert(!memcmp(d.out+14+81,hash,16));
}
int main() {
 assert(wpaSelfTest()==0 && wpaHandshakeSelfTest()==0 && wpaSuppSelfTest()==0);
 Marvell8897 d;connectTest(d);
 auto &s=d.wpaState;
 assert(d.idx==1 && s.gtkSlots==2 && d.rsc[0]==7 && d.key[0]==0x30);
 assert(s.rsnKeys.pairReady && !s.rsnKeys.pending);
 Example third(d,0x13ca,2);third.renewal(d,1,0x30,true);assert(third.submit(d));
 assert(d.tx==3&&d.group==1&&d.pair==1&&d.portOpened==1);
 Example g(d,0x1382,3);g.renewal(d);assert(g.submit(d));
 checkG2(d,g);
 assert(d.idx==2 && s.gtkSlots==6 && d.key[0]==0x50 && d.rsc[5]==12);
 assert(s.groupRx==1 && s.groupInstalled==1 && s.groupChecked==1 && s.groupReKeys==1);
 assert(!s.groupReKeyFail && d.group==2 && d.pair==1 && d.portOpened==1 && d.tx==4);
 assert(g.submit(d)); checkG2(d,g);
 assert(d.group==2 && d.pair==1 && d.tx==5 && s.groupReuse==1);
 Example newer(d,0x1382,4);newer.renewal(d);assert(newer.submit(d)); checkG2(d,newer);
 assert(d.tx==6&&d.group==2&&s.groupReuse==2);
 assert(g.submit(d));assert(s.groupStale==1 && d.tx==6);
 Example clash(d,0x1382,4);clash.renewal(d,1,0x42);assert(clash.submit(d));
 assert(s.groupStale==2&&d.tx==6&&d.group==2);
 assert(third.submit(d));assert(d.tx==6&&d.pair==1);
 for(int i=1;i<=256;i++) {
  Example rotation(d,0x1382,4+i);
  rotation.renewal(d,UInt8(1+!(i&1)),UInt8(0x60+i));
  assert(rotation.submit(d));checkG2(d,rotation);
  assert(s.groupInstalled==UInt32(1+i)&&d.group==UInt32(2+i));
 }
 assert(d.pair==1 && d.portOpened==1);
 Example invalid(d,0x1382,270); invalid.renewal(d);
 invalid.e()[81]^=1;assert(invalid.submit(d));assert(s.groupInvalid==1);
 invalid.e()[81]^=1;
 invalid.e()[100]^=1;invalid.sign(s.ptk);assert(invalid.submit(d));assert(s.groupInvalid==2);
 // Only standard RSN-CCMP group messages may result in a firmware update.
 for(auto flags : {0x1282,0x0382,0x1302,0x1383,0x1182,0x1b82,0x1782}){
  Example m(d,UInt16(flags),271);m.renewal(d);assert(m.submit(d));
 }
 assert(s.groupInvalid==9);
 Example missing(d,0x1382,272);missing.sign(s.ptk);assert(missing.submit(d));
 UInt8 malformed[48]{0xdd,22,0,15,172,1,1,0};
 memcpy(malformed+24,malformed,24);missing.wrap(s.ptk,malformed,48);assert(missing.submit(d));
 malformed[1]=23; missing.wrap(s.ptk,malformed,24);assert(missing.submit(d));
 malformed[1]=21; missing.wrap(s.ptk,malformed,24);assert(missing.submit(d));
 malformed[1]=22;malformed[5]=7;missing.wrap(s.ptk,malformed,24);assert(missing.submit(d));
 Example truncated(d,0x1382,273);truncated.renewal(d);--truncated.n;assert(truncated.submit(d));
 Example padded(d,0x1382,274);padded.renewal(d);padded.n=530;assert(padded.submit(d));
 assert(s.groupInvalid==16 && d.tx==262 && d.group==258 && d.pair==1);
 Example fail(d,0x1382,280);fail.renewal(d,1,0x12);
 d.failGroup=true;assert(fail.submit(d));assert(d.tx==262&&s.groupInstallFail==1);
 d.failGroup=false;d.failTx=true;assert(fail.submit(d));assert(d.tx==262&&s.groupSendFail==1&&d.group==259);
 d.failTx=false;assert(fail.submit(d));assert(d.tx==263&&d.group==259);checkG2(d,fail);
 assert(s.groupReKeyFail==20 && d.portOpened==1 && s.gtkValid);
 Marvell8897 other;
 Example early(other,0x1382,1);early.renewal(other);assert(early.submit(other));
 assert(other.wpaState.groupInactive==1 && !other.tx && !other.group);
 connectTest(other,3);assert(other.idx==3);
 Example later(other,0x1382,4);later.renewal(other);
 other.fSoftc.linkLostPending=true;assert(later.submit(other));
 other.fSoftc.linkLostPending=false;other.fSoftc.sta.closing=true;assert(later.submit(other));
 other.fSoftc.sta.closing=false;other.fSoftc.retireEpoch=81;assert(later.submit(other));
 other.fSoftc.retireEpoch=0;other.wpaState.enterprise=true;assert(!later.submit(other));
 other.wpaState.enterprise=false;later.buf[7]^=1;assert(!later.submit(other));later.buf[7]^=1;
 assert(other.wpaState.groupInactive==4 && other.tx==2 && other.group==1);
 other.changeSession=true;assert(later.submit(other));assert(other.tx==2);
 assert(!other.wpaState.groupReKeys && other.wpaState.groupInstallFail==1);
 puts("S4: CCMP pair and group interop, 256 rotations, duplicate, retry, rejection and session tests passed.");
}
"""
if __name__ == "__main__":
    common(Path(sys.argv[1]).resolve(), head, tail)
