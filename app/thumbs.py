# SPDX-License-Identifier: GPL-3.0-only
"""Small previews, made in the background and remembered in data/cache/thumbnails."""
import ctypes, hashlib, os, sys
from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage, QImageReader
from store import CACHE

DIR = CACHE / "thumbnails"
SIZE = 520                 # in the cache on disk
HALF = SIZE // 2           # in memory, as long as the photos are shown small
_vips = None


def vips():
    global _vips
    if _vips is None:
        os.environ.setdefault("VIPS_CONCURRENCY", "2")
        import pyvips
        pyvips.cache_set_max(0)      # don't hold files open: Windows couldn't replace them
        _vips = pyvips
    return _vips


def tidy_memory():
    """Linux keeps large blocks that a program is done with, which adds up after a few big scans. This makes it take them back at once."""
    if not sys.platform.startswith("linux"): return
    try: ctypes.CDLL(None).mallopt(-3, 128 * 1024)          # -3: M_MMAP_THRESHOLD
    except (AttributeError, OSError): pass                  # another kind of Linux, without this


tidy_memory()
raw_reader = None            # fn(path) -> (jpeg data, orientation), set by the main window


def raw_picture(path):
    data, turn = raw_reader(path)
    if not data: raise ValueError("no picture inside the raw file")
    im = vips().Image.new_from_buffer(data, "")
    if turn > 1 and (not im.get_typeof("orientation") or im.get("orientation") == 1): im = im.copy(); im.set_type(vips().GValue.gint_type, "orientation", turn)
    return im.autorot()


def is_raw(path): return path.lower().endswith(".arw")


def picture(path, SIZE=SIZE):
    """An 8-bit sRGB image, at most SIZE pixels wide or high (0 = full size)."""
    v = vips(); SIZE = SIZE or 10 ** 7
    if is_raw(path): im = raw_picture(path).thumbnail_image(SIZE, height=SIZE, size="down")
    elif path.lower().endswith((".tif", ".tiff")):
        im = v.Image.new_from_file(path, access="sequential", unlimited=True)      # scans can be one huge block
        if im.interpretation in ("rgb", "rgb16", "srgb") and im.bands > 3:
            im = im.extract_band(0, n=3)          # the 4th channel is infrared dust data
        elif im.interpretation in ("b-w", "grey16") and im.bands > 1:
            im = im.extract_band(0)
        im = im.thumbnail_image(SIZE, height=SIZE, size="down")
        if im.interpretation == "cmyk": im = im.icc_transform("srgb") if im.get_typeof("icc-profile-data") else im.colourspace("srgb")
    else:
        im = v.Image.thumbnail(path, SIZE, height=SIZE, size="down")
    if im.get_typeof("icc-profile-data") and im.interpretation not in ("b-w", "grey16"):
        try: im = im.icc_transform("srgb")
        except v.Error: pass
    im = im.colourspace("srgb").cast("uchar")
    if im.hasalpha(): im = im.flatten(background=255)
    return im


def make(path, size=SIZE): return picture(path, size).jpegsave_buffer(Q=85, keep="none")


def to_qimage(im):
    if im.bands == 1: im = im.bandjoin([im, im])
    elif im.bands > 3: im = im.extract_band(0, n=3)
    b = im.write_to_memory(); q = QImage(b, im.width, im.height, im.width * 3, QImage.Format_RGB888); q.data_ = b; return q      # the picture uses b itself: a copy would double the memory


LIMIT = 120e6


def levels(path):
    """The full picture plus smaller copies for fast zooming: ([images], scale of the first one)."""
    v = vips(); w, h = (lambda i: (i.width, i.height))(raw_picture(path) if is_raw(path) else v.Image.new_from_file(path, **({"unlimited": True} if path.lower().endswith((".tif", ".tiff")) else {}))); k = min(1.0, (LIMIT / (w * h)) ** .5)
    out = [to_qimage(picture(path, int(max(w, h) * k) if k < 1 else 0))]
    while max(out[-1].width(), out[-1].height()) > 1400: q = out[-1]; out.append(to_qimage(v.Image.new_from_memory(q.data_, q.width(), q.height(), 3, "uchar").copy(interpretation="srgb").resize(.5)))
    return out, k


def key(path):
    s = os.stat(path)
    return DIR / (hashlib.sha1(f"{path}|{s.st_size}|{s.st_mtime_ns}".encode("utf-8", "surrogateescape")).hexdigest() + ".jpg")


class Signals(QObject):
    done = Signal(str, QImage)
    big = Signal(str, object)


class Big(QRunnable):
    """Loads something larger than a thumbnail: fn(path) -> anything."""
    def __init__(self, path, fn, sig): super().__init__(); self.path, self.fn, self.sig = path, fn, sig

    def run(self):
        try: r = self.fn(self.path)
        except Exception as e: r = e.with_traceback(None)      # the traceback would keep the photo open
        try: self.sig.big.emit(self.path, r)
        except RuntimeError: pass


class Job(QRunnable):
    def __init__(self, path, th, half): super().__init__(); self.path, self.th, self.half, self.sig, self.n = path, th, half, th.sig, th.n

    def load(self, k):
        r = QImageReader(str(k)); s = r.size()
        if self.half and s.isValid() and max(s.width(), s.height()) > HALF: r.setScaledSize(s.scaled(QSize(HALF, HALF), Qt.KeepAspectRatio))
        return r.read()

    def run(self):
        if self.th.n - self.n > self.th.keep: self.th.asked.discard(self.path); return      # scrolled past long ago
        img = QImage()
        try:
            k = key(self.path)
            if k.exists(): img = self.load(k)
            if img.isNull():
                data = make(self.path); img.loadFromData(data)
                if self.half: img = img.scaled(HALF, HALF, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                DIR.mkdir(parents=True, exist_ok=True); k.write_bytes(data)
        except Exception:
            pass
        if self.half and not img.isNull(): img.setText("half", "1")
        try: self.sig.done.emit(self.path, img)
        except RuntimeError: pass


class Thumbs:
    def __init__(self):
        self.sig = Signals(); self.pool = QThreadPool(); self.pool.setMaxThreadCount(2)
        self.asked = set(); self.n = 0; self.keep = 100; self.paused = False      # keep: how many requests back still matter

    def ask(self, path, half=False):
        if path not in self.asked and not self.paused:
            self.asked.add(path); self.n += 1
            self.pool.start(Job(path, self, half), self.n)     # newest request first: that's what's on screen

    def pause(self):
        """Lets go of all photos, so they can be replaced safely (needed on Windows)."""
        self.paused = True; self.pool.clear(); self.pool.waitForDone()

    def resume(self): self.paused = False; self.asked = set()

    def forget(self): self.pool.clear(); self.asked.clear()

    def rename(self, path, old_key):
        """After writing metadata the picture is the same, so keep its preview."""
        try: os.replace(old_key, key(path))
        except OSError: pass
