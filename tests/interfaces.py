# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the patched C++ with synthetic records, no physical radio needed."""

import subprocess
import sys
from pathlib import Path


def main(p):
    def fn(txt, decl):
        i = txt.index(decl)
        return txt[i : txt.index("\n}", i) + 2]

    src = (p / "itl80211/openbsd/sys/_if_ether.h").read_text()
    code = (
        fn(src, "static inline int\nether_ifattach(")
        + "\n"
        + fn(src, "static inline void\nether_ifdetach(")
    )
    test = (
        """#include <cassert>
struct IOEthernetInterface { int dummy; };
struct _ifnet { IOEthernetInterface *iface; };
#define NULL nullptr
"""
        + code
        + """
int main(){
 _ifnet n={nullptr};
 IOEthernetInterface x[2]={{1},{2}};
 for(int i=0;i<1024;i++){
  int ok=ether_ifattach(&n,&x[i%2]);
  assert(ok==0 && n.iface==&x[i%2]);
  ether_ifdetach(&n);
  assert(n.iface==nullptr);
 }
}"""
    )
    (p / "iface.cpp").write_text(test)
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O2",
            "-Werror=return-type",
            "-fsanitize=address,undefined",
            "-fno-sanitize-recover=all",
            "-no-pie",
            "iface.cpp",
            "-o",
            "iface",
        ],
        check=True,
        cwd=p,
        timeout=30,
    )
    subprocess.run(["./iface"], check=True, cwd=p, timeout=12)
    print("S2: 1024 helper-pair tests passed under ASan/UBSan.")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
