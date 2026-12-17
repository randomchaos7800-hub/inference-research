#!/bin/bash
# usage: gate.sh NAME WORKTREE  -> fork-9-logs/gate/NAME.{log,result}
N=$1; W=$2; cd "$W" || exit 1
export PATH=$HOME/.cargo/bin:$PATH
D=/home/dino/work/stack-cr-backlog/pr1820-logs/gate; L=$D/$N; : > $L.result; : > $L.log
KS=/home/dino/work/kbuild/validation-sysroot/usr/src/linux-7.3.6-2
step(){ name=$1; shift; echo "=== $name $(date +%T)" >> $L.log; if "$@" >> $L.log 2>&1; then echo "PASS $name" >> $L.result; else echo "FAIL $name (rc=$?)" >> $L.result; fi; }
touch $L.stamp; echo "head $(git rev-parse HEAD)" >> $L.result
step fmt cargo fmt --all -- --check
step clippy cargo clippy --workspace --all-targets -- -D warnings
step test cargo test --workspace
step modules make modules KERNEL_UNAME=7.3.6-2-default KERNEL_SOURCES=$KS KERNEL_OUTPUT=$KS-obj/x86_64/default
step check_kernel_module python3 tools/check_kernel_module.py
step audit-codegen make -C src/nvidia audit-codegen
step native-codegen python3 tools/check_native_codegen.py
step gate_cases env NV_RS_KERNEL_IBT=1 python3 -m unittest tests/kernel-module-gate/test_gate_cases.py
step kernel_archive python3 tests/kernel-module-gate/test_kernel_archive.py
ko=$(find . -name nvidia_rs.ko -newer $L.stamp -not -path './target/*' | head -1); echo "ko $ko $(sha256sum $ko 2>/dev/null | cut -c1-16) buildid $(readelf -n $ko 2>/dev/null | awk '/Build ID/{print $3}')" >> $L.result
step new_tests cargo test -p nv-rs-core --lib gm107_clock
step host_fixtures bash src/nvidia/kernel/run-host-fixtures.sh
step kernel_unit bash tools/test_kernel_unit.sh
echo DONE >> $L.result
