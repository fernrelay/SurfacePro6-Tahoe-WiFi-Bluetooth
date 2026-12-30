"""Run the read-only macOS reporter against synthetic, deliberately private input."""

# SPDX-License-Identifier: GPL-2.0-only
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / "tools/check"
REGISTRY = """
  +-o Radio <class Controller, id 1>
    "SP6.WCL.build" = "S2"
    "SP6.WCL.requests" = 6
    "SP6.WCL.results" = 9
    "SP6.WCL.links" = 1
    "SSID" = "REDACT_ME"
  +-o Adapter <class IOUSBHostDevice, id 2>
    "idVendor" = 4742
    "idProduct" = 8268
"""
MOCK = {
    "uname": "Darwin",
    "sw_vers": "25G450",
    "ioreg": REGISTRY,
    "kmutil": "as.acidanthera.BlueToolFixup REDACT_ME",
    "kextstat": "",
    "networksetup": "Hardware Port: Ethernet\nDevice: en0\nHardware Port: Wi-Fi\nDevice: en7\nEthernet Address: REDACT_ME",
    "ipconfig": "192.0.2.157",
    "route": "  interface: en7",
    "system_profiler": '"controller_state" : "attrib_on",\n"controller_transport" : "USB",\n"address": "REDACT_ME"',
}


def test(shell, awk):
    source = CHECK.read_text()
    subprocess.run([shell, "-n", CHECK], check=True)

    def run(overrides=None, args=(), code=0, uid=501):
        mock = "awk() { " + shlex.quote(awk) + ' "$@"; }\n'
        for name, val in (MOCK | (overrides or {})).items():
            mock += (
                name
                + '() { printf "%s\\n" '
                + shlex.quote(val or "")
                + "; return "
                + str(int(val is None))
                + "; }\n"
            )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mock"
            path.write_text(mock + source.replace('"$EUID"', str(uid)))
            p = subprocess.run(
                [shell, path, *args], capture_output=True, text=True, timeout=10, check=False
            )
        assert p.returncode == code and not p.stderr, (p.returncode, p.stderr)
        assert "REDACT_ME" not in p.stdout and "192.0.2.157" not in p.stdout
        return p.stdout

    valid = run()
    for value in (
        "Driver  S2",
        "Completed links  1",
        "requests  6",
        "submitted records  9",
        "port  en7   IPv4  1",
        "via this port  1",
        "1286:204c  1",
        "BlueToolFixup  1",
        "Bluetooth  on",
    ):
        assert value in valid, value
    assert "IPv4  0" in run({"ipconfig": "169.254.1.3"})
    assert "via this port  0" in run({"route": "interface: utun5"})
    assert "port  -" in run({"networksetup": None})
    assert "1286:204c  0" in run(
        {
            "ioreg": REGISTRY.replace(
                '"idProduct"', '+-o Other <class Another, id 3>\n    "idProduct"'
            )
        }
    )
    assert "Driver  -" in run({"ioreg": None})
    assert "Bluetooth  -" in run({"system_profiler": None})
    assert "Driver  -" in run({"ioreg": REGISTRY.replace('"S2"', '"D1"')})
    s3 = (
        REGISTRY.replace('"S2"', '"S3"')
        + """
    "SP6.S3.same" = 2
    "SP6.S3.fwLoss" = 1
    "SP6.S3.eid" = 8
    "SP6.S3.reason" = 16
    "SP6.S3.rx" = 10737418240
    "SP6.S3.tx" = "REDACT_ME"
    "SP6.S3.unknown" = "REDACT_ME"
    "mw8897.wpa.retireCount" = 3
"""
    )
    candidate = run({"ioreg": s3})
    assert "Driver  S3" in candidate and "same AP 2" in candidate
    assert "retired 3" in candidate and "TX -  RX 10737418240" in candidate
    assert "losses 1" in candidate and "Last firmware loss event 8  reason 16" in candidate
    duplicate = s3 + '    "SP6.S3.reason" = 7\n'
    assert "Last firmware loss event 8  reason -" in run({"ioreg": duplicate})
    hidden = s3.replace('eid" = 8', 'eid" = "REDACT_ME"')
    assert "Last firmware loss event -  reason 16" in run({"ioreg": hidden})
    assert "Driver  -" in run({"ioreg": s3 + REGISTRY})
    assert "links  -" in run({"ioreg": REGISTRY.replace('links" = 1', 'links" = REDACT_ME')})
    s4 = (
        s3.replace('"S3"', '"S4"')
        + """
    "SP6.S4.received" = 2
    "SP6.S4.checked" = 2
    "SP6.S4.installed" = 1
    "SP6.S4.reused" = 1
    "SP6.S4.sent" = 2
    "SP6.S4.invalid" = 0
    "SP6.S4.stale" = 0
    "SP6.S4.inactive" = 0
    "SP6.S4.installFail" = 0
    "SP6.S4.sendFail" = 0
    "SP6.S4.other" = "REDACT_ME"
"""
    )
    report = run({"ioreg": s4})
    assert "Driver  S4" in report and "Last firmware loss event 8" in report
    assert "Group updates received 2  checked 2  installed 1  reused 1  replies queued 2" in report
    assert "Invalid 0  stale 0  inactive 0  install failures 0  send failures 0" in report
    assert "Group updates" not in candidate and "Group updates" not in valid
    duplicate4 = s4 + '   "SP6.S4.sent" = 10\n'
    assert "replies queued -" in run({"ioreg": duplicate4})
    for bad in ("4294967296", "-1", '"REDACT_ME"', "12345678901234567890"):
        data = s4.replace('S4.received" = 2', 'S4.received" = ' + bad)
        assert "Group updates received -" in run({"ioreg": data})
    run(args=("extra",), code=2)
    run(uid=0, code=2)
    run({"uname": "Linux"}, code=2)
    print(f"{Path(shell).name} / {Path(awk).name}: 22 synthetic reporter cases passed.")


if __name__ == "__main__":
    test(
        os.getenv("TEST_BASH") or shutil.which("bash"),
        os.getenv("TEST_AWK") or shutil.which("awk"),
    )
