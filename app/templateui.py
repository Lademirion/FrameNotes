# SPDX-License-Identifier: GPL-3.0-only
"""Settings > Names and descriptions: write a preset, or put it together from boxes."""
from PySide6.QtCore import QEvent, QMimeData, QPoint, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDrag
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)
import engine as en, presetfiles as pf, templates as tp

SAMPLE = {"camera": "Minolta XD-5", "lens": "Minolta MD 50mm f/1.7", "film": "CineStill 400D", "scanner": "Sony DSLR-A500", "scan_lens": "Sony DT 30mm f/2.8 Macro SAM", "iso": "400", "aperture": "f/5.6", "shutter": "1/250",
          "focal": "50", "roll": "12", "frame": "7", "film_format": "35mm", "process": "C-41", "date": "2026-01-24 14:30", "photographer": "Your name", "title": "Title", "place": "Place", "city": "City", "region": "Region", "country": "Country", "lab": "Lab", "developer": "Developer"}


class Chip(QPushButton):
    """A box that can be clicked or dragged into a text."""
    put = Signal(str)

    def __init__(self, token, tip): super().__init__(token); self.token = f"#{token}#"; self.setToolTip(tip); self.setAccessibleName(f"Insert {tip}"); self.setFocusPolicy(Qt.TabFocus); self.setAutoDefault(False); self.at = None; self.clicked.connect(lambda: self.put.emit(self.token))
    def mousePressEvent(self, e): self.at = e.position().toPoint(); super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.at is not None and e.buttons() & Qt.LeftButton and (e.position().toPoint() - self.at).manhattanLength() > QApplication.startDragDistance():
            self.at = None; self.setDown(False); d = QDrag(self); m = QMimeData(); m.setText(self.token); d.setMimeData(m); d.setPixmap(self.grab()); d.setHotSpot(QPoint(12, 12)); d.exec(Qt.CopyAction)


class Editor(QWidget):
    """The presets of one kind: choose which one to use, change its text, see an example."""
    changed = Signal(); focused = Signal(object)

    def __init__(self, presets, current, for_name, example, file):
        super().__init__(); self.old, self.all, self.for_name, self.example, self.file = dict(presets), dict(presets), for_name, example, file; self.now = current if current in self.all else next(iter(self.all), ""); self.start = self.all.get(self.now, "")
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6); h = QHBoxLayout(); h.setSpacing(6); v.addLayout(h)
        self.pick = QComboBox(); self.pick.setMinimumWidth(210); self.pick.setAccessibleName("Preset"); h.addWidget(self.pick, 1); self.b_new, self.b_ren, self.b_del, self.b_file = (QPushButton(t) for t in ("Save as new…", "Rename…", "Delete", "Open the text file"))
        for b, fn in ((self.b_new, self.save_as), (self.b_ren, self.rename), (self.b_del, self.delete), (self.b_file, lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.file))))): b.setAutoDefault(False); b.clicked.connect(lambda *_, fn=fn: fn()); h.addWidget(b)
        self.b_file.setToolTip(str(file)); self.edit = QLineEdit() if for_name else QPlainTextEdit(); self.edit.setAccessibleName("File name preset" if for_name else "Description preset"); v.addWidget(self.edit)
        if not for_name: self.edit.setFixedHeight(118); self.edit.setStyleSheet("min-height: 104px;")
        self.show = QLabel(objectName="muted"); self.show.setWordWrap(True); self.show.setTextFormat(Qt.PlainText); v.addWidget(self.show); self.bad = QLabel(objectName="error"); self.bad.setWordWrap(True); v.addWidget(self.bad)
        self.edit.installEventFilter(self); self.set_text(self.start); self.edit.textChanged.connect(self.refresh); self.pick.activated.connect(lambda i: self.choose(self.pick.itemData(i))); self.refresh()

    def eventFilter(self, o, e):
        if e.type() in (QEvent.FocusIn, QEvent.Drop, QEvent.DragEnter): self.focused.emit(self)
        return super().eventFilter(o, e)

    def text(self): return self.edit.text().strip() if self.for_name else self.edit.toPlainText().strip("\n")
    def set_text(self, t): self.edit.setText(t) if self.for_name else self.edit.setPlainText(t)

    def insert(self, t):
        if self.for_name: self.edit.insert(t)
        else: self.edit.insertPlainText(t)
        self.edit.setFocus()

    def refresh(self):
        """Typing changes the chosen preset. Nothing is saved until Settings is saved."""
        t = self.text()
        if not self.now: self.now = "My own text"
        self.all[self.now] = t; self.pick.blockSignals(True); self.pick.clear()
        for n, x in self.all.items(): self.pick.addItem(n + (" (changed)" if self.old.get(n) != x else ""), n)
        self.pick.setCurrentIndex(self.pick.findData(self.now)); self.pick.blockSignals(False); self.b_del.setEnabled(len(self.all) > 1)
        bad = tp.problems(t, self.for_name); self.bad.setText("\n".join(bad)); self.bad.setVisible(bool(bad)); get, old = self.example
        if self.for_name: s = tp.stem(t, get, old).replace("\0", "1".zfill(tp_width(t))); self.show.setText(f"Example: {s or '(nothing to build a name from)'}.jpg")
        else: self.show.setText("Example:\n" + (tp.describe(t, get) or "(nothing, this photo has none of these)"))
        self.changed.emit()

    def choose(self, n): self.now = n; self.start = self.all[n]; self.set_text(self.start); self.refresh()

    def ask_name(self, title, text=""):
        n, ok = QInputDialog.getText(self, title, "Name", text=text); n = pf.clean_name(n)
        if ok and n and n != text:
            if n in self.all: QMessageBox.information(self, title, "There is already a preset with that name.")
            else: return n

    def save_as(self):
        n = self.ask_name("Save as a new preset")
        if n: t = self.text(); self.all[self.now] = self.start; self.all[n] = t; self.choose(n)

    def rename(self):
        n = self.ask_name("Rename preset", self.now)
        if n: self.all = {n if k == self.now else k: t for k, t in self.all.items()}; self.now = n; self.refresh()

    def delete(self): self.all.pop(self.now); self.choose(next(iter(self.all)))

    def problem(self):
        """The first mistake in a preset that was changed here or is in use."""
        for n, t in self.all.items():
            bad = tp.problems(t, self.for_name) if n == self.now or t != self.old.get(n) else []
            if bad: self.choose(n); return bad[0]
        return ""


class TagLine(QLineEdit):
    """The tags to add, with an example below."""
    focused = Signal(object)

    def __init__(self, text, example, store):
        super().__init__(text); self.example, self.store = example, store; self.show = QLabel(objectName="muted"); self.show.setWordWrap(True); self.setAccessibleName("Tags"); self.textChanged.connect(self.refresh); self.refresh()

    def focusInEvent(self, e): super().focusInEvent(e); self.focused.emit(self)
    def dragEnterEvent(self, e): super().dragEnterEvent(e); self.focused.emit(self)
    def insert(self, t): super().insert((", " if self.text().strip() and self.cursorPosition() == len(self.text()) and not self.text().rstrip().endswith(",") else "") + t)
    def problem(self): return next(iter(tp.problems(self.text(), False)), "")

    def refresh(self):
        get = self.example[0]; out = [x for p in self.text().split(",") for x in en.tags_for(p.strip(), get, self.store)]; self.show.setText(self.problem() or "Example: " + (", ".join(out) or "(nothing, this photo has none of these)"))


def tp_width(t):
    m = tp.re.search(r"#ORD(\d)#", t, tp.re.I); return int(m[1]) if m else 2


class TemplatesTab(QWidget):
    def __init__(self, store, folder, example):
        super().__init__(); s = store.settings; h = QHBoxLayout(self); h.setSpacing(18); page = QWidget(objectName="rows"); left = QVBoxLayout(page); left.setContentsMargins(0, 0, 10, 0); left.setSpacing(7); lsc = QScrollArea(); lsc.setWidgetResizable(True); lsc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); lsc.setWidget(page); h.addWidget(lsc, 1)
        def check(k, text, to=left): c = QCheckBox(text); c.setChecked(s[k]); to.addWidget(c); self.checks[k] = c; return c
        self.checks = {}; left.addWidget(QLabel("Description", objectName="head")); check("auto_description", "Add the gear to the description when film stock, camera, lens or scanner is written")
        self.desc = Editor(store.descriptions, s["description_preset"], False, example, folder / pf.FILES["descriptions"]); left.addWidget(self.desc); check("auto_description_digital", "Also for photos without film stock")
        left.addSpacing(10); left.addWidget(QLabel("Tags", objectName="head")); check("tags_from_data", "Add these as keywords, which become tags on Flickr. Separate them with commas")
        self.tags = TagLine(s["tags_template"], example, store); left.addWidget(self.tags); left.addWidget(self.tags.show)
        left.addSpacing(10); left.addWidget(QLabel("File names", objectName="head")); check("rename_files", "Rename photos when changes are written")
        self.name = Editor(store.filenames, s["file_name_preset"], True, example, folder / pf.FILES["filenames"]); left.addWidget(self.name); check("title_from_name", "Also use the file name as title when a photo has no title (otherwise Windows shows the description there)"); check("order_restarts", "Start the order again at 1 when the rest of the name changes, such as for a new day"); left.addStretch()
        right = QVBoxLayout(); h.addLayout(right); right.addWidget(QLabel("Data boxes", objectName="head")); l = QLabel("Click a box, or drag it into a text. Write anything you like around them.", objectName="muted"); l.setWordWrap(True); l.setFixedWidth(250); right.addWidget(l)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFixedWidth(268); sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); right.addWidget(sc, 1); w = QWidget(objectName="rows"); g = QGridLayout(w); g.setContentsMargins(0, 0, 8, 0); g.setSpacing(6); sc.setWidget(w); self.target = self.desc; self.chips = {}
        for i, (t, tip) in enumerate([*tp.NAMES.items(), *tp.DATES.items(), *((k, x[1]) for k, x in tp.TOKENS.items())]):
            c = self.chips[t] = Chip(t, tip); c.put.connect(lambda x: self.target.insert(x)); g.addWidget(c, i // 2, i % 2)
        g.setRowStretch(99, 1)
        for e in (self.desc, self.tags, self.name): e.focused.connect(self.aim)
        self.aim(self.desc)

    def aim(self, e):
        self.target = e
        for t in tp.NAMES: self.chips[t].setEnabled(e is self.name)

    def problem(self): return self.desc.problem() or self.tags.problem() or self.name.problem()

    def store(self, s):
        for k, c in self.checks.items(): s[k] = c.isChecked()
        s["tags_template"] = self.tags.text().strip(); s.update(description_preset=self.desc.now, file_name_preset=self.name.now)
