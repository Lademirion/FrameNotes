WHAT FRAMENOTES IS BUILT ON
===========================
FrameNotes itself: GNU General Public License, version 3 (FrameNotes-GPL-3.txt here, LICENSE in the source code).
The parts below are included unchanged, apart from leaving out pieces that FrameNotes doesn't use. You may replace
them with your own versions: they are ordinary files in the "program" folder.

  Part                          Licence                        Text here                   Source code
  ExifTool 13.69                Artistic or GPL                perl-Artistic.txt, FrameNotes-GPL-3.txt   https://exiftool.org
    packaged by exiftool-vendored  MIT                         exiftool-package-LICENSE.txt
  Qt 6.12.1, PySide6, Shiboken  LGPL 3                         LGPL-3.txt, FrameNotes-GPL-3.txt
                                                               https://code.qt.io/cgit/pyside/pyside-setup.git
                                                               https://download.qt.io/official_releases/qt/
  libvips 8.18.8                LGPL 2.1 or later              LGPL-2.1.txt                https://github.com/libvips/libvips
    and the image libraries inside it, listed at               https://github.com/kleisauke/pyvips-binary
    packaged by pyvips-binary                                  libvips-LICENSE.txt
  pyvips 3.2.0                  MIT                            pyvips-LICENSE.txt          https://github.com/libvips/pyvips
  cffi 2.1.1                    MIT                            cffi-LICENSE.txt            https://github.com/python-cffi/cffi
  Python 3.12.16                PSF                            python-LICENSE.txt          https://www.python.org
  Perl 5.44.0                   Artistic or GPL                perl-Artistic.txt           https://www.perl.org
  OpenSSL 3.6.5                 Apache 2.0                     openssl-LICENSE.txt         https://www.openssl.org
  libffi, expat, bzip2, liblzma, zlib, libuuid, xcb-util       see the files with those names
  Python, Perl and the libraries after them were built by conda-forge: https://conda-forge.org

The list of cities inside ExifTool comes from GeoNames (https://www.geonames.org), licence CC BY 4.0.
The map comes from OpenStreetMap (https://www.openstreetmap.org/copyright), licence ODbL.
