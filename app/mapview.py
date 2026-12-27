# SPDX-License-Identifier: GPL-3.0-only
"""Map window for picking a GPS position. The only part of FrameNotes that uses the internet, and only after you allow it."""
import json, math
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl, QUrlQuery, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkDiskCache, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget)
import fields as fl, theme
from store import CACHE

AGENT = b"FrameNotes/1.3 (photo metadata editor; personal use)"
SEARCH = "https://nominatim.openstreetmap.org/search"
REVERSE = "https://nominatim.openstreetmap.org/reverse"


def read_address(got):
    """Place, city, region and country from an answer of OpenStreetMap."""
    a = got.get("address") or {}; first = lambda *ks: next((str(a[k]) for k in ks if a.get(k)), "")
    city = first("city", "town", "village", "hamlet", "municipality")
    known = str(got.get("name") or "") if got.get("category") in ("tourism", "historic", "leisure", "natural", "railway", "aeroway") else ""
    near = next((str(a[k]) for k in ("neighbourhood", "quarter", "suburb", "borough", "city_district", "hamlet", "village", "road") if a.get(k) and a[k] != city), "")
    return {"place": known or near, "city": city, "region": first("state", "province", "region", "county"), "country": first("country")}


def world(lat, lon, z):
    n = 256 * 2 ** z; s = math.sin(math.radians(max(-85.05, min(85.05, lat))))
    return QPointF((lon + 180) / 360 * n, (.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n)


def unworld(p, z):
    n = 256 * 2 ** z
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * p.y() / n)))), (p.x() / n * 360) % 360 - 180


class Map(QWidget):
    picked = Signal(float, float); trouble = Signal(str)

    def __init__(self, store, net):
        super().__init__(); self.store, self.net = store, net
        lat, lon, z = (store.settings["map_last_position"] + [59.33, 18.07, 5])[:3]
        self.z = int(max(2, min(19, z))); self.c = world(lat, lon, self.z); self.pin = None
        self.tiles, self.busy, self.failed = {}, {}, set(); self.drag = None; self.live = False
        self.setMinimumSize(560, 380); self.setCursor(Qt.CrossCursor); self.setFocusPolicy(Qt.StrongFocus)

    def go(self, lat, lon, z=None):
        self.z = z or self.z; self.c = world(lat, lon, self.z); self.update()

    def position(self): return (*unworld(self.c, self.z), self.z)

    def zoom(self, step, at=None):
        z = max(2, min(19, self.z + step))
        if z == self.z: return
        at = at or QPointF(self.width() / 2, self.height() / 2); off = at - QPointF(self.width() / 2, self.height() / 2)
        k = 2.0 ** (z - self.z); self.c = (self.c + off) * k - off; self.z = z
        for r in list(self.busy.values()): r.abort()
        self.update()

    def fetch(self, k):
        if not self.live or k in self.busy or k in self.failed or len(self.busy) >= 6: return
        z, x, y = k
        r = QNetworkRequest(QUrl(self.store.settings["map_tiles"].format(z=z, x=x, y=y)))
        r.setRawHeader(b"User-Agent", AGENT); r.setTransferTimeout(15000)
        r.setAttribute(QNetworkRequest.CacheLoadControlAttribute, QNetworkRequest.PreferCache)
        rep = self.net.get(r); self.busy[k] = rep; rep.finished.connect(lambda: self.got(k, rep))

    def got(self, k, rep):
        self.busy.pop(k, None); rep.deleteLater(); p = QPixmap()
        if rep.error() == QNetworkReply.NoError and p.loadFromData(rep.readAll()):
            if len(self.tiles) > 600: self.tiles.clear()
            self.tiles[k] = p; self.trouble.emit("")
        elif rep.error() != QNetworkReply.OperationCanceledError:
            self.failed.add(k); self.trouble.emit("The map could not be loaded. Check the internet connection, or type the position instead.")
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.SmoothPixmapTransform); p.fillRect(self.rect(), theme.col("well"))
        if not self.live: return
        n = 2 ** self.z; tl = self.c - QPointF(self.width() / 2, self.height() / 2); want = []
        for tx in range(math.floor(tl.x() / 256), math.floor((tl.x() + self.width()) / 256) + 1):
            for ty in range(max(0, math.floor(tl.y() / 256)), min(n - 1, math.floor((tl.y() + self.height()) / 256)) + 1):
                k = (self.z, tx % n, ty); r = QRectF(tx * 256 - tl.x(), ty * 256 - tl.y(), 256, 256)
                if k in self.tiles: p.drawPixmap(r, self.tiles[k], QRectF(self.tiles[k].rect())); continue
                want.append(((r.center() - QPointF(self.width() / 2, self.height() / 2)).manhattanLength(), k))
                for up in range(1, 5):                      # show a blurry parent tile meanwhile
                    q = (self.z - up, k[1] >> up, ty >> up)
                    if q in self.tiles:
                        s = 256 / 2 ** up; p.drawPixmap(r, self.tiles[q], QRectF((k[1] % 2 ** up) * s, (ty % 2 ** up) * s, s, s)); break
        for _, k in sorted(want): self.fetch(k)
        if self.pin:
            q = world(*self.pin, self.z) - tl
            q.setX(q.x() + round((self.width() / 2 - q.x()) / (256 * n)) * 256 * n)
            p.setRenderHint(QPainter.Antialiasing); s = QPainterPath(q); s.cubicTo(q + QPointF(-4, -12), q + QPointF(-14, -17), q + QPointF(-14, -27))
            s.arcTo(QRectF(q.x() - 14, q.y() - 41, 28, 28), 180, -180); s.cubicTo(q + QPointF(14, -17), q + QPointF(4, -12), q)
            p.setPen(QPen(QColor("#ffffff"), 2)); p.setBrush(QColor("#c4372b")); p.drawPath(s); p.setBrush(QColor("#ffffff")); p.drawEllipse(q + QPointF(0, -27), 5, 5)

    def mousePressEvent(self, e):
        if self.live and e.button() == Qt.LeftButton: self.drag = (e.position(), QPointF(self.c), False)

    def mouseMoveEvent(self, e):
        if self.drag:
            a, c, moved = self.drag; d = e.position() - a
            if moved or d.manhattanLength() > 6: self.drag = (a, c, True); self.c = c - d; self.setCursor(Qt.ClosedHandCursor); self.update()

    def mouseReleaseEvent(self, e):
        if self.drag and not self.drag[2]:
            lat, lon = unworld(self.c + e.position() - QPointF(self.width() / 2, self.height() / 2), self.z)
            self.pin = (lat, lon); self.picked.emit(lat, lon)
        self.drag = None; self.setCursor(Qt.CrossCursor); self.update()

    def wheelEvent(self, e):
        if e.angleDelta().y(): self.zoom(1 if e.angleDelta().y() > 0 else -1, e.position())


class MapDialog(QDialog):
    def __init__(self, parent, store, current="", offline=None):
        super().__init__(parent); self.store = store; self.offline = offline or (lambda *_: {}); self.value, self.found, self.reply, self.hold = "", {}, None, False; self.setWindowTitle("Choose where the photo was taken"); self.resize(900, 660)
        self.net = QNetworkAccessManager(self); cache = QNetworkDiskCache(self.net)
        cache.setCacheDirectory(str(CACHE / "map")); cache.setMaximumCacheSize(100 << 20); self.net.setCache(cache)
        v = QVBoxLayout(self); v.setContentsMargins(16, 16, 16, 14); h = QHBoxLayout(); v.addLayout(h)
        self.q = QLineEdit(placeholderText="Search for a place or address"); h.addWidget(self.q)
        self.find = QPushButton("Search"); self.find.clicked.connect(self.search); h.addWidget(self.find)
        for t, s, n in (("−", -1, "Zoom out"), ("+", 1, "Zoom in")):
            b = QPushButton(); b.setFixedWidth(42); theme.set_icon(b, "plus" if s > 0 else "minus"); b.setToolTip(n); b.setAccessibleName(n); b.setAutoDefault(False)
            b.clicked.connect(lambda _=0, s=s: self.map.zoom(s)); h.addWidget(b)
        self.hits = QListWidget(); self.hits.setMaximumHeight(120); self.hits.hide(); v.addWidget(self.hits); self.hits.itemClicked.connect(self.hit)
        self.map = Map(store, self.net); v.addWidget(self.map, 1)
        self.note = QLabel(objectName="muted"); self.note.setWordWrap(True); v.addWidget(self.note)
        h = QHBoxLayout(); v.addLayout(h); h.addWidget(QLabel("Position"))
        self.pos = QLineEdit(current, placeholderText="Click the map, or paste numbers or a link from Google Maps"); h.addWidget(self.pos, 1)
        g = QPushButton("Open in Google Maps"); g.clicked.connect(self.google); h.addWidget(g)
        self.ok = QPushButton("Use this position", objectName="main"); self.ok.clicked.connect(self.use); h.addWidget(self.ok)
        c = QPushButton("Cancel"); c.clicked.connect(self.reject); h.addWidget(c)
        for b in (self.find, g, c): b.setAutoDefault(False)
        self.err = QLabel(objectName="error"); v.addWidget(self.err); h = QHBoxLayout(); v.addLayout(h)
        self.fill = QCheckBox("Also fill in place, city, region and country"); self.fill.setChecked(store.settings["fill_in_location"]); self.fill.setToolTip("The position you choose is sent to OpenStreetMap to find the names. Without the internet, FrameNotes uses its own list of cities."); h.addWidget(self.fill); h.addStretch(); h.addWidget(QLabel("Names in", objectName="muted"))
        self.lang = QComboBox(); [self.lang.addItem(t, k) for t, k in (("English", "en"), ("the local language", "local"))]; self.lang.setCurrentIndex(max(0, self.lang.findData(store.settings["location_language"]))); h.addWidget(self.lang)
        self.where = QLabel(); self.where.setWordWrap(True); v.addWidget(self.where); self.soon = QTimer(self); self.soon.setSingleShot(True); self.soon.setInterval(1000); self.soon.timeout.connect(self.look_up)
        self.fill.toggled.connect(self.names); self.lang.activated.connect(self.names)
        cr = QLabel('Map data © <a style="color:%s" href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>' % theme.now["accent"], objectName="muted"); cr.setOpenExternalLinks(True); v.addWidget(cr)
        self.gate = QWidget(self.map); gv = QVBoxLayout(self.gate); gv.addStretch()
        t = QLabel("The map is downloaded from openstreetmap.org, so this window needs the internet.\n\nOnly the map area you look at, the places you search for and the position you choose are sent. "
                   "Your photos never leave this computer.\n\nYou can also skip the map and type a position below."); t.setWordWrap(True); t.setAlignment(Qt.AlignCenter); gv.addWidget(t)
        b = QPushButton("Allow and show the map", objectName="main"); b.clicked.connect(self.allow); gv.addWidget(b, 0, Qt.AlignCenter); gv.addStretch()
        gl = QVBoxLayout(self.map); gl.addWidget(self.gate)
        self.map.picked.connect(lambda a, b: self.pos.setText(fl.gps_text(a, b))); self.map.trouble.connect(self.note.setText)
        self.pos.textChanged.connect(self.check); self.q.returnPressed.connect(self.search)
        if store.settings["map_may_use_internet"]: self.start()
        else: self.find.setEnabled(False); self.q.setEnabled(False)
        self.check(center=True)

    def allow(self): self.store.settings["map_may_use_internet"] = True; self.start()

    def start(self):
        self.gate.hide(); self.map.live = True; self.find.setEnabled(True); self.q.setEnabled(True); self.map.update(); self.names()

    def check(self, *_, center=False):
        t = self.pos.text().strip(); before = self.value; self.value = ""
        try:
            if t:
                pin = fl.parse_gps(t); self.value = fl.gps_text(*pin)
                if pin != self.map.pin and (center or not self.map.pin or fl.gps_text(*self.map.pin) != self.value):
                    self.map.pin = pin; self.map.go(*pin, max(self.map.z, 14))
            self.err.setText("")
        except ValueError as e: self.err.setText(str(e))
        self.ok.setEnabled(bool(self.value)); self.map.update()
        if self.value != before: self.names()

    def names(self, *_):
        """Shows the nearest town at once, and asks OpenStreetMap for the exact place a moment later."""
        self.soon.stop(); self.found = {}; r, self.reply = self.reply, None
        if r: r.abort()
        on = self.fill.isChecked(); self.store.settings.update(fill_in_location=on, location_language=self.lang.currentData()); self.lang.setEnabled(on and self.map.live)
        if self.value and on:
            self.found = self.offline(*fl.parse_gps(self.value))
            if self.map.live: self.soon.start()
        self.show_names()

    def show_names(self):
        t = ", ".join(dict.fromkeys(v for k in ("place", "city", "region", "country") if (v := self.found.get(k)))); busy = self.soon.isActive() or self.reply
        self.where.setText(f"Will fill in: {t}" + (" (looking for the exact place…)" if busy else "") if t else "Looking for the place…" if busy else ""); self.where.setVisible(bool(self.where.text()))

    def look_up(self):
        a, b = fl.parse_gps(self.value); u = QUrl(REVERSE); q = QUrlQuery(); lang = self.lang.currentData()
        for k, v in (("format", "jsonv2"), ("lat", f"{a:.6f}"), ("lon", f"{b:.6f}"), ("zoom", "18"), ("addressdetails", "1"), ("accept-language", "en" if lang == "en" else "xx")): q.addQueryItem(k, v)      # "xx" matches no language, which gives the local names
        u.setQuery(q); r = QNetworkRequest(u); r.setRawHeader(b"User-Agent", AGENT); r.setTransferTimeout(7000); rep = self.reply = self.net.get(r)
        def done():
            rep.deleteLater()
            if rep is not self.reply: return
            self.reply = None
            try: got = json.loads(bytes(rep.readAll())) if rep.error() == QNetworkReply.NoError else None
            except ValueError: got = None
            if isinstance(got, dict) and got.get("address"):
                new = {k: v for k, v in read_address(got).items() if v}; self.found = {**self.found, **new} if lang == "en" else new
            self.show_names()
            if self.hold: self.accept()
        rep.finished.connect(done); self.show_names()

    def use(self):
        """Waits for the names if they are still being looked up."""
        if self.soon.isActive(): self.soon.stop(); self.look_up()
        if self.reply: self.hold = True; self.ok.setEnabled(False); self.ok.setText("One moment…")
        else: self.accept()

    def search(self):
        q = self.q.text().strip()
        if not q or not self.map.live: return
        u = QUrl(SEARCH); qq = QUrlQuery(); qq.addQueryItem("q", QUrl.toPercentEncoding(q).data().decode()); qq.addQueryItem("format", "jsonv2"); qq.addQueryItem("limit", "8"); u.setQuery(qq)
        r = QNetworkRequest(u); r.setRawHeader(b"User-Agent", AGENT); r.setTransferTimeout(15000); rep = self.net.get(r); self.note.setText("Searching…"); self.find.setEnabled(False)
        def done():
            self.find.setEnabled(True); self.hits.clear(); rep.deleteLater()
            try: got = json.loads(bytes(rep.readAll())) if rep.error() == QNetworkReply.NoError else None
            except ValueError: got = None
            if got is None: self.note.setText("The search did not work. Check the internet connection."); return
            for g in got:
                i = QListWidgetItem(g["display_name"]); i.setData(Qt.UserRole, (float(g["lat"]), float(g["lon"]))); self.hits.addItem(i)
            self.hits.setVisible(bool(got)); self.note.setText("Choose a result, then click the exact spot." if got else "Nothing found.")
        rep.finished.connect(done)

    def hit(self, i): self.hits.hide(); self.note.setText("Click the exact spot, or use this position."); a, b = i.data(Qt.UserRole); self.map.pin = None; self.pos.setText(fl.gps_text(a, b))

    def google(self):
        a, b = fl.parse_gps(self.value) if self.value else self.map.position()[:2]
        u = f"https://www.google.com/maps/search/?api=1&query={a:.6f},{b:.6f}" if self.value else f"https://www.google.com/maps/@{a:.6f},{b:.6f},{self.map.z}z"
        QDesktopServices.openUrl(QUrl(u)); self.note.setText("In Google Maps, right-click the spot, click the numbers to copy them, and paste them below.")

    def done(self, r):
        self.soon.stop(); rep, self.reply = self.reply, None
        if rep: rep.abort()
        self.store.settings["map_last_position"] = [round(x, 5) for x in self.map.position()]; super().done(r)
