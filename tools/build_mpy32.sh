#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
#
# Builds the 32-bit, single-precision MicroPython (unix port) for the memory test.
# Needs git, make, gcc with 32-bit support (Debian: gcc-multilib) and pkg-config.
#
#   tools/build_mpy32.sh WORKDIR
set -e
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
cd "$1"
[ -d micropython ] || git clone --depth 1 -b v1.24.1 https://github.com/micropython/micropython.git
cd micropython
work=$(pwd)
mkdir -p ports/unix/variants/photon32
cp "$here"/mpy32/mpconfigvariant.* ports/unix/variants/photon32/
make -C mpy-cross
make -C ports/unix VARIANT=photon32 submodules
make -C ports/unix VARIANT=photon32
echo
echo "export PHOTON_MPY=$work/ports/unix/build-photon32/micropython"
echo "export PHOTON_UNITTEST=$work/lib/micropython-lib/python-stdlib/unittest"
