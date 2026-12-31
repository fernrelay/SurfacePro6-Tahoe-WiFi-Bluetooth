"""Inspect the actual release executable with LLVM. No hardware access."""
import os,subprocess,hashlib,re,sys,pathlib
lab=pathlib.Path(__file__).resolve().parents[1]
exe=lab/'out/Surface Control.app/Contents/MacOS/SurfaceControl'
if not __debug__:raise RuntimeError("Run with assertions")
def cmd(*args):
    return subprocess.run([*args,str(exe)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode("utf-8","replace")
symbols=cmd("llvm-nm")
body=cmd("llvm-objdump","--macho","--disassemble","--no-show-raw-insn")
section=body.split("\n-[Controller applicationShouldTerminate:]:\n",1)[1].split("\nretq",1)[0]
section=re.split(r'\n(?=[^0-9a-f\s].*?:\n)',section,1)[0]
instructions=[]
for s in section.splitlines():
    ins=re.match(r'^([0-9a-f]+):\s*(\w+)\s*(.*)$',s.split('##')[0])
    if ins:instructions.append(ins.groups())
assert instructions and sum(op=='retq' for a,op,v in instructions)==1
assert 'applicationShouldTerminate:]_block_invoke' not in symbols
assert b'replyToApplicationShouldTerminate:' not in exe.read_bytes()
assert b'replyToApplicationShouldTerminate:' not in (lab/'out/main.o').read_bytes()
header=pathlib.Path(os.environ["SDK"])/'System/Library/Frameworks/AppKit.framework/Headers/NSApplication.h'
assert re.search(r'NSTerminateNow\s*=\s*1\b',header.read_text())
# Walk each normal branch in this release's Intel method; exceptions unwind.
# Skip external ObjC calls while invalidating any prior return value.
cases=0
def walk(i,value,trace):
    global cases
    while i<len(instructions):
        a,op,v=instructions[i]
        assert i not in trace
        trace=trace|{i}
        if op=="retq":
            assert value==1
            cases+=1;return
        if op.startswith("call"):value=None
        if op.startswith("j"):
            dest=int(v.strip(),16)
            j=next(k for k,t in enumerate(instructions) if int(t[0],16)==dest)
            walk(j,value,trace)
            if op=="jmp":return
        if re.search(r'%(?:rax|eax|ax|ah|al)$',v):
            value=1 if op in ("movl","movq") and re.match(r'^\$(?:0x)?1,',v) else None
        i+=1
    raise AssertionError("Expected normal exit")
walk(0,None,set())
assert cases==2
digest=hashlib.sha256(exe.read_bytes()).hexdigest()
assert digest+'  Contents/MacOS/SurfaceControl' in (lab/'Expected.sha256').read_text()
print('Intel release binary against AppKit SDK: %d/2 normal paths return NSTerminateNow; deferred delegate and reply selector absent.'%cases)
(lab/'out/exit-test.sha256').write_text(digest+'\n')
