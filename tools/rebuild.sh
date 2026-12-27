#!/bin/sh
set -e
cd /usr/src/tools
make hdboot
sync
echo BUILD_OK
