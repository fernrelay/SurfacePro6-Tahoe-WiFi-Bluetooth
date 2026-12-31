#pragma once
#import "Theme.hpp"
#include "../common/Keys.hpp"
#include "../common/Access.hpp"

namespace pad {
inline bool permitted(){return CGPreflightPostEventAccess();}
inline keyboard_access::State state() {
    return {permitted(), static_cast<bool>(AXIsProcessTrusted()), static_cast<bool>(IsSecureEventInputEnabled())};
}
inline bool canType() {
    return keyboard_access::State{permitted(),false,static_cast<bool>(IsSecureEventInputEnabled())}.canType();
}
inline CGEventFlags flags(unsigned f) {
    CGEventFlags bits=0;
    if(f&keymap::Sh)bits|=kCGEventFlagMaskShift;
    if(f&keymap::Ct)bits|=kCGEventFlagMaskControl;
    if(f&keymap::Cm)bits|=kCGEventFlagMaskCommand;
    if(f&keymap::Op)bits|=kCGEventFlagMaskAlternate;
    return bits;
}
inline bool send(CGKeyCode code,unsigned f) {
    if(!canType())return false;
    auto src=CGEventSourceCreate(kCGEventSourceStatePrivate);
    if(!src)return false;
    auto a=CGEventCreateKeyboardEvent(src,code,true);
    auto b=CGEventCreateKeyboardEvent(src,code,false);
    bool ok=a&&b;
    if(ok) {
        CGEventSetFlags(a,flags(f));CGEventSetFlags(b,flags(f));
        CGEventPost(kCGHIDEventTap,a); CGEventPost(kCGHIDEventTap,b);
    }
    if(a) CFRelease(a);
    if(b) CFRelease(b);
    CFRelease(src);return ok;
}
inline NSString* language(TISInputSourceRef ref) {
    if(!ref)return @"";
    NSArray* languages=(__bridge NSArray*)TISGetInputSourceProperty(ref,kTISPropertyInputSourceLanguages);
    return languages.firstObject?:@"";
}
inline NSString* current() {
    auto ref=TISCopyCurrentKeyboardInputSource();
    if(!ref)return @"";
    NSString* name=(__bridge NSString*)TISGetInputSourceProperty(ref,kTISPropertyLocalizedName);
    CFRelease(ref);return name?:@"";
}
inline BOOL switchLanguage() {
    if(IsSecureEventInputEnabled())return NO;
    auto cur=TISCopyCurrentKeyboardInputSource();
    BOOL chinese=[language(cur) hasPrefix:@"zh"];
    if(cur)CFRelease(cur);
    NSDictionary* filter=@{(__bridge NSString*)kTISPropertyInputSourceIsSelectCapable:@YES,
                           (__bridge NSString*)kTISPropertyInputSourceIsEnabled:@YES,
                           (__bridge NSString*)kTISPropertyInputSourceCategory:(__bridge NSString*)kTISCategoryKeyboardInputSource};
    auto list=TISCreateInputSourceList((__bridge CFDictionaryRef)filter,false);
    BOOL ok=NO;
    if(list) {
        for(CFIndex i=0;i<CFArrayGetCount(list);i++){
            auto item=(TISInputSourceRef)CFArrayGetValueAtIndex(list,i);
            if(![language(item) hasPrefix:chinese?@"en":@"zh"])continue;
            if(TISSelectInputSource(item)==noErr){ok=YES;break;}
        }
        CFRelease(list);
    }
    return ok;
}
// Determine only that a field is editable. Never request its text or selection.
inline bool field() {
    if(!state().canDetect())return false;
    auto front=NSWorkspace.sharedWorkspace.frontmostApplication;
    if(!front || front.processIdentifier<=0 || front.processIdentifier==NSProcessInfo.processInfo.processIdentifier)return false;
    AXUIElementRef app=AXUIElementCreateApplication(front.processIdentifier);
    if(!app)return false;
    AXUIElementSetMessagingTimeout(app,0.055);
    CFTypeRef focus=nullptr;
    bool yes=false;
    if(AXUIElementCopyAttributeValue(app,kAXFocusedUIElementAttribute,&focus)==kAXErrorSuccess && focus &&
       CFGetTypeID(focus)==AXUIElementGetTypeID()) {
        auto e=(AXUIElementRef)focus;
        AXUIElementSetMessagingTimeout(e,0.055);
        CFTypeRef role=nullptr,sub=nullptr;
        AXUIElementCopyAttributeValue(e,kAXRoleAttribute,&role);
        AXUIElementCopyAttributeValue(e,kAXSubroleAttribute,&sub);
        if(role && !(sub && CFEqual(sub,kAXSecureTextFieldSubrole))) {
            yes=CFEqual(role,kAXTextFieldRole)||CFEqual(role,kAXTextAreaRole)||CFEqual(role,kAXComboBoxRole);
        }
        if(role)CFRelease(role);if(sub)CFRelease(sub);
    }
    if(focus)CFRelease(focus);
    CFRelease(app);return yes;
}
}

@interface FloatingPanel:NSPanel @end
@implementation FloatingPanel
- (BOOL)canBecomeKeyWindow{return NO;}
- (BOOL)canBecomeMainWindow{return NO;}
- (BOOL)worksWhenModal{return NO;}
@end
static FloatingPanel* makeFloat(NSRect f) {
    FloatingPanel* p=[[FloatingPanel alloc] initWithContentRect:f
        styleMask:(NSWindowStyleMaskBorderless|NSWindowStyleMaskNonactivatingPanel)
        backing:NSBackingStoreBuffered defer:NO];
    p.releasedWhenClosed=NO;p.floatingPanel=YES;
    p.level=NSFloatingWindowLevel+2;p.becomesKeyOnlyIfNeeded=YES;
    p.hidesOnDeactivate=NO;p.backgroundColor=NSColor.clearColor;p.opaque=NO;
    p.hasShadow=YES;p.collectionBehavior=NSWindowCollectionBehaviorCanJoinAllSpaces |
        NSWindowCollectionBehaviorFullScreenAuxiliary | NSWindowCollectionBehaviorIgnoresCycle;
    p.animationBehavior=NSWindowAnimationBehaviorNone;
    return p;
}
@class P1Pad;
@interface PadView : P1View
@property(nonatomic,weak) P1Pad* pad;
@property(nonatomic) BOOL bubble;
@end
@interface P1Pad : NSObject {
    keymap::Sticky stick;
    NSPoint origin,grab;
    NSInteger pressed,flash;
    NSUInteger flashToken;
    BOOL dragging,moved,manualHidden,blocked,wasField;
    NSTimeInterval messageEnd,lastCheck;
    NSString* message;
    NSTimer* backTimer;
    pid_t targetPID;
}
@property(nonatomic,strong) FloatingPanel *board,*bubble;
@property(nonatomic,weak) NSWindow *host;
@property(nonatomic,copy) void (^settingsChanged)(void);
@property(nonatomic,copy) void (^explainAccess)(void);
@property(nonatomic) BOOL hiddenForLock;
- (void)layout;
- (void)show;
- (void)toggle;
- (void)hide;
- (void)refresh:(BOOL)checkField;
- (void)button:(NSInteger)i;
- (void)begin:(NSEvent*)e view:(PadView*)v;
- (void)end:(NSEvent*)e view:(PadView*)v;
- (void)move:(NSEvent*)e view:(PadView*)v;
- (void)paint:(PadView*)v;
@end
@implementation PadView
- (BOOL)acceptsFirstMouse:(NSEvent*)e {return YES;}
- (BOOL)acceptsFirstResponder{return NO;}
- (BOOL)needsPanelToBecomeKey{return NO;}
- (void)drawRect:(NSRect)r{[self.pad paint:self];}
- (void)mouseDown:(NSEvent*)e{[self.pad begin:e view:self];}
- (void)mouseDragged:(NSEvent*)e{[self.pad move:e view:self];}
- (void)mouseUp:(NSEvent*)e{[self.pad end:e view:self];}
@end

@implementation P1Pad
- (instancetype)init {
    if((self=[super init])) {
        pressed=flash=-1;
        self.board=makeFloat(NSMakeRect(0,0,980,343));
        self.bubble=makeFloat(NSMakeRect(0,0,68,57));
        for(FloatingPanel *p in @[self.board,self.bubble]) {
            PadView* v=[[PadView alloc] initWithFrame:p.contentView.bounds];
            v.autoresizingMask=NSViewWidthSizable|NSViewHeightSizable;
            v.pad=self;v.bubble=p==self.bubble;p.contentView=v;
            [p setAccessibilityLabel:v.bubble?@"显示触控键盘":@"Surface 触控键盘"];
        }
        [self layout];
    }
    return self;
}
- (void)layout {
    NSScreen* screen=panelScreen();
    if(!screen)return;
    NSRect box=screen.visibleFrame;
    NSInteger size=sp6::cap((int)[NSUserDefaults.standardUserDefaults integerForKey:PrefSize],0,2);
    BOOL top=[NSUserDefaults.standardUserDefaults boolForKey:PrefTop];
    CGFloat w=floor(MIN(NSWidth(box)-24, size==0?865:size==1?1030:1210));
    CGFloat h=round(MIN(NSHeight(box)*0.53,MAX(266.,w*.34)));
    NSRect b=NSMakeRect(round(NSMidX(box)-w*.5),top?NSMaxY(box)-h-12:NSMinY(box)+12,w,h);
    [self.board setFrame:b display:YES];
    [self.bubble setFrameOrigin:NSMakePoint(NSMaxX(box)-83,NSMinY(box)+MIN(145,NSHeight(box)*0.22))];
    [self refresh:NO];
}
- (void)note:(NSString*)txt {
    message=txt;messageEnd=NSProcessInfo.processInfo.systemUptime+3;
    self.board.contentView.needsDisplay=YES;
}
- (void)show {
    if(self.hiddenForLock)return;
    if(!pad::permitted()) {
        if(self.explainAccess)self.explainAccess();
        return;
    }
    manualHidden=NO;
    stick.clear();
    [self.bubble orderOut:nil];
    [self.board orderFrontRegardless];
    self.board.contentView.needsDisplay=YES;
}
- (void)hide {
    [backTimer invalidate];backTimer=nil;pressed=flash=-1;++flashToken;stick.clear();manualHidden=YES;
    [self.board orderOut:nil];[self refresh:NO];
}
- (void)toggle { if(self.board.visible)[self hide];else [self show]; }
- (void)setHiddenForLock:(BOOL)v {
    _hiddenForLock=v;
    if(v){[self hide];[self.bubble orderOut:nil];}
    else {manualHidden=NO;wasField=NO;[self refresh:NO];}
}
- (void)refresh:(BOOL)checkField {
    if(self.hiddenForLock)return;
    BOOL b=[NSUserDefaults.standardUserDefaults boolForKey:PrefFloat];
    if(b && !self.board.visible && !self.bubble.visible)[self.bubble orderFrontRegardless];
    if(!b && self.bubble.visible)[self.bubble orderOut:nil];
    if(checkField && [NSUserDefaults.standardUserDefaults boolForKey:PrefSmart] && !self.host.keyWindow) {
        BOOL field=pad::field();
        if(field && !wasField && !manualHidden && !self.board.visible) [self show];
        if(!field)manualHidden=NO;
        wasField=field;
    }
    if(self.board.visible) {
        BOOL paused=!pad::canType();
        if(paused!=blocked) {
            if(paused){stick.clear();[backTimer invalidate];backTimer=nil;pressed=-1;}
            blocked=paused;self.board.contentView.needsDisplay=YES;
        }
        if(NSProcessInfo.processInfo.systemUptime-lastCheck>=1.8) {
            self.board.contentView.needsDisplay=YES;
            lastCheck=NSProcessInfo.processInfo.systemUptime;
        }
    }
}
- (NSRect)tool:(int)i width:(CGFloat)w {
    if(i==5) return NSMakeRect(12,4,MIN(216.,w*.35),40);
    return NSMakeRect(w-9-(5-i)*47,4,45,40);
}
- (NSRect)key:(int)idx bounds:(NSRect)rect {
    int row=idx/20,col=idx%20;
    const auto& line=keymap::rows[row];
    int left=0;
    for(int i=0;i<col;++i)left+=line.keys[i].units;
    int right=left+line.keys[col].units;
    CGFloat h=(NSHeight(rect)-56)/5.0,w=NSWidth(rect)-20;
    CGFloat x=10+round(w*left/150),y=46+round(h*row);
    return NSMakeRect(x,y,10+round(w*right/150)-x,46+round(h*(row+1))-y);
}
- (NSInteger)at:(NSPoint)p view:(PadView*)v {
    if(v.bubble)return 200;
    if(!NSPointInRect(p,v.bounds))return -1;
    if(p.y<46) {
        for(int k=0;k<6;k++) if(NSPointInRect(p,[self tool:k width:NSWidth(v.bounds)]))return 100+k;
        return 199;
    }
    for(int j=0;j<5;++j)for(int k=0;k<keymap::rows[j].length;++k) {
        int i=j*20+k;
        if(NSPointInRect(p,[self key:i bounds:v.bounds]))return i;
    }
    return -1;
}
- (void)paint:(PadView*)v {
    NSRect r=v.bounds;
    CGFloat w=NSWidth(r);
    if(v.bubble) {
        rect(NSInsetRect(r,2,2),pressed==200?hex(0x123e39):accent(),18,hex(0xffffff,.22));
        symbol(@"keyboard",r,25,lime());return;
    }
    BOOL dark=[NSUserDefaults.standardUserDefaults boolForKey:PrefTheme];
    NSColor* panel=dark?hex(0x172629,.98):hex(0xe2ebeb,.99);
    NSColor* base=dark?hex(0x35474a):NSColor.whiteColor;
    NSColor* text=dark?hex(0xf5fbf8):ink();
    NSColor* soft=dark?hex(0x273b3e):hex(0xcddcde);
    NSColor* keyline=dark?hex(0x102123):hex(0xbacacc);
    rect(r,panel,21,dark?hex(0x40595a):hex(0xc6d7d8));
    rect(NSMakeRect(w/2-24,7,48,4),dark?hex(0x577170):hex(0x9fb2b3),2);
    NSString* note=messageEnd>NSProcessInfo.processInfo.systemUptime?message:nil;
    if(!pad::permitted())note=@"按键未授权 · 点此看说明";
    if(IsSecureEventInputEnabled())note=@"安全输入中，键盘已暂停";
    if(!note)note=pad::current();
    draw(note?:@"输入法",[self tool:5 width:w],font(14,NSFontWeightMedium),text,NSTextAlignmentLeft);
    NSArray* icons=@[@"sun.max",@"minus",@"plus",[NSUserDefaults.standardUserDefaults boolForKey:PrefTop]?@"arrow.down.to.line":@"arrow.up.to.line",@"keyboard.chevron.compact.down"];
    for(int k=0;k<5;k++) {
        NSRect a=[self tool:k width:w];
        if(pressed==100+k)rect(a,soft,8);
        symbol(icons[k],a,17,text);
    }
    for(int j=0;j<5;j++)for(int k=0;k<keymap::rows[j].length;++k){
        int i=j*20+k;
        const auto& key=keymap::rows[j].keys[k];
        NSRect dest=NSInsetRect([self key:i bounds:r],3,3);
        BOOL active=pressed==i || flash==i || stick.active(key.code);
        BOOL enter=key.code==36;
        NSColor* bg=(active?(dark?lime():hex(0xa5edc1)):enter?accent():key.code>=500 || key.code==51 || key.code==53 || key.code==48 || key.code>=123?soft:base);
        rect(NSOffsetRect(dest,0,1.5),keyline,9);
        if(pressed==i)dest=NSOffsetRect(dest,0,1);
        rect(dest,bg,9);
        NSString* value=[NSString stringWithUTF8String:key.text(stick)];
        CGFloat size=value.length>1?(w>=860?16:14):MIN(24,NSHeight(dest)*0.49);
        draw(value,dest,font(size,NSFontWeightMedium),active?ink():enter?NSColor.whiteColor:text);
        if((key.code==3 || key.code==38) && NSHeight(dest)>36)
            rect(NSMakeRect(NSMidX(dest)-5,NSMaxY(dest)-6,10,2),[text colorWithAlphaComponent:.28],1);
    }
}
- (void)begin:(NSEvent*)e view:(PadView*)v {
    [backTimer invalidate];backTimer=nil;
    pressed=[self at:[v convertPoint:e.locationInWindow fromView:nil] view:v];
    dragging=pressed==199 || pressed==200;
    moved=NO;origin=v.window.frame.origin;grab=NSEvent.mouseLocation;
    targetPID=NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier;
    v.needsDisplay=YES;
    if(pressed==13 && !stick.flags && !stick.caps && pad::canType()) {
        __weak P1Pad* weak=self;
        backTimer=[NSTimer timerWithTimeInterval:0.08 repeats:YES block:^(NSTimer* t){
            P1Pad* me=weak;
            if(!me || me->pressed!=13 || me->targetPID!=NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier ||
               !me.board.visible || IsSecureEventInputEnabled()) { [t invalidate];return; }
            me->moved=YES;
            if(!pad::send(51,0))[t invalidate];
        }];
        backTimer.fireDate=[NSDate dateWithTimeIntervalSinceNow:0.48];
        [NSRunLoop.mainRunLoop addTimer:backTimer forMode:NSRunLoopCommonModes];
    }
}
- (void)move:(NSEvent*)e view:(PadView*)v {
    if(dragging) {
        NSPoint p=NSEvent.mouseLocation;
        CGFloat dx=p.x-grab.x,dy=p.y-grab.y;
        if(hypot(dx,dy)<5 && !moved)return;
        moved=YES;
        NSRect s=panelScreen().visibleFrame, f=v.window.frame;
        p.x=MAX(NSMinX(s),MIN(NSMaxX(s)-NSWidth(f),origin.x+dx));
        p.y=MAX(NSMinY(s),MIN(NSMaxY(s)-NSHeight(f),origin.y+dy));
        [v.window setFrameOrigin:p];
        return;
    }
    if(pressed>=0 && pressed<100){
        NSInteger i=[self at:[v convertPoint:e.locationInWindow fromView:nil] view:v];
        if(i!=pressed) {
            [backTimer invalidate];backTimer=nil;
            if(!moved)pressed=(i>=0 && i<100)?i:-1;
            v.needsDisplay=YES;
        }
    }
}
- (void)end:(NSEvent*)e view:(PadView*)v {
    [backTimer invalidate];backTimer=nil;
    NSInteger i=pressed;pressed=-1;
    if(i>=0 && !moved && i==[self at:[v convertPoint:e.locationInWindow fromView:nil] view:v]) {
        if(i<100 && !IsSecureEventInputEnabled() && !self.hiddenForLock){
            flash=i;
            auto token=++flashToken;
            __weak P1Pad* weak=self;
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW,90*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
                P1Pad* me=weak;
                if(!me || me->flashToken!=token)return;
                me->flash=-1;me.board.contentView.needsDisplay=YES;
            });
        }
        [self button:i];
    }
    v.needsDisplay=YES;
}
- (void)button:(NSInteger)i {
    NSUserDefaults* d=NSUserDefaults.standardUserDefaults;
    if(i==200){ [self show]; return; }
    if(i>=100) {
        if(i==104){[self hide];return;}
        if(i==105){
            if(IsSecureEventInputEnabled()){stick.clear();return;}
            if(!pad::permitted()){[self hide];if(self.explainAccess)self.explainAccess();}
            else if(!pad::switchLanguage())[self note:@"请先在系统添加中英文输入法"];
            return;
        }
        if(i==100)[d setBool:![d boolForKey:PrefTheme] forKey:PrefTheme];
        if(i==101||i==102)[d setInteger:sp6::cap((int)[d integerForKey:PrefSize]+(i==101?-1:1),0,2) forKey:PrefSize];
        if(i==103)[d setBool:![d boolForKey:PrefTop] forKey:PrefTop];
        if(i<=103){[self layout];if(self.settingsChanged)self.settingsChanged();}
        return;
    }
    if(i<0 || i%20>=keymap::rows[i/20].length)return;
    if(IsSecureEventInputEnabled()){stick.clear();[self note:@"请使用实体键盘"];return;}
    if(!pad::permitted()){stick.clear();[self note:@"按键未授权 · 点此看说明"];return;}
    const auto& key=keymap::rows[i/20].keys[i%20];
    if(stick.toggle(key.code))return;
    if(key.code==keymap::Lang) {
        if(!pad::switchLanguage())[self note:@"请先在系统添加中英文输入法"];
        stick.flags=0;return;
    }
    if(targetPID!=NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier) {
        [self note:@"输入窗口已切换，请重新点按"];stick.clear();return;
    }
    if(!pad::send((CGKeyCode)key.code,stick.effective(key.alpha()))) [self note:@"无法发送按键"];
    stick.flags=0;
}
@end
