#pragma once
#import "Bridge.hpp"
using namespace p1;
namespace ui {
inline NSColor* hex(unsigned n,double a=1){
    return [NSColor colorWithSRGBRed:((n>>16)&255)/255.0 green:((n>>8)&255)/255.0 blue:(n&255)/255.0 alpha:a];
}
inline NSColor *ink(){return hex(0x152b30);}
inline NSColor *muted(){return hex(0x546c70);}
inline NSColor *accent(){return hex(0x00685F);}
inline NSColor *fog(){return hex(0xeff5f4);}
inline NSColor *boundary(){return hex(0xdbe6e4);}
inline NSColor *lime(){return hex(0xc8fa9a);}
inline NSColor *warning(){return hex(0xa34715);}
inline NSFont* font(CGFloat s, CGFloat w=NSFontWeightRegular){return [NSFont systemFontOfSize:s weight:w];}
inline NSImage* glyph(NSString* s,CGFloat px,NSColor* tint) {
    NSImage* source=[NSImage imageWithSystemSymbolName:s accessibilityDescription:nil];
    if(!source) source=[NSImage imageWithSystemSymbolName:@"circle" accessibilityDescription:nil];
    auto config=[NSImageSymbolConfiguration configurationWithPointSize:px weight:NSFontWeightMedium];
    if(tint) config=[config configurationByApplyingConfiguration:[NSImageSymbolConfiguration configurationWithPaletteColors:@[tint]]];
    return [source imageWithSymbolConfiguration:config];
}
inline void rect(NSRect r,NSColor* fill,CGFloat corner,NSColor* edge=nil) {
    NSBezierPath* path=[NSBezierPath bezierPathWithRoundedRect:NSInsetRect(r,0.5,0.5) xRadius:corner yRadius:corner];
    [fill setFill];[path fill];
    if(edge) { [edge setStroke];path.lineWidth=1;[path stroke]; }
}
inline void draw(NSString* s,NSRect r,NSFont* f,NSColor* c, NSTextAlignment align=NSTextAlignmentCenter) {
    NSMutableParagraphStyle* a=[[NSMutableParagraphStyle alloc] init];
    a.alignment=align;
    a.lineBreakMode=NSLineBreakByTruncatingTail;
    NSDictionary* p=@{NSFontAttributeName:f,NSForegroundColorAttributeName:c,NSParagraphStyleAttributeName:a};
    CGFloat h=ceil([s sizeWithAttributes:p].height);
    [s drawInRect:NSMakeRect(r.origin.x,round(NSMidY(r)-h/2),r.size.width,h+1) withAttributes:p];
}
inline void symbol(NSString *name,NSRect r,CGFloat size,NSColor *c) {
    auto im=glyph(name,size,c);
    auto s=im.size;
    [im drawInRect:NSMakeRect(round(NSMidX(r)-s.width/2),round(NSMidY(r)-s.height/2),s.width,s.height)
       fromRect:NSZeroRect operation:NSCompositingOperationSourceOver fraction:1 respectFlipped:YES hints:nil];
}
inline NSScreen* panelScreen() {
    for(NSScreen* screen in NSScreen.screens) {
        CGDirectDisplayID disp=[screen.deviceDescription[@"NSScreenNumber"] unsignedIntValue];
        if(CGDisplayIsBuiltin(disp)) return screen;
    }
    return NSScreen.screens.firstObject?:NSScreen.mainScreen;
}
inline NSTextField* label(NSView* parent,NSRect f,NSString* s,CGFloat n,CGFloat w=NSFontWeightRegular,NSColor* c=nil) {
    auto view=[NSTextField labelWithString:s];
    view.frame=f;view.font=font(n,w);view.textColor=c?:ink();
    view.lineBreakMode=NSLineBreakByTruncatingTail;
    [parent addSubview:view];return view;
}
inline NSTextField* body(NSView* parent,NSRect f,NSString* s,CGFloat n=14,NSColor* c=nil) {
    auto l=label(parent,f,s,n,NSFontWeightRegular,c?:muted());
    l.maximumNumberOfLines=0;l.lineBreakMode=NSLineBreakByWordWrapping;
    [[l cell] setWraps:YES];return l;
}
inline void addIcon(NSView *v,NSRect r,NSString *s,CGFloat size,NSColor *color) {
    NSImageView *im=[[NSImageView alloc] initWithFrame:r];
    im.image=glyph(s,size,color);im.imageScaling=NSImageScaleNone;[v addSubview:im];
}
}
using namespace ui;

@interface P1View : NSView @end
@implementation P1View
- (BOOL)isFlipped { return YES; }
@end
static P1View* blockView(NSView* parent, NSRect f,NSColor* bg,CGFloat corner=0,NSColor* stroke=nil) {
    P1View* v=[[P1View alloc] initWithFrame:f];
    v.wantsLayer=YES;v.layer.backgroundColor=bg.CGColor;
    v.layer.cornerRadius=corner;
    if(stroke){v.layer.borderWidth=1;v.layer.borderColor=stroke.CGColor;}
    if(parent)[parent addSubview:v];
    return v;
}
@interface P1Button:NSButton
@property(nonatomic,strong) NSColor *fill;
@property(nonatomic,strong) NSColor *border;
@property(nonatomic,strong) NSColor *tone;
@property(nonatomic,copy) NSString *symbolName;
@property(nonatomic,copy) NSString *caption;
@property(nonatomic) CGFloat pointSize;
@property(nonatomic) CGFloat radius;
@property(nonatomic) BOOL card;
@property(nonatomic) BOOL picked;
@property(nonatomic) BOOL vertical;
@end
@implementation P1Button
- (BOOL)isFlipped{return YES;}
- (BOOL)acceptsFirstMouse:(NSEvent*)event{return YES;}
- (BOOL)acceptsFirstResponder{return YES;}
- (void)drawRect:(NSRect)dirty {
    NSRect b=self.bounds;BOOL down=self.highlighted;
    BOOL light=self.enabled;
    NSColor* bg=self.fill?:NSColor.whiteColor;
    NSColor* fg=self.tone?:ink();
    NSColor* edge=self.border;
    if(self.picked) {bg=hex(0x075b52);fg=NSColor.whiteColor;edge=nil;}
    if(!light) {bg=hex(0xeaf0ef);fg=hex(0x738687);}
    if(down && light) bg=[bg blendedColorWithFraction:0.13 ofColor:fg];
    rect(b,bg,self.radius?:11,edge);
    CGFloat w=NSWidth(b),h=NSHeight(b),size=self.pointSize?:14;
    if(self.card) {
        NSColor* sub=self.picked?hex(0xd0ebe4):muted();
        symbol(self.symbolName,NSMakeRect(13,12,33,32),21,self.picked?lime():fg);
        if(self.picked)symbol(@"checkmark.circle.fill",NSMakeRect(w-41,16,24,24),16,lime());
        draw(self.title,NSMakeRect(17,49,w-25,28),font(19,NSFontWeightSemibold),fg,NSTextAlignmentLeft);
        draw(self.caption,NSMakeRect(17,81,w-24,22),font(13),sub,NSTextAlignmentLeft);
    } else if(self.vertical) {
        symbol(self.symbolName,NSMakeRect(0,9,w,28),19,self.picked?lime():fg);
        draw(self.title,NSMakeRect(2,42,w-4,20),font(13,NSFontWeightMedium),fg);
    } else if(self.symbolName.length) {
        if(!self.title.length) symbol(self.symbolName,b,size,fg);
        else {
            symbol(self.symbolName,NSMakeRect(10,0,25,h),15,fg);
            draw(self.title,NSMakeRect(37,0,w-45,h),font(size,NSFontWeightMedium),fg,NSTextAlignmentLeft);
        }
    } else draw(self.title,NSInsetRect(b,3,0),font(size,NSFontWeightMedium),fg);
    if(self.window.firstResponder==self && self.window.keyWindow){
        NSBezierPath *focus=[NSBezierPath bezierPathWithRoundedRect:NSInsetRect(b,3,3) xRadius:9 yRadius:9];
        focus.lineWidth=2;[hex(0x64bfb1) setStroke];[focus stroke];
    }
}
- (void)setPicked:(BOOL)v{_picked=v;self.needsDisplay=YES;}
@end
static P1Button* makeButton(NSView* parent,NSRect rect,NSString* title,id target,SEL sel,BOOL primary=NO) {
    P1Button* b=[[P1Button alloc] initWithFrame:rect];
    [b setButtonType:NSButtonTypeMomentaryChange];
    b.title=title;b.target=target;b.action=sel;b.bordered=NO;
    b.pointSize=14;b.focusRingType=NSFocusRingTypeNone;
    b.fill=primary?accent():fog();b.tone=primary?NSColor.whiteColor:ink();
    b.radius=10;
    [parent addSubview:b];return b;
}
