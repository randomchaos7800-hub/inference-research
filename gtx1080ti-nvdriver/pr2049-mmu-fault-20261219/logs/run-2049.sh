#!/bin/bash
set -u
source ~/candidate-nvenc-1215/lib.sh
H=$HOME/pr2049-hw
C=$HOME/candidate-nvenc-1215-cr
KO=$HOME/restack2-build/pr2049-on-G/kernel-open/nvidia_rs.ko
L=(sudo env LD_LIBRARY_PATH=$HOME/cuda-12.9/lib64 python3 $HOME/restack2-build/pr2049-on-G/tools/rmapi_namespace_launcher.py
   --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 --)
mkdir -p "$H"
cd "$H"

echo "=== PR #2049 + restack2/G HARDWARE TEST ($(date -Is)) ==="
echo "KO sha256: $(sha256sum "$KO")"

# Production is already up and has initialized both cards; unload production and load #2049+restack2/G
if lsmod | grep -q "^nvidia_rs "; then
  echo "=== Unloading production nvidia_rs ==="
  unload || { echo "PROD UNLOAD FAILED"; exit 4; }
fi

TA=$(date "+%F %T")
echo "=== Loading #2049+restack2/G nvidia_rs.ko ==="
load_ko "$KO" || { echo "LOAD FAILED"; exit 1; }
sleep 3

echo "=== 1. nvidia-smi ==="
"${L[@]}" nvidia-smi --query-gpu=index,name,pci.bus_id,clocks.sm,clocks.mem,temperature.gpu,power.limit --format=csv 2>&1 | tail -3

echo "=== 2. Normal CUDA smoke + P2P ==="
"${L[@]}" timeout -k 5 120 "$HOME/torch-venv/bin/python" "$C/smoke.py" 2>&1 | grep -E "devices|card|peer|SMOKE"

echo "=== 3. Managed memory + revoke probe (no-regression check) ==="
"${L[@]}" env LD_LIBRARY_PATH=$HOME/cuda-12.9/lib64 timeout -k 5 180 ~/nvdriver-logs/prtests/managed 192 200 2>&1 | tail -2
echo "  managed rc=${PIPESTATUS[0]}"
"${L[@]}" env LD_LIBRARY_PATH=$HOME/cuda-12.9/lib64 timeout -k 5 180 ~/restack2-hw/revoke-probe 64 8 2>&1 | tail -4
echo "  revoke-probe rc=${PIPESTATUS[0]}"

echo "=== 4. Control valid store on card 0 and card 1 ==="
"${L[@]}" timeout -k 5 30 python3 "$H/cuda_fault_2049.py" control 0
echo "  control0 rc=$?"
"${L[@]}" timeout -k 5 30 python3 "$H/cuda_fault_2049.py" control 1
echo "  control1 rc=$?"

TF=$(date "+%F %T")
echo "=== 5. Illegal-address store to 0xdead0000 on card 0 ==="
"${L[@]}" timeout -k 5 30 python3 "$H/cuda_fault_2049.py" fault 0 0xdead0000
echo "  fault0 rc=$?"
sleep 2

echo "=== 6. Kernel log around fault ==="
sudo journalctl -k --since "$TF" --no-pager | grep -iE "xid|fault|mmu|rc|pfifo|4c47|nvidia_rs|timed out|warn|bug|oops" | head -n 50

echo "=== 7. Card 1 isolation check (after card 0 faulted) ==="
"${L[@]}" timeout -k 5 30 python3 "$H/cuda_fault_2049.py" control 1
echo "  card1-after-card0-fault rc=$?"

echo "=== 8. New context on card 0 (expected 999 until step-3 GR reset) ==="
"${L[@]}" timeout -k 5 30 python3 "$H/cuda_fault_2049.py" control 0
echo "  card0-new-ctx-after-fault rc=$?"

echo "=== 9. Kernel log since load (full summary) ==="
sudo journalctl -k --since "$TA" --no-pager > "$H/dmesg-2049.log"
wc -l "$H/dmesg-2049.log"
echo "=== DONE ($(date -Is)) ==="
