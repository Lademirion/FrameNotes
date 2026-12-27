#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Puts the finished programs together in build/ and packs them into out/. Run packaging/get_parts.py first.
# Needs bash, gcc with static glibc, and mingw-w64 (Fedora: gcc glibc-static mingw64-gcc; Debian/Ubuntu: gcc mingw-w64).
set -e; cd "$(dirname "$0")/.."; [ -d parts/pyvips ] || { echo "Run python3 packaging/get_parts.py first."; exit 1; }
L=build/linux/FrameNotes; N=build/windows/FrameNotes; PV=$(echo parts/pyvips/pyvips-*/pyvips)
rm -rf build; mkdir -p "$L/program" "$N/program" out

trimqt() { # keep only the parts of Qt that are used
  ( cd "$1/PySide6"
    rm -rf qml Qt/qml examples doc glue include typesystems metatypes Qt/metatypes scripts support translations Qt/translations resources Qt/resources lib/cmake Qt/libexec *.pyi *.lib *.exe designer linguist lrelease lupdate lconvert assistant balsam* qml* svgtoqml uic rcc
    find . \( -iname '*Qml*' -o -iname '*Quick*' -o -iname '*Labs*' -o -iname '*Lottie*' -o -iname '*Designer*' -o -iname '*QtHelp*' -o -iname '*Qt6Help*' -o -iname '*Sql*' -o -iname '*QtTest*' -o -iname '*Qt6Test*' -o -iname '*UiTools*' -o -iname 'opengl32sw.dll' -o -iname '*OpenGLWidgets*' -o -iname '*PrintSupport*' -o -iname '*Concurrent*' -o -iname '*WaylandCompositor*' -o -iname '*WaylandEglCompositor*' -o -iname '*EglF*' \) -exec rm -rf {} + 2>/dev/null || true
    for d in plugins Qt/plugins; do [ -d $d ] && (cd $d; rm -rf sqldrivers qmltooling qmllint designer help printsupport egldeviceintegrations generic networkinformation assetimporters; rm -f platforminputcontexts/*virtualkeyboard* platforms/*{eglfs,linuxfb,vnc,vkkhr,minimalegl,direct2d}*); done; true ) ; }

trimpy() { # and of Python
  ( cd "$1"; rm -rf lib-dynload/{_tkinter,_curses,_curses_panel,_crypt,nis,_sqlite3,readline,_test}*.so sqlite3 curses venv test idlelib tkinter ensurepip lib2to3 turtledemo site-packages distutils pydoc_data __pycache__ config-3.12*
    find . -name __pycache__ -type d -exec rm -rf {} + ; true ) ; }

echo "Linux"
P=$L/program/python; mkdir -p $P/bin $P/lib; cp parts/linux/bin/python3.12 $P/bin/python3
cp -r parts/linux/lib/python3.12 $P/lib/; trimpy $P/lib/python3.12
for l in libz.so.1 libffi.so.8 libssl.so.3 libcrypto.so.3 libexpat.so.1 liblzma.so.5 libbz2.so.1.0 libuuid.so.1; do cp -L parts/linux/lib/$l $P/lib/; done
S=$P/lib/python3.12/site-packages; mkdir -p $S; cp -r parts/packages-linux/{PySide6,shiboken6,cffi,pyvips_binary.libs} parts/packages-linux/*.so "$PV" $S/; trimqt $S
for l in cursor.so.0 icccm.so.4 image.so.0 keysyms.so.1 render-util.so.0 util.so.1; do cp -L parts/linux/lib/libxcb-$l $S/PySide6/Qt/lib/; done
mkdir -p $L/program/perl/bin $L/program/perl/lib; cp parts/linux/bin/perl $L/program/perl/bin/; cp -r parts/linux/lib/perl5 $L/program/perl/lib/
find $L/program/perl \( -name '*.pod' -o -name '*.a' -o -name '*.h' -o -name Pod -o -name CPAN -o -name unicore.txt -o -name TAP -o -name 'Test*' \) -prune -exec rm -rf {} +
cp -r parts/exiftool-linux/package/bin $L/program/exiftool; (cd $L/program/exiftool; rm -rf config_files arg_files fmt_files build_geolocation MANIFEST META* Makefile.PL perl-Image* t html)
gcc -O2 -static -o $L/FrameNotes packaging/launch_linux.c

echo "Windows"
P=$N/program/python; mkdir -p $P
cp parts/windows/{python.exe,pythonw.exe} parts/windows/*.dll $P/; rm -f $P/{vcamp140,vcomp140,concrt140,ucrtbase}.dll $P/api-ms-*.dll
cp -r parts/windows/DLLs $P/; rm -f $P/DLLs/{_msi*,_sqlite3*,_wmi*,_tkinter*,_test*,*.pdb,xxlimited*,tcl*,tk*}
for l in ffi-8 libexpat expat liblzma libbz2 bzip2 zlib libssl-3-x64 libcrypto-3-x64 libmpdec-4; do cp parts/windows/Library/bin/$l.dll $P/ 2>/dev/null || true; done
cp -r parts/windows/Lib $P/Lib; trimpy $P/Lib
S=$P/Lib/site-packages; mkdir -p $S; cp -r parts/packages-windows/{PySide6,shiboken6,cffi} parts/packages-windows/*.pyd parts/packages-windows/*.dll "$PV" $S/; trimqt $S
cp -r parts/exiftool-windows/package/bin $N/program/exiftool
T=$(mktemp -d); (cd packaging; x86_64-w64-mingw32-windres icon.rc -O coff -o $T/icon.o; x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows -o ../$N/FrameNotes.exe launch_win.c $T/icon.o); rm -r $T

for T in $L $N; do
  cp -r app $T/program/app; rm -rf $T/program/app/__pycache__; cp -r themes $T/themes; cp packaging/README.txt $T/
  cp -r licenses $T/program/licenses; cp LICENSE $T/program/licenses/FrameNotes-GPL-3.txt
done
python3 - <<'P'
import tarfile, zipfile
from pathlib import Path
with zipfile.ZipFile("out/FrameNotes-windows.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p in sorted(Path("build/windows/FrameNotes").rglob("*")): z.write(p, p.relative_to("build/windows"))
def plain(i): i.uid = i.gid = 0; i.uname = i.gname = ""; return i
with tarfile.open("out/FrameNotes-linux.tar.gz", "w:gz") as t: t.add("build/linux/FrameNotes", "FrameNotes", filter=plain)
P
du -sh $L $N; ls -l out
