#pragma once
#import "Theme.hpp"
#include <initializer_list>
@interface P1TargetWindow:NSWindow @end
@implementation P1TargetWindow
- (BOOL)canBecomeKeyWindow{return YES;}
- (BOOL)canBecomeMainWindow{return YES;}
@end

@interface P1Targets:P1View {
    sp6::Calibration *test;
    NSTimeInterval blockedUntil;
    NSRect cancelBox,undoBox,saveBox,restartBox;
    NSString *hint;
    BOOL accepted;
}
@property(nonatomic,copy) void (^complete)(BOOL save,sp6::Config cfg);
- (void)setup:(sp6::Config)c;
- (void)closeWith:(BOOL)save;
@end
@implementation P1Targets
- (BOOL)acceptsFirstResponder{return YES;}
- (void)setup:(sp6::Config)c {
    test=new sp6::Calibration(c);
    blockedUntil=NSProcessInfo.processInfo.systemUptime+0.38;
    hint=@"用平时点小按钮的手指，轻点圆心后抬起。";
    accepted=NO;
}
- (void)dealloc { delete test; }
- (void)drawRect:(NSRect)dirty {
    if(!test)return;
    NSRect b=self.bounds;
    [hex(0x0c292c) setFill]; NSRectFill(b);
    CGFloat w=NSWidth(b),h=NSHeight(b),cx=w/2,cy=h/2;
    BOOL done=test->complete();
    int current=test->count();
    cancelBox=NSMakeRect(cx-205,h-53,114,40);
    undoBox=NSMakeRect(cx+91,h-53,114,40);
    if(!done) {
        for(int i=0;i<9;i++) {
            auto a=sp6::target(i);
            CGFloat x=a.x*w/sp6::Full,y=a.y*h/sp6::Full;
            NSRect p=NSMakeRect(x-4,y-4,8,8);
            rect(p,hex(0x2a494d),4);
        }
        auto t=test->next();
        CGFloat x=t.x*w/sp6::Full,y=t.y*h/sp6::Full;
        NSColor* tint=current<9?lime():hex(0x89dbff);
        [tint setStroke];
        for(CGFloat r:{13.,28.}) {
            NSBezierPath* ring=[NSBezierPath bezierPathWithOvalInRect:NSMakeRect(x-r,y-r,r*2,r*2)];
            ring.lineWidth=r==13?2:1;[ring stroke];
        }
        [NSBezierPath setDefaultLineWidth:1.0];
        [NSBezierPath strokeLineFromPoint:NSMakePoint(x-36,y) toPoint:NSMakePoint(x-9,y)];
        [NSBezierPath strokeLineFromPoint:NSMakePoint(x+9,y) toPoint:NSMakePoint(x+36,y)];
        [NSBezierPath strokeLineFromPoint:NSMakePoint(x,y-36) toPoint:NSMakePoint(x,y-9)];
        [NSBezierPath strokeLineFromPoint:NSMakePoint(x,y+9) toPoint:NSMakePoint(x,y+36)];
        rect(NSMakeRect(x-4,y-4,8,8),tint,4);
        // Keep instructions clear of the centre target and of validation dots.
        CGFloat infoY=cy+(y>=cy-30?-1:1)*MIN(150.,h*.23);
        NSString* phase=current<9?@"对准圆心":@"独立复测";
        NSString* counter=[NSString stringWithFormat:@"%@    %d / %d",phase,current<9?current+1:current-8,current<9?9:4];
        draw(counter,NSMakeRect(0,infoY-34,w,34),font(24,NSFontWeightSemibold),tint);
        draw(hint,NSMakeRect(0,infoY+8,w,26),font(16),hex(0xd2eae6));
        for(int i=0;i<13;i++) rect(NSMakeRect(cx-76+12*i,h-35,9,6),i<current?tint:hex(0x466565),3);
        rect(undoBox,hex(0x204044),12);
        draw(@"退回上点",undoBox,font(14),hex(current?0xffffff:0x809393));
    } else {
        auto score=test->evaluate();
        NSRect card=NSMakeRect(cx-280,cy-170,560,340);
        rect(card,hex(0x183b3e),24,hex(0x3c5555));
        draw(score.ok?@"校准结果":@"这次建议重测",NSMakeRect(cx-250,cy-141,500,45),font(25,NSFontWeightSemibold),NSColor.whiteColor);
        draw(@"四个复测点的平均偏差",NSMakeRect(cx-250,cy-85,500,28),font(14),hex(0xb0cece));
        NSString* results=[NSString stringWithFormat:@"%.1f  →  %.1f mm",score.oldMean,score.newMean];
        draw(results,NSMakeRect(cx-250,cy-54,500,61),font(41,NSFontWeightMedium),score.ok?lime():hex(0xfad196));
        NSString* worst=[NSString stringWithFormat:@"最大偏差约 %.1f mm   ·   %@",score.worst,score.ok?@"保存后生效，可撤销":@"仍保留原来的触屏设置"];
        draw(worst,NSMakeRect(cx-245,cy+19,490,32),font(15),hex(0xd2eae6));
        restartBox=NSMakeRect(cx-229,cy+82,218,52);
        saveBox=NSMakeRect(cx+11,cy+82,218,52);
        rect(restartBox,hex(0x2f5154),13);
        rect(saveBox,score.ok?lime():hex(0x314c4f),13);
        draw(@"重新校准",restartBox,font(16,NSFontWeightSemibold),NSColor.whiteColor);
        draw(score.ok?@"应用校准":@"偏差偏大，未保存",saveBox,font(16,NSFontWeightSemibold),score.ok?ink():hex(0xb0c9c7));
        cancelBox=NSMakeRect(cx-87,cy+192,174,45);
    }
    rect(cancelBox,hex(0x204044),12);
    draw(@"退出  Esc",cancelBox,font(14),NSColor.whiteColor);
}
- (void)closeWith:(BOOL)save {
    if(accepted || !test)return;
    if(save && !test->evaluate().ok)return;
    accepted=YES;
    if(self.complete)self.complete(save,test->trial);
}
- (void)keyDown:(NSEvent*)e {
    if(e.keyCode==53) [self closeWith:NO];
    else if(e.keyCode==51){test->undo();self.needsDisplay=YES;}
    else if(e.keyCode==36 && test->complete())[self closeWith:YES];
}
- (void)mouseDown:(NSEvent*)e {
    NSPoint p=[self convertPoint:e.locationInWindow fromView:nil];
    if(NSPointInRect(p,cancelBox)){[self closeWith:NO];return;}
    auto now=NSProcessInfo.processInfo.systemUptime;
    if(now<blockedUntil || accepted)return;
    hint=@"用平时点小按钮的手指，轻点圆心后抬起。";
    if(test->complete()) {
        if(NSPointInRect(p,saveBox)) { [self closeWith:YES];return; }
        if(NSPointInRect(p,restartBox))test->reset();
    } else if(NSPointInRect(p,undoBox)) test->undo();
    else {
        sp6::Point q{int(lround(p.x*sp6::Full/NSWidth(self.bounds))),int(lround(p.y*sp6::Full/NSHeight(self.bounds)))};
        if(!test->collect(q))hint=@"偏离目标较远，请抬起手指再点一次。";
        else if(test->count()>=9)hint=@"继续点蓝色圆心，复测不会改变前面九个点。";
    }
    blockedUntil=now+0.21;
    self.needsDisplay=YES;
}
@end
