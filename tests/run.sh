#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Runs the tests on the finished Linux program: bash tests/run.sh, or bash tests/run.sh v21 mouse
# They use a real window on a virtual screen, so they need xvfb, openbox and xdotool, and pip packages numpy, pillow and tifffile for the sample photos.
# Everything happens in /tmp. A copy of the program is tested, with the code that is in app/ right now.
cd "$(dirname "$0")/.."; export FRAMENOTES_REPO=$PWD FRAMENOTES_ROOT=/tmp/framenotes-test/FrameNotes
[ -d build/linux/FrameNotes ] || { echo "Run bash packaging/build.sh first."; exit 1; }
rm -rf /tmp/framenotes-test; mkdir -p /tmp/framenotes-test; cp -r build/linux/FrameNotes /tmp/framenotes-test/; rm -rf $FRAMENOTES_ROOT/program/app $FRAMENOTES_ROOT/themes; cp -r app $FRAMENOTES_ROOT/program/app; cp -r themes $FRAMENOTES_ROOT/themes
[ -f "/tmp/samples/notes.txt" ] || python3 tests/make_samples.py /tmp/samples || exit 1
bad=0
for t in ${@:-test_engine lists mouse new ui2 ui3 v12 v13 v14 v15 v16 v17 v18 v19 v20 v21 v22 v23 v24}; do
  log=/tmp/framenotes-test/$t.log
  timeout 200 xvfb-run -a -s "-screen 0 1600x1000x24" bash -c "openbox & sleep 1; $FRAMENOTES_ROOT/program/python/bin/python3 -I -B '$PWD/tests/$t.py'" >"$log" 2>&1
  if grep -q "FAILURES: 0" "$log"; then echo "ok    $t"; else echo "FAIL  $t   see $log"; grep -E "^FAIL|[a-zA-Z]Error" "$log" | cut -c1-300; bad=1; fi
done; exit $bad
