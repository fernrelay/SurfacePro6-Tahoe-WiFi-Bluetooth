#ifndef SP6_P1_KEYS
#define SP6_P1_KEYS
namespace keymap {
// ANSI macOS virtual keycodes. Labels are presentation only; macOS handles text and candidates.
enum Extra { Shift=500, Caps, Ctrl, Option, Cmd, Lang };
enum Flags { Sh=1, Ct=2, Op=4, Cm=8 };
struct Sticky {
    unsigned flags=0; bool caps=false;
    static unsigned bit(int code) {
        return code==Shift?Sh:code==Cmd?Cm:code==Ctrl?Ct:code==Option?Op:0;
    }
    bool active(int code) const {return code==Caps?caps:!!(flags&bit(code));}
    bool toggle(int code) {
        if(code==Caps) {caps=!caps; return true;}
        if(!bit(code))return false;
        flags^=bit(code);return true;
    }
    unsigned effective(bool alpha)const {return flags^(alpha && caps?Sh:0);}
    void clear() {flags=0;caps=false;}
};
struct Key {
    const char* plain;
    const char* shifted;
    int code;
    int units;
    bool alpha() const {return plain[0]>='a'&&plain[0]<='z'&&!plain[1];}
    const char* text(const Sticky& s)const {return shifted && (s.effective(alpha())&Sh) ? shifted:plain;}
};
static constexpr Key numbers[]={
    {"esc",nullptr,53,12},{"1","!",18,10},{"2","@",19,10},{"3","#",20,10},{"4","$",21,10},
    {"5","%",23,10},{"6","^",22,10},{"7","&",26,10},{"8","*",28,10},{"9","(",25,10},
    {"0",")",29,10},{"-","_",27,10},{"=","+",24,10},{"⌫",nullptr,51,18}};
static constexpr Key top[]={
    {"tab",nullptr,48,15},{"q","Q",12,10},{"w","W",13,10},{"e","E",14,10},{"r","R",15,10},
    {"t","T",17,10},{"y","Y",16,10},{"u","U",32,10},{"i","I",34,10},{"o","O",31,10},
    {"p","P",35,10},{"[","{",33,10},{"]","}",30,10},{"\\","|",42,15}};
static constexpr Key home[]={
    {"大写",nullptr,Caps,18},{"a","A",0,10},{"s","S",1,10},{"d","D",2,10},{"f","F",3,10},
    {"g","G",5,10},{"h","H",4,10},{"j","J",38,10},{"k","K",40,10},{"l","L",37,10},
    {";",":",41,10},{"'","\"",39,10},{"回车",nullptr,36,22}};
static constexpr Key lower[]={
    {"⇧",nullptr,Shift,23},{"z","Z",6,10},{"x","X",7,10},{"c","C",8,10},{"v","V",9,10},
    {"b","B",11,10},{"n","N",45,10},{"m","M",46,10},{",","<",43,10},{".",">",47,10},
    {"/","?",44,10},{"↑",nullptr,126,12},{"⇧",nullptr,Shift,15}};
static constexpr Key bottom[]={
    {"中 / 英",nullptr,Lang,18},{"ctrl",nullptr,Ctrl,13},{"⌥",nullptr,Option,13},{"⌘",nullptr,Cmd,13},
    {"空格",nullptr,49,46},{"`","~",50,11},{"←",nullptr,123,12},{"↓",nullptr,125,12},{"→",nullptr,124,12}};
struct Row {const Key* keys;int length;};
template<int n> constexpr Row row(const Key(&k)[n]){return {k,n};}
static constexpr Row rows[]={row(numbers),row(top),row(home),row(lower),row(bottom)};
inline bool valid() {
    for(auto r:rows){
        int total=0;
        for(int i=0;i<r.length;i++) total+=r.keys[i].units;
        if(total!=150)return false;
    }
    return true;
}
}
#endif
