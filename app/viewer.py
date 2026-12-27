# SPDX-License-Identifier: GPL-3.0-only
"""The full-size view and the larger preview on hover."""
import os
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QColor, QFont, QImage, QKeySequence, QPainter, QPainterPath, QPixmap, QShortcut
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget, QPushButton
import theme, thumbs
from theme import col

EXPOSURE = ("focal", "aperture", "shutter", "iso")


def lines(info):
    """Camera, lens and film on their own lines; the exposure on one: 50 mm   f/2.8   1/125 s   ISO 400"""
    out, done = [], False; d = {k: v for k, _, v in info}
    say = {"focal": lambda v: f"{v} mm", "aperture": str, "shutter": lambda v: f"{v} s", "iso": lambda v: f"ISO {v}"}
    for k, label, v in info:
        if k in EXPOSURE:
            if not done: out.append("    ".join(say[x](d[x]) for x in EXPOSURE if x in d)); done = True
        elif k in ("camera", "lens", "film", "date", "description", "title", "notes"): out.append(" ".join(str(v).split()))
        else: out.append(f"{label}: {' '.join(str(v).split())}")
    return out


def paint_info(p, r, text, font, compact=False):
    """White text on a dark strip along the bottom of r (or in a small box in its corner), readable on any photo."""
    if not text: return
    p.setFont(font); m = p.fontMetrics(); h = m.height() + 3; n = min(len(text), max(1, (r.height() // 2) // h)); box = QRectF(r.left(), r.bottom() + 1 - n * h - 18, r.width(), n * h + 18)
    if compact:
        w = min(r.width() - 24, max(m.horizontalAdvance(t) for t in text[:n]) + 30); box = QRectF(r.left() + 12, box.top() - 12, w, box.height()); c = QPainterPath(); c.addRoundedRect(box, 8, 8); p.fillPath(c, QColor(12, 12, 14, 190))
    else: p.fillRect(box, QColor(12, 12, 14, 190))
    p.setPen(QColor("#ffffff"))
    for i, t in enumerate(text[:n]): p.drawText(QRectF(box.left() + 14, box.top() + 9 + i * h, box.width() - 28, h), Qt.AlignVCenter | Qt.AlignLeft, m.elidedText(t, Qt.ElideRight, int(box.width()) - 28))


class Hover(QWidget):
    """Lives inside the main window and lets every click through."""
    SIZES = {"small": 420, "medium": 620, "large": 900}

    def __init__(self, parent, th):
        super().__init__(parent); self.setAttribute(Qt.WA_TransparentForMouseEvents); self.setFocusPolicy(Qt.NoFocus); self.hide(); self.pool = QThreadPool(); self.pool.setMaxThreadCount(1)
        self.path = ""; self.pix = None; self.text = []; self.kept = {}; self.th = th; self.sig = thumbs.Signals(); self.sig.big.connect(self.arrived)

    def go(self): self.path = ""; self.pool.clear(); self.hide()

    def look_at(self, path, small, tile, size, info):
        try: k = (path, os.stat(path).st_mtime_ns)
        except OSError: return
        self.path, self.k, self.text = path, k, lines(info); self.pix = self.kept.get(k) or small or None
        if not self.pix: return
        W, H = self.parent().width() - 16, self.parent().height() - 16; m = self.SIZES.get(size, 620); s = self.pix.size().scaled(QSize(min(m, W), min(m, H)), Qt.KeepAspectRatio); s = s.expandedTo(QSize(min(260, W), 1))
        x = tile.right() + 10 if tile.right() + 10 + s.width() <= W else tile.left() - 10 - s.width() if tile.left() - 10 - s.width() >= 8 else W + 8 - s.width()
        y = max(8, min(tile.center().y() - s.height() // 2, H + 8 - s.height())); self.setGeometry(x, y, s.width(), s.height()); self.raise_(); self.show(); self.update()
        if k not in self.kept: self.pool.clear(); self.pool.start(thumbs.Big(path, lambda p: thumbs.to_qimage(thumbs.picture(p, 1100)), self.sig))

    def arrived(self, path, r):
        if isinstance(r, QImage) and path == self.path:
            if len(self.kept) >= 6: self.kept.pop(next(iter(self.kept)))
            self.pix = self.kept[self.k] = QPixmap.fromImage(r); self.update()

    def paintEvent(self, _):
        if not self.pix: return
        p = QPainter(self); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); r = self.rect(); c = QPainterPath(); c.addRoundedRect(QRectF(r), 8, 8); p.setClipPath(c); p.fillRect(r, QColor("#0c0c0e"))
        q = QRect(QPoint(0, 0), self.pix.size().scaled(r.size(), Qt.KeepAspectRatio)); q.moveCenter(r.center()); p.drawPixmap(q, self.pix); paint_info(p, r, self.text, self.font())
        p.setClipping(False); p.setPen(col("edge")); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(r).adjusted(.5, .5, -.5, -.5), 8, 8)


class Canvas(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__(); self.imgs, self.fit, self.z, self.c, self.drag, self.text, self.note = [], True, 1.0, QPointF(), None, [], ""; self.setMinimumSize(300, 200); self.setCursor(Qt.OpenHandCursor)

    def show_images(self, imgs, keep=False):
        old = self.imgs[0].width() if self.imgs else 0; self.imgs = imgs
        if not keep: self.fit = True
        elif old and not self.fit: k = imgs[0].width() / old; self.c *= k; self.z /= k
        self.refit()

    def fitting(self): i = self.imgs[0]; s = self.devicePixelRatioF(); return min(self.width() * s / i.width(), self.height() * s / i.height(), 1.0 if self.real else 1e9)
    real = True

    def refit(self):
        if self.imgs and self.fit: self.z = self.fitting(); self.c = QPointF(self.imgs[0].width() / 2, self.imgs[0].height() / 2)
        self.update(); self.changed.emit()

    def resizeEvent(self, _): self.refit()

    def zoom(self, z, at=None):
        if not self.imgs: return
        s = self.devicePixelRatioF(); mid = QPointF(self.width() / 2, self.height() / 2); at = at or mid; low = min(self.fitting(), 1.0); z = max(low, min(8.0, z)); p = self.c + (at - mid) * s / self.z
        self.z = z; self.c = p - (at - mid) * s / z; self.fit = z <= low * 1.001; self.hold(); self.refit()

    def hold(self):
        """Keeps the picture from being dragged out of sight."""
        i = self.imgs[0]; s = self.devicePixelRatioF()
        lim = lambda v, n, w: n / 2 if n <= w else max(w / 2, min(n - w / 2, v))
        self.c = QPointF(lim(self.c.x(), i.width(), self.width() * s / self.z), lim(self.c.y(), i.height(), self.height() * s / self.z))

    def wheelEvent(self, e):
        if e.angleDelta().y(): self.zoom(self.z * (1.25 if e.angleDelta().y() > 0 else .8), e.position())

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.drag = (e.position(), QPointF(self.c)); self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.drag and self.imgs: self.c = self.drag[1] - (e.position() - self.drag[0]) * self.devicePixelRatioF() / self.z; self.hold(); self.update()

    def mouseReleaseEvent(self, _): self.drag = None; self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, e): self.zoom(1.0, e.position()) if self.fit and self.z < 1 else self.to_fit()

    def to_fit(self): self.fit = True; self.refit()

    def paintEvent(self, _):
        p = QPainter(self); p.fillRect(self.rect(), QColor("#0c0c0e"))
        if self.imgs:
            s = self.devicePixelRatioF(); i, k = self.imgs[0], 1.0
            for x in self.imgs:                         # the smallest copy that is still sharp enough
                if x.width() / self.imgs[0].width() >= self.z * .99: i, k = x, x.width() / self.imgs[0].width()
            w, h = self.imgs[0].width() * self.z / s, self.imgs[0].height() * self.z / s; o = QPointF(self.width() / 2, self.height() / 2) - self.c * self.z / s
            see = QRectF(o.x(), o.y(), w, h).intersected(QRectF(self.rect())); src = QRectF((see.x() - o.x()) * s / self.z * k, (see.y() - o.y()) * s / self.z * k, see.width() * s / self.z * k, see.height() * s / self.z * k)
            p.setRenderHint(QPainter.SmoothPixmapTransform, self.z < 2); p.drawImage(see, i, src)
        if self.note: p.setPen(QColor("#d0d0d6")); p.drawText(self.rect().adjusted(20, 14, -20, -14), Qt.AlignHCenter | (Qt.AlignTop if self.imgs else Qt.AlignVCenter) | Qt.TextWordWrap, self.note)
        f = QFont(self.font()); paint_info(p, self.rect(), self.text, f, True)


class Viewer(QDialog):
    def __init__(self, parent, model, row, info, settings, th):
        super().__init__(parent); self.setWindowFlag(Qt.WindowMaximizeButtonHint); self.model, self.row, self.info, self.s = model, row, info, settings; self.pool = QThreadPool(); self.pool.setMaxThreadCount(1); self.scale = 1.0; self.path = ""
        self.sig = thumbs.Signals(); self.sig.big.connect(self.arrived); v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); self.cv = Canvas(); v.addWidget(self.cv, 1); bar = QHBoxLayout(); bar.setContentsMargins(12, 8, 12, 8); bar.setSpacing(6); v.addLayout(bar)
        def tool(i, tip, fn, key=None):
            b = QToolButton(); theme.set_icon(b, i); b.setIconSize(QSize(20, 20)); b.setToolTip(tip); b.setAccessibleName(tip); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda *_: fn()); bar.addWidget(b); return b
        self.prev = tool("left", "Previous photo (Left arrow)", lambda: self.step(-1)); self.next = tool("right", "Next photo (Right arrow)", lambda: self.step(1)); self.name = QLabel(); bar.addSpacing(8); bar.addWidget(self.name, 1)
        tool("minus", "Zoom out (-)", lambda: self.cv.zoom(self.cv.z * .8)); self.zl = QLabel(objectName="muted"); self.zl.setFixedWidth(52); self.zl.setAlignment(Qt.AlignCenter); bar.addWidget(self.zl); tool("plus", "Zoom in (+)", lambda: self.cv.zoom(self.cv.z * 1.25))
        for t, fn in (("Fit", self.cv.to_fit), ("100%", lambda: self.cv.zoom(1.0 / self.scale))): b = QPushButton(t, objectName="quiet"); b.setFocusPolicy(Qt.NoFocus); b.setAutoDefault(False); b.clicked.connect(lambda *_, fn=fn: fn()); bar.addWidget(b)
        self.ib = tool("info", "Show or hide the photo data (I)", self.flip); b = QPushButton("Close"); b.setFocusPolicy(Qt.NoFocus); b.setAutoDefault(False); b.clicked.connect(self.accept); bar.addSpacing(6); bar.addWidget(b)
        for k, fn in ((Qt.Key_Left, lambda: self.step(-1)), (Qt.Key_Right, lambda: self.step(1)), (Qt.Key_Space, lambda: self.step(1)), (Qt.Key_Plus, lambda: self.cv.zoom(self.cv.z * 1.25)), (Qt.Key_Minus, lambda: self.cv.zoom(self.cv.z * .8)), (Qt.Key_0, self.cv.to_fit),
                      (Qt.Key_1, lambda: self.cv.zoom(1.0 / self.scale)), (Qt.Key_I, self.flip), (Qt.Key_F11, self.full), (Qt.Key_F, self.full), (Qt.Key_Return, self.accept), (Qt.Key_Enter, self.accept)): QShortcut(QKeySequence(k), self, activated=fn)
        self.cv.changed.connect(lambda: self.zl.setText(f"{self.cv.z * self.scale * 100:.0f}%" if self.cv.imgs and self.ready else "")); self.ready = False
        g = parent.screen().availableGeometry(); self.resize(int(g.width() * .88), int(g.height() * .88)); self.load()

    def full(self): self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def flip(self): self.s["info_in_viewer"] = not self.s["info_in_viewer"]; self.write_info()

    def write_info(self): self.cv.text = lines(self.info(self.path)) if self.s["info_in_viewer"] else []; self.cv.update()

    def step(self, d):
        r = self.row + d
        if 0 <= r < len(self.model.files): self.row = r; self.load()

    def load(self):
        self.path = f = self.model.files[self.row]; n = len(self.model.files); self.ready = False; self.scale = 1.0; self.setWindowTitle(os.path.basename(f)); self.name.setText(f"{os.path.basename(f)}   ({self.row + 1} of {n})"); self.prev.setEnabled(self.row > 0); self.next.setEnabled(self.row < n - 1)
        small = self.model.pix.get(f); self.cv.real = False; self.cv.note = "" if small else "Opening…"; self.cv.show_images([small.toImage()] if small else []); self.write_info(); small = None; self.pool.clear(); self.pool.start(thumbs.Big(f, thumbs.levels, self.sig))

    def arrived(self, path, r):
        if path != self.path: return
        self.cv.real = True
        if isinstance(r, Exception): self.cv.note = "This photo can't be shown."; self.cv.imgs = []; self.cv.update(); return
        imgs, self.scale = r; self.ready = True; self.cv.note = f"Very large photo, shown at {self.scale * 100:.0f}% of its size" if self.scale < 1 else ""; self.cv.show_images(imgs, True)

    def done(self, r): self.path = ""; self.pool.clear(); self.pool.waitForDone(); self.cv.imgs = []; super().done(r)      # lets go of the photo right away
