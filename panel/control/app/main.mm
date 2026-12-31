#import "Keyboard.hpp"
#import "Targets.hpp"
#import "Backlight.hpp"
#import <ServiceManagement/ServiceManagement.h>

static NSUserDefaults* prefs(){return NSUserDefaults.standardUserDefaults;}
static NSSwitch* toggleLine(NSView* box,CGFloat x,CGFloat y,CGFloat w,NSString* title,NSString* note, id delegate, SEL act) {
    label(box,NSMakeRect(x,y+2,w-68,23),title,15,NSFontWeightSemibold);
    label(box,NSMakeRect(x,y+27,w-65,22),note,13,NSFontWeightRegular,muted());
    auto s=[[NSSwitch alloc] initWithFrame:NSMakeRect(x+w-49,y+7,49,31)];
    s.controlSize=NSControlSizeLarge;[s sizeToFit];
    [s setFrameOrigin:NSMakePoint(x+w-NSWidth(s.frame),round(y+24-NSHeight(s.frame)/2))];
    s.target=delegate;s.action=act;[s setAccessibilityLabel:title];[box addSubview:s];return s;
}
static BOOL on(NSControl* c) {return [(NSSwitch*)c state]==NSControlStateValueOn;}
static void setOn(NSSwitch* s,BOOL v){s.state=v?NSControlStateValueOn:NSControlStateValueOff;}
static void line(NSView* b,int y){blockView(b,NSMakeRect(20,y,NSWidth(b.bounds)-40,1),boundary());}
static P1View* card(NSView* p,int y,int h){return blockView(p,NSMakeRect(0,y,634,h),NSColor.whiteColor,17,boundary());}
static void setText(NSTextField* l,NSString* s,BOOL fail=NO) {
    l.stringValue=s?:@"";
    l.textColor=fail?warning():accent();
}
static NSMenuItem* item(NSMenu* m,NSString* text,id target,SEL action,NSString* k=@""){
    auto it=[[NSMenuItem alloc] initWithTitle:text action:action keyEquivalent:k];
    it.target=target; [m addItem:it];return it;
}
static void smallButton(P1Button *b) {
    b.pointSize=13; b.fill=hex(0xe5f1ed); b.tone=accent();
}
static NSString* durationText(NSTimeInterval delta){
    auto n=(unsigned long long)MAX(0,delta);
    if(n<60) return [NSString stringWithFormat:@"%llu 秒",n];
    return [NSString stringWithFormat:@"%llu 分 %02llu 秒",n/60,n%60];
}

@interface Controller:NSObject <NSApplicationDelegate,NSWindowDelegate> {
    Bridge io;
    Meter meter;
    Status power;
    p1::Cell cell;
    sp6::Config config;
    sp6::Standby standby;
    p11::LockRelay relay;
    p11::Plan plan;
    p11::Backlight lamp;
    NSTimer* keyTimer;
    double lockDue;
    NSString *lockInfo;
    unsigned sentShortcut,confirmed,checkErrors;
    NSWindow* panel;
    P1TargetWindow* targetPanel;
    P1Pad* keys;
    NSRunningApplication* previousApp;
    NSStatusItem *tray;
    NSMenuItem *showKeyItem;
    NSMutableArray<P1View*>* pages;
    NSMutableArray<P1Button*> *tabs,*modes;
    NSTextField *header,*subhead,*thermal,*cpu,*charge,*reading,*opMessage,*seen,*ver,*touchInfo,*tapCounts;
    NSTextField *keyStatus,*wakeStatus,*sleepInfo,*locks,*loginMsg,*phaseHint,*powerInfo;
    NSTextField *keyHelp;
    P1Button *locate;
    P1Button *calibrate,*undo,*defaultsTouch,*reload,*auth,*lockTest,*showKey,*more;
    P1Button *speedMinus,*speedPlus,*deadMinus,*deadPlus,*holdMinus,*holdPlus;
    NSTextField *speedText,*deadText,*holdText;
    NSSwitch *scroll,*reverse,*menuTouch,*align,*floatKey,*autoKey,*night,*top,*shortLock,*idlePower,*login;
    NSSegmentedControl* size;
    NSTimer *timer,*until;
    id profileActivity;
    NSTimeInterval lastPoll,lastRenew,delayUntil,postedAt,pollExpire,lockAt,displayAt,sleepAt,nextLocate;
    BOOL good,pending,coolNotice,restarting,quitting,applied,screenOff,hiddenSession,lockSession;
    int currentTab,load;
    unsigned sent,serial,automatic,attempts,idleTries,locksBefore,observedAtSleep;
    NSUInteger screenCycles,sleepCycles;
    NSString *recentWake,*recentSleep,*memo,*issue;
}
- (void)display;
- (void)tick;
- (void)endCal;
- (void)refreshRelay;
- (void)sendLock:(BOOL)physical;
- (void)request:(unsigned)op autoReason:(unsigned)reason;
- (void)paint;
- (void)maintainLease:(BOOL)keep;
@end

@implementation Controller
- (void)setupMenu {
    NSMenu* bar=[NSMenu new];
    auto root=[NSMenuItem new]; [bar addItem:root];
    auto appMenu=[[NSMenu alloc] initWithTitle:@"Surface 控制台"];
    root.submenu=appMenu;
    item(appMenu,@"打开控制台",self,@selector(display),@"1");
    item(appMenu,@"显示或隐藏键盘",self,@selector(toggleKeys),@"k");
    item(appMenu,@"收起窗口",self,@selector(hide),@"w");
    [appMenu addItem:NSMenuItem.separatorItem];
    item(appMenu,@"退出 Surface 控制台",self,@selector(quitPanel),@"q");
    [NSApp setMainMenu:bar];
    tray=[NSStatusBar.systemStatusBar statusItemWithLength:NSVariableStatusItemLength];
    tray.button.image=[NSImage imageWithSystemSymbolName:@"slider.horizontal.3" accessibilityDescription:@"Surface 控制台"];
    tray.button.toolTip=@"Surface 控制台";
    NSMenu* m=[NSMenu new];
    item(m,@"Surface 控制台",self,@selector(display));
    showKeyItem=item(m,@"显示触控键盘",self,@selector(toggleKeys));
    [m addItem:NSMenuItem.separatorItem];
    item(m,@"恢复普通模式",self,@selector(restore));
    item(m,@"锁定屏幕",self,@selector(lockNow));
    [m addItem:NSMenuItem.separatorItem];
    item(m,@"退出控制台",self,@selector(quitPanel)); tray.menu=m;
}
- (void)build {
    NSRect frame=NSMakeRect(0,0,866,578);
    panel=[[NSWindow alloc] initWithContentRect:frame styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
    panel.title=@"Surface 控制台 P1.1.1";
    panel.releasedWhenClosed=NO;panel.delegate=self;
    panel.appearance=[NSAppearance appearanceNamed:NSAppearanceNameAqua];
    panel.backgroundColor=fog();panel.titlebarAppearsTransparent=YES;
    [panel center];
    P1View* full=blockView(nil,frame,fog());panel.contentView=full;
    auto rail=blockView(full,NSMakeRect(12,8,170,558),hex(0x123b3b),22);
    addIcon(rail,NSMakeRect(15,20,34,34),@"rectangle.landscape.rotate",23,lime());
    label(rail,NSMakeRect(54,21,111,25),@"Surface",20,NSFontWeightSemibold,NSColor.whiteColor);
    label(rail,NSMakeRect(55,48,119,20),@"PRO 6  /  P1.1.1",12,NSFontWeightMedium,hex(0xaccdc7));
    tabs=[NSMutableArray array];pages=[NSMutableArray array];
    NSArray* titles=@[@"工作模式",@"触屏手势",@"屏幕键盘",@"锁屏待机"];
    NSArray* icons=@[@"gauge.with.dots.needle.67percent",@"hand.tap",@"keyboard",@"lock"];
    for(int i=0;i<4;i++) {
        auto b=makeButton(rail,NSMakeRect(11,95+i*57,148,49),titles[i],self,@selector(changePage:));
        b.tag=i; b.symbolName=icons[i]; b.fill=hex(0x123b3b);
        b.pointSize=16;b.tone=hex(0xcfe4e0);
        [tabs addObject:b];
        auto pg=blockView(full,NSMakeRect(206,90,634,430),fog());
        pg.hidden=YES;[pages addObject:pg];
    }
    login= [[NSSwitch alloc] initWithFrame:NSMakeRect(110,427,45,28)];
    [login sizeToFit];[login setFrameOrigin:NSMakePoint(112,437)];
    login.target=self;login.action=@selector(setLogin:);
    [login setAccessibilityLabel:@"登录后启动"];[rail addSubview:login];
    label(rail,NSMakeRect(17,437,93,22),@"登录后启动",14,NSFontWeightMedium,hex(0xe1f1ed));
    loginMsg=label(rail,NSMakeRect(17,466,143,21),@"",12,NSFontWeightRegular,hex(0xbad2cb));
    blockView(rail,NSMakeRect(17,492,136,1),hex(0x305755));
    ver=label(rail,NSMakeRect(17,511,145,26),@"正在连接…",13,NSFontWeightMedium,lime());
    header=label(full,NSMakeRect(208,14,358,40),@"工作模式",27,NSFontWeightSemibold);
    subhead=label(full,NSMakeRect(209,57,600,25),@"",14,NSFontWeightRegular,muted());
    more=makeButton(full,NSMakeRect(704,17,134,39),@"显示键盘",self,@selector(toggleKeys));
    more.symbolName=@"keyboard";more.fill=NSColor.whiteColor;more.border=boundary();
    seen=label(full,NSMakeRect(208,538,635,25),@"",13,NSFontWeightMedium,muted());
    [self buildMode];[self buildTouch];[self buildKeys];[self buildSleep]; [self select:0];
}
- (void)buildMode {
    auto page=pages[0];
    modes=[NSMutableArray array];
    NSArray *m=@[@"续航",@"普通",@"性能"],*h=@[@"按供电方式节能",@"恢复启动时的档位",@"优先争取动态睿频"];
    NSArray *ic=@[@"leaf",@"circle.lefthalf.filled",@"bolt.fill"];
    for(int j=0;j<3;++j){
        auto b=makeButton(page,NSMakeRect(215*j,0,204,118),m[j],self,@selector(mode:));
        b.card=YES;b.caption=h[j];b.symbolName=ic[j];b.fill=NSColor.whiteColor;b.border=boundary();
        b.tag=(j==0?2:j==1?1:4);b.radius=17;
        [modes addObject:b];
    }
    auto readout=card(page,132,116);
    label(readout,NSMakeRect(20,16,320,21),@"Surface 固件回读",13,NSFontWeightMedium,muted());
    reading=label(readout,NSMakeRect(20,40,470,31),@"尚未读取",20,NSFontWeightSemibold);
    reload=makeButton(readout,NSMakeRect(501,18,111,45),@"重新读取",self,@selector(inspect));smallButton(reload);
    opMessage=label(readout,NSMakeRect(20,79,595,25),@"",14);
    auto meters=card(page,262,103);
    NSArray* tags=@[@"电池电量",@"CPU 占用",@"系统热状态"];
    for(int i=0;i<3;++i) {
        label(meters,NSMakeRect(20+207*i,16,172,20),tags[i],13,NSFontWeightMedium,muted());
        auto v=label(meters,NSMakeRect(20+207*i,43,190,40),@"—",22,NSFontWeightSemibold);
        if(i==0)charge=v;else if(i==1)cpu=v;else thermal=v;
        if(i<2)blockView(meters,NSMakeRect(207*(i+1),21,1,60),boundary());
    }
    powerInfo=body(page,NSMakeRect(4,375,626,55),@"使用电池时优先请求节能档。接电或固件不接受时，恢复普通档并适度调暗内屏。切回时保留你手动调整的亮度。性能档仍受温度、电量和功耗限制。",13);
}
- (P1Button*)step:(NSView*)v x:(int)x y:(int)y kind:(NSInteger)tag {
    auto b=makeButton(v,NSMakeRect(x,y,40,39),tag>0?@"＋":@"−",self,@selector(adjust:));
    b.tag=tag;b.pointSize=19;b.tone=accent();return b;
}
- (void)buildTouch {
    auto p=pages[1];
    auto area=card(p,0,101);
    label(area,NSMakeRect(19,14,280,25),@"九点校准",17,NSFontWeightSemibold);
    touchInfo=label(area,NSMakeRect(19,48,281,38),@"",13,NSFontWeightRegular,muted());
    calibrate=makeButton(area,NSMakeRect(457,27,155,46),@"开始校准",self,@selector(startCal),YES);
    calibrate.symbolName=@"scope";
    undo=makeButton(area,NSMakeRect(291,27,72,46),@"撤销",self,@selector(revertTouch));
    defaultsTouch=makeButton(area,NSMakeRect(371,27,78,46),@"重置",self,@selector(resetTouch));
    auto gestures=card(p,114,158);
    scroll=toggleLine(gestures,18,15,279,@"单指滚动",@"滑动滚页，按住再拖拽",self,@selector(configTouch:));
    reverse=toggleLine(gestures,334,15,279,@"反转滚动",@"上下与左右一起反转",self,@selector(configTouch:));
    line(gestures,78);
    menuTouch=toggleLine(gestures,18,91,279,@"长按右键",@"停留 0.7 秒后抬手",self,@selector(configTouch:));
    align=toggleLine(gestures,334,91,279,@"方向锁定",@"上下滚动时减少横向晃动",self,@selector(configTouch:));
    auto tuning=card(p,285,110);
    NSArray* desc=@[@"防抖范围",@"按住转为拖拽",@"滚动速度"];
    for(int i=0;i<3;i++){
        int x=17+i*209;
        label(tuning,NSMakeRect(x,14,176,22),desc[i],14,NSFontWeightMedium,muted());
        auto minus=[self step:tuning x:x y:48 kind:-1-i];
        auto plus=[self step:tuning x:x+137 y:48 kind:1+i];
        auto txt=label(tuning,NSMakeRect(x+42,55,93,28),@"",16,NSFontWeightSemibold);
        txt.alignment=NSTextAlignmentCenter;
        if(!i){deadText=txt;deadMinus=minus;deadPlus=plus;}
        else if(i==1){holdText=txt;holdMinus=minus;holdPlus=plus;}
        else {speedText=txt;speedMinus=minus;speedPlus=plus;}
    }
    tapCounts=label(p,NSMakeRect(4,407,625,22),@"",13,NSFontWeightRegular,muted());
}
- (void)buildKeys {
    auto p=pages[2];
    auto box=card(p,0,97);
    label(box,NSMakeRect(20,15,303,27),@"浮动键盘",17,NSFontWeightSemibold);
    keyStatus=label(box,NSMakeRect(20,51,278,28),@"",13,NSFontWeightMedium,muted());
    auth=makeButton(box,NSMakeRect(303,23,144,48),@"权限设置",self,@selector(grant));
    showKey=makeButton(box,NSMakeRect(458,23,155,48),@"打开键盘",self,@selector(typing),YES);
    auto settings=card(p,108,225);
    floatKey=toggleLine(settings,18,12,279,@"键盘浮标",@"在屏幕边缘快速展开",self,@selector(keySettings:));
    autoKey=toggleLine(settings,332,12,281,@"点输入框弹出",@"仅识别支持辅助功能的控件",self,@selector(keySettings:));
    line(settings,75);
    top=toggleLine(settings,18,88,279,@"停靠上方",@"关闭后默认靠下显示",self,@selector(keySettings:));
    night=toggleLine(settings,332,88,281,@"深色键盘",@"适合在夜间使用",self,@selector(keySettings:));
    line(settings,149);
    label(settings,NSMakeRect(19,176,161,26),@"键盘尺寸",15,NSFontWeightSemibold);
    size=[NSSegmentedControl segmentedControlWithLabels:@[@"紧凑",@"标准",@"宽大"] trackingMode:NSSegmentSwitchTrackingSelectOne target:self action:@selector(keySettings:)];
    size.controlSize=NSControlSizeLarge;size.frame=NSMakeRect(303,166,310,39);size.segmentDistribution=NSSegmentDistributionFillEqually;[settings addSubview:size];
    keyHelp=body(p,NSMakeRect(5,346,486,80),@"",13);
    locate=makeButton(p,NSMakeRect(498,350,129,45),@"定位应用",self,@selector(revealApp));
    locate.toolTip=@"在访达中显示正在运行的这一份控制台。";
    auth.toolTip=@"打开系统设置中的「隐私与安全性 → 辅助功能」。";
}
- (void)buildSleep {
    auto p=pages[3];
    auto box=card(p,0,154);
    shortLock=toggleLine(box,20,14,592,@"短按电源键锁屏",@"保持控制台运行并允许辅助功能，短按后松开",self,@selector(changeKey:));
    line(box,77);
    idlePower=toggleLine(box,20,89,592,@"锁屏或熄屏时自动节能",@"屏幕点亮或解锁后恢复先前的工作档位",self,@selector(changeStandby:));
    auto report=card(p,167,180);
    label(report,NSMakeRect(19,17,300,26),@"本次会话",17,NSFontWeightSemibold);
    lockTest=makeButton(report,NSMakeRect(478,12,135,45),@"立即锁屏",self,@selector(lockNow),YES);
    lockTest.symbolName=@"lock";
    locks=label(report,NSMakeRect(19,53,459,26),@"",14,NSFontWeightRegular,muted());
    wakeStatus=label(report,NSMakeRect(19,87,592,25),@"",14,NSFontWeightMedium);
    sleepInfo=label(report,NSMakeRect(19,117,592,25),@"",14,NSFontWeightMedium);
    phaseHint=label(report,NSMakeRect(19,147,600,24),@"",13,NSFontWeightMedium,accent());
    body(p,NSMakeRect(5,361,625,63),@"短按会调用「立即锁屏」。以实际出现锁屏界面为准。接电时锁屏可暂回普通档并调暗内屏，亮屏恢复。沿用 S4 的唤醒方式，不强制系统深睡。",14);
}

- (void)select:(int)i {
    currentTab=i;
    for(int j=0;j<4;j++){ pages[j].hidden=i!=j; tabs[j].picked=i==j; }
    header.stringValue=tabs[i].title;
    subhead.stringValue=@[@"选择使用方式，下方显示固件实际回读的档位。",@"把小按钮点准，让手指滑动时直接滚页。",@"在正在使用的应用里输入，保留系统输入法。",@"锁定当前会话，分别观察熄屏和系统睡眠。"][i];
    if(keys) [self paint];
}
- (void)changePage:(P1Button*)sender {[self select:(int)sender.tag];}
- (void)display {
    if(targetPanel){ [targetPanel makeKeyAndOrderFront:nil];return; }
    NSRunningApplication* front=NSWorkspace.sharedWorkspace.frontmostApplication;
    if(front && front.processIdentifier!=NSProcessInfo.processInfo.processIdentifier) previousApp=front;
    [NSApp activateIgnoringOtherApps:YES];
    [panel makeKeyAndOrderFront:nil];
    if(io.hasHub() && !pending && !standby.want() && NSProcessInfo.processInfo.systemUptime-lastPoll>3)
        [self request:sp6::Query autoReason:0];
    [self paint];
}
- (void)hide { [panel orderOut:nil]; }
- (BOOL)applicationShouldHandleReopen:(NSApplication*)sender hasVisibleWindows:(BOOL)flag {
    [self display];return YES;
}
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication*)a {return NO;}
- (void)typing {
    if(!pad::permitted()){[self accessHelp];return;}
    [self hide];
    if(previousApp && !previousApp.terminated)
        [previousApp activateWithOptions:0];
    else [NSApp deactivate];
    [keys show];
}
- (void)toggleKeys {
    if(keys.board.visible){[keys hide];return;}
    if(panel.isKeyWindow)[self typing];else [keys show];
}
- (void)accessHelp {
    if(quitting || hiddenSession || screenOff || lockSession || targetPanel)return;
    [self select:2];
    [self display];
}
- (void)revealApp {
    NSURL *url=NSBundle.mainBundle.bundleURL;
    if(url.isFileURL)[NSWorkspace.sharedWorkspace activateFileViewerSelectingURLs:@[url]];
}
// Only this explicit button navigates to System Settings. Never trigger an OS permission prompt on a key press.
- (void)grant {
    NSURL* p=[NSURL URLWithString:@"x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"];
    if(![NSWorkspace.sharedWorkspace openURL:p])
        setText(seen,@"请打开「隐私与安全性 → 辅助功能」。",YES);
}
- (void)setLogin:(NSSwitch*)sender {
    NSError* e=nil;
    SMAppService* service=SMAppService.mainAppService;
    BOOL changed=on(sender)?[service registerAndReturnError:&e]:[service unregisterAndReturnError:&e];
    if(!changed || service.status==SMAppServiceStatusRequiresApproval){
        loginMsg.stringValue=@"请检查登录项";
        [SMAppService openSystemSettingsLoginItems];
    } else loginMsg.stringValue=on(sender)?@"随登录载入设置":@"可从菜单栏退出";
    setOn(sender,service.status==SMAppServiceStatusEnabled);
}
- (void)keySettings:(id)sender {
    if(sender==floatKey)[prefs() setBool:on(floatKey) forKey:PrefFloat];
    if(sender==night)[prefs() setBool:on(night) forKey:PrefTheme];
    if(sender==top)[prefs() setBool:on(top) forKey:PrefTop];
    if(sender==autoKey) {
        if(on(autoKey) && !pad::state().supportsAutomatic()) {
            setOn(autoKey,NO);
            [self keyReflect];return;
        }
        [prefs() setBool:on(autoKey) forKey:PrefSmart];
    }
    if(sender==size)[prefs() setInteger:size.selectedSegment forKey:PrefSize];
    [keys layout];[self paint];
}
- (void)keyReflect {
    setOn(floatKey,[prefs() boolForKey:PrefFloat]);setOn(top,[prefs() boolForKey:PrefTop]);
    auto state=pad::state();
    setOn(night,[prefs() boolForKey:PrefTheme]);
    autoKey.enabled=state.supportsAutomatic();
    setOn(autoKey,state.supportsAutomatic() && [prefs() boolForKey:PrefSmart]);
    size.selectedSegment=sp6::cap((int)[prefs() integerForKey:PrefSize],0,2);
    NSString* status=[NSString stringWithFormat:@"按键 %@   ·   输入框识别 %@",
                       state.post?@"已允许":@"待授权",state.focus?@"已允许":@"待授权"];
    setText(keyStatus,status,!state.post);
    NSString *path=NSBundle.mainBundle.bundlePath;
    if([path hasPrefix:@"/Volumes/"] || [path containsString:@"/AppTranslocation/"]) {
        keyHelp.stringValue=@"请先退出控制台，把应用拖入「应用程序」，推出安装映像后，从安装位置重新打开。不要给安装映像里的副本授权。";
    } else if(state.secure) {
        keyHelp.stringValue=@"系统正在保护输入。屏幕键盘已暂停，请使用实体键盘。回到普通文本框后再试，无需重新授权。";
    } else if(!state.post) {
        keyHelp.stringValue=@"点「权限设置」，用 ＋ 添加并打开这份控制台的辅助功能权限。若开关已开仍无法输入，先用「定位应用」确认位置，再移除旧项、添加这一份并退出重开。";
    } else if(!state.focus) {
        keyHelp.stringValue=@"现在能手动打字。要点输入框自动弹出键盘，还需允许输入框识别。可用「定位应用」确认当前副本，再到「权限设置」里添加，退出重开后检查。";
    } else {
        keyHelp.stringValue=@"先点文本框，再点浮标。中 / 英切换系统输入法。点一下 ⇧、⌘、ctrl 或 ⌥ 再点字母可用组合键。按住上缘可移动键盘，点右上角收起。";
    }
    showKey.enabled=keys.board.visible || state.canType();
    showKey.title=keys.board.visible?@"收起键盘":@"打开键盘";
    showKey.action=keys.board.visible?@selector(toggleKeys):@selector(typing);
}
- (void)refreshTouch {
    BOOL available=io.hasTouch() && applied;
    setOn(scroll,config.flags&sp6::SingleScroll);setOn(menuTouch,config.flags&sp6::RightClick);
    setOn(reverse,config.flags&sp6::Flip);setOn(align,config.flags&sp6::LockAxis);
    align.enabled=reverse.enabled=on(scroll)&&available;
    menuTouch.enabled=scroll.enabled=calibrate.enabled=defaultsTouch.enabled=available;
    sp6::Config lastCfg;
    undo.enabled=available&&decode([prefs() dataForKey:PrefPrev],lastCfg);
    deadText.stringValue=[NSString stringWithFormat:@"%.1f mm",config.threshold/10.0];
    holdText.stringValue=[NSString stringWithFormat:@"%u ms",config.hold];
    speedText.stringValue=[NSString stringWithFormat:@"%u%%",config.speed];
    deadMinus.enabled=available && config.threshold>10;deadPlus.enabled=available && config.threshold<45;
    holdMinus.enabled=available&&on(scroll)&&config.hold>200;holdPlus.enabled=available&&on(scroll)&&config.hold<600;
    speedMinus.enabled=available&&on(scroll)&&config.speed>35;speedPlus.enabled=available&&on(scroll)&&config.speed<200;
    setText(touchInfo,!available?@"未检测到 T1 触控驱动":sp6::calibrated(config)?@"九点修正已生效":@"轻点防抖开启，尚未校准",!available);
}
- (void)saveConfig:(sp6::Config)c undoable:(BOOL)allow {
    auto err=io.set(c);
    if(err!=KERN_SUCCESS) {
        setText(seen,errorText(err),YES);
        applied=io.get(config);
    } else {
        if(allow && std::memcmp(&c,&config,sizeof(c))) [prefs() setObject:encode(config) forKey:PrefPrev];
        config=c;applied=YES;
        [prefs() setObject:encode(c) forKey:PrefTouch];
        setText(seen,@"已回读触屏设置，下一次触摸生效。");
    }
    [self refreshTouch];
}
- (void)configTouch:(id)sender {
    auto c=config;
    c.flags=(on(scroll)?sp6::SingleScroll:0)|(on(menuTouch)?sp6::RightClick:0)|
        (on(reverse)?sp6::Flip:0)|(on(align)?sp6::LockAxis:0);
    [self saveConfig:c undoable:YES];
}
- (void)adjust:(P1Button*)b {
    auto c=config;int d=b.tag>0?1:-1;
    switch(labs(b.tag)){
        case 1:c.threshold=sp6::cap(int(c.threshold)+d*5,10,45);break;
        case 2:c.hold=sp6::cap(int(c.hold)+d*50,200,600);break;
        case 3:c.speed=sp6::cap(int(c.speed)+d*10,35,200);break;
    }
    [self saveConfig:c undoable:YES];
}
- (void)resetTouch {[self saveConfig:sp6::defaults() undoable:YES];}
- (void)revertTouch {
    sp6::Config c;
    if(decode([prefs() dataForKey:PrefPrev],c))[self saveConfig:c undoable:YES];
}
- (void)startCal {
    auto screen=panelScreen();
    if(!screen||targetPanel||!io.get(config))return;
    if(NSScreen.screens.count>1){
        setText(seen,@"校准前请断开外接屏幕，确保坐标对应 Surface 内屏。",YES);return;
    }
    [keys hide];[keys.bubble orderOut:nil];
    targetPanel=[[P1TargetWindow alloc] initWithContentRect:screen.frame styleMask:NSWindowStyleMaskBorderless backing:NSBackingStoreBuffered defer:NO];
    targetPanel.releasedWhenClosed=NO;
    targetPanel.level=NSMainMenuWindowLevel+2;
    targetPanel.collectionBehavior=NSWindowCollectionBehaviorFullScreenAuxiliary;
    auto view=[[P1Targets alloc] initWithFrame:targetPanel.contentView.bounds];
    [view setup:config];__weak Controller* weak=self;
    view.complete=^(BOOL save,sp6::Config c){
        Controller* me=weak;
        if(me) {
            [me endCal];
            if(save)[me saveConfig:c undoable:YES];
        }
    };
    targetPanel.contentView=view;
    [targetPanel makeKeyAndOrderFront:nil];[targetPanel makeFirstResponder:view];
    until=[NSTimer scheduledTimerWithTimeInterval:240 repeats:NO block:^(NSTimer* t){[weak endCal];}];
}
- (void)endCal {
    if(!targetPanel)return;
    [until invalidate];until=nil;
    [targetPanel orderOut:nil];targetPanel=nil;
    if(!hiddenSession && !screenOff && !lockSession)[panel makeKeyAndOrderFront:nil];
    [keys refresh:NO];
}
- (void)changeKey:(NSSwitch*)sender {
    auto r=io.setLock(on(sender));
    if(r==KERN_SUCCESS) [prefs() setBool:on(sender) forKey:PrefLock];
    setOn(sender,io.lockKey());
    [self refreshRelay];
    setText(seen,r==KERN_SUCCESS?@"已回读按键设置，音量键保持原功能。":errorText(r),r!=KERN_SUCCESS);
}
- (void)changeStandby:(NSSwitch*)sender {
    standby.enabled=on(sender);
    [prefs() setBool:on(sender) forKey:PrefIdle];
    idleTries=0;
    [self tick];
}
- (void)refreshRelay {
    [keyTimer invalidate];keyTimer=nil;
    relay.pause(NSProcessInfo.processInfo.systemUptime,0.2);
    if(quitting||hiddenSession||lockSession||screenOff||standby.sleeping||!io.canLock()||!io.lockKey())return;
    unsigned base=0;
    bool valid=io.keySample(base);
    relay.sample(NSProcessInfo.processInfo.systemUptime,valid,base,true);
    __weak Controller* weak=self;
    keyTimer=[NSTimer timerWithTimeInterval:0.16 repeats:YES block:^(NSTimer* t) {
        Controller *me=weak;
        if(!me||me->quitting){[t invalidate];return;}
        auto now=NSProcessInfo.processInfo.systemUptime;
        unsigned count=0;
        bool ok=me->io.keySample(count);
        bool allow=!(me->standby.sleeping||me->screenOff||me->hiddenSession||me->lockSession||me->restarting);
        if(me->relay.sample(now,ok,count,allow) && me->io.lockKey()) [me sendLock:YES];
    }];
    keyTimer.tolerance=.025;
    [NSRunLoop.mainRunLoop addTimer:keyTimer forMode:NSRunLoopCommonModes];
}
- (void)lockNow { [self sendLock:NO]; }
- (void)sendLock:(BOOL)physical {
    if(quitting||hiddenSession||lockSession||screenOff||standby.sleeping||lockDue)return;
    if(targetPanel) [self endCal];
    if(!pad::permitted()) {
        lockInfo=@"请先为此版本允许辅助功能。可用实体键盘锁屏。";
        setText(seen,lockInfo,YES);
        return;
    }
    if(physical && !p11::unlockedConsole()) {
        lockInfo=@"当前桌面状态未确认，未发送快捷键。";
        setText(seen,lockInfo,YES);return;
    }
    [keys hide];
    if(!pad::send(kVK_ANSI_Q,keymap::Ct|keymap::Cm)){
        lockInfo=@"未能发送快捷键，请使用实体键盘锁屏。";
        setText(seen,lockInfo,YES);return;
    }
    ++sentShortcut;
    lockDue=NSProcessInfo.processInfo.systemUptime+3.0;
    lockInfo=physical?@"已收到机身短按，正在等锁屏通知。":@"正在等系统锁屏通知。";
    relay.pause(NSProcessInfo.processInfo.systemUptime,1.0);
    [self paint];
}
- (void)inspect {
    if(pending)return;
    [self locate];
    plan.rejected=false;idleTries=checkErrors=0;
    if(io.hasHub())[self request:sp6::Query autoReason:0];
    [self paint];
}
- (void)locate {
    io.locate();
    good=io.fetch(power);applied=io.get(config);
    if(applied){
        sp6::Config saved;
        if(decode([prefs() dataForKey:PrefTouch],saved) && std::memcmp(&saved,&config,sizeof(saved))) {
            auto r=io.set(saved);
            if(r==KERN_SUCCESS)config=saved;
            else setText(seen,errorText(r),YES);
        }
    }
    if(io.canLock() && io.lockKey()!=[prefs() boolForKey:PrefLock]){
        auto r=io.setLock([prefs() boolForKey:PrefLock]);
        if(r!=KERN_SUCCESS)setText(seen,errorText(r),YES);
    }
    shortLock.enabled=io.canLock();setOn(shortLock,io.lockKey());
    [self refreshRelay];
    idlePower.enabled=good;setOn(idlePower,standby.enabled);
    ver.stringValue=good&&applied?@"P1  ·  驱动已连接":good?@"P1  ·  仅电源":applied?@"T1  ·  仅触屏":@"键盘独立运行";
    [self refreshTouch];
}
- (void)mode:(P1Button*)sender {
    if(pending||quitting||standby.sleeping||hiddenSession||screenOff||lockSession)return;
    cell=battery();plan.supply(p11::source(cell));
    unsigned mode=(unsigned)sender.tag;
    if(mode==sp6::Fast && shouldCool(cell)){issue=@"温度较高或电池电量不足，暂不请求性能档。";[self paint];return;}
    plan.select(mode);coolNotice=NO;idleTries=checkErrors=0;issue=memo=nil;
    if(!plan.manual)lamp.leave(NSProcessInfo.processInfo.systemUptime);
    [self request:plan.manual?plan.goal():mode autoReason:p11::Manual];
}
- (void)restore {
    if(pending)return;
    plan.clear();idleTries=checkErrors=0;coolNotice=NO;
    lamp.leave(NSProcessInfo.processInfo.systemUptime);
    [self request:sp6::Ordinary autoReason:p11::Manual];
}
- (void)request:(unsigned)op autoReason:(unsigned)reason {
    if(pending || quitting || hiddenSession || standby.sleeping) return;
    if(!io.fetch(power) || power.phase || !power.online){
        issue=@"电源控制器尚未就绪。";delayUntil=NSProcessInfo.processInfo.systemUptime+1;return;
    }
    if(op==sp6::Fast && shouldCool(cell)) { issue=@"温度较高或电池电量不足，暂不请求性能档。";return; }
    // A fresh P1 readback already at baseline needs no additional firmware
    // operation. In particular, toggling the AC brightness policy must not
    // collide with the driver's guard interval after a query.
    if(reason==p11::Manual && op==sp6::Ordinary && !power.error && !power.changed &&
       p11::Plan::at(op,power.base,power.value)) {
        issue=nil;memo=@"已核对普通档。";delayUntil=0;
        [self tick];[self paint];return;
    }
    serial=power.serial;
    IOReturn r=io.power(op);
    auto now=NSProcessInfo.processInfo.systemUptime;
    delayUntil=now+0.5;
    if(r!=KERN_SUCCESS){
        issue=errorText(r);
        if(op==sp6::Saver && plan.wantsSaver() && r!=kIOReturnBusy){
            plan.rejectedSaver();idleTries=0;
        }
        if(reason!=p11::Manual)delayUntil=now+1.5;
        return;
    }
    sent=op;pending=YES;automatic=reason;postedAt=now;pollExpire=now+4;
    lastPoll=now;issue=nil;
    [self paint];
    [self soon];
}
- (void)soon {
    __weak Controller* weak=self;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,130*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
        Controller* me=weak;
        if(me && me->pending && !me->quitting && !me->standby.sleeping){
            [me tick];
            if(me->pending)[me soon];
        }
    });
}
- (void)paint {
    BOOL ready=good&&power.online && !power.phase && !pending;
    BOOL has=ready && power.value && power.base;
    auto value=power.value;
    BOOL soft=has && !power.error && plan.soft() && !plan.rejected && value==power.base;
    for(P1Button* b in modes) {
        b.enabled=has && !(b.tag==4 && shouldCool(cell));
        if(b.tag==2)b.caption=soft?@"普通档 · 内屏节能":plan.source==p11::Battery&&!plan.refused?@"优先硬件节能":@"普通档 · 内屏节能";
        b.picked=has && (soft&&lamp.state!=p11::Lamp::Denied?b.tag==2:(value==power.base?b.tag==1:value==b.tag));
        b.needsDisplay=YES;
    }
    reload.enabled=!pending && (!good || !power.phase);
    if(!good) reading.stringValue=@"未检测到 P1 电源驱动";
    else if(pending || power.phase)reading.stringValue=@"正在等待固件回读…";
    else if(!power.online) reading.stringValue=@"电源控制器休眠中";
    else if(!value) reading.stringValue=@"等待有效档位";
    else reading.stringValue=[NSString stringWithFormat:@"%@  ·  档位 %u     初始 %u",title(value),value,power.base];
    if(!good)setText(opMessage,@"未检测到 P1 电源驱动。原 S4 下可独立使用键盘。",YES);
    else if(issue.length)setText(opMessage,issue,YES);
    else if(pending || power.phase)setText(opMessage,@"收到确认前不会显示为已切换。");
    else if(power.error)setText(opMessage,faultText(power.error),YES);
    else if(soft){
        NSString *why=plan.source==p11::AC?@"接电":plan.refused?@"硬件节能档未确认":@"供电来源待确认";
        NSString *how=lamp.state==p11::Lamp::None?@"等待内屏可用":p11::message(lamp.state);
        setText(opMessage,[NSString stringWithFormat:@"%@，使用普通档 · %@",why,how],lamp.state==p11::Lamp::Denied);
    }
    else if(coolNotice)setText(opMessage,@"已触发温度或低电量保护，请核对当前回读。",YES);
    else if(value)setText(opMessage,memo?:@"已完成固件读取。");
    else setText(opMessage,@"请点重新读取。",YES);
    charge.stringValue=cell.charge>=0?[NSString stringWithFormat:@"%d%%  %@",cell.charge,cell.ac?@"· 接电":@""]:cell.ac?@"外接电源":@"—";
    cpu.stringValue=load>=0?[NSString stringWithFormat:@"%d%%",load]:@"—";
    thermal.stringValue=heat();
    thermal.textColor=NSProcessInfo.processInfo.thermalState>=NSProcessInfoThermalStateSerious?warning():ink();
    if(currentTab==1) tapCounts.stringValue=[NSString stringWithFormat:@"本次启动   ·   轻点 %u      单指滚动 %u      拖拽 %u",io.counter(@"taps"),io.counter(@"scrolls"),io.counter(@"drags")];
    if(currentTab==3){
        locks.stringValue=io.canLock()?[NSString stringWithFormat:@"边沿 %u    短按 %u    快捷键 %u    已确认 %u",io.edgeCount(),io.lockCount(),sentShortcut,confirmed]:@"未检测到按键驱动，可使用系统锁屏快捷键。";
        wakeStatus.stringValue=[NSString stringWithFormat:@"熄屏  %lu 次     %@",(unsigned long)screenCycles,recentWake?:@"等待首次熄屏和点亮"];
        sleepInfo.stringValue=[NSString stringWithFormat:@"整机睡眠  %lu 次     %@",(unsigned long)sleepCycles,recentSleep?:@"暂未收到系统睡眠通知"];
        phaseHint.stringValue=lockDue?lockInfo:!pad::permitted()?@"请在「屏幕键盘」中允许辅助功能。":lockInfo?:memo?:@"轻按机身电源键，松开后查看是否进入锁屏。";
    }
    if(currentTab==2)[self keyReflect];
    NSString* t=keys.board.visible?@"收起键盘":@"显示键盘";
    more.title=t;showKeyItem.title=t;
}


- (void)tick {
    if(quitting || standby.sleeping || hiddenSession)return;
    auto now=NSProcessInfo.processInfo.systemUptime;
    if(lockDue && now>=lockDue){
        lockDue=0;
        lockInfo=@"未收到锁屏确认，请检查锁屏界面或使用实体键盘。";
        setText(seen,lockInfo,YES);
    }
    if(!pending){
        cell=battery();
        load=meter.load();
        auto old=plan.source;
        plan.supply(p11::source(cell));
        if(old!=plan.source){idleTries=checkErrors=0;}
    }
    if(restarting && now<nextLocate)return;
    if(restarting && now>=nextLocate){
        restarting=NO;
        [self inspect];
        return;
    }
    good=io.fetch(power);
    if(pending && good && power.phase==0 && power.serial!=serial) {
        pending=NO;
        const auto expected=sent==sp6::Ordinary?power.base:sent;
        if(power.error || !power.value || (expected && expected!=power.value)) {
            issue=power.error?faultText(power.error):@"档位尚未确认，请重新读取。";
            if(sent==sp6::Saver && (plan.wantsSaver()||plan.restore==sp6::Saver)){
                plan.rejectedSaver();delayUntil=now+0.52;idleTries=checkErrors=0;
                issue=@"未确认硬件节能档，正在核对普通档。";
            } else if(automatic)delayUntil=now+1.5;
        } else {
            lastRenew=now;
            if(automatic==p11::Idle) memo=@"锁屏期间的档位已回读。";
            else if(automatic==p11::Restore) {
                memo=@"亮屏后已恢复原档，回读一致。";lockInfo=memo;plan.restore=0;
            }
            else if(sent==sp6::Query)memo=@"已读取控制器当前档位。";
            else if(power.base==sent&&sent!=sp6::Ordinary)memo=@"启动时已经是这个档位。";
            else memo=[NSString stringWithFormat:@"固件已确认%@档。",title(power.value)];
            if(sent!=sp6::Query)idleTries=0;
            checkErrors=0;issue=nil;
        }
    } else if(pending && now>=pollExpire) {
        pending=NO; issue=@"未收到回读，当前档位不确定。请重新读取。";
        if(sent==sp6::Saver && plan.wantsSaver())plan.rejectedSaver();
        delayUntil=now+1.1;
    }
    if(good && !pending && !power.phase && power.online) {
        plan.transition(standby.want(),power.base,power.value);
        if(!power.base && attempts<2 && now>=delayUntil) {
            ++attempts;[self request:sp6::Query autoReason:0];
        } else if(power.base && now>=delayUntil && !plan.rejected) {
            bool hot=shouldCool(cell);
            unsigned desired=plan.wantsSaver()?plan.goal():plan.back(hot);
            unsigned reason=plan.away?p11::Idle:plan.manual?p11::Follow:p11::Restore;
            if(hot && power.value==sp6::Fast && power.value!=power.base && !desired) {
                desired=sp6::Ordinary;reason=p11::Protect;coolNotice=YES;
            }
            if(desired) {
                if(power.error||!power.value) {
                    if(checkErrors<2){
                        ++checkErrors;
                        [self request:sp6::Query autoReason:p11::Fallback];
                    }else {plan.rejected=true;issue=@"档位回读未确认，请点「重新读取」。";}
                }else if(!p11::Plan::at(desired,power.base,power.value)){
                    if(idleTries<2) {
                        ++idleTries;
                        [self request:desired autoReason:reason];
                    }else {plan.rejected=true;issue=@"暂时无法切换，已停止重试。请点「重新读取」。";}
                }else if(plan.restore && !plan.wantsSaver()) {
                    memo=@"已核对亮屏后的原档。";lockInfo=memo;plan.restore=0;idleTries=0;
                }else if(plan.wantsSaver()){
                    issue=nil;idleTries=0;
                }
            }
        }
        if(!pending && power.changed && !power.error && power.value &&
           power.value==power.target && now-lastRenew>14.0 && !(power.value==4 && shouldCool(cell))) {
            if(io.power(sp6::Renew)!=KERN_SUCCESS)issue=@"未能续期，驱动将尝试自动恢复普通档。";
            lastRenew=now;
        }
    }
    // Keep a light owned by an explicit saver choice when the screen later locks.
    // No backlight write to a sleeping or unknown display.
    BOOL soft=plan.soft()&&!plan.rejected&&good&&power.online&&power.value&&power.value==power.base&&!power.error;
    if(!pending && (!power.phase || !good)){
        auto old=lamp.state;
        lamp.step(soft,!screenOff && !hiddenSession && !standby.sleeping,now);
        if(old!=lamp.state && lamp.state!=p11::Lamp::None) {
            NSString *msg=p11::message(lamp.state);
            setText(seen,msg,lamp.state==p11::Lamp::Denied);
            if(lamp.state==p11::Lamp::Restored && !plan.wantsSaver() && !plan.restore)
                lockInfo=@"已恢复内屏亮度，当前档位见「工作模式」。";
        }
    }
    [self maintainLease:(good && power.online && (power.changed || pending)) || (keyTimer.valid && !screenOff && !lockSession)];
    if(!targetPanel && !screenOff && !lockSession) [keys refresh:!pending];
    if(panel.visible || pending || tray.menu.isAttached)[self paint];
    else showKeyItem.title=keys.board.visible?@"收起键盘":@"显示键盘";
}
- (void)maintainLease:(BOOL)keep {
    if(keep && !profileActivity)
        profileActivity=[NSProcessInfo.processInfo beginActivityWithOptions:(NSActivityUserInitiatedAllowingIdleSystemSleep & ~(NSActivityAutomaticTerminationDisabled | NSActivitySuddenTerminationDisabled)) reason:@"响应机身按键并核对档位，允许系统睡眠"];
    if(!keep && profileActivity){
        [NSProcessInfo.processInfo endActivity:profileActivity];
        profileActivity=nil;
    }
}
- (void)screenEvent:(NSNotification*)event {
    if(quitting)return;
    NSString* n=event.name;
    NSTimeInterval t=NSDate.date.timeIntervalSince1970;
    if([n isEqualToString:@"com.apple.screenIsLocked"]){
        if(lockSession)return;
        lockSession=YES;lockAt=t;
        if(lockDue){++confirmed;lockInfo=@"已收到系统锁屏通知。";lockDue=0;}
        else lockInfo=@"系统已锁屏。";
        standby.lock();
    } else if([n isEqualToString:@"com.apple.screenIsUnlocked"]){
        lockSession=NO;standby.unlock();lockDue=0;
    } else if([n isEqualToString:NSWorkspaceScreensDidSleepNotification]){
        if(screenOff)return;
        screenOff=YES;standby.sleepScreen();displayAt=t;
    } else if([n isEqualToString:NSWorkspaceScreensDidWakeNotification]){
        screenOff=NO;standby.wakeScreen();
        if(displayAt>0){ ++screenCycles;recentWake=[NSString stringWithFormat:@"上次熄屏持续 %@",durationText(t-displayAt)];displayAt=0;}
    } else if([n isEqualToString:NSWorkspaceWillSleepNotification]){
        if(standby.sleeping)return;
        standby.sleep();sleepAt=t;
        pending=NO;
        if(!plan.manual&&!plan.restore&&power.value==sp6::Fast&&power.value!=power.base)
            plan.restore=sp6::Fast;
    } else if([n isEqualToString:NSWorkspaceDidWakeNotification]){
        standby.wake();screenOff=NO;
        if(sleepAt>0){++sleepCycles;recentSleep=[NSString stringWithFormat:@"系统睡眠通知间隔 %@",durationText(t-sleepAt)];sleepAt=0;}
        pending=NO;restarting=YES;nextLocate=NSProcessInfo.processInfo.systemUptime+1.4;
        delayUntil=nextLocate;attempts=0;
    } else if([n isEqualToString:NSWorkspaceSessionDidResignActiveNotification]){
        hiddenSession=YES;pending=NO;
    } else if([n isEqualToString:NSWorkspaceSessionDidBecomeActiveNotification]){
        hiddenSession=NO;restarting=YES;nextLocate=NSProcessInfo.processInfo.systemUptime+1;
    }
    idleTries=checkErrors=0;
    [self refreshRelay];
    if(standby.sleeping || hiddenSession) [self maintainLease:NO];
    keys.hiddenForLock=hiddenSession||lockSession||screenOff||standby.sleeping;
    if(keys.hiddenForLock)[self endCal];
    [self tick];
}
- (void)resized:(NSNotification*)event {
    [self endCal];[keys layout];
}
- (void)applicationDidFinishLaunching:(NSNotification*)n {
    [prefs() registerDefaults:@{PrefTop:@NO,PrefSize:@1,PrefTheme:@NO,PrefFloat:@YES,PrefSmart:@NO,PrefIdle:@YES,PrefLock:@YES}];
    config=sp6::defaults();load=-1;
    standby.enabled=[prefs() boolForKey:PrefIdle];
    [self setupMenu];[self build];
    keys=[P1Pad new];keys.host=panel;
    __weak Controller* weak=self;
    keys.settingsChanged=^{[weak keyReflect];};
    keys.explainAccess=^{[weak accessHelp];};
    auto center=NSWorkspace.sharedWorkspace.notificationCenter;
    for(NSString* name in @[NSWorkspaceScreensDidSleepNotification,NSWorkspaceScreensDidWakeNotification,
        NSWorkspaceWillSleepNotification,NSWorkspaceDidWakeNotification,
        NSWorkspaceSessionDidResignActiveNotification,NSWorkspaceSessionDidBecomeActiveNotification])
        [center addObserver:self selector:@selector(screenEvent:) name:name object:nil];
    for(NSString* name in @[@"com.apple.screenIsLocked",@"com.apple.screenIsUnlocked"])
        [NSDistributedNotificationCenter.defaultCenter addObserver:self selector:@selector(screenEvent:) name:name object:nil suspensionBehavior:NSNotificationSuspensionBehaviorDeliverImmediately];
    [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(resized:) name:NSApplicationDidChangeScreenParametersNotification object:nil];
    [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(heatEvent:) name:NSProcessInfoThermalStateDidChangeNotification object:nil];
    setOn(login,SMAppService.mainAppService.status==SMAppServiceStatusEnabled);
    loginMsg.stringValue=on(login)?@"随登录载入设置":@"可从菜单栏退出";
    cell=battery();meter.load();
    plan.supply(p11::source(cell));lamp.load();
    seen.stringValue=@"关闭窗口后驻留菜单栏。退出控制台会尝试恢复启动时的档位。";
    [self locate];
    if(good){++attempts;[self request:sp6::Query autoReason:0];}
    [self paint];
    NSAppleEventDescriptor* e=NSAppleEventManager.sharedAppleEventManager.currentAppleEvent;
    BOOL loginLaunch=[e paramDescriptorForKeyword:keyAEPropData].enumCodeValue==keyAELaunchedAsLogInItem;
    if(!loginLaunch)[self display];
    timer=[NSTimer timerWithTimeInterval:1.0 repeats:YES block:^(NSTimer* t){[weak tick];}];
    timer.tolerance=0.22;
    [NSRunLoop.mainRunLoop addTimer:timer forMode:NSRunLoopCommonModes];
}
- (void)heatEvent:(NSNotification*)n {
    __weak Controller* weak=self;
    dispatch_async(dispatch_get_main_queue(),^{[weak tick];});
}
- (void)quitPanel {
    if(quitting)return;
    if(!hiddenSession && !standby.sleeping && !screenOff)
        lamp.leave(NSProcessInfo.processInfo.systemUptime);
    if(!hiddenSession && !standby.sleeping && io.fetch(power) && power.online && !power.phase && power.changed)
        (void)io.power(sp6::Ordinary);
    [NSApp terminate:nil];
}
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication*)a {
    // Never defer system logout for UI timers, display I/O or a firmware reply.
    // The driver's existing lease expires if the application stops renewing.
    if(quitting)return NSTerminateNow;
    quitting=YES;pending=NO;[timer invalidate];[keyTimer invalidate];[until invalidate];
    [self maintainLease:NO];
    [NSDistributedNotificationCenter.defaultCenter removeObserver:self];
    [NSWorkspace.sharedWorkspace.notificationCenter removeObserver:self];
    [NSNotificationCenter.defaultCenter removeObserver:self];
    return NSTerminateNow;
}
@end

int main(int argc,const char* argv[]) {
    @autoreleasepool {
        if(argc==2 && !strcmp(argv[1],"--status"))return diag();
        if(argc==2 && !strcmp(argv[1],"--self-test")){
            auto c=sp6::defaults();sp6::Config d={};
            if(!keymap::valid() || !sp6::valid(c) || !decode(encode(c),d) || memcmp(&d,&c,sizeof(c)))return 7;
            p11::LockRelay k;
            if(k.sample(1,true,9,true)||k.sample(1.2,true,10,true)||!k.sample(1.4,true,10,true))return 8;
            if(!p11::Shade::close(p11::Shade::dimmed(.75f),.60f))return 9;
            printf("P1.1.1 · 触屏、键盘、按键与节能策略自检通过。\n");return 0;
        }
        NSApplication* app=NSApplication.sharedApplication;
        auto identifier=NSBundle.mainBundle.bundleIdentifier;
        if(identifier){
            for(NSRunningApplication* a in [NSRunningApplication runningApplicationsWithBundleIdentifier:identifier])
                if(a.processIdentifier!=NSProcessInfo.processInfo.processIdentifier){
                    [a activateWithOptions:0];return 0;
                }
        }
        __attribute__((objc_precise_lifetime)) Controller* delegate=[Controller new];
        app.delegate=delegate;
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        [app run];
        (void)delegate;
    }
    return 0;
}

