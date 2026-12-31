"""Exercise the portable code and lint the exact Objective-C++ shutdown path."""
import pathlib,sys,subprocess,tempfile,os,plistlib,hashlib
lab=pathlib.Path(__file__).resolve().parents[1]
if not __debug__:
    raise SystemExit("Do not use python -O")
def check():
    body=(lab/"app/main.mm").read_text(encoding="utf8")
    term=body.split("- (NSApplicationTerminateReply)applicationShouldTerminate:",1)[1].split("\n}",1)[0]
    assert term.count("return NSTerminateNow;")==2
    assert not any(x in body for x in ("NSTerminateLater","replyToApplicationShouldTerminate","NSTerminateCancel","stopModal","runModal"))
    assert not any(x in term for x in ("io.","lamp.","keys ","dispatch_","scheduledTimer","sleep(","waitUntil","performSelector","[self tick]"))
    assert all("["+i+" invalidate]" in term for i in ("timer","keyTimer","until"))
    assert "NSActivityAutomaticTerminationDisabled | NSActivitySuddenTerminationDisabled" in body
    assert "if(quitting || standby.sleeping || hiddenSession)return;" in body
    assert "[me sendLock:YES]" in body and "[self sendLock:NO]" in body
    assert body.count("pad::send(kVK_ANSI_Q,keymap::Ct|keymap::Cm)")==1
    assert "relay.sample" in body and "relay.pause" in body
    data=plistlib.loads((lab/"app/Info.plist").read_bytes())
    assert data["CFBundleShortVersionString"]=="1.1.1" and data["CFBundleIdentifier"]=="io.fernrelay.SurfaceControlP1"
    app="\n".join(f.read_text(encoding="utf8") for f in (lab/"app").iterdir() if f.suffix in {".mm",".hpp"})
    assert not any(s in app for s in ("sudo ","pmset ","AuthorizationExecute","/bin/sh","system(","popen(","NSTask"))
    assert '@"touch-P1-v1"' in app and "CGDisplayIsBuiltin" in app and "CGDisplayIsAsleep" in app
    assert data["CFBundleVersion"]=="3"
    assert not any(token in app for token in ("CGRequestPostEventAccess","AXIsProcessTrustedWithOptions",
      "kAXTrustedCheckOptionPrompt","tccutil","TCC.db","AXValueAttribute","AXSelectedTextAttribute"))
    assert app.count("Privacy_Accessibility")==1
    grant=body.split("- (void)grant {",1)[1].split("\n}",1)[0]
    assert "Privacy_Accessibility" in grant and "openURL:p" in grant
    assert body.count("@selector(grant)")==1 and "[self grant]" not in app
    assert "activateFileViewerSelectingURLs" in body and "autoKey.enabled=state.supportsAutomatic()" in body
    kb=(lab/"app/Keyboard.hpp").read_text(encoding="utf8")
    assert "if(!state().canDetect())return false;" in kb and "if(!canType())return false;" in kb
    assert "if(!pad::permitted()){stick.clear();" in kb and "if(!pad::send(51,0))[t invalidate]" in kb
    assert "CGPreflightPostEventAccess" not in (lab/"app/Bridge.hpp").read_text()
    assert "if(!pad::permitted()){[self accessHelp];return;}" in body
    print("PASS permission flow: no system prompt request APIs, only manual settings navigation and separate checks.")
    print("Source checks: immediate termination, no deferred reply or firmware I/O, identity and privilege checks OK",flush=True)
def main():
    check()
    with tempfile.TemporaryDirectory() as t:
        for name in ("access","core","keys","session","driver_exit"):
            flags=["-std=c++17","-O1","-g","-Wall","-Wextra","-Werror","-fno-omit-frame-pointer","-fsanitize=address,undefined","-fno-sanitize-recover=all"]
            if sys.platform.startswith("linux"):flags+=["-no-pie"]
            exe=pathlib.Path(t)/name
            subprocess.run([os.environ.get("CXX","c++"),*flags,"tests/"+name+".cpp","-o",exe],cwd=lab,check=True)
            subprocess.run([exe],cwd=lab,check=True)
    print("All policy and regression tests passed under ASan + UBSan.")
if __name__=="__main__":main()
