#!/bin/bash
# sudo resets the environment. This wrapper is the process the namespace launcher execs.
# Only the package folder is on the library path: the package must carry its own CUDA libraries.
export CUDA_DEVICE_ORDER=PCI_BUS_ID
PKG=$(cat /home/dino/engines/strata-glimmer-pr/harness/PKG_DIR)
export LD_LIBRARY_PATH="$PKG"
exec "$PKG/strata-glimmer" "$@"
