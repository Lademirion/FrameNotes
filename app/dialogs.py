# SPDX-License-Identifier: GPL-3.0-only
"""Preview, progress, presets, 'add a field' and settings windows."""
import copy
from PySide6.QtCore import QThread, Qt, QUrl, Signal
from PySide6.QtGui import QBrush, QDesktopServices, QFont, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton,
    QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)
import os, shutil
from templateui import TemplatesTab
import fields as fl, presetfiles as pf, store as st, theme
from pathlib import Path
from theme import col


def say(parent, title, text, icon=QMessageBox.Information, details=""):
    m = QMessageBox(icon, title, text, QMessageBox.Ok, parent); m.setTextFormat(Qt.PlainText)
    if details: m.setDetailedText(details)
    m.exec()


def ask(parent, title, text, yes, no="Cancel"):
    m = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, parent); m.setTextFormat(Qt.PlainText)
    y = m.addButton(yes, QMessageBox.AcceptRole); n = m.addButton(no, QMessageBox.RejectRole); m.setDefaultButton(y); m.setEscapeButton(n)
    m.exec(); return m.clickedButton() is y


def plural(n, word): return f"{n} {word}{'' if n == 1 else 's'}"


# ---- background work with a progress bar ------------------------------------------
class Work(QThread):
    step = Signal(int, int, str)

    def __init__(self, fn): super().__init__(); self.fn = fn; self.stop = False; self.result = None; self.error = None

    def run(self):
        try: self.result = self.fn(self)
        except st.Problem as e: self.error = str(e)
        except Exception as e: self.error = f"{type(e).__name__}: {e}"


class Progress(QDialog):
    def __init__(self, parent, title, fn, can_stop=True):
        super().__init__(parent); self.setWindowTitle(title); self.setMinimumWidth(440); self.setModal(True)
        v = QVBoxLayout(self); self.lab = QLabel(title); v.addWidget(self.lab); self.bar = QProgressBar(); self.bar.setRange(0, 0); self.bar.setTextVisible(False); v.addWidget(self.bar)
        self.b = QPushButton("Stop after this photo"); self.b.setVisible(can_stop); v.addWidget(self.b, 0, Qt.AlignRight); self.b.clicked.connect(self.halt)
        self.work = Work(fn); self.work.step.connect(self.show_step); self.work.finished.connect(self.accept)

    def show_step(self, i, n, name): self.bar.setRange(0, n); self.bar.setValue(i); self.lab.setText(f"{name}  ({min(i + 1, n)} of {n})")
    def halt(self): self.work.stop = True; self.b.setEnabled(False); self.b.setText("Stopping…")
    def reject(self): self.halt()          # closing the window never interrupts a write half-way

    def go(self):
        self.work.start()
        if not self.work.wait(150): self.exec()
        self.work.wait()
        if self.work.error: raise st.Problem(self.work.error)
        return self.work.result


# ---- preview ----------------------------------------------------------------------
class Preview(QDialog):
    def __init__(self, parent, plans, settings, replan, only_names=False):
        super().__init__(parent); self.setWindowTitle("Check the changes before writing"); self.resize(900, 620); self.replan = replan; self.only_names = only_names
        v = QVBoxLayout(self); v.setSpacing(8); v.setContentsMargins(18, 16, 18, 16); self.head = QLabel(objectName="title"); v.addWidget(self.head)
        n = settings["backup_folder_name"]
        self.b = QLabel(f"The originals are first copied to the folder “{n}” next to the photos." if settings["make_backups"]
                        else "Backups are turned off. The photos are changed without keeping a copy."); v.addWidget(self.b)
        if only_names: self.b.setText("Only the names change. Nothing is written into the photos.")
        elif not settings["make_backups"]: self.b.setObjectName("error")
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(["Photo / field", "Now", "After"]); self.tree.setWordWrap(True)
        self.tree.setSelectionMode(QAbstractItemView.NoSelection); v.addWidget(self.tree, 1); h = self.tree.header(); h.setStretchLastSection(True)
        self.tree.setColumnWidth(0, 270); self.tree.setColumnWidth(1, 270)
        if any(p.path.lower().endswith(".arw") for p in plans) and not only_names: self.b.setText(self.b.text() + " ARW files stay as they are: their data goes into an .xmp file next to them."); self.b.setWordWrap(True)
        h = QHBoxLayout(); v.addLayout(h); h.addStretch()
        c = QPushButton("Go back"); c.clicked.connect(self.reject); h.addWidget(c)
        self.w = QPushButton(objectName="main"); self.w.setDefault(True); self.w.clicked.connect(self.accept); h.addWidget(self.w); self.fill(plans)

    def fill(self, plans):
        self.plans = [p for p in plans if p.rows]; self.tree.clear(); n = len(self.plans)
        self.head.setText(f"{plural(sum(len(p.rows) for p in self.plans), 'change')} in {plural(n, 'photo')}")
        for p in self.plans:
            top = QTreeWidgetItem([os.path.basename(p.path), "", plural(len(p.rows), "change")]); f = QFont(self.font()); f.setBold(True); top.setFont(0, f)
            self.tree.addTopLevelItem(top)
            for r in p.rows:
                i = QTreeWidgetItem([r.label, r.old or "not set", (r.new or ("not changed" if r.note.startswith("skipped") else "removed")) + (f"\n({r.note})" if r.note else "")])
                for c in (0, 1, 2): i.setToolTip(c, i.text(c)); i.setTextAlignment(c, Qt.AlignTop | Qt.AlignLeft)
                if not r.old: i.setForeground(1, QBrush(col("muted")))
                if not r.new: i.setForeground(2, QBrush(col("danger")))
                top.addChild(i)
            top.setExpanded(n <= 40)
        todo = sum(bool(p.tags or p.new_path) for p in self.plans); self.w.setEnabled(todo > 0); self.w.setText(f"Rename {plural(n, 'photo')}" if self.only_names else f"Write to {plural(todo, 'photo')}")


# ---- presets ----------------------------------------------------------------------
class SavePreset(QDialog):
    def __init__(self, parent, store, items):
        """items: [(field, value, ticked)]"""
        super().__init__(parent); self.setWindowTitle("Save preset"); self.resize(460, 480); self.store = store
        v = QVBoxLayout(self); v.addWidget(QLabel("Name")); self.name = QComboBox(); self.name.setEditable(True); self.name.addItems(list(store.presets)); self.name.setCurrentText("")
        self.name.lineEdit().setPlaceholderText("For example: F3 + Portra 400 + V600"); v.addWidget(self.name)
        v.addWidget(QLabel("Values to include")); self.list = QListWidget(); v.addWidget(self.list, 1)
        for f, val, on in items:
            i = QListWidgetItem(f"{f.label}:  {val.splitlines()[0] if val else ''}"); i.setData(Qt.UserRole, (f.id, val)); i.setFlags(i.flags() | Qt.ItemIsUserCheckable)
            i.setCheckState(Qt.Checked if on else Qt.Unchecked); self.list.addItem(i)
        b = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel); v.addWidget(b); b.accepted.connect(self.save); b.rejected.connect(self.reject)

    def save(self):
        n = pf.clean_name(self.name.currentText()); vals = {}
        for k in range(self.list.count()):
            i = self.list.item(k)
            if i.checkState() == Qt.Checked: a, b = i.data(Qt.UserRole); vals[a] = b
        if not n or not vals: say(self, "Save preset", "Give the preset a name and tick at least one value."); return
        if n in self.store.presets and not ask(self, "Save preset", f"Replace the preset “{n}”?", "Replace"): return
        self.presets = {**self.store.presets, n: vals}; self.result_name = n; self.accept()


# ---- add a field ------------------------------------------------------------------
class AddField(QDialog):
    def __init__(self, parent, store, tags_fn):
        super().__init__(parent); self.setWindowTitle("Add a field"); self.resize(520, 500); self.store, self.tags_fn, self.tags = store, tags_fn, []
        v = QVBoxLayout(self); self.own = QRadioButton("Make my own field"); self.own.setChecked(True); v.addWidget(self.own)
        self.name = QLineEdit(placeholderText="Name, for example Push / pull"); v.addWidget(self.name); self.where = QLabel(objectName="muted"); self.where.setWordWrap(True); v.addWidget(self.where)
        self.std = QRadioButton("Use an existing metadata tag"); v.addWidget(self.std)
        self.find = QLineEdit(placeholderText="Search, for example Humidity or Headline"); v.addWidget(self.find); self.list = QListWidget(); v.addWidget(self.list, 1)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); b.button(QDialogButtonBox.Ok).setText("Add field"); v.addWidget(b); b.accepted.connect(self.add); b.rejected.connect(self.reject)
        self.name.textChanged.connect(self.hint); self.std.toggled.connect(self.switch); self.find.textChanged.connect(self.fill); self.hint(); self.switch(False)

    def hint(self, *_):
        t = fl.tag_name(self.name.text()); self.where.setText(f"Stored as XMP-FrameNotes:{t or '…'}. Other programs may not show fields you invent yourself.")

    def switch(self, on):
        self.find.setEnabled(on); self.list.setEnabled(on); self.name.setEnabled(not on)
        if on and not self.tags: self.tags = self.tags_fn(); self.fill()

    def fill(self, *_):
        q = self.find.text().lower(); self.list.clear(); self.list.addItems([t for t in self.tags if q in t.lower()][:400])

    def add(self):
        if self.own.isChecked():
            label = " ".join(self.name.text().split()); t = fl.tag_name(label)
            if not t: say(self, "Add a field", "The name needs at least one ordinary letter (a-z)."); return
            tag = "XMP-FrameNotes:" + t
        else:
            if not self.list.currentItem(): say(self, "Add a field", "Choose a tag from the list."); return
            tag = self.list.currentItem().text(); label = tag.split(":")[1]
        used = {t.lower(): f.label for f in fl.BUILTIN for t in f.tags + f.also}; used.update({str(e["tag"]).lower(): e.get("label", "") for e in self.store.fields if e.get("tag")})
        if tag.lower() in used: say(self, "Add a field", f"That is already covered by the field “{used[tag.lower()]}”."); return
        self.entry = {"id": "my:" + tag, "label": label, "tag": tag, "show": True}; self.accept()


# ---- about ------------------------------------------------------------------------
class About(QDialog):
    def __init__(self, parent, exif):
        super().__init__(parent); self.setWindowTitle("About FrameNotes"); self.setMinimumWidth(500); v = QVBoxLayout(self); v.setContentsMargins(28, 24, 28, 20); v.setSpacing(6); h = QHBoxLayout(); h.setSpacing(18); v.addLayout(h)
        s = self.devicePixelRatioF(); p = QPixmap(str(Path(__file__).with_name("icon.png"))).scaledToWidth(round(72 * s), Qt.SmoothTransformation); p.setDevicePixelRatio(s); l = QLabel(); l.setPixmap(p); h.addWidget(l, 0, Qt.AlignTop)
        t = QVBoxLayout(); t.setSpacing(3); h.addLayout(t, 1); t.addWidget(QLabel(f"{st.OWNER} {st.APP}", objectName="title")); t.addWidget(QLabel(st.TAGLINE)); t.addWidget(QLabel(f"Version {st.VERSION}", objectName="muted")); v.addSpacing(12)
        v.addWidget(QLabel("Developed by", objectName="head")); g = QFormLayout(); g.setHorizontalSpacing(22); g.setVerticalSpacing(8); v.addLayout(g)
        for a, b in st.CREDITS: g.addRow(QLabel(a), QLabel(b, objectName="muted"))
        v.addSpacing(10); v.addWidget(QLabel("Built with", objectName="head")); l = QLabel(f"ExifTool {exif} by Phil Harvey reads and writes the metadata. Qt for Python draws the window, libvips opens the images, and Python runs it all. The map comes from OpenStreetMap.", objectName="muted"); l.setWordWrap(True); v.addWidget(l); v.addSpacing(10)
        v.addWidget(QLabel("Licence", objectName="head")); l = QLabel("Copyright © 2026 Lademirion. FrameNotes is free software: you may use, share and change it under the GNU General Public License, version 3. It comes without any warranty." + (f' <a style="color:{theme.now["accent"]}" href="{st.SOURCE}">Source code</a>' if st.SOURCE else ""), objectName="muted"); l.setOpenExternalLinks(True); l.setWordWrap(True); v.addWidget(l); v.addSpacing(12)
        h = QHBoxLayout(); v.addLayout(h); b = QPushButton("Open the licences"); b.setAutoDefault(False); b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(next((p for p in (st.ROOT / "program" / "licenses", st.ROOT / "licenses") if p.exists()), st.ROOT))))); h.addWidget(b); h.addStretch()
        b = QPushButton("Close", objectName="main"); b.setDefault(True); b.clicked.connect(self.accept); h.addWidget(b)


# ---- settings ---------------------------------------------------------------------
TITLES = {"cameras": "Cameras", "lenses": "Lenses", "films": "Film stocks", "scanners": "Scanners"}

class Settings(QDialog):
    def __init__(self, parent, store, tab=0):
        super().__init__(parent); self.setWindowTitle("Settings"); self.resize(1020, min(820, self.screen().availableGeometry().height() - 60)); self.store = store; s = store.settings; self.cleared = set()
        v = QVBoxLayout(self); v.setContentsMargins(18, 12, 18, 16); self.tabs = QTabWidget(); self.tabs.setDocumentMode(True); self.tabs.tabBar().setDrawBase(False); v.addWidget(self.tabs)
        # General
        w = QWidget(); g = QVBoxLayout(w); g.setSpacing(12); self.tabs.addTab(w, "General")
        def check(key, text):
            c = QCheckBox(text); c.setChecked(s[key]); g.addWidget(c); return c
        self.checks = {"make_backups": check("make_backups", "Keep a backup of the original before changing a photo")}
        h = QHBoxLayout(); h.addSpacing(26); h.addWidget(QLabel("Name of the backup folder")); self.bname = QLineEdit(s["backup_folder_name"]); self.bname.setFixedWidth(200); h.addWidget(self.bname); h.addStretch(); g.addLayout(h)
        self.checks["make_backups"].toggled.connect(self.bname.setEnabled); self.bname.setEnabled(s["make_backups"])
        for k, t in (("preview_before_writing", "Show the changes and ask before writing"), ("film_fields_for_digital", "Keep the film and scanner fields on for photos from digital cameras"),
                     ("camera_becomes_scanner", "When you choose a film camera or film stock, move the digital camera and lens to Scanner and clear the scan's ISO, aperture and shutter speed"), ("focal_from_lens", "Let the focal length follow the lens"), ("iso_from_film", "Let the ISO follow the film stock"), ("only_favourites", "Show only favourites in the drop-downs. Searching still finds everything"), ("include_subfolders", "Include photos in subfolders"), ("map_may_use_internet", "Allow the map window to use the internet"), ("fill_in_location", "Fill in place, city, region and country when a GPS position is chosen")): self.checks[k] = check(k, t)
        g.addSpacing(10); g.addWidget(QLabel("Clear remembered things", objectName="head")); h = QHBoxLayout(); g.addLayout(h)
        for k, t in (("recent", "Recent folders"), ("zoom", "Zoom level"), ("cache", "Thumbnails and map cache")):
            b = QPushButton(t); h.addWidget(b); b.clicked.connect(lambda _=0, k=k, b=b, t=t: (self.cleared.add(k), b.setEnabled(False), b.setText(t + ": will be cleared")))
        h.addStretch(); g.addSpacing(10); h = QHBoxLayout(); g.addLayout(h); b = QPushButton("Open the settings folder"); h.addWidget(b); b2 = QPushButton("Open the presets folder"); b2.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(st.PRESETS)))); h.addWidget(b2); h.addStretch()
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(st.DATA)))); l = QLabel("All settings, lists and presets are text files there, which you can also edit by hand.", objectName="muted"); g.addWidget(l); g.addStretch()
        # Appearance
        w = QWidget(); g = QVBoxLayout(w); g.setSpacing(10); self.tabs.addTab(w, "Appearance"); h = QHBoxLayout(); g.addLayout(h); h.addWidget(QLabel("Theme")); self.look = QComboBox(); self.look.setMinimumWidth(300); h.addWidget(self.look); h.addStretch()
        self.look.activated.connect(self.try_look); self.t_about = QLabel(objectName="muted"); self.t_about.setWordWrap(True); g.addWidget(self.t_about); self.t_notes = QLabel(); self.t_notes.setWordWrap(True); self.t_notes.setTextInteractionFlags(Qt.TextSelectableByMouse); g.addWidget(self.t_notes); g.addSpacing(6)
        h = QHBoxLayout(); g.addLayout(h)
        for t, fn in (("Open the themes folder", self.open_themes), ("Look for new themes", self.fill_looks)): b = QPushButton(t); b.clicked.connect(lambda *_, fn=fn: fn()); h.addWidget(b)
        h.addStretch(); l = QLabel("A theme is a folder or a ZIP file. Put it in the themes folder and it appears in the list above. When you save a change to the theme in use, the window updates straight away.", objectName="muted"); l.setWordWrap(True); g.addWidget(l); g.addStretch(); self.fill_looks(s["appearance"])
        # Display
        w = QWidget(); g = QVBoxLayout(w); g.setSpacing(12); self.tabs.addTab(w, "Display"); self.checks["hover_preview"] = c = QCheckBox("Show a larger preview when the mouse rests on a photo"); c.setChecked(s["hover_preview"]); g.addWidget(c)
        h = QHBoxLayout(); h.addSpacing(26); h.addWidget(QLabel("Size")); self.hsize = QComboBox(); self.hsize.setMinimumWidth(130); [self.hsize.addItem(t, k) for k, t in (("small", "Small"), ("medium", "Medium"), ("large", "Large"))]; self.hsize.setCurrentIndex(max(0, self.hsize.findData(s["hover_size"]))); h.addWidget(self.hsize); h.addStretch(); g.addLayout(h)
        for k, t in (("info_on_hover", "Show photo data on the larger preview"), ("info_in_viewer", "Show photo data in the full-size view")): self.checks[k] = c = QCheckBox(t); c.setChecked(s[k]); g.addWidget(c)
        g.addWidget(QLabel("Data to show", objectName="head")); g.addWidget(QLabel("Fields that a photo doesn't have are left out.", objectName="muted")); self.il = QListWidget(); g.addWidget(self.il, 1)
        for e in store.fields:
            i = QListWidgetItem(str(e.get("label") or e["id"])); i.setData(Qt.UserRole, e["id"]); i.setFlags(i.flags() | Qt.ItemIsUserCheckable); i.setCheckState(Qt.Checked if e["id"] in s["info_fields"] else Qt.Unchecked); self.il.addItem(i)
        # Lists
        # Fields
        w = QWidget(); g = QVBoxLayout(w); self.tabs.addTab(w, "Fields"); g.addWidget(QLabel("Tick the fields you want to see. Drag to change the order within a group. Double-click to rename.", objectName="muted"))
        self.fl = QListWidget(); self.fl.setDragDropMode(QAbstractItemView.InternalMove); g.addWidget(self.fl, 1)
        for e in store.fields:
            i = QListWidgetItem(str(e.get("label") or e["id"])); i.setData(Qt.UserRole, dict(e)); i.setFlags(i.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            i.setCheckState(Qt.Checked if e.get("show", True) else Qt.Unchecked); f = fl.BY_ID.get(e["id"]); i.setToolTip(f"{f.group if f else 'My own field'}: {', '.join(f.tags) if f else e.get('tag', '')}"); self.fl.addItem(i)
        h = QHBoxLayout(); g.addLayout(h); b = QPushButton("Remove my own field"); h.addWidget(b); h.addWidget(QLabel("Fields you added can be removed here. This doesn't touch any photos.", objectName="muted")); h.addStretch(); b.clicked.connect(self.del_field)
        # Presets
        self.presets, self.presets_before = copy.deepcopy(store.presets), copy.deepcopy(store.presets); w = QWidget(); g = QVBoxLayout(w); self.tabs.addTab(w, "Presets"); g.addWidget(QLabel("Field presets fill in several fields at once. To make one, press New here, or fill in fields in the main window and press Save preset there.", objectName="muted"))
        ph = QHBoxLayout(); ph.setSpacing(12); g.addLayout(ph, 1); self.pl = QListWidget(); self.pl.setFixedWidth(280); ph.addWidget(self.pl); pv = QVBoxLayout(); ph.addLayout(pv, 1); pv.addWidget(QLabel("What it fills in, one field per line", objectName="head")); self.pd = QPlainTextEdit(placeholderText="Camera = Minolta XD-5\nFilm stock = CineStill 400D"); self.pd.setAccessibleName("Preset values"); pv.addWidget(self.pd, 1); self.pbad = QLabel(objectName="error"); self.pbad.setWordWrap(True); pv.addWidget(self.pbad); self.pd.textChanged.connect(self.pedit); self.ptext = {}
        h = QHBoxLayout(); g.addLayout(h)
        for t, fn in (("New…", self.pnew), ("Rename…", self.ren), ("Delete", self.dele), ("Open the text file", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(st.PRESETS / pf.FILES["presets"]))))): b = QPushButton(t); b.setAutoDefault(False); b.clicked.connect(lambda *_, fn=fn: fn()); h.addWidget(b)
        h.addStretch(); h.addWidget(QLabel("Fill in automatically when a folder is opened:")); self.dp = QComboBox(); self.dp.setMinimumWidth(180); h.addWidget(self.dp); self.default = s["default_preset"]
        self.dp.activated.connect(lambda: setattr(self, "default", self.dp.currentData())); self.pl.currentItemChanged.connect(self.pshow); self.pfill()
        self.texts = TemplatesTab(store, st.PRESETS, parent.example()); self.tabs.addTab(self.texts, "Names and descriptions")
        b = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel); v.addWidget(b); b.accepted.connect(self.save); b.rejected.connect(self.reject); self.tabs.setCurrentIndex(tab)

    def fill_looks(self, choice=None):
        choice = choice or self.look.currentData(); self.look.clear()
        for a, t in (("system", "Light or dark, same as the system"), ("light", "Light"), ("dark", "Dark"), ("colours", "My system's own colours")): self.look.addItem(t, a)
        ts = theme.installed()
        if ts: self.look.insertSeparator(4)
        for t in ts: t.load(); self.look.addItem(t.name, t.id)
        self.look.setCurrentIndex(max(0, self.look.findData(choice))); self.describe()

    def describe(self):
        k = self.look.currentData(); t = theme.find(k); t and t.load()
        self.t_about.setText((t.about + (f"\nMade by {t.author}" if t.author else "")).strip() if t else {"system": "Switches by itself when the system does.", "colours": "Uses the accent colour of Windows, or the whole colour scheme of KDE."}.get(k, "")); self.t_about.setVisible(bool(self.t_about.text()))
        self.t_notes.setText("Worth checking in this theme:\n" + "\n".join("•  " + n for n in t.notes[:12]) if t and t.notes else ""); self.t_notes.setVisible(bool(self.t_notes.text()))

    def try_look(self, *_): self.describe(); self.parent().restyle_all(self.look.currentData())

    def open_themes(self):
        try: theme.THEMES.mkdir(exist_ok=True)
        except OSError: pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(theme.THEMES)))

    def reject(self): self.parent().restyle_all(); super().reject()

    def del_field(self):
        i = self.fl.currentItem()
        if i and i.data(Qt.UserRole).get("tag"): self.fl.takeItem(self.fl.row(i))
        elif i: say(self, "Fields", "Built-in fields can't be removed, but you can untick them to hide them.")

    def pfill(self):
        self.pl.clear(); self.pl.addItems(list(self.presets)); self.dp.clear(); self.dp.addItem("None", "")
        for p in self.presets: self.dp.addItem(p, p)
        self.dp.setCurrentIndex(max(0, self.dp.findData(self.default))); self.default = self.dp.currentData(); self.pshow()

    def pshow(self, *_):
        i = self.pl.currentItem(); n = i.text() if i else None; self.pd.blockSignals(True); self.pd.setPlainText(self.ptext.get(n, pf.fields_to_text(self.presets[n], self.store.field_label)) if n in self.presets else ""); self.pd.blockSignals(False); self.pd.setEnabled(n in self.presets); self.pbad.setText(self.pmistake(n)); self.pbad.setVisible(bool(self.pbad.text()))

    def pmistake(self, n):
        if n not in self.ptext or n not in self.presets: return ""
        vals, bad = pf.text_to_fields(self.ptext[n], self.store.field_id)
        for k, v in vals.items():
            if k in fl.BY_ID and v:
                try: fl.normalise(fl.BY_ID[k], v)
                except ValueError as e: bad.append(f"{self.store.field_label(k)}: {e}")
        return bad[0][0].upper() + bad[0][1:] if bad else ""

    def pedit(self):
        n = self.pl.currentItem().text(); self.ptext[n] = self.pd.toPlainText(); self.presets[n] = pf.text_to_fields(self.ptext[n], self.store.field_id)[0]; self.pbad.setText(self.pmistake(n)); self.pbad.setVisible(bool(self.pbad.text()))

    def pnew(self):
        n, ok = QInputDialog.getText(self, "New preset", "Name, for example XD-5 with CineStill"); n = pf.clean_name(n)
        if not ok or not n: return
        if n in self.presets: say(self, "New preset", "There is already a preset with that name."); return
        self.presets[n] = {}; self.pfill(); self.pl.setCurrentRow(self.pl.count() - 1); self.pd.setFocus()

    def ren(self):
        i = self.pl.currentItem()
        if not i: return
        a = i.text(); b, ok = QInputDialog.getText(self, "Rename preset", "New name", text=a); b = pf.clean_name(b)
        if ok and b and b != a:
            if b in self.presets: say(self, "Rename preset", "There is already a preset with that name."); return
            self.presets = {b if k == a else k: v for k, v in self.presets.items()}; self.ptext = {b if k == a else k: v for k, v in self.ptext.items()}; self.default = b if self.default == a else self.default; self.pfill()

    def dele(self):
        i = self.pl.currentItem()
        if i: self.presets.pop(i.text()); self.ptext.pop(i.text(), None); self.pfill()

    def save(self):
        t = self.texts.problem()
        if t: self.tabs.setCurrentWidget(self.texts); say(self, "Settings", t); return
        for n in self.ptext:
            t = self.pmistake(n)
            if t: self.tabs.setCurrentIndex(4); self.pl.setCurrentItem(self.pl.findItems(n, Qt.MatchExactly)[0]); say(self, "Settings", f"Preset “{n}”: {t}"); return
        n = self.bname.text().strip()
        if not n or any(c in n for c in '\\/:*?"<>|') or n in (".", "..") or n.endswith("."): say(self, "Settings", "The backup folder name can't be empty or contain any of \\ / : * ? \" < > |"); self.tabs.setCurrentIndex(0); return
        s = self.store.settings; s["backup_folder_name"] = n; s["hover_size"] = self.hsize.currentData(); s["info_fields"] = [self.il.item(r).data(Qt.UserRole) for r in range(self.il.count()) if self.il.item(r).checkState() == Qt.Checked]; s["appearance"] = self.look.currentData(); s["default_preset"] = self.default or ""
        for k, c in self.checks.items(): s[k] = c.isChecked()
        self.texts.store(s); out = []
        for r in range(self.fl.count()):
            i = self.fl.item(r); e = i.data(Qt.UserRole); e["label"] = i.text().strip() or e["label"]; e["show"] = i.checkState() == Qt.Checked; out.append(e)
        self.store.fields = out
        if "recent" in self.cleared: s["recent_folders"] = []
        if "zoom" in self.cleared: s["zoom_percent"] = 100
        try:
            for k, new, old in (("presets", self.presets, self.presets_before), ("descriptions", self.texts.desc.all, self.texts.desc.old), ("filenames", self.texts.name.all, self.texts.name.old)):
                if new != old: self.store.save_presets(k, new, old)
            for k in ("fields", "settings"): self.store.save(k)
        except st.Problem as e: say(self, "Settings", str(e), QMessageBox.Warning)
        if "cache" in self.cleared:
            for d in ("thumbnails", "map"): shutil.rmtree(st.CACHE / d, ignore_errors=True)
        self.accept()
