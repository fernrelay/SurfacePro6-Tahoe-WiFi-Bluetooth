#pragma once
#import "Bridge.hpp"
#include "../common/SessionPolicy.hpp"
#include <IOKit/graphics/IOGraphicsLib.h>
#include <dlfcn.h>
#include <unistd.h>

namespace p11 {
inline Source source(p1::Cell c) {
    return c.ac?AC:(c.known&&c.charge>=0?Battery:Unknown);
}
inline bool unlockedConsole() {
    NSDictionary* d=CFBridgingRelease(CGSessionCopyCurrentDictionary());
    if(!d || ![d[(__bridge NSString*)kCGSessionOnConsoleKey] boolValue])return false;
    NSNumber* uid=d[(__bridge NSString*)kCGSessionUserIDKey];
    if(!uid||uid.unsignedIntValue!=getuid())return false;
    return ![d[@"CGSSessionScreenIsLocked"] boolValue];
}
inline CGDirectDisplayID builtin() {
    CGDirectDisplayID ids[16]={};
    uint32_t n=0;
    if(CGGetOnlineDisplayList(16,ids,&n)!=kCGErrorSuccess)return 0;
    CGDirectDisplayID found=0;
    for(uint32_t i=0;i<n;i++)if(CGDisplayIsBuiltin(ids[i])) {
        if(found)return 0;
        found=ids[i];
    }
    return found;
}
struct LightIO {
    using Reader=int (*)(CGDirectDisplayID,float*);
    using Writer=int (*)(CGDirectDisplayID,float);
    struct DisplayAPI {
        Reader read=nullptr; Writer write=nullptr;
        DisplayAPI(){
            // Optional system implementation. Never load from a user-supplied path.
            auto h=dlopen("/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices",RTLD_LAZY|RTLD_LOCAL);
            if(!h)return;
            read=reinterpret_cast<Reader>(dlsym(h,"DisplayServicesGetBrightness"));
            write=reinterpret_cast<Writer>(dlsym(h,"DisplayServicesSetBrightness"));
        }
    };
    static DisplayAPI& api(){static DisplayAPI a;return a;}
    CGDirectDisplayID id=0;
    io_service_t service=0; // borrowed framebuffer port
    bool ds=false;
    bool usable() const {return id && CGDisplayIsBuiltin(id)&&CGDisplayIsOnline(id)&&CGDisplayIsActive(id)&&!CGDisplayIsAsleep(id);}
    bool open(float& current) {
        id=builtin();
        if(!usable())return false;
        ds=api().read&&api().write;
        if(ds&&read(current))return true;
        ds=false;
        service=CGDisplayIOServicePort(id);
        return service&&read(current);
    }
    bool read(float& current) const {
        current=-1;
        if(!usable())return false;
        if(ds){
            if(api().read(id,&current)!=0)return false;
        }else if(!service||IODisplayGetFloatParameter(service,0,CFSTR(kIODisplayBrightnessKey),&current)!=kIOReturnSuccess)return false;
        return Shade::valid(current);
    }
    bool write(float x) const {
        if(!usable()||!Shade::valid(x))return false;
        if(ds)return api().write(id,x)==0;
        return service&&IODisplaySetFloatParameter(service,0,CFSTR(kIODisplayBrightnessKey),x)==kIOReturnSuccess;
    }
};
inline NSString* message(Lamp l) {
    switch(l) {
        case Lamp::None:return @"";
        case Lamp::Set:return @"内屏已调暗";
        case Lamp::Low:return @"已在低亮度，保持原值";
        case Lamp::Manual:return @"保留手动亮度";
        case Lamp::Denied:return @"内屏亮度未确认，请手动调节";
        case Lamp::Waiting:return @"核对内屏亮度…";
        case Lamp::Restored:return @"内屏亮度已恢复";
    }
    return @"";
}
// Keep one small, local restore receipt. Automatic brightness changes are
// treated like manual adjustments. Avoid writes while the screen is off.
struct Preferences {
    static void store(const Shade& shade){
        auto d=NSUserDefaults.standardUserDefaults;
        if(shade.active)[d setObject:@[@(shade.display),@(shade.original),@(shade.target)] forKey:@"P11-Panel-restore"];
        else [d removeObjectForKey:@"P11-Panel-restore"];
    }
    static void load(Shade& shade) {
        NSArray* a=[NSUserDefaults.standardUserDefaults arrayForKey:@"P11-Panel-restore"];
        if(a.count!=3)return;
        for(id v in a)if(![v isKindOfClass:NSNumber.class])return;
        float from=[a[1] floatValue],to=[a[2] floatValue];
        if(Shade::close(Shade::dimmed(from),to))shade.save([a[0] unsignedIntValue],from,to);
    }
};
using Backlight=LightSession<LightIO,Preferences>;
}
