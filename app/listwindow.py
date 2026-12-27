# SPDX-License-Identifier: GPL-3.0-only
"""The list editor: every list in one window, with search, filters and drop-downs that follow the definitions."""
import copy, json
from PySide6.QtCore import QAbstractTableModel, QItemSelection, QItemSelectionModel, QModelIndex, QPoint, QRect, QSize, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QIntValidator, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QScrollArea, QTableView, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)
import fields as fl, lists as L, store as st
from theme import col, icon

GEAR = {"cameras": "Cameras", "lenses": "Lenses", "films": "Film stocks", "scanners": "Scanners"}
DEFS = {"mounts": "Mounts", "camera_brands": "Camera brands", "lens_brands": "Lens brands", "film_formats": "Film formats", "film_processes": "Film processes", "scanner_types": "Scanner types"}
FILTERS = {"cameras": ("make", "type", "mount"), "lenses": ("make", "mount"), "films": ("make", "process"), "scanners": ("make", "type")}
EVERY = {"make": "All brands", "type": "All types", "mount": "All mounts", "process": "All processes"}
HELP = {"cameras": "Digital cameras are also offered under Scanner.", "lenses": "A lens is offered for cameras that take its mount.", "films": "A photo gets these tags, plus Film and the brand.", "scanners": "",
        "mounts": "The cameras in “also take” can use those mounts with the usual adapter.", "camera_brands": "Decides which mounts you can choose for a brand's cameras.", "lens_brands": "Decides which mounts you can choose for a brand's lenses."}
natural = L.natural
low = L.low


class MultiPick(QPushButton):
    """A button that opens a list where several things can be ticked."""
    changed = Signal(list)

    def __init__(self, options, empty="None"):
        super().__init__(objectName="pick"); self.options, self.empty, self.now = options, empty, []; self.setAutoDefault(False); self.clicked.connect(self.open); self.put([])

    def put(self, vals): self.now = list(vals); self.show_text()

    def show_text(self):
        t = ", ".join(self.now); self.setToolTip(t if len(t) > 26 else ""); self.setText(self.fontMetrics().elidedText(t or self.empty, Qt.ElideRight, max(120, self.width() - 34)))

    def resizeEvent(self, e): super().resizeEvent(e); self.show_text()

    def paintEvent(self, e): super().paintEvent(e); p = QPainter(self); icon("down").paint(p, QRect(self.width() - 25, (self.height() - 16) // 2, 16, 16), Qt.AlignCenter, QIcon.Normal if self.isEnabled() else QIcon.Disabled); p.end()

    def open(self):
        self.pop = p = QFrame(self.window(), Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint); p.setAttribute(Qt.WA_TranslucentBackground); p.setAttribute(Qt.WA_DeleteOnClose); o = QVBoxLayout(p); o.setContentsMargins(0, 0, 0, 0); shell = QFrame(objectName="pop"); o.addWidget(shell)
        v = QVBoxLayout(shell); v.setContentsMargins(8, 8, 8, 8); find = QLineEdit(placeholderText="Type to search"); v.addWidget(find); self.box = b = QListWidget(objectName="plain"); v.addWidget(b)
        have = {low(x) for x in self.now}; opts = list(self.options()); known = {low(x) for x in opts}
        for t in self.now + [x for x in opts if low(x) not in have]:
            i = QListWidgetItem(t if low(t) in known else f"{t}  (not allowed)"); i.setData(Qt.UserRole, t); i.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable); i.setCheckState(Qt.Checked if low(t) in have else Qt.Unchecked); b.addItem(i)
        find.setVisible(b.count() > 9); find.textChanged.connect(lambda q: [b.item(r).setHidden(not all(w in b.item(r).text().lower() for w in q.lower().split())) for r in range(b.count())])
        b.itemChanged.connect(self.ticked); b.itemClicked.connect(self.clicked_item); self.last = None
        w, h = max(self.width(), 280), min(380, 34 + b.count() * 31 + (40 if b.count() > 9 else 0)); p.resize(w, h); at = self.mapToGlobal(QPoint(0, self.height() + 3)); scr = self.screen().availableGeometry()
        if at.y() + h > scr.bottom(): at = self.mapToGlobal(QPoint(0, -h - 3))
        p.move(max(scr.left(), min(at.x(), scr.right() - w)), max(scr.top(), at.y())); p.show(); (find if find.isVisible() else b).setFocus()

    def ticked(self, i):
        self.last = i; self.put([self.box.item(r).data(Qt.UserRole) for r in range(self.box.count()) if self.box.item(r).checkState() == Qt.Checked]); self.changed.emit(self.now)

    def clicked_item(self, i):
        if self.last is i: self.last = None; return          # the tick box itself was clicked
        i.setCheckState(Qt.Unchecked if i.checkState() == Qt.Checked else Qt.Checked); self.last = None


class Rows(QAbstractTableModel):
    def __init__(self, win): super().__init__(win); self.w = win; self.cols, self.rows = [], []

    def rowCount(self, p=QModelIndex()): return 0 if p.isValid() else len(self.rows)
    def columnCount(self, p=QModelIndex()): return 0 if p.isValid() else len(self.cols) + 1

    def headerData(self, s, o, role):
        if o == Qt.Horizontal and role == Qt.DisplayRole: return "★" if s == 0 else "Type" if self.cols[s - 1].key == "type" else self.cols[s - 1].label
        if o == Qt.Horizontal and role == Qt.TextAlignmentRole: return Qt.AlignCenter if s == 0 else Qt.AlignLeft | Qt.AlignVCenter

    def flags(self, i):
        f = super().flags(i)
        if not self.w.can_move(): return f
        return f | Qt.ItemIsDragEnabled if i.isValid() else f | Qt.ItemIsDropEnabled      # drop between rows, not on them

    def supportedDropActions(self): return Qt.MoveAction

    def dropMimeData(self, data, action, row, column, parent):
        r = row if row >= 0 else parent.row() if parent.isValid() else len(self.rows); QTimer.singleShot(0, lambda: self.w.move_to(r)); return False      # the list is changed there, not by the table

    def text(self, e, c): return ", ".join(L.as_list(e.get(c.key)))

    def data(self, i, role=Qt.DisplayRole):
        e = self.rows[i.row()]
        if i.column() == 0:
            if role == Qt.DisplayRole: return ("★" if e.get("favorite") else "☆") if self.w.stars() else ""
            if role == Qt.ForegroundRole: return col("star" if e.get("favorite") else "faint")
            if role == Qt.TextAlignmentRole: return Qt.AlignCenter
            return None
        c = self.cols[i.column() - 1]
        if role == Qt.DisplayRole: t = self.text(e, c); return t or ("No name yet" if c.key == "name" else self.w.auto_tag(e) if c.key == "tags" else self.w.series(e) if c.key == "series" else "")
        if role == Qt.ForegroundRole and not self.text(e, c): return col("muted")
        if c.key == "name" and self.w.wrong(e):
            if role == Qt.DecorationRole: return self.w.dot
            if role == Qt.ToolTipRole: return "\n".join(t for t, _ in self.w.wrong(e))


KINDS = {"rename": "Renamed or joined", "differ": "Different from yours", "fill": "Something to fill in", "add": "Not in your lists"}


class CompareWindow(QDialog):
    """Shows what the included lists have that yours don't. Nothing changes until someone presses the button."""
    def __init__(self, parent, tips, names):
        super().__init__(parent); self.setWindowTitle("Compare with the included lists"); s = self.screen().availableGeometry(); self.resize(min(1060, s.width() - 60), min(720, s.height() - 80)); self.tips = tips; v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(10)
        l = QLabel("Tick what you want to take over. Your favourites and everything you added yourself stay. Where yours is different, nothing is ticked: yours may well be right."); l.setWordWrap(True); v.addWidget(l)
        self.t = t = QTreeWidget(); t.setHeaderLabels(["Item", "List", "Yours", "Included"]); t.setAlternatingRowColors(True); t.setUniformRowHeights(True); v.addWidget(t, 1); hh = t.header(); hh.setStretchLastSection(True)
        for n, w in enumerate((390, 130, 220)): t.setColumnWidth(n, w)
        for k, title in KINDS.items():
            some = [x for x in tips if x.kind == k]
            if not some: continue
            top = QTreeWidgetItem([f"{title}  ({len(some)})"]); f = top.font(0); f.setBold(True); top.setFont(0, f); top.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate); t.addTopLevelItem(top); kids = []
            for x in some:
                i = QTreeWidgetItem([x.item, names.get(x.where, x.where), x.mine, x.theirs]); i.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemNeverHasChildren); i.setCheckState(0, Qt.Checked if x.on else Qt.Unchecked); i.setData(0, Qt.UserRole, x); [i.setToolTip(c, i.text(c)) for c in (0, 2, 3)]; kids.append(i)
            top.addChildren(kids); top.setExpanded(True)
        h = QHBoxLayout(); v.addLayout(h); self.count = QLabel(objectName="muted"); h.addWidget(self.count); h.addStretch(); b = QPushButton("Cancel"); b.setAutoDefault(False); b.clicked.connect(self.reject); h.addWidget(b); self.ok = QPushButton("Take over what is ticked", objectName="main"); self.ok.clicked.connect(self.accept); h.addWidget(self.ok); self.wait = QTimer(self, singleShot=True, interval=0); self.wait.timeout.connect(self.tally); t.itemChanged.connect(lambda *_: self.wait.start()); self.tally()

    def chosen(self): return [i.data(0, Qt.UserRole) for n in range(self.t.topLevelItemCount()) for top in [self.t.topLevelItem(n)] for i in map(top.child, range(top.childCount())) if i.checkState(0) == Qt.Checked]
    def tally(self): n = len(self.chosen()); self.count.setText(f"{n} of {len(self.tips)} ticked"); self.ok.setEnabled(n > 0)


class ListWindow(QDialog):
    def __init__(self, parent, store, name=None):
        super().__init__(parent); self.setWindowTitle("Lists"); s = self.screen().availableGeometry(); self.resize(min(1280, s.width() - 40), min(820, s.height() - 60)); self.store = store; self.cur = None; self.order = None; self.loading = False; self.cache = {}; self.changed = set(); self.renamed = {}; self.form = {}
        self.d = {n: copy.deepcopy(getattr(store, n)) for n in st.LISTS}
        for k, v in store.values.items():
            if k not in st.SHARED: self.d["v:" + k] = [{"name": o, "favorite": o in v["favorites"]} for o in dict.fromkeys([*map(str, v["options"]), *map(str, v["favorites"])])]
        for k in L.TABLES: self.d[k] = copy.deepcopy(store.definitions[k])
        for k in L.CHOICES: self.d[k] = [{"name": x} for x in store.definitions[k]]
        self.names = {**GEAR, **DEFS}; short = {}
        for f in fl.BUILTIN:
            if f.list and f.list not in st.LISTS and "v:" + f.list in self.d: short.setdefault("v:" + f.list, f.label)
        for k in self.d: short.setdefault(k, k[2:]) if k.startswith("v:") else None
        self.enum = {"v:" + f.list for f in fl.BUILTIN if f.list and f.kind == "enum"}; first = ["v:photographer", "v:lab", "v:developer"]; short = {k: short[k] for k in first + [k for k in short if k not in first] if k in short}; self.names.update(short, **{k: v for k, v in (("v:photographer", "Photographers"), ("v:lab", "Labs"), ("v:developer", "Developers")) if k in short})
        px = QPixmap(20, 20); px.fill(Qt.transparent); p = QPainter(px); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen); p.setBrush(col("star")); p.drawEllipse(4, 4, 12, 12); f = QFont(self.font()); f.setPixelSize(10); f.setBold(True); p.setFont(f); p.setPen(QColor("#ffffff") if col("star").lightness() < 150 else QColor("#000000")); p.drawText(QRect(4, 4, 12, 12), Qt.AlignCenter, "!"); p.end(); self.dot = QIcon(px)
        h = QHBoxLayout(self); h.setContentsMargins(14, 14, 16, 14); h.setSpacing(14)
        self.side = QListWidget(objectName="recent"); self.side.setFixedWidth(204); self.side.setIconSize(QSize(16, 16)); sv = QVBoxLayout(); sv.setSpacing(8); h.addLayout(sv); sv.addWidget(self.side, 1); self.cmp = QPushButton("Compare with included"); self.cmp.setAutoDefault(False); self.cmp.setToolTip("Shows what the lists that come with FrameNotes have that yours don't"); self.cmp.clicked.connect(self.compare); sv.addWidget(self.cmp)
        for title, keys in (("Gear", GEAR), ("People and darkroom", [k for k in first if k in short]), ("Definitions", DEFS), ("Other lists", [k for k in short if k not in first])):
            i = QListWidgetItem(title); f = i.font(); f.setBold(True); i.setFont(f); i.setFlags(Qt.NoItemFlags); self.side.addItem(i)
            for k in keys: i = QListWidgetItem(); i.setData(Qt.UserRole, k); self.side.addItem(i)
        for r in range(self.side.count()): self.side.item(r).setSizeHint(QSize(0, max(32, self.fontMetrics().height() + 15)))      # not measured by the list itself: on Windows that can happen before the styling is in place
        v = QVBoxLayout(); v.setSpacing(9); h.addLayout(v, 1); t = QHBoxLayout(); v.addLayout(t); self.title = QLabel(objectName="head"); t.addWidget(self.title); self.help = QLabel(objectName="muted"); t.addWidget(self.help, 1)
        self.to_own = QPushButton("Use as my order", objectName="link"); self.to_own.setAutoDefault(False); self.to_own.setToolTip("Puts the list in the order you see now, so you can rearrange it from there"); self.to_own.clicked.connect(self.keep_order); t.addWidget(self.to_own)
        self.how_label = QLabel("Order"); t.addWidget(self.how_label); self.how = QComboBox(); self.how.setMinimumWidth(130); self.how.setAccessibleName("Order"); self.how.setToolTip("Also used in the drop-downs of the main window"); self.how.activated.connect(self.choose_order); t.addWidget(self.how)
        t = QHBoxLayout(); v.addLayout(t); self.find = QLineEdit(placeholderText="Search"); self.find.setClearButtonEnabled(True); self.find.setMinimumWidth(140); t.addWidget(self.find, 1); self.combos = []
        for _ in range(3): c = QComboBox(); c.setMaxVisibleItems(18); c.setMinimumWidth(112); c.setSizeAdjustPolicy(QComboBox.AdjustToContents); c.activated.connect(self.filter); t.addWidget(c); self.combos.append(c)
        self.fav = QCheckBox("Favourites"); self.odd = QCheckBox(); t.addWidget(self.fav); t.addWidget(self.odd); self.find.textChanged.connect(self.filter); self.fav.toggled.connect(self.filter); self.odd.toggled.connect(self.filter)
        self.t = QTableView(); self.m = Rows(self); self.t.setModel(self.m); self.t.setShowGrid(False); self.t.verticalHeader().hide(); self.t.verticalHeader().setDefaultSectionSize(32); self.t.setSelectionBehavior(QAbstractItemView.SelectRows); self.t.setSelectionMode(QAbstractItemView.ExtendedSelection); self.t.setWordWrap(False); self.t.setDragDropMode(QAbstractItemView.DragDrop); self.t.setDefaultDropAction(Qt.MoveAction); self.t.setDragDropOverwriteMode(False); self.t.setDropIndicatorShown(True); v.addWidget(self.t, 1)
        hh = self.t.horizontalHeader(); hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter); hh.setHighlightSections(False); hh.setSectionsClickable(True); hh.sectionClicked.connect(self.sort_by); self.t.clicked.connect(self.click); self.t.selectionModel().selectionChanged.connect(self.show_item)
        t = QHBoxLayout(); v.addLayout(t); self.b = {}
        for k, text, fn in (("add", "Add", self.add), ("copy", "Make a copy", self.duplicate), ("del", "Remove", self.remove), ("up", "Move up", lambda: self.move_by(-1)), ("down", "Move down", lambda: self.move_by(1))): b = QPushButton(text); b.setAutoDefault(False); b.clicked.connect(lambda *_, fn=fn: fn()); t.addWidget(b); self.b[k] = b
        for k, key in (("up", "Alt+Up"), ("down", "Alt+Down")): self.b[k].setShortcut(key); self.b[k].setToolTip(f"{key}. You can also drag rows with the mouse")
        t.addStretch(); self.count = QLabel(objectName="muted"); t.addWidget(self.count)
        # the form
        r = QVBoxLayout(); h.addLayout(r); self.sc = QScrollArea(); self.sc.setFixedWidth(330); self.sc.setWidgetResizable(True); self.sc.setFrameShape(QFrame.NoFrame); self.sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); r.addWidget(self.sc, 1); t = QHBoxLayout(); r.addLayout(t)
        b = QPushButton("Open the text file", objectName="link"); b.setAutoDefault(False); b.setToolTip("Edit it in any text editor. FrameNotes keeps your changes from both places."); b.clicked.connect(self.open_file); t.addWidget(b); t.addStretch(); b = QPushButton("Cancel"); b.setAutoDefault(False); b.clicked.connect(self.reject); t.addWidget(b); b = QPushButton("Save", objectName="main"); b.setAutoDefault(False); b.clicked.connect(self.save); t.addWidget(b)
        self.new_rules(); self.label_side(); self.side.currentItemChanged.connect(lambda i, _: i and i.data(Qt.UserRole) and self.open_list(i.data(Qt.UserRole))); name = st.SHARED.get(name, name); self.go(name if name in self.d else f"v:{name}" if f"v:{name}" in self.d else "cameras")

    # ---- what is shown ----
    def stars(self): return self.cur in GEAR or self.cur.startswith("v:")
    def cols(self): return L.COLS.get(self.cur) or [L.Col("name", self.names[self.cur])]
    def auto_tag(self, e): return L.film_tag(str(e.get("make") or ""), str(e.get("name") or "")) if e.get("name") else ""

    def new_rules(self):
        self.rules = L.Rules({**{k: [e for e in self.d[k] if str(e.get("name") or "").strip()] for k in L.TABLES}, **{k: [e["name"] for e in self.d[k]] for k in L.CHOICES}}, [st.Store.label(c) for c in self.d["cameras"]]); self.cache = {}; self.twice = {}; self.ser = {}

    def wrong(self, e, n=None):
        n = n or self.cur
        if n.startswith("v:") or n in L.CHOICES: return []
        if id(e) not in self.cache:
            if n not in self.twice: self.twice[n] = L.doubles(self.d[n])
            self.cache[id(e)] = self.rules.problems(n, e, self.twice[n])
        return self.cache[id(e)]

    def mode(self): return self.store.settings["list_order"].get(self.cur, "own") if self.cur in GEAR or self.cur.startswith("v:") else "own"

    def series(self, e):
        if id(e) not in self.ser: self.ser = L.all_series(self.d[self.cur])
        return self.ser.get(id(e), "")

    def can_move(self): return self.cur is not None and self.cur not in L.TABLES and self.mode() == "own" and not self.order

    def choose_order(self, *_):
        o = self.store.settings["list_order"]; o[self.cur] = self.how.currentData(); self.order = None; self.t.horizontalHeader().setSortIndicatorShown(False)
        try: self.store.save("settings")
        except st.Problem: pass          # it still works until FrameNotes is closed
        self.set_columns(); self.filter()

    def set_columns(self):
        """Series gets a column while the list is sorted by it."""
        k = self.cur; self.m.beginResetModel(); self.m.cols = [c for c in self.cols() if c.table or c.key == "series" and self.mode() == "series"]
        if self.m.cols[-1].key == "series": self.m.cols.insert(2, self.m.cols.pop())
        self.m.rows = []; self.m.endResetModel(); hh = self.t.horizontalHeader(); hh.setSectionResizeMode(0, QHeaderView.Fixed); self.t.setColumnWidth(0, 34); self.t.setColumnHidden(0, not self.stars())
        for n, c in enumerate(self.m.cols): hh.setSectionResizeMode(n + 1, QHeaderView.Stretch if c.key == "name" or c.key in ("mounts", "also_takes") else QHeaderView.Interactive); self.t.setColumnWidth(n + 1, {"make": 128, "series": 96, "type": 92 if k == "cameras" else 110, "film_format": 104, "mount": 140, "iso": 60, "process": 80, "tags": 170}.get(c.key, 120))
        self.to_own.setVisible(self.mode() != "own")

    def keep_order(self):
        """Makes the order that is shown the person's own. Every brand keeps its places in the file."""
        es = self.d[self.cur]; new = {}
        for e in L.ordered(es, self.mode()): new.setdefault(low(e.get("make")), []).append(e)
        its = {k: iter(v) for k, v in new.items()}; es[:] = [next(its[low(e.get("make"))]) for e in list(es)]; self.changed.add(self.cur); self.how.setCurrentIndex(0); self.choose_order()

    def label_side(self):
        for r in range(self.side.count()):
            i = self.side.item(r); k = i.data(Qt.UserRole)
            if k: bad = any(self.wrong(e, k) for e in self.d[k]); i.setText(f"{self.names[k]}  ({len(self.d[k])})"); i.setIcon(self.dot if bad else QIcon())

    def go(self, k):
        for r in range(self.side.count()):
            if self.side.item(r).data(Qt.UserRole) == k: self.side.setCurrentRow(r); self.side.scrollToItem(self.side.item(r))

    def open_list(self, k):
        self.tidy(); self.cur = k; self.order = None; self.loading = True; self.title.setText(self.names[k]); self.help.setText(HELP.get(k, "The EXIF standard decides these words, so they can be removed or moved but not changed." if k in self.enum else ""))
        self.find.clear(); self.fav.setChecked(False); self.odd.setChecked(False); self.fav.setVisible(self.stars()); self.odd.setVisible(k in L.COLS); self.ser = {}; self.set_columns()
        self.t.horizontalHeader().setSortIndicatorShown(False); self.how.clear()
        if self.stars():
            for a, b in L.ORDERS.items():
                if a != "series" or k in GEAR: self.how.addItem(b, a)
            self.how.setCurrentIndex(max(0, self.how.findData(self.mode())))
        self.how.setVisible(self.stars()); self.how_label.setVisible(self.stars())
        for b in ("up", "down"): self.b[b].setVisible(k not in L.TABLES)
        self.b["copy"].setVisible(k in GEAR); self.b["add"].setEnabled(k not in self.enum); self.fill_filters(); self.build_form(); self.loading = False; self.filter()

    def fill_filters(self):
        keys = FILTERS.get(self.cur, ())
        for n, c in enumerate(self.combos):
            c.setVisible(n < len(keys))
            if n < len(keys):
                was = c.currentData() if not self.loading else ""; seen = {}; [seen.setdefault(low(x), x) for e in self.d[self.cur] for x in L.as_list(e.get(keys[n]))]; c.clear(); c.addItem(EVERY[keys[n]], "")
                for x in sorted(seen.values(), key=str.lower): c.addItem(x, x)
                c.setCurrentIndex(max(0, c.findData(was)))

    def filter(self, *_, keep=None):
        if self.loading: return
        keep = keep if keep is not None else self.selected(); q = self.find.text().lower().split(); want = [(k, low(c.currentData())) for k, c in zip(FILTERS.get(self.cur, ()), self.combos) if c.currentData()]; cols = self.cols()
        hit = lambda e: (not q or all(w in t for t in [" ".join(" ".join(L.as_list(e.get(c.key))) for c in cols).lower()] for w in q)) and all(v in map(low, L.as_list(e.get(k))) for k, v in want) and (not self.fav.isChecked() or e.get("favorite")) and (not self.odd.isChecked() or self.wrong(e))
        ids = {id(e) for e in keep}; rows = [e for e in self.d[self.cur] if hit(e) or not e.get("name") and id(e) in ids]
        if self.order: k, back = self.order; rows.sort(key=lambda e: natural(", ".join(L.as_list(e.get(k)))) if k != "favorite" else not e.get("favorite"), reverse=back)
        elif self.stars():
            self.ser = {}
            if self.mode() != "own": shown = {id(e) for e in rows}; rows = [e for e in L.ordered(self.d[self.cur], self.mode()) if id(e) in shown]
            if self.cur in GEAR: rows.sort(key=lambda e: low(e.get("make")))
        elif self.cur in L.TABLES: rows.sort(key=lambda e: low(e.get("name")))
        self.m.beginResetModel(); self.m.rows = rows; self.m.endResetModel(); n = len(self.d[self.cur]); self.count.setText(f"{len(rows)} of {n}" if len(rows) != n else f"{n} in the list"); self.count_odd(); self.pick([r for r, e in enumerate(rows) if id(e) in ids])

    def count_odd(self):
        n = sum(bool(self.wrong(e)) for e in self.d[self.cur]) if self.cur in L.COLS else 0; self.odd.setText(f"Needs a look ({n})" if n else "Needs a look"); self.odd.setEnabled(bool(n) or self.odd.isChecked())

    def pick(self, rs):
        sel = QItemSelection(); [sel.select(self.m.index(r, 0), self.m.index(r, self.m.columnCount() - 1)) for r in rs]; self.t.selectionModel().select(sel, QItemSelectionModel.ClearAndSelect)
        if rs: self.t.selectionModel().setCurrentIndex(self.m.index(rs[0], 1), QItemSelectionModel.NoUpdate); self.t.scrollTo(self.m.index(rs[0], 1))
        self.show_item()

    def selected(self): return [self.m.rows[i.row()] for i in self.t.selectionModel().selectedRows(1)]

    def sort_by(self, c):
        """Sorts by a column for now: upwards, downwards, and back to the chosen order."""
        k = "favorite" if c == 0 else self.m.cols[c - 1].key; same = self.order and self.order[0] == k; self.order = None if same and self.order[1] else (k, bool(same)); hh = self.t.horizontalHeader()
        if self.order: hh.setSortIndicator(c, Qt.DescendingOrder if self.order[1] else Qt.AscendingOrder)
        hh.setSortIndicatorShown(bool(self.order) and c > 0); self.filter()

    def click(self, i):
        if i.column() == 0 and self.stars(): e = self.m.rows[i.row()]; e["favorite"] = not e.get("favorite"); self.changed.add(self.cur); self.m.dataChanged.emit(i, i)

    # ---- the form ----
    def build_form(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(4, 0, 8, 4); v.setSpacing(5); self.form = {}; self.sc.setWidget(w); self.head = QLabel(objectName="head"); self.head.setWordWrap(True); v.addWidget(self.head)
        for c in self.cols():
            lab = QLabel(c.label); v.addSpacing(5); v.addWidget(lab); note = None
            if c.kind in ("text", "number", "words"): x = QLineEdit(placeholderText=c.hint); x.setToolTip(c.hint); x.textEdited.connect(lambda t, c=c: self.put(c, L.words(t) if c.kind == "words" else t.strip())); x.editingFinished.connect(self.settled); c.kind == "number" and x.setValidator(QIntValidator(0, 999999, x))
            elif c.kind == "brand": x = QComboBox(); x.setEditable(True); x.setInsertPolicy(QComboBox.NoInsert); x.setMaxVisibleItems(18); x.lineEdit().editingFinished.connect(lambda c=c, x=x: self.put_brand(c, x.currentText())); x.activated.connect(lambda _, c=c, x=x: self.put_brand(c, x.currentText()))
            elif c.kind in ("choice", "mount"): x = QComboBox(); x.setMaxVisibleItems(18); x.activated.connect(lambda _, c=c, x=x: self.put(c, x.currentData(), True))
            else: x = MultiPick(lambda c=c: self.options(c), "Choose…" if c.of or c.kind == "cameras" else "None"); x.changed.connect(lambda vals, c=c: self.put(c, (vals[0] if len(vals) == 1 else vals) if c.key == "mount" else vals, True))
            x.setAccessibleName(c.label); x.setMinimumHeight(32); x.setMinimumWidth(0); lab.setBuddy(x); v.addWidget(x)
            if self.cur in self.enum: x.setReadOnly(True)
            if c.kind in ("mount", "mounts") and c.of: note = QPushButton(objectName="link"); note.setAutoDefault(False); note.clicked.connect(lambda *_, c=c: self.show_brand(c)); v.addWidget(note)
            elif c.key == "adapts": note = QLabel(objectName="muted"); note.setWordWrap(True); v.addWidget(note)
            self.form[c.key] = (c, lab, x, note)
        self.trouble = QWidget(); self.tv = QVBoxLayout(self.trouble); self.tv.setContentsMargins(0, 10, 0, 0); v.addWidget(self.trouble); v.addStretch(); self.formw = w

    def item(self): s = self.selected(); return s[0] if len(s) == 1 else None

    def options(self, c, e=None):
        e = e or self.item() or {}
        if c.kind == "cameras": fixed = [st.Store.label(x) for x in self.d["cameras"] if low(L.FIXED) in map(low, L.as_list(x.get("mount")))]; seen = set(fixed); return sorted(fixed, key=str.lower) + [x for x in (st.Store.label(y) for y in self.d["cameras"]) if x not in seen]
        if c.kind == "choice": return self.rules.choices[c.of]
        every = [m for m in self.rules.mounts.values()]; ok = self.rules.allowed(c.of, e.get("make")) if c.of else None
        return ok if ok is not None else [m for m in every if c.of or m != L.FIXED]

    def show_item(self, *_):
        if self.loading or not self.form: return
        self.loading = True; e = self.item(); n = len(self.selected()); self.formw.setEnabled(e is not None); self.b["copy"].setEnabled(bool(e)); self.b["del"].setEnabled(n > 0); mv = bool(e) and self.can_move(); r = self.t.selectionModel().selectedRows(1)[0].row() if e else 0; self.b["up"].setEnabled(mv and self.near(r, -1)); self.b["down"].setEnabled(mv and self.near(r, 1))
        one = L.ONE.get(self.cur, "item"); self.head.setText((st.Store.label(e) or f"New {one}") if e else f"{n} selected" if n else "Select something to edit it, or press Add."); e = e or {}
        for k, (c, lab, x, note) in self.form.items():
            v = L.as_list(e.get(k))
            if isinstance(x, QLineEdit):
                if x.text() != ", ".join(v) and not (c.kind == "words" and x.hasFocus() and L.words(x.text()) == v): x.setText(", ".join(v))
                if k == "tags": x.setPlaceholderText(self.auto_tag(e) or c.hint)
                if k == "series": x.setPlaceholderText(e and self.series(e) or c.hint)
            elif isinstance(x, MultiPick): x.put(v)
            elif c.kind == "brand":
                have = {low(b): b for b in [str(i.get("make") or "") for i in self.d[self.cur]] + (self.rules.names[c.of] if c.of else []) if b}; x.clear(); x.addItems(sorted(have.values(), key=str.lower)); x.setCurrentText(", ".join(v)); x.lineEdit().setCursorPosition(0)
            else:
                x.clear(); opts = self.options(c, e); x.addItem("", "") if c.key != "type" or self.cur != "cameras" else None; now = ", ".join(v)
                for o in opts: x.addItem({"film": "Film", "digital": "Digital"}.get(o, o) if c.of == "camera_types" else o, o)
                r = next((r for r in range(x.count()) if low(x.itemData(r)) == low(now)), -1)
                if r < 0 and now: x.addItem(f"{now}  (not allowed)", now); r = x.count() - 1
                x.setCurrentIndex(r)
        self.follow(e); self.loading = False

    def follow(self, e):
        """Parts of the form that depend on other parts."""
        def show(k, on):
            if k in self.form: [x.setVisible(on) for x in self.form[k][1:] if x]
        show("film_format", e.get("type") != "digital"); show("fits_cameras", low(L.FIXED) in map(low, L.as_list(e.get("mount"))) or bool(e.get("fits_cameras")))
        for k in ("mount",):
            if k in self.form and (b := self.form[k][3]): m = str(e.get("make") or ""); b.setVisible(self.rules.allowed(self.form[k][0].of, m) is not None); b.setText(f"Change which mounts {m} has…")
        if "adapts" in self.form: a = [x for m in L.as_list(e.get("mount")) for x in self.rules.also.get(low(m), [])]; self.form["adapts"][3].setText(f"{e.get('mount')} cameras already take {', '.join(a)}." if a else ""); self.form["adapts"][3].setVisible(bool(a)); show("adapts", low(e.get("mount")) != low(L.FIXED)) if low(e.get("mount")) == low(L.FIXED) and not e.get("adapts") else [x.setVisible(True) for x in self.form["adapts"][1:3]]
        while self.tv.count(): x = self.tv.takeAt(0).widget(); x and (x.hide(), x.deleteLater())
        for text, fix in self.wrong(e) if e else ():
            l = QLabel(text, objectName="warn"); l.setWordWrap(True); self.tv.addWidget(l)
            if fix: b = QPushButton(fix[0]); b.setAutoDefault(False); b.clicked.connect(lambda *_, f=fix: QTimer.singleShot(0, lambda: self.fix(f))); self.tv.addWidget(b)

    def put(self, c, v, whole=False):
        e = self.item()
        if self.loading or e is None: return
        if c.kind == "number" and isinstance(v, str) and v.isdigit(): v = int(v)
        was = e.get(c.key)
        if was == v or was in (None, "", []) and v in (None, "", []): return
        old = st.Store.label(e) if self.cur == "cameras" else str(e.get("name") or ""); e[c.key] = v; self.changed.add(self.cur); self.twice.pop(self.cur, None); self.cache.pop(id(e), None)
        if c.key in ("name", "make") and self.cur in ("cameras",) + L.TABLES + L.CHOICES: self.renamed.setdefault(id(e), (self.cur, e, old)) if old else None
        r = self.t.currentIndex().row(); self.m.dataChanged.emit(self.m.index(r, 0), self.m.index(r, self.m.columnCount() - 1)); self.head.setText(st.Store.label(e) or f"New {L.ONE.get(self.cur, 'item')}")
        if whole: self.settled(); self.show_item()
        else: self.follow(e); self.cur == "films" and self.form["tags"][2].setPlaceholderText(self.auto_tag(e))

    def settled(self):
        """After a change is complete: names used in other lists follow, and everything is checked again."""
        if self.loading or self.cur is None: return
        todo, self.renamed = list(self.renamed.values()), {}
        for n, e, old in todo:
            new = st.Store.label(e) if n == "cameras" else str(e.get("name") or "")
            if new and new != old: self.rename(n, old, new)
        if self.cur in L.COLS or self.cur in L.CHOICES: self.new_rules(); self.label_side(); self.count_odd(); (e := self.item()) is not None and self.follow(e); self.t.viewport().update()

    def rename(self, n, old, new):
        def swap(lst, k):
            for e in self.d[lst]:
                v = e.get(k)
                if isinstance(v, list) and any(low(x) == low(old) for x in v): e[k] = [new if low(x) == low(old) else x for x in v]; self.changed.add(lst)
                elif isinstance(v, str) and low(v) == low(old): e[k] = new; self.changed.add(lst)
        for lst, k in {"cameras": [("lenses", "fits_cameras")], "mounts": [("cameras", "mount"), ("cameras", "adapts"), ("lenses", "mount"), ("mounts", "also_takes"), ("camera_brands", "mounts"), ("lens_brands", "mounts")], "camera_brands": [("cameras", "make")], "lens_brands": [("lenses", "make")],
                       "film_formats": [("cameras", "film_format")], "film_processes": [("films", "process")], "scanner_types": [("scanners", "type")]}.get(n, ()): swap(lst, k)

    def put_brand(self, c, t):
        e = self.item(); t = " ".join(t.split())
        if self.loading or e is None or t == str(e.get("make") or ""): return
        known = next((b for b in (self.rules.names[c.of] if c.of else []) if low(b) == low(t)), t); self.put(c, known); ok = [m for m in (self.rules.allowed(c.of, known) or []) if m != L.FIXED] if c.of else []
        if len(ok) == 1 and not e.get("mount"): e["mount"] = ok[0]
        self.cache.pop(id(e), None); self.settled(); self.show_item()

    def show_brand(self, c):
        e = self.item(); m = low((e or {}).get("make")); self.go(c.of); r = next((r for r, x in enumerate(self.m.rows) if low(x["name"]) == m), None); r is not None and self.pick([r])

    def fix(self, f):
        """One of the buttons under a warning."""
        _, what, *a = f
        if what == "choice": self.d[a[0]].append({"name": a[1]}); self.changed.add(a[0])
        elif what == "mount": self.d["mounts"].append({"name": a[0], "also_takes": []}); self.changed.add("mounts")
        elif what == "brand": self.d[a[0]].append({"name": a[1], "mounts": a[2]}); self.changed.add(a[0])
        elif what == "allow":
            b = next(x for x in self.d[a[0]] if low(x["name"]) == low(a[1])); b["mounts"] = L.as_list(b.get("mounts")) + [a[2]]; self.changed.add(a[0])
        self.settled(); self.show_item()

    # ---- the included lists ----
    def included(self):
        """The lists that come with the program, in the same shape as self.d."""
        read = lambda n: json.loads((st.DEFAULTS / f"{n}.json").read_text(encoding="utf-8")); out = {n: read(n) for n in st.LISTS}; d = read("definitions"); out.update({k: d[k] for k in L.TABLES}, **{k: [{"name": x} for x in d[k]] for k in L.CHOICES})
        for k, v in read("values").items(): out["v:" + k] = [{"name": x, "favorite": False} for x in v["options"]]
        out.update({"v:" + k: read(n) for k, n in st.SPLIT.items() if (st.DEFAULTS / f"{n}.json").exists()}); return {k: v for k, v in out.items() if k not in self.enum}

    def tips(self): return L.compare(self.d, self.included(), st.RENAMED, st.Store.label, self.rename)

    def compare(self):
        from dialogs import say
        self.tidy(); tips = self.tips()
        if not tips: say(self, "Compare", "Your lists have everything that is in the included ones."); return
        w = CompareWindow(self, tips, self.names)
        if w.exec(): self.take_over(w.chosen())

    def take_over(self, tips):
        """New names first, so that the rest finds them."""
        for x in sorted(tips, key=lambda x: x.kind != "rename"): x.do(); self.changed.add(x.where)
        self.twice = {}; self.new_rules(); self.fill_filters(); self.label_side(); self.filter(keep=[]); self.count.setText(f"{len(tips)} change{'s' if len(tips) != 1 else ''} taken over. Press Save to keep them.")

    # ---- buttons ----
    def add(self):
        keys = FILTERS.get(self.cur, ()); e = {c.key: [] if c.kind in ("mounts", "cameras", "words") and c.key != "mount" else "" for c in self.cols()}
        for k, c in zip(keys, self.combos): e[k] = c.currentData() or e[k]
        if self.cur == "cameras": e["type"] = e["type"] or "film"
        if self.stars(): e["favorite"] = False
        self.insert(e)

    def duplicate(self):
        e = self.item()
        if e: self.insert({**copy.deepcopy(e), "name": f"{e['name']} copy", "favorite": False, **({"tags": []} if "tags" in e else {})})

    def insert(self, e):
        self.find.clear(); self.fav.setChecked(False); self.odd.setChecked(False); es = self.d[self.cur]; same = [i for i, x in enumerate(es) if low(x.get("make")) == low(e.get("make"))] if self.cur in GEAR and e.get("make") else []; es.insert(same[-1] + 1 if same else len(es), e); self.changed.add(self.cur); self.twice.pop(self.cur, None); self.new_rules(); self.filter(keep=[e])
        k = "make" if "make" in self.form and not e.get("make") else "name"; x = self.form[k][2]; x.setFocus(); (x.lineEdit() if isinstance(x, QComboBox) else x).selectAll(); self.label_side()

    def remove(self):
        gone = {id(e) for e in self.selected()}; r = min((i.row() for i in self.t.selectionModel().selectedRows(1)), default=0); self.d[self.cur][:] = [e for e in self.d[self.cur] if id(e) not in gone]; self.changed.add(self.cur); self.new_rules(); self.filter(keep=[]); self.label_side()
        if self.m.rows: self.pick([min(r, len(self.m.rows) - 1)])

    def near(self, r, d):
        """Whether the row can change places with the one above (-1) or below (1). Brands stay together."""
        rows = self.m.rows; return 0 <= r + d < len(rows) and (self.cur not in GEAR or low(rows[r].get("make")) == low(rows[r + d].get("make")))

    def move_by(self, d):
        rs = self.t.selectionModel().selectedRows(1)
        if len(rs) == 1 and self.can_move() and self.near(rs[0].row(), d): self.move_to(rs[0].row() + (d if d < 0 else 2))

    def move_to(self, r):
        """Moves the selected items in front of row r. Works while filtering too: they end up next to the items you see."""
        rows = self.m.rows; sel = self.selected(); ids = {id(e) for e in sel}
        if not sel or not self.can_move(): return
        brand = {low(e.get("make")) for e in sel} if self.cur in GEAR else None; ok = lambda e: not brand or {low(e.get("make"))} == brand
        after = next((e for e in rows[r:] if id(e) not in ids), None); before = next((e for e in reversed(rows[:r]) if id(e) not in ids), None); after = after if after and ok(after) else None; before = before if before and ok(before) else None
        if not after and not before: self.count.setText("Brands stay in alphabetical order. Move an item within its own brand."); return
        es = [e for e in self.d[self.cur] if id(e) not in ids]; at = next(i for i, e in enumerate(es) if e is (after or before)) + (0 if after else 1); es[at:at] = sel; self.d[self.cur][:] = es; self.changed.add(self.cur); self.filter(keep=sel)

    def tidy(self):
        """Leaves out items that never got a name."""
        self.settled()
        if self.cur and any(not str(e.get("name") or "").strip() for e in self.d[self.cur]): self.d[self.cur][:] = [e for e in self.d[self.cur] if str(e.get("name") or "").strip()]; self.new_rules(); self.label_side()

    def open_file(self):
        n = "definitions" if self.cur in DEFS else st.SPLIT.get(self.cur[2:], "values") if self.cur.startswith("v:") else self.cur; QDesktopServices.openUrl(QUrl.fromLocalFile(str(st.DATA / f"{n}.json")))

    def reject(self):
        from dialogs import ask
        self.renamed = {}
        if self.changed and not ask(self, "Close without saving?", "Your changes to the lists haven't been saved.", "Close without saving", "Keep editing"): return
        super().reject()

    def save(self):
        from dialogs import say
        fw = self.focusWidget(); fw and fw.clearFocus(); self.tidy(); s = self.store; todo = []
        for n in st.LISTS:
            if n in self.changed: setattr(s, n, self.d[n]); todo.append(n)
        if self.changed & set(DEFS): s.definitions = {**s.definitions, **{k: self.d[k] for k in L.TABLES}, **{k: [e["name"] for e in self.d[k]] for k in L.CHOICES}}; todo.append("definitions"); [s.values[k].update(options=list(s.definitions[d])) for k, d in st.SHARED.items()]
        if any(k.startswith("v:") for k in self.changed): s.values = {**{k: s.values[k] for k in st.SHARED}, **{k[2:]: {"options": [e["name"] for e in v], "favorites": [e["name"] for e in v if e.get("favorite")]} for k, v in self.d.items() if k.startswith("v:")}}; todo.append("values")
        bad = []
        for n in todo:
            try: s.save(n)
            except st.Problem as e: bad.append(str(e))
        if bad: say(self, "Lists", "\n\n".join(bad)); return
        self.changed = set(); self.accept()
