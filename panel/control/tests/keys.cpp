#include "../common/LockKey.hpp"
#include "../common/Keys.hpp"
#include <cstdio>
#include <cassert>
#include <set>
#include <string>
#include <cctype>
int main(){
    assert(keymap::valid());
    std::set<int> seen;
    std::set<char> labels;
    keymap::Sticky f;
    int total=0;
    for(auto row:keymap::rows){
        for(int j=0;j<row.length;j++){
            auto k=row.keys[j];++total;
            assert(k.units>=10 && k.code>=0);
            if(k.code<500)assert(seen.insert(k.code).second);
            if(k.alpha()){
                f.clear();assert(labels.insert(*k.text(f)).second);
                assert(f.toggle(keymap::Shift));assert(*k.text(f)==std::toupper(*k.plain));
                assert(f.toggle(keymap::Caps));assert(*k.text(f)==*k.plain);
            }
        }
    }
    assert(labels.size()==26);
    f.clear();assert(f.toggle(keymap::Cmd)&&f.toggle(keymap::Option));
    assert(f.effective(false)==(keymap::Cm|keymap::Op));
    f.clear();assert(!f.effective(true));
    for(int w:{700,865,1030,1210}){
        int last=0;
        for(auto row:keymap::rows){
            int start=0;
            for(int i=0;i<row.length;i++){
                int end=start+row.keys[i].units;
                int width=(w-20)*end/150-(w-20)*start/150;
                assert(width>=44 && width<350+50);start=end;
            }
            last=start;assert(last==150);
        }
    }
    printf("Keyboard: %d keys, 26 letters, 4 layout widths, modifiers: PASS\n",total);
    sp6::LockKey k;
    assert(!k.press(1,1000));assert(k.press(1,1060));
    assert(!k.press(2,1090));assert(!k.press(1,1910));assert(!k.press(1,3260));
    assert(k.holds==1 && k.taps==1);assert(k.press(2,4130));
    assert(!k.press(1,5600));assert(!k.press(1,5607));
    k.reset();assert(!k.active && !k.press(1,8500));assert(k.press(1,8630));
    assert(!k.press(0,9520));
    puts("Button: both edges, short, long, bounce, coalesced interrupt, resume: PASS");
    sp6::Standby s;
    s.lock();assert(s.next(1,4,false,false)==2);
    s.sleepScreen();assert(s.next(1,2,false,false)==0);
    s.wakeScreen();assert(s.next(1,2,false,false)==4);
    assert(s.next(1,4,false,false)==0 && !s.lowered);
    s.lock();assert(s.next(1,4,false,false)==2);
    s.unlock();assert(s.next(1,2,true,false)==1);
    assert(!s.next(1,1,true,false));
    s.lock();assert(!s.next(1,2,false,false));
    s.unlock();assert(!s.next(1,2,false,false));
    s.sleepScreen();assert(s.next(3,3,false,false)==2);
    s.sleep();assert(!s.next(3,2,false,false));
    s.wake();assert(s.next(3,2,false,false)==1);
    assert(!s.next(3,3,false,false));
    s.enabled=false;s.lock();assert(!s.next(3,3,false,false));
    puts("Lock saver: enter once, restore base or performance, hot guard, hold, full sleep: PASS");
}
