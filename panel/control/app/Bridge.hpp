// User-facing bridge. No network, shell, config.plist access or raw SSAM API.
#pragma once
#import <Cocoa/Cocoa.h>
#import <CoreGraphics/CoreGraphics.h>
#import <QuartzCore/QuartzCore.h>
#import <IOKit/IOKitLib.h>
#import <IOKit/ps/IOPowerSources.h>
#import <IOKit/ps/IOPSKeys.h>
#import <Carbon/Carbon.h>
#import <ApplicationServices/ApplicationServices.h>
#import <mach/mach.h>
#include <cstring>
#include "../common/Calibration.hpp"
#include "../common/PanelPower.hpp"
#include "../common/LockKey.hpp"

namespace p1 {
static NSString *const PrefTouch=@"touch-P1-v1";
static NSString *const PrefFloat=@"keyboardBubble";
static NSString *const PrefSize=@"keyboardScale";
static NSString *const PrefTop=@"keyboardTop";
static NSString *const PrefSmart=@"showOnEdit";
static NSString *const PrefPrev=@"previous-P1-v1";
static NSString *const PrefTheme=@"keyboardDark";
static NSString *const PrefLock=@"powerKey";
static NSString *const PrefIdle=@"lockSaves";
struct Status {
    unsigned version,base,value,phase,error,serial,writes,online,changed,target;
};
static_assert(sizeof(Status)==40,"Status wire format");
struct Cell {int charge=-1; bool ac=false; bool known=false;};
inline Cell battery() {
    Cell v;
    CFTypeRef b=IOPSCopyPowerSourcesInfo();
    if(!b) return v;
    CFStringRef t=IOPSGetProvidingPowerSourceType(b);
    if(t) {v.ac=CFEqual(t,CFSTR(kIOPSACPowerValue));v.known=v.ac||CFEqual(t,CFSTR(kIOPSBatteryPowerValue));}
    CFArrayRef list=IOPSCopyPowerSourcesList(b);
    if(list) {
        for(CFIndex i=0;i<CFArrayGetCount(list);i++) {
            NSDictionary* source=(__bridge NSDictionary*)IOPSGetPowerSourceDescription(b,CFArrayGetValueAtIndex(list,i));
            if(![source[@kIOPSTypeKey] isEqualToString:@kIOPSInternalBatteryType]) continue;
            double max=[source[@kIOPSMaxCapacityKey] doubleValue];
            if(max>0 && source[@kIOPSCurrentCapacityKey])
                v.charge=sp6::cap(lround([source[@kIOPSCurrentCapacityKey] doubleValue]*100/max),0,100);
            break;
        }
        CFRelease(list);
    }
    CFRelease(b);
    return v;
}
struct Meter {
    natural_t last[CPU_STATE_MAX]={};
    bool ready=false;
    int load() {
        host_cpu_load_info_data_t data={};
        mach_msg_type_number_t n=HOST_CPU_LOAD_INFO_COUNT;
        auto host=mach_host_self();
        auto result=host_statistics(host,HOST_CPU_LOAD_INFO,(host_info_t)&data,&n);
        mach_port_deallocate(mach_task_self(),host);
        if(result!=KERN_SUCCESS || n!=HOST_CPU_LOAD_INFO_COUNT) return -1;
        unsigned long long all=0, idle=0;
        for(int j=0;j<CPU_STATE_MAX;j++) {
            natural_t delta=data.cpu_ticks[j]-last[j];
            last[j]=data.cpu_ticks[j]; all+=delta;
            if(j==CPU_STATE_IDLE) idle=delta;
        }
        if(!ready || !all){ready=true;return -1;}
        return int(((all-idle)*100+all/2)/all);
    }
};
inline NSString* heat() {
    switch(NSProcessInfo.processInfo.thermalState) {
        case NSProcessInfoThermalStateNominal:return @"正常";
        case NSProcessInfoThermalStateFair:return @"略高";
        case NSProcessInfoThermalStateSerious:return @"较高";
        case NSProcessInfoThermalStateCritical:return @"过热";
        default:return @"未知";
    }
}
inline bool shouldCool(Cell v) {
    return NSProcessInfo.processInfo.thermalState>=NSProcessInfoThermalStateSerious ||
           (!v.ac && v.charge>=0 && v.charge<=15);
}
inline id read(io_registry_entry_t service, NSString* key) {
    if(!service) return nil;
    return CFBridgingRelease(IORegistryEntryCreateCFProperty(service,(__bridge CFStringRef)key,kCFAllocatorDefault,0));
}
inline io_service_t find(const char* cls,NSString* key) {
    auto service=IOServiceGetMatchingService(kIOMainPortDefault,IOServiceMatching(cls));
    if(service && read(service,key)) return service;
    if(service) IOObjectRelease(service);
    // Some HID children are registered without a matchable personality.
    io_iterator_t it=0;
    if(IORegistryCreateIterator(kIOMainPortDefault,kIOServicePlane,kIORegistryIterateRecursively,&it)!=KERN_SUCCESS) return 0;
    while((service=IOIteratorNext(it))) {
        if(IOObjectConformsTo(service,cls)&&read(service,key)) break;
        IOObjectRelease(service);
    }
    IOObjectRelease(it);
    return service;
}
inline bool decode(id b,sp6::Config& c) {
    if(![b isKindOfClass:NSData.class] || [b length]!=sizeof(c)) return false;
    sp6::Config safe;
    [b getBytes:&safe length:sizeof(safe)];
    if(!sp6::valid(safe)) return false;
    c=safe;return true;
}
inline NSData* encode(const sp6::Config& c) {
    return [NSData dataWithBytes:&c length:sizeof(c)];
}
class Bridge {
    io_service_t hub=0,touch=0,buttons=0;
    static IOReturn send(io_service_t s,NSDictionary* object) {
        return s?IORegistryEntrySetCFProperties(s,(__bridge CFTypeRef)object):kIOReturnNotFound;
    }
public:
    Bridge()=default;
    Bridge(const Bridge&)=delete;
    ~Bridge() { clear(); }
    void clear() {
        if(hub) IOObjectRelease(hub);
        if(touch) IOObjectRelease(touch);
        if(buttons) IOObjectRelease(buttons);
        hub=0;touch=0;buttons=0;
    }
    void locate() {
        clear();
        hub=find("SurfaceSerialHubDriver",@"SP6.P1.power");
        touch=find("SurfaceTouchscreenHIDEventDriver",@"SP6.P1.touchABI");
        buttons=find("SurfaceButtonDriver",@"SP6.P1.lockReady");
    }
    bool hasTouch() const {return touch!=0;}
    bool hasHub() const {return hub!=0;}
    bool canLock() const {return [read(buttons,@"SP6.P1.lockReady") intValue]==1;}
    bool lockKey() const {return [read(buttons,@"SP6.P1.lockKey") intValue]==1;}
    unsigned edgeCount() const {return [read(buttons,@"SP6.P1.edges") unsignedIntValue];}
    unsigned lockCount() const {return [read(buttons,@"SP6.P1.locks") unsignedIntValue];}
    bool keySample(unsigned &count) const {
        if(!buttons)return false;
        NSNumber *value=read(buttons,@"SP6.P1.locks");
        if(![value isKindOfClass:NSNumber.class])return false;
        count=value.unsignedIntValue;
        return true;
    }
    IOReturn setLock(bool on) {
        auto err=send(buttons,@{@"SP6.P1.lockKey":@(on?1:0)});
        return (err==KERN_SUCCESS && on!=lockKey())?kIOReturnNotReadable:err;
    }
    bool fetch(Status& s) {
        s={};
        NSData* b=read(hub,@"SP6.P1.power");
        if(![b isKindOfClass:NSData.class] || b.length!=sizeof(Status))return false;
        [b getBytes:&s length:sizeof(s)];
        return s.version==1 && s.value<=4 && s.base<=4 && s.phase<=4 &&
               s.online<=1 && s.error<=6 && s.target<=4 && s.changed<=1;
    }
    bool get(sp6::Config& c) {
        return [read(touch,@"SP6.P1.touchABI") intValue]==1 && decode(read(touch,@"SP6.P1.touch"),c);
    }
    IOReturn power(unsigned op) {
        return sp6::Power::legal(op)?send(hub,@{@"SP6.P1.mode":@(op)}):kIOReturnBadArgument;
    }
    IOReturn set(const sp6::Config& c) {
        if(!sp6::valid(c))return kIOReturnBadArgument;
        auto err=send(touch,@{@"SP6.P1.touch":encode(c)});
        sp6::Config got={};
        if(err==KERN_SUCCESS && (!get(got)||std::memcmp(&c,&got,sizeof(c)))) return kIOReturnNotReadable;
        return err;
    }
    unsigned counter(NSString* key) { return [read(touch,[@"SP6.P1." stringByAppendingString:key]) unsignedIntValue]; }
};
inline NSString* errorText(IOReturn r) {
    if(r==kIOReturnNotPermitted || r==kIOReturnNotPrivileged) return @"系统拒绝了写入，请使用当前登录用户。";
    if(r==kIOReturnBusy)return @"驱动正在处理上一次操作，稍后重试。";
    if(r==kIOReturnNotFound || r==kIOReturnNotReady) return @"还未找到 P1 驱动，请检查启动方式。";
    return [NSString stringWithFormat:@"写入未能确认 · 0x%08x",(unsigned)r];
}
inline NSString* faultText(unsigned code) {
    switch(code) {
        case sp6::Transport:return @"控制器没有按时响应，请重新读取。";
        case sp6::Malformed:return @"固件返回了未知档位，已停止切换。";
        case sp6::Mismatch:return @"回读和请求不一致，请核对当前档位。";
        case sp6::Offline:return @"电源控制器正在休眠。";
        case sp6::Expired:return @"面板停止响应，驱动已尝试恢复原档。";
        case sp6::Unknown:return @"等待首次读取。";
        default:return @"";
    }
}
inline NSString* title(unsigned n){
    switch(n){case 1:return @"标准"; case 2:return @"节能";
        case 3:return @"增强"; case 4:return @"最高性能";default:return @"未读取";}
}
inline int diag() {
    Bridge io;io.locate();
    auto b=battery();Status s={};
    sp6::Config c={};
    const auto ready=io.fetch(s),ok=io.get(c);
    printf("Surface 控制台 P1.1.1 · 只读检查\n");
    printf("机身按键 %s   锁屏映射 %s   边沿 %u   已发锁屏 %u\n",io.canLock()?"就绪":"未发现",io.lockKey()?"开":"关",io.edgeCount(),io.lockCount());
    printf("电源驱动 %s   就绪 %u   初始 %u   回读 %u   阶段 %u   状态 %u   已发切换 %u\n",
        ready?"P1":"未加载",s.online,s.base,s.value,s.phase,s.error,s.writes);
    printf("触屏驱动 %s   九点修正 %s   单指滚动 %s   轻点 %u   滚动 %u   拖拽 %u\n",
        ok?"T1":"未加载",ok&&sp6::calibrated(c)?"有":"无",
        ok&&(c.flags&sp6::SingleScroll)?"开":"关",io.counter(@"taps"),io.counter(@"scrolls"),io.counter(@"drags"));
    printf("电池 %s   热状态 %s   按键和输入框授权请在控制台的「屏幕键盘」中查看。\n",
        (b.charge>=0?[[NSString stringWithFormat:@"%d%%",b.charge] UTF8String]:"未读到"),
        heat().UTF8String);
    return 0;
}
}
