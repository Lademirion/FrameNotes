# SPDX-License-Identifier: GPL-3.0-only
"""FrameNotes: batch-edit photo metadata, for film scans and digital photos."""
import gc, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.platform.startswith("linux") and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
    os.environ.setdefault("QT_QPA_PLATFORMTHEME", "xdgdesktopportal")     # use KDE's own folder dialog
from PySide6.QtCore import QAbstractListModel, QEvent, QFileSystemWatcher, QItemSelectionModel, QModelIndex, QPoint, QRect, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QStyle, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget, QStyleOptionViewItem)
import engine as en, lists, fields as fl, store as st, templates as tp
from listwindow import ListWindow
from dialogs import TITLES, About, AddField, Preview, Progress, SavePreset, Settings, ask, plural, say
from mapview import MapDialog
from viewer import Hover, Viewer
import thumbs
from thumbs import Thumbs, key as thumb_key
import theme
from theme import col
from widgets import FieldRow, Part, restyle

FOLLOWING = ("scanner", "scan_lens", "camera", "lens", "focal", "focal35", "max_aperture", *en.SCAN_EXPOSURE, "keywords")      # fields that can follow from another one
OPEN = (fl.MAIN, fl.SCAN, fl.OWN)     # groups that start unfolded
BASE = 210                       # thumbnail width at 100 %
ZOOMS = [50, 65, 80, 100, 125, 150, 200, 250]


class Reader(QThread):
    """Reads the metadata of a whole folder in the background."""
    got = Signal(int, dict); failed = Signal(str)

    def __init__(self, et, files, run): super().__init__(); self.et, self.files, self.n = et, files, run; self.stop = False

    def run(self):
        try:
            for i in range(0, len(self.files), 25):
                if self.stop: return
                self.got.emit(self.n, self.et.read(self.files[i:i + 25]))
        except st.Problem as e: self.failed.emit(str(e))


class Photos(QAbstractListModel):
    def __init__(self, thumbs):
        super().__init__(); self.files, self.pix, self.row = [], {}, {}; self.edited = set(); self.thumbs = thumbs; self.half = True; self.small = set(); self.on_screen = 40;      # small: photos with only a half-size thumbnail in memory
        thumbs.sig.done.connect(self.arrived)

    def rowCount(self, p=QModelIndex()): return 0 if p.isValid() else len(self.files)

    def renamed(self, moves):
        """Same photos, same places, new names."""
        self.files = [moves.get(f, f) for f in self.files]; self.pix = {moves.get(f, f): p for f, p in self.pix.items()}; self.small = {moves.get(f, f) for f in self.small}; self.row = {f: i for i, f in enumerate(self.files)}
        if self.files: self.dataChanged.emit(self.index(0), self.index(len(self.files) - 1))

    def set_files(self, files):
        self.beginResetModel(); self.thumbs.forget(); self.files, self.pix = files, {}; self.small = set(); self.row = {f: i for i, f in enumerate(files)}; self.endResetModel()

    def data(self, i, role=Qt.DisplayRole):
        if not i.isValid(): return None
        f = self.files[i.row()]
        if role == Qt.DisplayRole: return os.path.basename(f)
        if role == Qt.UserRole: return f
        if role == Qt.UserRole + 1: return f in self.edited
        if role == Qt.DecorationRole:
            p = self.pix.pop(f, None)
            if p is not None: self.pix[f] = p          # the ones used last are at the end
            if p is None or not self.half and f in self.small: self.thumbs.ask(f, self.half)
            return p

    def arrived(self, f, img):
        self.thumbs.asked.discard(f)
        if f in self.row:
            self.pix.pop(f, None); self.pix[f] = QPixmap.fromImage(img) if not img.isNull() else False; (self.small.add if img.text("half") else self.small.discard)(f); self.tidy(); i = self.index(self.row[f]); self.dataChanged.emit(i, i)


    def tidy(self):
        """Keeps a few screens of thumbnails in memory. The rest is read from the cache on disk when you scroll back."""
        most = max(120, 3 * self.on_screen)
        while len(self.pix) > most: f = next(iter(self.pix)); del self.pix[f]; self.small.discard(f)

    def looks(self, tile, view, scale):
        """How the photos are shown now: size of a tile and of the window, and how many real pixels one pixel is."""
        self.on_screen = (view.width() // max(1, tile.width()) + 1) * (view.height() // max(1, tile.height()) + 2); self.thumbs.keep = 2 * self.on_screen; self.half = (tile.width() - 22) * scale <= thumbs.HALF
        for f, p in self.pix.items() if self.half else ():
            if p and f not in self.small: self.pix[f] = p.scaled(thumbs.HALF, thumbs.HALF, Qt.KeepAspectRatio, Qt.SmoothTransformation) if max(p.width(), p.height()) > thumbs.HALF else p; self.small.add(f)
        self.tidy()


class Tile(QStyledItemDelegate):
    zoom = 100

    def sizeHint(self, o, i):
        w = int(BASE * self.zoom / 100); return QSize(w + 22, int(w * .72) + 22 + QFontMetrics(o.font).height() + 16)

    def paint(self, p, o, i):
        p.save(); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform); r = o.rect; fh = QFontMetrics(o.font).height()
        sel, hov = bool(o.state & QStyle.State_Selected), bool(o.state & QStyle.State_MouseOver)
        box = QRect(r.left() + 11, r.top() + 11, r.width() - 22, r.height() - fh - 34); pix = i.data(Qt.DecorationRole)
        if pix: q = QRect(QPoint(0, 0), pix.size().scaled(box.size(), Qt.KeepAspectRatio)); q.moveCenter(box.center())
        else: q = box
        clip = QPainterPath(); k = theme.look["shape"]["photos"]; clip.addRoundedRect(q, k, k); p.save(); p.setClipPath(clip)
        if pix: p.drawPixmap(q, pix)
        else:
            p.fillRect(q, col("surface")); s = self.parent().devicePixelRatioF(); g = theme.pixmap("image", theme.now["faint"], 28, scale=s)
            p.drawPixmap(q.center().x() - 14, q.center().y() - (24 if pix is False else 14), g)
            if pix is False: p.setPen(col("muted")); p.drawText(q.adjusted(6, 26, -6, 0), Qt.AlignCenter, "No preview")
        p.restore(); ring = q.adjusted(-4, -4, 3, 3)
        if sel or hov:
            p.setBrush(Qt.NoBrush); p.setPen(QPen(col("accent" if sel else "edge"), 3 if sel else 2)); p.drawRoundedRect(ring, k + 3 if k else 0, k + 3 if k else 0)
        elif o.state & QStyle.State_HasFocus: p.setBrush(Qt.NoBrush); p.setPen(QPen(col("faint"), 1, Qt.DashLine)); p.drawRoundedRect(ring, k + 3 if k else 0, k + 3 if k else 0)
        if sel:
            d = QRect(q.right() - 25, q.top() + 6, 20, 20); p.setPen(QPen(col("onaccent"), 1.5)); p.setBrush(col("accent")); p.drawEllipse(d)
            p.drawPixmap(d.left() + 3, d.top() + 3, theme.pixmap("check", theme.now["onaccent"], 14, scale=self.parent().devicePixelRatioF()))
        if i.data(Qt.UserRole + 1):                                # filled in, but not written yet
            d = QRect(q.left() + 7, q.top() + 7, 13, 13); p.setPen(QPen(col("surface"), 2)); p.setBrush(col("star")); p.drawEllipse(d)
        t = QRect(r.left() + 6, r.bottom() - fh - 13, r.width() - 12, fh + 4); p.setPen(col("ink" if sel else "muted"))
        p.drawText(t, Qt.AlignCenter, o.fontMetrics.elidedText(i.data(), Qt.ElideMiddle, t.width())); p.restore()


class Grid(QListView):
    zoomed = Signal(int); opened = Signal(int); rest = Signal(int); left = Signal()

    def __init__(self):
        super().__init__(objectName="grid"); self.setViewMode(QListView.IconMode); self.setResizeMode(QListView.Adjust); self.setMovement(QListView.Static)
        self.setSelectionMode(QListView.ExtendedSelection); self.setUniformItemSizes(True); self.setVerticalScrollMode(QListView.ScrollPerPixel); self.setMouseTracking(True)
        self.setSpacing(2); self.pan = None; self.verticalScrollBar().setSingleStep(40); self.setAccessibleName("Photos"); self.before = []; self.swallow = False; self.over = -1; self.wait = QTimer(self); self.wait.setSingleShot(True); self.wait.setInterval(450); self.wait.timeout.connect(lambda: self.rest.emit(self.over))

    def resizeEvent(self, e): super().resizeEvent(e); self.tell()

    def tell(self):
        """Lets the list know how much of it is on screen."""
        d = self.itemDelegate(); o = QStyleOptionViewItem(); self.initViewItemOption(o)
        if isinstance(d, Tile) and isinstance(self.model(), Photos): self.model().looks(d.sizeHint(o, None), self.viewport().size(), self.devicePixelRatioF())

    def wheelEvent(self, e):
        self.unhover()
        if e.modifiers() & Qt.ControlModifier: self.zoomed.emit(1 if e.angleDelta().y() > 0 else -1); e.accept()
        else: super().wheelEvent(e)

    def unhover(self): self.wait.stop(); self.over = -1; self.left.emit()

    def leaveEvent(self, e): self.unhover(); super().leaveEvent(e)

    def keyPressEvent(self, e):
        self.unhover(); i = self.currentIndex()
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and i.isValid(): self.opened.emit(i.row())
        else: super().keyPressEvent(e)

    def mouseDoubleClickEvent(self, e):
        """Opens the photo and puts back the selection that the first click of the double-click replaced."""
        i = self.indexAt(e.position().toPoint()); self.unhover()
        if e.button() != Qt.LeftButton or not i.isValid() or e.modifiers(): super().mouseDoubleClickEvent(e); return
        if self.before:
            m = self.selectionModel(); m.clearSelection()
            for r in self.before: m.select(self.model().index(r, 0), QItemSelectionModel.Select)
        self.swallow = True; self.opened.emit(i.row())

    def mousePressEvent(self, e):
        self.unhover(); self.swallow = False
        if e.button() == Qt.LeftButton: self.before = [i.row() for i in self.selectionModel().selectedIndexes()]
        if e.button() == Qt.MiddleButton: self.pan = (e.position().y(), self.verticalScrollBar().value()); self.setCursor(Qt.ClosedHandCursor)
        else: super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        i = self.indexAt(e.position().toPoint()); r = i.row() if i.isValid() and not e.buttons() else -1
        if r != self.over:
            self.left.emit(); self.over = r; self.wait.start() if r >= 0 else self.wait.stop()
        if self.pan: self.verticalScrollBar().setValue(int(self.pan[1] + self.pan[0] - e.position().y()))
        else: super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.swallow: self.swallow = False
        elif self.pan: self.pan = None; self.unsetCursor()
        else: super().mouseReleaseEvent(e)


class Group(QWidget):
    def __init__(self, name, is_open, on_toggle):
        super().__init__(); self.name = name; v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 6); v.setSpacing(0); h = QHBoxLayout(); v.addLayout(h)
        self.head = QPushButton(name, objectName="group"); self.head.setIconSize(QSize(18, 18)); self.head.setCheckable(True); self.head.setChecked(is_open); self.head.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); h.addWidget(self.head)
        self.count = QLabel(objectName="small"); h.addWidget(self.count); self.note = QPushButton(objectName="link"); self.note.hide(); v.addWidget(self.note, 0, Qt.AlignLeft); self.body = QWidget(); self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(4, 2, 0, 8); self.lay.setSpacing(0); v.addWidget(self.body); self.rows = []; self.force = False; self.shown = None
        self.head.toggled.connect(lambda on: (self.apply(), on_toggle(name, on)))

    def apply(self):
        on = self.head.isChecked() or self.force; self.body.setVisible(on); n = sum(r.is_on() for r in self.rows); self.count.setText(f"{n} filled in" if n else "")
        if on != self.shown: self.shown = on; theme.set_icon(self.head, "down" if on else "right")


class Window(QMainWindow):
    def __init__(self, store):
        super().__init__(); self.store = store; self.setWindowTitle("FrameNotes"); self.setAcceptDrops(True)
        self.et = en.ExifTool(self.own_tags()); self.et_raw = en.ExifTool(); thumbs.raw_reader = self.et_raw.preview; self.folder = ""; self.meta = {}; self.reader = None; self.run = 0; self.old_readers = []; self.rows = {}; self.groups = {}
        self.worked_out = {}
        self.declined = set()    # {(photo, field id)}: scanner fields the user didn't want filled in
        self.drafts = {}         # {photo: {field id: value, or None to remove}}: filled in for that photo, not written yet
        self.defaults, self.loose, self.shown, self.known, self.located, self.filled = {}, {}, [], {}, None, {}; self.leaving = False; self.said = ""
        self.thumbs = Thumbs(); self.model = Photos(self.thumbs); self.build(); self.menus(); self.build_rows()
        s = store.settings; self.set_zoom(s["zoom_percent"]); self.fill_recent(); self.fill_presets(); self.use_default_preset(); self.refresh_selection()
        w = s["window"]; self.resize(*(w[:2] if len(w) >= 2 and all(isinstance(x, int) and x > 300 for x in w[:2]) else (1420, 860)))

    def own_tags(self): return [str(e["tag"]).split(":")[1] for e in self.store.fields if str(e.get("tag", "")).startswith("XMP-FrameNotes:")]

    # ---- layout (follows the mock-up) ----
    def build(self):
        c = theme.Area("window", "window", "win"); self.setCentralWidget(c); h = QHBoxLayout(c); h.setContentsMargins(0, 0, 14, 0); h.setSpacing(0); sp = QSplitter(Qt.Horizontal); sp.setHandleWidth(14); sp.setChildrenCollapsible(False); h.addWidget(sp)
        def tool(icon, tip, fn, text=""):
            b = QToolButton(); theme.set_icon(b, icon); b.setIconSize(QSize(18, 18)); b.setToolTip(tip); b.setAccessibleName(tip); b.clicked.connect(lambda *_: fn()); return b
        # left: recent folders
        left = theme.Area("sidebar", "side", "side"); v = QVBoxLayout(left); v.setContentsMargins(10, 14, 6, 10); v.setSpacing(6); l = QLabel("Recent", objectName="sidehead"); l.setContentsMargins(6, 4, 0, 2); v.addWidget(l)
        self.recent = QListWidget(objectName="recent"); self.recent.setTextElideMode(Qt.ElideMiddle); self.recent.setIconSize(QSize(18, 18)); self.recent.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.recent.setAccessibleName("Recent folders"); v.addWidget(self.recent)
        self.recent.itemClicked.connect(lambda i: self.open_folder(i.data(Qt.UserRole))); self.recent.itemActivated.connect(lambda i: self.open_folder(i.data(Qt.UserRole)) if i.data(Qt.UserRole) != self.folder else None)
        left.setMinimumWidth(150); sp.addWidget(left)
        # middle: folder and photos
        mid = QWidget(); v = QVBoxLayout(mid); v.setContentsMargins(0, 14, 0, 14); v.setSpacing(10); ph = QHBoxLayout(); ph.setSpacing(8); v.addLayout(ph)
        self.path = QLineEdit(objectName="path", placeholderText="No folder chosen"); self.path.setAccessibleName("Folder"); self.path_icon = self.path.addAction(theme.icon("folder"), QLineEdit.LeadingPosition); theme.set_icon(self.path_icon, "folder")
        self.path.returnPressed.connect(lambda: self.open_folder(self.path.text().strip().strip('"'))); ph.addWidget(self.path, 1)
        b = QPushButton("Browse"); b.setMinimumHeight(24); b.clicked.connect(self.browse); ph.addWidget(b)
        s = QHBoxLayout(); s.setSpacing(4); v.addLayout(s); s.addWidget(tool("minus", "Smaller images", lambda: self.step_zoom(-1)))
        self.slider = QSlider(Qt.Horizontal); self.slider.setRange(0, len(ZOOMS) - 1); self.slider.setPageStep(1); self.slider.setFixedWidth(110); self.slider.setAccessibleName("Image size"); self.slider.valueChanged.connect(lambda i: self.set_zoom(ZOOMS[i])); s.addWidget(self.slider)
        s.addWidget(tool("plus", "Larger images", lambda: self.step_zoom(1))); self.zl = QLabel(objectName="muted"); self.zl.setFixedWidth(46); s.addWidget(self.zl); s.addStretch()
        self.count = QLabel(objectName="muted"); s.addWidget(self.count); s.addSpacing(6); self.b_all = QPushButton("Select all", objectName="link"); self.b_all.clicked.connect(self.all_or_none); s.addWidget(self.b_all)
        box = theme.Area("photos", "well", "well"); bv = QVBoxLayout(box); bv.setContentsMargins(6, 6, 2, 6)
        self.grid = Grid(); self.grid.setModel(self.model); self.tile = Tile(self.grid); self.grid.setItemDelegate(self.tile); bv.addWidget(self.grid, 1)
        # shown only while there are no photos
        self.empty = QWidget(); ev = QVBoxLayout(self.empty); ev.setSpacing(10); ev.addStretch(); self.empty_pic = QLabel(); self.empty_pic.setAlignment(Qt.AlignCenter); ev.addWidget(self.empty_pic); ev.addSpacing(8)
        self.empty_name = QLabel(f"{st.OWNER} {st.APP}", objectName="title"); self.empty_name.setAlignment(Qt.AlignCenter); ev.addWidget(self.empty_name); self.empty_tag = QLabel(st.TAGLINE, objectName="muted"); self.empty_tag.setAlignment(Qt.AlignCenter); ev.addWidget(self.empty_tag); ev.addSpacing(14); self.empty_head = QLabel(objectName="head"); self.empty_head.setAlignment(Qt.AlignCenter); ev.addWidget(self.empty_head); self.empty_text = QLabel(objectName="muted"); self.empty_text.setAlignment(Qt.AlignCenter); self.empty_text.setWordWrap(True); ev.addWidget(self.empty_text)
        ev.addSpacing(6); b = QPushButton("Browse for a folder", objectName="main"); b.clicked.connect(self.browse); ev.addWidget(b, 0, Qt.AlignCenter); ev.addStretch(); bv.addWidget(self.empty, 1)
        self.grid.zoomed.connect(self.step_zoom); self.grid.opened.connect(self.view); self.hover = Hover(c, self.thumbs); self.grid.rest.connect(self.show_hover); self.grid.left.connect(self.hover.go); self.grid.selectionModel().selectionChanged.connect(lambda *_: self.sel_timer.start(30)); self.model.modelReset.connect(lambda: self.sel_timer.start(30))
        self.sel_timer = QTimer(self); self.sel_timer.setSingleShot(True); self.sel_timer.timeout.connect(self.refresh_selection); v.addWidget(box, 1); mid.setMinimumWidth(420); sp.addWidget(mid)
        # right: the fields
        right = QWidget(); v = QVBoxLayout(right); v.setContentsMargins(0, 14, 0, 14); v.setSpacing(10); panel = theme.Area("panel", "surface", "card"); v.addWidget(panel, 1); p = QVBoxLayout(panel); p.setContentsMargins(16, 14, 6, 8); p.setSpacing(8)
        self.title = QLabel(objectName="title"); self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred); p.addWidget(self.title); self.sub = QLabel(objectName="muted"); self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred); p.addWidget(self.sub); p.addSpacing(4)
        h2 = QHBoxLayout(); h2.setContentsMargins(0, 0, 10, 0); h2.setSpacing(6); p.addLayout(h2); self.preset = QComboBox(); self.preset.setAccessibleName("Preset"); self.preset.activated.connect(self.choose_preset); h2.addWidget(self.preset, 1)
        b = QPushButton("Save preset", objectName="quiet"); theme.set_icon(b, "bookmark"); b.clicked.connect(self.save_preset); h2.addWidget(b)
        h2 = QHBoxLayout(); h2.setContentsMargins(0, 0, 10, 0); h2.setSpacing(12); p.addLayout(h2); self.find = QLineEdit(placeholderText="Find a field"); self.find_icon = self.find.addAction(theme.icon("search"), QLineEdit.LeadingPosition); theme.set_icon(self.find_icon, "search")
        self.find.setClearButtonEnabled(True); self.find.textChanged.connect(self.filter_rows); h2.addWidget(self.find, 1)
        self.only = QCheckBox("Only filled in"); self.only.setChecked(self.store.settings["only_filled_in"]); self.only.toggled.connect(lambda on: (self.store.settings.update(only_filled_in=on), self.filter_rows())); h2.addWidget(self.only)
        r = QFrame(objectName="rule"); r.setFixedHeight(1); p.addWidget(r)
        self.sc = QScrollArea(); self.sc.setWidgetResizable(True); self.sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.sc.setFrameShape(QFrame.NoFrame); self.sc.viewport().setAutoFillBackground(False); p.addWidget(self.sc, 1)
        b = QPushButton("Add a field", objectName="link"); theme.set_icon(b, "plus", "accent"); b.clicked.connect(self.add_field); p.addWidget(b, 0, Qt.AlignLeft)
        self.pend = QLabel(objectName="pending"); self.pend.setWordWrap(True); v.addWidget(self.pend)
        bh = QHBoxLayout(); bh.setSpacing(8); v.addLayout(bh); self.b_rev = QPushButton("Revert", objectName="quiet"); theme.set_icon(self.b_rev, "undo"); self.b_rev.setIconSize(QSize(18, 18)); self.b_rev.setToolTip("Undo what you filled in for the selected photos"); self.b_rev.clicked.connect(self.revert); bh.addWidget(self.b_rev); bh.addStretch()
        for t, fn, tip, name in (("Okay", self.okay, "Write the changes and close", ""), ("Apply", self.apply, "Write the changes (Ctrl+S)", "main"), ("Cancel", self.close, "Close without writing", "")):
            b = QPushButton(t, objectName=name); b.setMinimumWidth(92); b.setMinimumHeight(24); b.setToolTip(tip); b.clicked.connect(fn); bh.addWidget(b); setattr(self, "b_" + t.lower(), b)
        right.setMinimumWidth(440); sp.addWidget(right); sp.setStretchFactor(0, 0); sp.setStretchFactor(1, 1); sp.setStretchFactor(2, 0); sp.setSizes([180, 760, 480]); self.show_empty()

    def photo_info(self, f):
        """The fields chosen under Settings > Display, as [(field id, label, value)]."""
        m = self.meta.get(f) or {}; cat = {**fl.BY_ID, **self.cat}; return [(k, cat[k].label, v) for k in self.store.settings["info_fields"] if k in cat and (v := fl.read(cat[k], m))]

    def show_hover(self, row):
        s = self.store.settings
        if not s["hover_preview"] or not 0 <= row < len(self.model.files) or self.thumbs.paused: return
        f = self.model.files[row]; r = self.grid.visualRect(self.model.index(row)); c = self.centralWidget(); r.moveTopLeft(self.grid.viewport().mapTo(c, r.topLeft()))
        self.hover.look_at(f, self.model.pix.get(f), r, s["hover_size"], self.photo_info(f) if s["info_on_hover"] else [])

    def view(self, row):
        self.hover.go(); d = Viewer(self, self.model, row, self.photo_info, self.store.settings, self.thumbs); d.exec(); d.deleteLater(); self.quiet_save(); self.grid.setFocus()

    def toast(self, text, ms=6000):
        """A short message above the buttons."""
        self.said = text; self.after_change(); QTimer.singleShot(ms, lambda: self.said == text and (setattr(self, "said", ""), self.after_change()))

    def show_empty(self):
        """The hint replaces the photo area. It must never lie on top of it."""
        has = bool(self.model.files); self.grid.setVisible(has); self.empty.setVisible(not has); self.empty_name.setVisible(not self.folder); self.empty_tag.setVisible(not self.folder); self.b_all.setEnabled(has)
        self.empty_pic.setPixmap(theme.pixmap("strip", theme.now["faint"], 180, 90, (60, 30), self.devicePixelRatioF()))
        self.empty_head.setText("No photos in this folder" if self.folder else "Choose a folder with photos"); self.empty_text.setText("There are no JPEG, PNG, TIFF or ARW files here." if self.folder else "You can also drop a folder anywhere in this window.")

    def all_or_none(self):
        self.grid.clearSelection() if len(self.selected()) == len(self.model.files) else self.grid.selectAll(); self.grid.setFocus()

    def restyle_all(self, choice=None):
        theme.apply(QApplication.instance(), choice or self.store.settings["appearance"]); self.show_empty(); self.fill_recent(); self.grid.scheduleDelayedItemsLayout(); self.watch(choice)

    def watch(self, choice=None):
        """Shows edits to the theme in use as soon as they are saved."""
        if not hasattr(self, "watcher"):
            self.watcher = QFileSystemWatcher(self); self.again = QTimer(self); self.again.setSingleShot(True); self.again.timeout.connect(lambda: self.restyle_all(self.trying))
            self.watcher.fileChanged.connect(lambda *_: self.again.start(250)); self.watcher.directoryChanged.connect(lambda *_: self.again.start(250))
        self.trying = choice; old = self.watcher.files() + self.watcher.directories(); old and self.watcher.removePaths(old); t = theme.find(choice or self.store.settings["appearance"])
        if t: self.watcher.addPaths([str(p) for p in ([t.path, *list(t.path.rglob("*"))[:200]] if t.path.is_dir() else [t.path]) if not p.name.startswith(".")])

    def menus(self):
        def add(m, text, fn, k=None):
            a = QAction(text, self); a.triggered.connect(lambda *_: fn()); m.addAction(a)
            if k: a.setShortcut(QKeySequence(k))
            return a
        m = self.menuBar().addMenu("&File"); add(m, "Open folder…", self.browse, "Ctrl+O"); add(m, "Refresh folder", lambda: self.folder and self.open_folder(self.folder), "F5"); m.addSeparator()
        self.a_apply = add(m, "Apply changes", self.apply, "Ctrl+S"); self.a_rest = add(m, "Restore selected photos from backup…", self.restore); self.a_name = add(m, "Rename selected photos…", self.rename_only, "F2"); add(m, "Update photos edited earlier…", self.update_old); self.a_move = add(m, "Take descriptions out of Windows' Subject field…", self.move_descriptions); m.addSeparator(); add(m, "Quit", self.close, "Ctrl+Q")
        m = self.menuBar().addMenu("&Edit"); add(m, "Select all photos", lambda: (self.grid.selectAll(), self.grid.setFocus()), "Ctrl+Shift+A"); add(m, "Select no photos", self.grid.clearSelection, "Ctrl+D"); m.addSeparator(); add(m, "Revert the selected photos", self.revert, "Ctrl+R"); self.a_all = add(m, "Revert all photos", self.revert_all)
        add(m, "Find a field", lambda: self.find.setFocus(), "Ctrl+F")
        m = self.menuBar().addMenu("&Settings")
        add(m, "Lists…", self.edit_lists, "Ctrl+L"); m.addSeparator()
        for i, t in enumerate(("General…", "Appearance…", "Display…", "Fields…", "Presets…", "Names and descriptions…")): add(m, t, lambda i=i: self.settings(i))
        m.addSeparator(); add(m, "Add a field…", self.add_field); add(m, "Reload lists from the text files", self.reload); add(m, "Open the presets folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(st.PRESETS)))); add(m, "Open the settings folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(st.DATA))))
        m = self.menuBar().addMenu("&Help"); add(m, "Quick guide", self.guide, "F1"); add(m, "About FrameNotes", self.about)

    def dragEnterEvent(self, e):
        if any(u.isLocalFile() for u in e.mimeData().urls()): e.acceptProposedAction()

    def dropEvent(self, e):
        p = next(u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()); self.open_folder(p if os.path.isdir(p) else os.path.dirname(p))

    # ---- folders ----
    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "Choose a folder with photos", self.folder or next((r for r in self.store.settings["recent_folders"] if os.path.isdir(r)), str(Path.home())))
        if d: self.open_folder(d)

    def open_folder(self, d):
        if not d: return
        d = os.path.normpath(os.path.expanduser(str(d))); r = self.store.settings["recent_folders"]
        if not os.path.isdir(d):
            if d in r and ask(self, "Folder not found", f"This folder can't be found:\n{d}\n\nThe drive may not be connected.", "Remove from Recent", "Keep"): r.remove(d); self.fill_recent()
            elif d not in r: say(self, "Folder not found", f"This folder can't be found:\n{d}", QMessageBox.Warning)
            self.path.setText(self.folder); return
        if d != self.folder and any(self.drafts.values()):
            if not ask(self, "Changes not written", f"You filled in data for {plural(sum(map(bool, self.drafts.values())), 'photo')} in this folder that hasn't been written.\n\nOpen the other folder without writing it?", "Open without writing", "Stay here"): self.fill_recent(); self.path.setText(self.folder); return
            self.drafts = {}
        if d != self.folder: r[:] = [d] + [x for x in r if x != d][:11]; self.quiet_save()
        self.folder = d; self.fill_recent(); self.path.setText(d); self.path.setCursorPosition(0); keep = set(self.selected())
        try: files = en.list_images(d, self.store)
        except OSError as e: say(self, "Folder", f"The folder can't be read: {e.strerror}", QMessageBox.Warning); return
        self.drafts = {f: x for f, x in self.drafts.items() if f in set(files)}; self.meta = {}; self.model.set_files(files); self.show_empty(); self.grid.setFocus()
        self.run += 1
        if self.reader: self.reader.stop = True; self.old_readers = [x for x in self.old_readers if x.isRunning()] + [self.reader]
        self.reader = Reader(self.et, files, self.run); self.reader.got.connect(self.got_meta); self.reader.failed.connect(lambda m: say(self, "Reading photos", m, QMessageBox.Warning)); self.reader.start()
        for f in keep:
            if f in self.model.row: self.grid.selectionModel().select(self.model.index(self.model.row[f]), QItemSelectionModel.Select)
        if not self.drafts and not self.loose: self.use_default_preset()
        self.refresh_selection()

    def got_meta(self, run, d):
        if run == self.run:
            self.meta.update({k: v for k, v in d.items() if k not in self.meta})
            if set(d) & set(self.selected()): self.sel_timer.start(30)

    def fill_recent(self):
        self.recent.clear(); from PySide6.QtWidgets import QListWidgetItem
        for d in self.store.settings["recent_folders"]:
            i = QListWidgetItem(os.path.basename(d) or d); i.setIcon(theme.icon("folder")); i.setToolTip(d); i.setData(Qt.UserRole, d); self.recent.addItem(i)
            if d == self.folder: self.recent.setCurrentItem(i)

    def set_zoom(self, z):
        z = min(ZOOMS, key=lambda a: abs(a - z)); self.store.settings["zoom_percent"] = z; self.tile.zoom = z; self.zl.setText(f"{z}%"); self.slider.blockSignals(True); self.slider.setValue(ZOOMS.index(z)); self.slider.blockSignals(False)
        i = self.grid.currentIndex(); self.tile.sizeHintChanged.emit(QModelIndex()); self.grid.scheduleDelayedItemsLayout(); self.grid.tell()
        if i.isValid(): QTimer.singleShot(0, lambda: self.grid.scrollTo(i))

    def step_zoom(self, d): self.set_zoom(ZOOMS[max(0, min(len(ZOOMS) - 1, ZOOMS.index(self.tile.zoom) + d))])

    def selected(self): return [self.model.files[r] for r in sorted(i.row() for i in self.grid.selectionModel().selectedIndexes())]

    # ---- fields ----
    def catalog(self):
        out, seen = [], set()
        for e in self.store.fields:
            i = e.get("id"); f = fl.BY_ID.get(i)
            if f: f = fl.Field(**{**f.__dict__, "label": str(e.get("label") or f.label)})
            elif e.get("tag") and ":" in str(e["tag"]): f = fl.custom_field({**e, "id": i or "my:" + e["tag"]})
            else: continue
            if f.id not in seen: seen.add(f.id); out.append((f, e.get("show", True) is not False))
        return out + [(f, True) for f in fl.BUILTIN if f.id not in seen]

    def build_rows(self):
        self.rows, self.groups = {}, {}; w = QWidget(objectName="rows"); w.setMinimumWidth(0); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 8, 0); v.setSpacing(0)
        cat = self.catalog(); self.cat = {f.id: f for f, _ in cat}; closed = self.store.settings["closed_groups"]
        for g in (fl.MAIN, fl.SCAN, fl.OWN, fl.DESC, fl.EXPO, fl.FILM, fl.CAM, fl.PLACE, fl.OTHER):
            fs = [f for f, show in cat if f.group == g and show]
            if not fs and g != fl.OTHER: continue
            grp = Group(g, g in OPEN and g not in closed or f"+{g}" in closed, self.group_toggled); self.groups[g] = grp; v.addWidget(grp)
            for f in fs: self.add_row(grp, f)
            if g == fl.SCAN: grp.note.clicked.connect(self.film_anyway)
        v.addStretch(); self.sc.setWidget(w); self.extra_ids = (); self.known.update(self.cat)

    def add_row(self, grp, f):
        r = FieldRow(f); self.rows[f.id] = r; self.known[f.id] = f; grp.rows.append(r); grp.lay.addWidget(r)
        r.changed.connect(self.row_changed); r.want_list.connect(self.show_list); r.star.connect(self.star); r.add_to_list.connect(self.add_option)
        r.edit_list.connect(lambda f: self.edit_lists(f.list)); r.want_map.connect(self.show_map); r.settled.connect(self.position_typed)

    def group_toggled(self, name, on):
        c = self.store.settings["closed_groups"]; default = name in OPEN; k = name if default else f"+{name}"; mark = on != default
        if mark and k not in c: c.append(k)
        if not mark and k in c: c.remove(k)

    # Everything filled in belongs to the photos it was filled in for, until it is written or reverted.
    def pending(self): return {k: r.value for k, r in self.rows.items() if r.pending}

    def filled_in(self, f): return self.drafts.get(f, self.defaults)

    def moved(self, f):
        """follows(), worked out once for as long as nothing changes for the photo."""
        d = self.filled_in(f)
        if not d: return {}
        key = (tuple(d.items()), id(self.meta.get(f)), tuple(k for k in FOLLOWING if (f, k) in self.declined)); old = self.worked_out.get(f)
        if not old or old[0] != key: old = self.worked_out[f] = (key, self.follows(f))
        return old[1]

    def follows(self, f):
        """What follows from the camera and lens that were filled in: scanner, scanner lens and focal length."""
        d, m, S = self.filled_in(f), self.meta.get(f), self.store.settings; ok = lambda x: {k: v for k, v in x.items() if (f, k) not in self.declined}
        if not m or not (tagged := self.tag_fields()) & set(d) and not {"camera", "lens", "film"} & set(d): return {}
        out = ok(en.camera_to_scanner(m, d, self.store)) if (d.get("camera") or d.get("film")) and S["camera_becomes_scanner"] else {}
        if S["iso_from_film"]: out.update({k: v for k, v in ok(en.iso_from_film(m, {**d, **out}, self.store)).items() if k not in d})
        if out.get("iso") and out["iso"] == fl.read(fl.BY_ID["iso"], m): del out["iso"]      # the scan happened to have the film's ISO: leave it
        if S["focal_from_lens"]: out.update(ok(en.focal_from_lens(m, {**d, **out}, self.store)))
        if ("keywords" not in d or f not in self.drafts) and tagged & set(d):
            words, have = en.with_tags(m, {**d, **out}, en.after(m, {**d, **out}, self.known), self.store)
            if words != have: out.update(ok({"keywords": ", ".join(words) or None}))
        return out

    def tag_fields(self): S = self.store.settings; return tp.used(S["tags_template"]) if S["tags_from_data"] else set()

    def retag(self, f, was):
        """Updates keywords the user typed or took from a preset after the camera, lens or film changed. was: what was filled in before."""
        d, m = self.drafts.get(f, {}), self.meta.get(f)
        if not m or not d.get("keywords") or not self.tag_fields(): return
        now, old = (en.after(m, x, self.known) for x in (self.waiting(f), was)); changed = {k for k in self.tag_fields() if now(k) != old(k)}
        if changed: d["keywords"] = ", ".join(en.with_tags(m, d, now, self.store, before=old, changed=changed)[0]) or None

    def waiting(self, f): return {**self.filled_in(f), **self.moved(f)}

    def changes(self):
        """{photo: {field id: value}}: everything Apply will write."""
        out = {f: self.waiting(f) for f in {**self.drafts, **dict.fromkeys(self.shown)}}; n = self.model.row; return {f: out[f] for f in sorted(out, key=lambda f: n.get(f, 0)) if out[f]}

    def keep(self, rows):
        """Remembers what was just filled in, for the photos it was filled in for."""
        self.worked_out = {} if len(self.worked_out) > 5000 else self.worked_out; ids = {r.f.id for r in rows}; tagged = self.tag_fields(); was = {f: self.waiting(f) for f in self.shown}
        if ids & ({"camera", "lens", "film"} | tagged): self.declined -= {x for x in self.declined if x[0] in self.shown}
        for f in self.shown:
            m = self.moved(f); self.declined |= {(f, r.f.id) for r in rows if not r.pending and not r.mixed and r.f.id in m}
        for d in [self.drafts.setdefault(f, dict(self.defaults)) for f in self.shown] or [self.loose]:
            for r in rows:
                if r.pending: d[r.f.id] = r.value
                elif not r.mixed: d.pop(r.f.id, None)
        if ids & tagged:
            for f in self.shown: self.retag(f, was[f])
        if not self.defaults: self.drafts = {f: d for f, d in self.drafts.items() if d}
        if self.shown and ids & {*tagged, "camera", "lens", "scanner", "scan_lens", "film", "focal", *en.SCAN_EXPOSURE}: self.show_values([k for k in FOLLOWING if k in self.rows and (k not in ids or k == "keywords" and len(ids) > 1 or not self.rows[k].pending and any(k in self.moved(f) for f in self.shown))])

    def show_values(self, keys, loading=False):
        """Shows what the selected photos hold and what is filled in for them."""
        ms = [self.meta.get(f) for f in self.shown]; ws = [self.waiting(f) for f in self.shown]
        for k in keys: r = self.rows[k]; r.set_files([fl.read(r.f, m) if m else None for m in ms], loading, [(k in w, w.get(k)) for w in ws])

    def refresh_selection(self):
        self.worked_out = {}; self.sel_timer.stop(); sel = self.shown = self.selected()
        if sel and self.loose:                       # filled in before any photo was selected
            for f in sel: was = self.waiting(f); self.drafts[f] = {**self.filled_in(f), **self.loose}; self.retag(f, was)
            self.loose = {}
        ms = [self.meta.get(f) for f in sel]; loading = any(m is None for m in ms); known = [m for m in ms if m is not None]
        covered = {t for f in list(self.cat.values()) + fl.BUILTIN for t in f.tags + f.also} | {"EXIF:GPSLongitude", "XMP-exif:GPSLongitude", "IPTC:TimeCreated"}
        extra = sorted({t for m in known for t, v in m.items() if t[0] != "_" and t not in covered and fl.SHOWN_SPACES.match(t) and not fl.TECHNICAL.search(t) and not isinstance(v, (list, dict))})[:80]
        if tuple(extra) != self.extra_ids:
            g = self.groups[fl.OTHER]
            for r in list(g.rows):
                if r.f.tags[0] not in extra: g.rows.remove(r); self.rows.pop(r.f.id); r.deleteLater()
            for t in extra:
                if t not in self.rows: self.add_row(g, fl.Field(t, t.split(":")[1], fl.OTHER, "text", [t]))
            self.extra_ids = tuple(extra)
        self.show_values(self.rows, loading)
        for k, x in ({} if sel else {**self.defaults, **self.loose}).items():
            if k in self.rows: self.rows[k].set_pending(x)
        n = len(sel); N = len(self.model.files); self.count.setText((f"Files: {N}" if N else "") + (f"     Selected: {n}" if n else "")); self.b_all.setText("Select none" if n and n == N else "Select all")
        self.title.setText(self.title.fontMetrics().elidedText(os.path.basename(sel[0]), Qt.ElideMiddle, max(200, self.title.width())) if n == 1 else f"{n} photos selected" if n else "Exif data")
        wh = (ms[0] or {}).get("_size") if n == 1 else None
        self.sub.setToolTip((ms[0] or {}).get("_error", "") if n == 1 else ""); self.sub.setText((os.path.splitext(sel[0])[1][1:].upper() + (f", {wh[0]} × {wh[1]} pixels" if wh else "") + (f". Can't read its data: {ms[0]['_error']}" if ms[0] and "_error" in ms[0] else f". Changes are saved in {os.path.basename(en.sidecar(sel[0]))}" if en.is_raw(sel[0]) else "")) if n == 1 else "Changes are written to all of them." if n else "Select one or more photos to see and edit their data."); self.after_change()

    def row_changed(self, r): self.keep([r]); self.after_change()

    def effective(self, k):
        r = self.rows.get(k)
        return "" if not r else (r.value or "") if r.pending else (r.common or "")

    def after_change(self):
        cam = self.store.find("cameras", self.effective("camera")); dig = cam and cam.get("type") == "digital"
        for r in self.rows.values():
            if not r.f.film_only: continue
            why = "Not used for digital photos" if dig and not self.store.settings["film_fields_for_digital"] else ""
            if r.f.id == "scan_lens" and not why:
                s = self.store.find("scanners", self.effective("scanner")); why = "Only when a camera was the scanner" if s else ""
            r.lock(why)
        if fl.SCAN in self.groups: n = self.groups[fl.SCAN].note; n.setText("On for digital photos too. Turn off" if self.store.settings["film_fields_for_digital"] else "Off for digital photos. Scanned film with a camera? Turn on"); n.setVisible(bool(dig))
        self.hints(); here = [r.f.label for r in self.rows.values() if r.pending or r.mixed]; ch = self.changes(); n = len(ch); bad = self.mistakes(ch); lost = [f for f, _ in bad if f not in self.shown]; bad = {k for _, k in bad} | {r.f.id for r in self.rows.values() if r.problem()}
        if self.model.edited != set(ch): self.model.edited = set(ch); self.grid.viewport().update()
        for g in self.groups.values(): g.apply()
        self.filter_rows(); self.pend.setVisible(bool(here or ch or self.said)); restyle(self.pend, bad="true" if bad else "false")
        names = ", ".join(here[:4]) + (f" and {len(here) - 4} more" if len(here) > 4 else ""); mine = sum(f in ch for f in self.shown); rest = n - mine
        t = f"Not written yet: {names}" + (f", for {plural(mine, 'selected photo')}. " if mine else ". Select the photos to write to. ") if here else ""
        if rest: t += f"{plural(rest, 'other photo')} {'has' if rest == 1 else 'have'} changes too." if here else f"Changes for {plural(rest, 'photo')} haven't been written yet."
        if bad: t += f" Fix {plural(len(bad), 'field')} marked in red" + (f" in {os.path.basename(lost[0])}." if lost else ".")
        self.pend.setText(t.strip() or self.said)
        ok = n > 0 and not bad; self.b_apply.setEnabled(ok); self.a_apply.setEnabled(ok); self.b_rev.setEnabled(bool(here)); self.a_all.setEnabled(bool(ch or self.loose)); self.a_rest.setEnabled(n > 0); self.a_name.setEnabled(n > 0)

    def mistakes(self, ch):
        """[(photo, field id)] for values that can't be written."""
        seen, out = {}, []
        for f, d in ch.items():
            for k, v in d.items():
                if v and k in self.known:
                    if (k, v) not in seen:
                        try: fl.normalise(self.known[k], v); seen[k, v] = False
                        except ValueError: seen[k, v] = True
                    if seen[k, v]: out.append((f, k))
        return out

    def film_anyway(self): self.store.settings["film_fields_for_digital"] = not self.store.settings["film_fields_for_digital"]; self.quiet_save(); self.after_change()

    def hints(self):
        r = self.rows.get("iso"); film = self.store.find("films", self.effective("film"))
        auto = {k for f in self.shown for k in self.moved(f)}
        for k, t in (("scanner", "Moved here from Camera"), ("scan_lens", "Moved here from Lens"), ("camera", "Moved to Scanner. Choose the film camera here"), ("lens", "Moved to Scanner lens. Choose the film camera's lens here"), ("focal", "Follows the lens"), ("focal35", "Follows the lens"), ("max_aperture", "Follows the lens"), ("keywords", "Tags follow the camera, lens and film stock"), ("aperture", "This was the scan's aperture"), ("shutter", "This was the scan's shutter speed")):
            if k in self.rows: self.rows[k].info.setText(t); self.rows[k].info.setVisible(k in auto)
        if "film" in self.rows: x = self.rows["film"]; t = en.film_tags(self.effective("film"), self.store) if x.pending and "#FILM#" in self.store.settings["tags_template"].upper() and self.store.settings["tags_from_data"] else []; x.info.setText("Tags: " + ", ".join(t)); x.info.setVisible(bool(t))
        if r: t = ("Follows the film" if self.effective("iso") else "This was the scan's ISO") if "iso" in auto else f"Box speed of {self.store.label(film)}: ISO {film['iso']}" if film and film.get("iso") and str(film["iso"]) != self.effective("iso") else ""; r.info.setText(t); r.info.setVisible(bool(t))

    def filter_rows(self, *_):
        q, only = self.find.text().lower().split(), self.only.isChecked()
        for g in self.groups.values():
            any_ = False
            for r in g.rows:
                s = (r.f.label + " " + " ".join(r.f.tags)).lower(); show = all(w in s for w in q) and (not only or r.is_on() or r.pending); r.setVisible(show); any_ |= show
            g.force = bool(q) or only; g.setVisible(any_); g.apply()

    def revert(self):
        """Undoes what was filled in for the selected photos."""
        for f in self.shown: self.drafts.pop(f, None)
        self.declined -= {x for x in self.declined if x[0] in self.shown}
        self.defaults, self.loose, self.located = {}, {}, None; self.preset.setCurrentIndex(0); self.refresh_selection()

    def revert_all(self): self.drafts = {}; self.revert()

    # ---- lists ----
    def lens_camera(self, f):
        """The camera a lens list should match: the scanning camera for Scanner lens, otherwise the camera."""
        return self.store.find("cameras", self.effective("scanner" if f.id == "scan_lens" else "camera"))

    def show_list(self, r):
        s, name = self.store, r.f.list; mount = None; nick = {s.label(e): ", ".join(lists.as_list(e["nickname"])) for e in (s.films if name == "films" else s.cameras) if e.get("nickname")} if name in ("cameras", "scanners", "films") else {}
        if name in st.LISTS:
            how = s.settings["list_order"]; es = lists.ordered(getattr(s, name), how.get(name)); digital = [e for e in lists.ordered(s.cameras, how.get("cameras")) if e.get("type") == "digital"]; cam = self.lens_camera(r.f) if name == "lenses" else None
            fits = [e for e in es if s.lens_fits(e, cam)] if cam else es
            if cam and not fits: fits, cam = es, None
            if cam:
                every = s.settings["show_lenses_for_other_mounts"]
                def flip(on): s.settings["show_lenses_for_other_mounts"] = on; r.picker.close(); self.show_list(r)
                mount = (every, flip)
            usable = es if not cam or mount[0] else fits
            def brands(title, es):       # one heading for the part, then one per brand
                out = [(Part(title), [])] if title and es else []
                for m in sorted({str(e.get("make", "")) for e in es}, key=str.lower): out.append((m or "Other", [(s.label(e), bool(e.get("favorite"))) for e in es if str(e.get("make", "")) == m]))
                return out
            fav = brands("Favourites", [e for e in (usable + digital if name == "scanners" else usable) if e.get("favorite")]); n = len(fav)
            if cam: sec = fav + brands(f"Fits {s.label(cam)}", fits); rest = [e for e in es if e not in fits] if mount[0] else []
            else: sec = fav; rest = [e for e in es if name != "cameras" or e.get("type") != "digital"]
            sec += brands("Needs an adapter" if cam else "Film cameras" if name == "cameras" else f"All {TITLES[name].lower()}" if fav or name == "scanners" else "", rest)
            if name in ("cameras", "scanners"):
                sec += brands("Digital cameras", digital)
        else:
            d = s.values.setdefault(name, {"options": [], "favorites": []}); fav = [str(x) for x in d["favorites"] if name not in st.SHARED or x in d["options"]]; opts = list(map(str, d["options"]))
            if s.settings["list_order"].get("v:" + name) == "name": opts.sort(key=lists.natural); fav.sort(key=lists.natural)
            sec = ([(Part("Favourites"), []), ("", [(o, True) for o in fav]), (Part("All"), [])] if fav else []) + [("", [(o, o in fav) for o in opts])]; n = 2 if fav else 0
        r.popup(sec, mount, nick, n if s.settings["only_favourites"] else 0)

    def star(self, f, t):
        if f.list in st.LISTS:
            n = f.list; e = self.store.find(n, t)
            if not e and n == "scanners": n = "cameras"; e = self.store.find(n, t)
            if e: e["favorite"] = not e.get("favorite"); self.try_save(n)
        else:
            v = self.store.values[f.list]; fav = v["favorites"]; fav.remove(t) if t in fav else fav.append(t); self.try_save("values")

    def add_option(self, f, t):
        try: t = fl.normalise(f, t)
        except ValueError as e: say(self, f.label, str(e)); return
        r = self.rows[f.id]
        if f.list in st.LISTS:
            make, name = self.store.split(f.list, t); e = {"make": make, "name": name}
            if f.list == "cameras": e.update(type="film", film_format="", mount="", adapts=[])
            if f.list == "lenses": cam = self.lens_camera(f) or {}; m = cam.get("mount", ""); e.update(mount=m, fits_cameras=[self.store.label(cam)] if m == "Fixed" else [])
            if f.list == "films": e.update(iso=int(self.effective("iso")) if self.effective("iso").isdigit() else "", process="", tags=[])
            if f.list == "scanners": e.update(type="")
            e["favorite"] = False; ok = self.store.rules().allowed({"cameras": "camera_brands", "lenses": "lens_brands"}.get(f.list, ""), make) if "mount" in e else None
            if ok and len(ok) == 2 and not e["mount"]: e["mount"] = ok[0]      # the brand has only one
            getattr(self.store, f.list).append(e); self.try_save(f.list)
        else: self.store.values.setdefault(f.list, {"options": [], "favorites": []})["options"].append(t); self.try_save("values")
        r.typed(t); r.show_text(t)

    def show_map(self, r):
        d = MapDialog(self, self.store, r.text(), self.whereabouts)
        if d.exec(): r.typed(d.value); r.show_text(d.value); self.fill_location(d.value, d.found)
        self.quiet_save()

    def whereabouts(self, lat, lon):
        try: return self.et_raw.whereabouts(lat, lon)
        except st.Problem: return {}

    def position_typed(self, r):
        """A position was typed or pasted straight into the field."""
        if self.store.settings["fill_in_location"] and self.located != (tuple(self.shown), r.value): self.fill_location(r.value, self.whereabouts(*fl.parse_gps(r.value)))

    def fill_location(self, position, found):
        self.located = (tuple(self.shown), position)
        for k in ("place", "city", "region", "country"):
            r = self.rows.get(k)
            if r and found.get(k): r.put(found[k]); self.filled[k] = found[k]
            elif r and found and r.pending and r.value == self.filled.get(k): r.revert()       # a name for the previous position

    def add_field(self):
        d = AddField(self, self.store, lambda: self.guard(lambda: Progress(self, "Reading the list of tags", lambda w: self.et.writable_tags(), False).go()) or [])
        if d.exec(): self.store.fields.append(d.entry); self.try_save("fields"); self.fields_changed(); r = self.rows.get(d.entry["id"]); r and QTimer.singleShot(50, lambda: (self.sc.ensureWidgetVisible(r), r.edit.setFocus()))

    def fields_changed(self):
        if self.own_tags() != self.et.own: self.et.close(); self.et.own = self.own_tags()
        self.build_rows(); self.refresh_selection()

    # ---- presets ----
    def fill_presets(self): self.preset.clear(); self.preset.addItem("Choose a preset", ""); [self.preset.addItem(n, n) for n in self.store.presets]

    def use_preset(self, name):
        for k, x in self.store.presets.get(name, {}).items():
            if k in self.rows and str(x): self.rows[k].set_pending(str(x))
        i = self.preset.findData(name); self.preset.setCurrentIndex(max(i, 0)); self.keep([self.rows[k] for k in self.store.presets.get(name, {}) if k in self.rows]); self.after_change()

    def use_default_preset(self):
        n = self.store.settings["default_preset"]
        if n in self.store.presets: self.defaults = {k: str(v) for k, v in self.store.presets[n].items() if k in self.known and str(v)}; self.preset.setCurrentIndex(max(self.preset.findData(n), 0))

    def choose_preset(self, i):
        n = self.preset.itemData(i)
        if n: self.use_preset(n)

    def save_preset(self):
        p = self.pending(); items = []
        for k, r in self.rows.items():
            v = r.value if r.pending else r.common
            if v and not r.problem() and r.f.group != fl.OTHER: items.append((r.f, fl.normalise(r.f, v), k in p if p else k not in ("date", "notes", "frame", "gps", "title", "description", "rating")))
        if not items: say(self, "Save preset", "Fill in some fields first, or select a photo that already has them."); return
        d = SavePreset(self, self.store, items)
        if d.exec(): self.guard(lambda: self.store.save_presets("presets", d.presets)); self.fill_presets(); self.preset.setCurrentIndex(self.preset.findData(d.result_name))

    # ---- writing ----
    def guard(self, fn):
        try: return fn()
        except st.Problem as e: say(self, "FrameNotes", str(e), QMessageBox.Warning)

    def example(self):
        """What the templates show as an example: the selected photo if it has data, otherwise made-up data."""
        from templateui import SAMPLE
        sel = self.selected(); m = self.meta.get(sel[0]) if sel else None; get = lambda k: self.effective(k) or (fl.read(fl.BY_ID[k], m) if m else None)
        return (get, os.path.splitext(os.path.basename(sel[0]))[0]) if m and (get("camera") or get("film")) else (SAMPLE.get, "DSC00021")

    def relocate(self, moves):
        """After renaming: everything that is remembered about a photo follows it."""
        if not moves: return
        self.meta = {moves.get(f, f): m for f, m in self.meta.items()}; self.drafts = {moves.get(f, f): d for f, d in self.drafts.items()}; self.shown = [moves.get(f, f) for f in self.shown]; self.model.renamed(moves); self.thumbs.asked |= set(moves.values())

    def rename_only(self):
        sel = self.selected()
        if not sel: return
        fresh = self.guard(lambda: self.et.read(sel))
        if fresh is None: return
        plans = [en.Plan(f) for f in sel if "_error" not in fresh[f]]; self.guard(lambda: en.add_names(plans, fresh, fl.BY_ID, self.store, True)); plans = [p for p in plans if p.new_path]
        if not plans: say(self, "Rename", "These photos already have the right names, or they have no data to build a name from.\n\nThe template is under Settings > Names and descriptions."); return
        d = Preview(self, plans, self.store.settings, None, True)
        if not d.exec(): return
        r = self.exclusive("Renaming", lambda w: en.rename_all({p.path: p.new_path for p in plans}, self.store))
        if r is None: return
        self.relocate(r[0]); self.refresh_selection(); self.toast(f"Renamed {plural(len(r[0]), 'photo')}")
        if r[1]: say(self, "Rename", "\n".join(f"{os.path.basename(f)}: {m}" for f, m in r[1][:10]), QMessageBox.Warning)

    def move_descriptions(self):
        """For photos written by version 1.3 or older. Prepares the change; Apply writes it."""
        sel = self.shown or list(self.model.files); hit = [f for f in sel if not en.is_raw(f) and (m := self.meta.get(f)) and m.get("EXIF:ImageDescription") and "description" not in self.waiting(f)]
        if not hit: say(self, "Descriptions", "None of these photos have their description in that field."); return
        for f in hit: self.drafts.setdefault(f, dict(self.defaults))["description"] = fl.read(fl.BY_ID["description"], self.meta[f])
        self.refresh_selection(); self.apply()

    def update_old(self):
        """Tags, focal length and scanner for photos that were edited before. Prepares the changes; Apply writes them."""
        hit = 0
        for f in self.shown:
            m = self.meta.get(f)
            if not m or "_error" in m: continue
            d = dict(self.waiting(f)); new = {}; film = fl.read(fl.BY_ID["film"], m)
            if film and "film" not in d and "camera" not in d and self.store.settings["camera_becomes_scanner"]:      # a film stock, but still the digital camera
                new = en.camera_to_scanner(m, {**d, "film": film}, self.store); d.update(new)
                if new: x = {**(en.iso_from_film(m, d, self.store) if self.store.settings["iso_from_film"] else {}), **en.focal_from_lens(m, d, self.store)}; new.update(x)
                if new.get("iso") and new["iso"] == fl.read(fl.BY_ID["iso"], m): del new["iso"]
                d = {**self.waiting(f), **new}
            if film and "film" not in d and (e := self.store.find("films", film)) and self.store.label(e).lower() != film.lower(): new["film"] = d["film"] = self.store.label(e)       # it has another name in the list now
            get = en.after(m, d, self.known); lens = get("lens")
            if self.store.settings["tags_from_data"]:
                words, have = en.with_tags(m, d, get, self.store, True)
                if words != have: new["keywords"] = ", ".join(words)
            raw = en.is_raw(f); now = fl.read(fl.BY_ID["keywords"], m)
            if now and "keywords" not in new and "keywords" not in d and not fl.words_in_step(m.get("_side", {}) if raw else m, raw): new["keywords"] = now
            if lens and "lens" not in d: new.update(en.focal_from_lens({k: v for k, v in m.items() if "Lens" not in k}, {**d, "lens": lens}, self.store))
            if new: self.drafts[f] = {**self.filled_in(f), **new}; hit += 1
        if not self.shown: say(self, "Update photos", "Select the photos first."); return
        if not hit: say(self, "Update photos", "The selected photos are already up to date."); return
        self.refresh_selection(); self.apply()

    def exclusive(self, title, job):
        def run(w):
            self.thumbs.pause(); self.hover.pool.clear(); self.hover.pool.waitForDone(); gc.collect(); return job(w)      # let go of all photos first
        self.hover.go()
        try: return self.guard(lambda: Progress(self, title, run).go())
        finally: self.thumbs.resume(); self.grid.viewport().update()

    def apply(self):
        """Returns True when everything was written."""
        fw = QApplication.focusWidget(); self.b_apply.setFocus() if fw and not isinstance(fw, QPushButton) else None
        if self.sel_timer.isActive(): self.refresh_selection()
        ch = self.changes(); sel = list(ch)
        if not sel or self.mistakes(ch) or any(r.problem() for r in self.rows.values()): return False
        self.presets_from_files(); cat = {**fl.BY_ID, **self.known}
        def read(w):
            out = {}
            for i in range(0, len(sel), 25):
                if w.stop: return None
                w.step.emit(i, len(sel), "Reading the photos"); out.update(self.et.read(sel[i:i + 25]))
            return out
        fresh = self.guard(lambda: Progress(self, "Reading the photos", read).go())
        if fresh is None: return False
        self.meta.update(fresh); unreadable = [f for f in sel if "_error" in fresh[f]]
        def plan(mv):
            ps = [x for x in (en.make_plan(f, fresh[f], ch[f], cat, self.store, mv) for f in sel if f not in unreadable) if x.rows]
            if self.store.settings["rename_files"]: en.add_names([x for x in ps if x.tags], fresh, cat, self.store)
            en.add_titles(ps, fresh, cat, self.store)
            return ps
        plans = plan(False)
        if not plans:
            say(self, "Nothing to write", "These photos can't be read:\n" + "\n".join(map(os.path.basename, unreadable[:10])) if unreadable else "The photos already have these values."); 
            if not unreadable: self.written(sel); return True
            return False
        if self.store.settings["preview_before_writing"]:
            d = Preview(self, plans, self.store.settings, plan)
            if not d.exec(): return False
            plans = d.plans
        plans = [x for x in plans if x.tags]
        def write(w):
            done, errs = {}, [(f, fresh[f]["_error"]) for f in unreadable]
            for i, x in enumerate(plans):
                if w.stop: errs += [(y.path, "Not written, because you pressed Stop") for y in plans[i:]]; break
                w.step.emit(i, len(plans), f"Writing {os.path.basename(x.path)}")
                try: k = thumb_key(x.path)
                except OSError: k = None
                try: m, warn = en.apply_plan(self.et, x, self.store); done[x.path] = m; errs += [(x.path, t) for t in warn]
                except (st.Problem, OSError) as e: errs.append((x.path, str(e) if isinstance(e, st.Problem) else e.strerror or str(e)))
                if k and x.path in done: self.thumbs.rename(x.path, k)
            moves, more = en.rename_all({x.path: x.new_path for x in plans if x.new_path and x.path in done}, self.store)
            return done, errs + more, moves
        res = self.exclusive("Writing", write)
        if res is None: self.sel_timer.start(0); return False
        done, errs, moves = res; self.meta.update(done); same = [f for f in sel if f not in unreadable and f not in {x.path for x in plans}]; self.relocate(moves); self.written([moves.get(f, f) for f in [*done, *same]])
        if errs:
            self.refresh_selection(); say(self, "Some photos had problems", f"{plural(len(done), 'photo')} written, {plural(len(errs), 'problem')}:\n\n" + "\n".join(f"{os.path.basename(f)}: {m}" for f, m in errs[:8]) + ("\n…" if len(errs) > 8 else ""),
                QMessageBox.Warning, "\n".join(f"{f}: {m}" for f, m in errs)); return False
        self.toast(f"Written to {plural(len(done), 'photo')}", 6000); return True

    def written(self, files):
        for f in files: self.drafts.pop(f, None)
        self.declined.clear(); self.defaults = {}; self.preset.setCurrentIndex(0); self.refresh_selection()

    def okay(self):
        if self.sel_timer.isActive(): self.refresh_selection()
        if not self.changes() and not self.loose: self.leaving = True; self.close(); return
        if not self.changes(): say(self, "Okay", "Select the photos the changes should go to, or press Cancel to close without writing."); return
        if self.apply(): self.leaving = True; self.close()

    def restore(self):
        sel = self.selected(); bs = {}
        name = self.store.settings["backup_folder_name"]; have = [f for f in sel if bs.setdefault(os.path.dirname(f), en.Backups(os.path.dirname(f), name)) and en.can_restore(f, bs[os.path.dirname(f)])]
        if not have: say(self, "Restore", f"There are no backups of these photos in “{name}”."); return
        if not ask(self, "Restore", f"Put back the original of {plural(len(have), 'photo')}? Everything written since the backup is lost, and photos get their old names back.", f"Restore {plural(len(have), 'photo')}"): return
        def go(w):
            moves = {}
            for i, f in enumerate(have):
                if w.stop: break
                w.step.emit(i, len(have), os.path.basename(f)); moves[f] = en.restore(f, bs[os.path.dirname(f)])
            return moves, self.et.read(list(moves.values()))
        r = self.exclusive("Restoring", go)
        if r: [self.drafts.pop(f, None) for f in have]; self.relocate({a: b for a, b in r[0].items() if a != b}); self.meta.update(r[1]); self.refresh_selection(); self.toast(f"Restored {plural(len(have), 'photo')}", 6000)

    # ---- settings, help, closing ----
    def settings(self, tab=0):
        self.presets_from_files(); sub, bn = self.store.settings["include_subfolders"], self.store.settings["backup_folder_name"]; d = Settings(self, self.store, tab)
        if d.exec():
            self.restyle_all(); self.fill_presets(); self.set_zoom(self.store.settings["zoom_percent"]); self.fields_changed()
            if self.folder and (sub, bn) != (self.store.settings["include_subfolders"], self.store.settings["backup_folder_name"]): self.open_folder(self.folder)

    def edit_lists(self, name=None):
        """The list editor: cameras, lenses, films and everything else in the drop-downs."""
        self.presets_from_files()
        if ListWindow(self, self.store, name).exec(): self.lists_changed()

    def lists_changed(self): self.worked_out = {}; self.fields_changed()

    def reload(self):
        z = dict(self.store.settings); self.store.load(); self.store.settings.update({k: z[k] for k in ("recent_folders", "zoom_percent")}); self.fill_presets(); self.lists_changed(); self.show_broken() or self.toast("Lists reloaded" + self.odd_ones(), 6000)

    def presets_from_files(self):
        """Picks up lists and presets that were edited in a text editor."""
        new = self.store.lists_changed_outside()
        if new:
            self.lists_changed()
            if not self.store.broken: self.toast("Read the changes in " + ", ".join(f"{n}.json" for n in new) + self.odd_ones(), 6000)
        if self.store.presets_changed_outside():
            n = self.preset.currentData(); self.fill_presets(); self.preset.setCurrentIndex(max(0, self.preset.findData(n))); return True
        return bool(new)

    def odd_ones(self):
        n = self.store.to_check(); return ". Needs a look: " + ", ".join(f"{x} in {k}" for k, x in n.items()) if n else ""

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow() and hasattr(self, "preset") and QApplication.activeModalWidget() is None and self.presets_from_files() and (self.store.broken or self.store.warnings): QTimer.singleShot(0, self.show_broken)

    def show_broken(self):
        if self.store.warnings and not self.store.broken: say(self, "Presets", "Worth fixing in the presets folder:\n\n" + "\n".join(self.store.warnings[:12]) + "\n\nThe rest of the presets work.", QMessageBox.Warning); return True
        if self.store.broken: say(self, "Settings files", "These files have a typing mistake, so the built-in version is used for now:\n\n" + "\n".join(self.store.broken.values()) + "\n\nFix the file in a text editor and come back here; FrameNotes reads it again by itself.", QMessageBox.Warning); return True

    def try_save(self, n): self.guard(lambda: self.store.save(n))

    def quiet_save(self):
        try: self.store.save("settings")
        except st.Problem: pass

    def guide(self):
        say(self, "Quick guide", "1. Choose a folder with Browse.\n2. Select photos: click, Ctrl+click, Shift+click or drag a box around them. The arrow keys and Ctrl+A work too.\n3. Fill in fields on the right. Only fields you change are written, and only to the photos that were selected when you filled them in. You can fill in different photos one after another; a small dot marks the ones with changes.\n4. Press Apply, check the list of changes, then write.\n\n"
            "Toggles: on means the field is in the photo, off means it isn't. Turning one off removes that field from the photos when you press Apply.\n\nThe arrow next to a field opens its list. Click a star there to make a favourite.\n\n"
            "Double-click a photo (or press Enter) to see it full size. Rest the mouse on a photo for a larger preview; choose what it shows under Settings > Display.\n\nZoom with Ctrl + mouse wheel. Hold the middle mouse button to drag the photo area.\n\nSettings > Names and descriptions builds the gear list for the description, and file names from the photo's data. File > Rename does only the names.\n\nARW raw files are never changed. Their data goes into an .xmp file next to them.\n\nOriginals are kept in the backup folder next to the photos. File > Restore puts them back.")

    def about(self):
        try: v = self.et.run(["-ver"]).strip()
        except st.Problem: v = "missing"
        About(self, v).exec()

    def closeEvent(self, e):
        n = sum(map(bool, self.drafts.values()))
        if not self.leaving and (n or self.loose) and not ask(self, "Close without writing?", f"You filled in data for {plural(n, 'photo')} that hasn't been written." if n else "You filled in fields that haven't been written to any photo.", "Close without writing", "Keep editing"): e.ignore(); return
        self.store.settings["window"] = [self.width(), self.height()]; self.quiet_save()
        for r in [self.reader, *self.old_readers]:
            if r: r.stop = True; r.wait(8000)
        self.thumbs.forget(); self.thumbs.pool.waitForDone(5000); self.hover.pool.waitForDone(5000); self.et.close(); self.et_raw.close(); e.accept()


def start():
    if sys.platform == "win32":
        import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FrameNotes")
    app = QApplication(sys.argv); app.setApplicationName("FrameNotes"); app.setStyle("Fusion"); app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.png"))))
    store = st.Store(); theme.apply(app, store.settings["appearance"]); w = Window(store); w.watch(); w.show()
    app.styleHints().colorSchemeChanged.connect(lambda *_: store.settings["appearance"] in ("system", "colours") and QTimer.singleShot(0, w.restyle_all))
    try: store.create_missing(); store.add_new_items()
    except st.Problem as e: say(w, "FrameNotes", f"{e}\n\nMove the FrameNotes folder somewhere you can write to, such as your home folder.", QMessageBox.Warning)
    QTimer.singleShot(0, w.show_broken)
    a = [x for x in sys.argv[1:] if not x.startswith("-")]
    if a: w.open_folder(a[0] if os.path.isdir(a[0]) else os.path.dirname(os.path.abspath(a[0])))
    return app, w


def crash(t, v, tb):
    import traceback; text = "".join(traceback.format_exception(t, v, tb))
    try: st.write_text(st.DATA / "error-log.txt", text)
    except OSError: pass
    if sys.stderr: sys.stderr.write(text)
    if QApplication.instance(): say(None, "Something went wrong", f"{v}\n\nDetails were saved in data/error-log.txt.", QMessageBox.Critical)


if __name__ == "__main__":
    sys.excepthook = crash
    app, w = start(); sys.exit(app.exec())
