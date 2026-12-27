#!/bin/bash
# setup.sh one|two gpus dir : same flags as 2026-12-20
cd $HOME/$3
exec bash $HOME/work/maya-tr/ns.sh $1 $HOME/$3/maya.sh --setup --yes --plain --no-start --no-vision --ablation off --backend cuda --nvcc $HOME/cuda-12.9/bin/nvcc --host-compiler g++-14 --model nemochonk-maya-s --model-dir $HOME/models/maya/nemochonk --gpus $2 --port 8092
