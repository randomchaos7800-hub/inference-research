# Bench on NVIDIA stock 580.178.04 since 2026-12-31 ~05:05 (Dino)
Why: nvidia_rs v3.6.9 thermal guard accepts only 1..125 C; a P40 at <= 0 C (cold shed) reads None -> treated as overheat -> hard latch -> cudaSetDevice INVALID_STATE all boot (Neon 2 diagnosis).
Changed (backups *.bak-20261231-stock):
- /etc/modprobe.d: 00-block-stock-nvidia.conf and nvdriver.conf renamed *.off-stock; new 00-stock-mode-20261231.conf blocks nvidia_rs
- /etc/modules-load.d/nvdriver.conf: nvidia + nvidia_uvm (was nvidia_rs)
- nvdriver-devnodes.service disabled; new nvidia-stock-init.service (nodes + persistence), llama-qwen4.service.d/stock.conf
- /usr/local/bin/gpu-launch shim (stock: UUID pin + setpriv; nvidia_rs: old launcher). llama-qwen4-start, strata-big-start, ~/bin/play7b-start call it.
- strata-big-watchdog and p40-watchdog (watchdog.sh) fall back to nvidia-smi temps under stock.
Revert to nvidia_rs:
  sudo rm /etc/modprobe.d/00-stock-mode-20261231.conf
  sudo mv /etc/modprobe.d/00-block-stock-nvidia.conf.off-stock /etc/modprobe.d/00-block-stock-nvidia.conf
  sudo mv /etc/modprobe.d/nvdriver.conf.off-stock /etc/modprobe.d/nvdriver.conf
  sudo cp -a /etc/modules-load.d/nvdriver.conf.bak-20261231-stock /etc/modules-load.d/nvdriver.conf
  sudo systemctl disable nvidia-stock-init.service; sudo systemctl enable nvdriver-devnodes.service
  (gpu-launch and the watchdog fallbacks are safe to leave: they follow whichever driver is loaded)
  sudo systemctl reboot
