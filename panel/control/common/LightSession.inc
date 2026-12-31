template<class LightIO,class Storage>
struct LightSession {
    Shade shade;
    bool requested=false;
    double due=0;
    Lamp state=Lamp::None;
    unsigned checks=0,restoreAttempts=0;
    void cache(){Storage::store(shade);}
    void load(){Storage::load(shade);}
    void finish(Lamp s){shade.forget();cache();state=s;due=0;checks=restoreAttempts=0;}
    void step(bool need,bool canChange,double now) {
        if(!canChange)return;
        if(!need) {
            if(requested) {due=0;restoreAttempts=0;}
            requested=false;
            if(!shade.active || now<due)return;
            if(restoreAttempts>=2 && state==Lamp::Denied)return;
            LightIO io;float x=-1;
            if(!io.open(x)||io.id!=shade.display) {
                state=Lamp::Denied;due=now+6;return;
            }
            if(Shade::close(x,shade.original)){finish(Lamp::Restored);return;}
            if(!shade.ours(io.id,x)){finish(Lamp::Manual);return;}
            if(restoreAttempts>=2){state=Lamp::Denied;return;}
            ++restoreAttempts;
            if(!io.write(shade.original)){
                state=Lamp::Denied;due=now+6;return;
            }
            float back=0;
            if(io.read(back)&&Shade::close(back,shade.original)){finish(Lamp::Restored);return;}
            // Do not keep writing if the device defers its update.
            due=now+0.65;state=Lamp::Waiting;return;
        }
        if(!requested) {
            requested=true; checks=restoreAttempts=0;
            if(shade.active){due=now;state=Lamp::Waiting;return;}
            LightIO io;float x;
            if(!io.open(x)){state=Lamp::Denied;return;}
            float goal=Shade::dimmed(x);
            if(!shade.save(io.id,x,goal)){state=Lamp::Low;return;}
            cache();
            if(!io.write(goal)){finish(Lamp::Denied);return;}
            state=Lamp::Waiting;due=now+0.60;return;
        }
        if(!shade.active||now<due)return;
        LightIO io; float x;
        if(!io.open(x)||shade.display!=io.id){state=Lamp::Denied;due=now+5;return;}
        if(shade.ours(io.id,x)) {
            state=Lamp::Set;
            due=now+2.0;
        } else if(state==Lamp::Waiting && ++checks<2) {
            due=now+0.65;
        } else finish(state==Lamp::Waiting?Lamp::Denied:Lamp::Manual);
    }
    void leave(double now){
        due=0;step(false,true,now);
    }
};
