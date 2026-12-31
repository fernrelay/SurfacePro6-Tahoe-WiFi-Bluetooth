#include "../common/Access.hpp"
#include <cassert>
#include <cstdio>
int main() {
    for(int v=0;v<8;v++){
        keyboard_access::State s{bool(v&1),bool(v&2),bool(v&4)};
        assert(s.canType()==(v==1 || v==3));
        assert(s.canDetect()==(v==3));
        assert(s.supportsAutomatic()==(v==3 || v==7));
        for(int repeat=0;repeat<1000;repeat++) {
            assert(!s.canDetect() || s.canType());
            if(s.secure)assert(!s.canDetect() && !s.canType());
            if(!s.post && s.focus)assert(!s.canType());
        }
    }
    puts("PASS manual typing, secure input, post access, optional auto field detection: 8 combinations.");
}
