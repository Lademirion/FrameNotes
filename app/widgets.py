# SPDX-License-Identifier: GPL-3.0-only
"""The building blocks: toggle, pop-up list and one row per field."""
from PySide6.QtCore import Property, QDate, QEasingCurve, QEvent, QPropertyAnimation, QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QCalendarWidget, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget)
import fields as fl

import theme
from theme import col


def restyle(w, **props):
    changed = False
    for k, v in props.items():
        if w.property(k) != v: w.setProperty(k, v); changed = True
    if changed: w.style().unpolish(w); w.style().polish(w)


class Toggle(QAbstractButton):
    """On = this field is in the photo. Off = it isn't."""
    def __init__(self, name=""):
        super().__init__(); self.setCheckable(True); self.setCursor(Qt.PointingHandCursor); self._x = 0.0
        self.setAccessibleName(name); self.setFixedSize(36, 32); self.setFocusPolicy(Qt.TabFocus)
        self.anim = QPropertyAnimation(self, b"pos_", self); self.anim.setDuration(130); self.anim.setEasingCurve(QEasingCurve.OutCubic); self.toggled.connect(self._go)

    def _go(self, on):
        self.anim.stop()
        if self.isVisible(): self.anim.setStartValue(self._x); self.anim.setEndValue(1.0 if on else 0.0); self.anim.start()
        else: self._set(1.0 if on else 0.0)

    def _get(self): return self._x
    def _set(self, v): self._x = v; self.update()
    pos_ = Property(float, _get, _set)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setOpacity(1 if self.isEnabled() else .4); r = QRect(2, 7, 32, 18)
        own = theme.look["toggles"].get("on" if self.isChecked() else "off")
        if own:
            theme.draw_file(p, own, QRectF(r.adjusted(-1, -2, 1, 2)))
            if self.hasFocus(): p.setPen(QPen(col("accent"), 1)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(r.adjusted(-2, -3, 2, 3), 4, 4)
            return
        a, b, x = col("track"), col("accent"), self._x
        mix = QColor(*(round(m + (n - m) * x) for m, n in zip(a.getRgb()[:3], b.getRgb()[:3])))
        if self.hasFocus(): p.setPen(QPen(col("accent"), 1.5)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(r.adjusted(-1, -2, 1, 2), 11, 11)
        p.setPen(Qt.NoPen); p.setBrush(mix); p.drawRoundedRect(r, 9, 9); p.setBrush(col("knob")); p.drawEllipse(r.left() + 2 + round(14 * x), r.top() + 2, 14, 14)


class Part(str):
    """The title of a whole part of a drop-down, such as Favourites. Plain titles are brands."""


class PickDelegate(QStyledItemDelegate):
    def paint(self, p, o, i):
        head = i.data(Qt.UserRole + 1) == "head"
        p.save()
        if i.data(Qt.UserRole + 1) == "part":
            f = QFont(o.font); f.setBold(True); f.setPointSizeF(f.pointSizeF() * 1.1); p.setFont(f); p.setPen(col("ink")); r = o.rect.adjusted(8, 6 if i.row() else 0, -8, 0); p.drawText(r, Qt.AlignVCenter, i.data())
            if i.row(): p.setPen(col("line")); p.drawLine(o.rect.left() + 8, o.rect.top() + 4, o.rect.right() - 8, o.rect.top() + 4)
            p.restore(); return
        if head:
            f = QFont(o.font); f.setBold(True); p.setFont(f); p.setPen(col("muted"))
            p.drawText(o.rect.adjusted(8, 4, -8, 0), Qt.AlignVCenter, i.data()); p.restore(); return
        from PySide6.QtWidgets import QStyle
        if o.state & (QStyle.State_Selected | QStyle.State_MouseOver): (p.setRenderHint(QPainter.Antialiasing), p.setPen(Qt.NoPen), p.setBrush(col("tint")), p.drawRoundedRect(o.rect.adjusted(2, 1, -2, -1), 5, 5))
        p.setPen(col("ink"))
        t = o.fontMetrics.elidedText(i.data(), Qt.ElideRight, o.rect.width() - 50); n = i.data(Qt.UserRole + 3)
        if n: p.setPen(col("muted")); p.drawText(o.rect.adjusted(24 + o.fontMetrics.horizontalAdvance(t), 0, -36, 0), Qt.AlignVCenter, n); p.setPen(col("ink"))
        p.drawText(o.rect.adjusted(14, 0, -36, 0), Qt.AlignVCenter, t)
        fav = i.data(Qt.UserRole + 2); p.setPen(col("star" if fav else "faint"))
        f = QFont(o.font); f.setPointSizeF(f.pointSizeF() * 1.25); p.setFont(f)
        p.drawText(QRect(o.rect.right() - 32, o.rect.top(), 28, o.rect.height()), Qt.AlignCenter, "★" if fav else "☆"); p.restore()

    def sizeHint(self, o, i): return QSize(100, 40 if i.data(Qt.UserRole + 1) == "part" and i.row() else 31)


class Picker(QFrame):
    """Pop-up list with a search box, favourites on top and an 'add' button."""
    def __init__(self, row, sections, new_text="", mount_filter=None, nick=None, short=0):
        super().__init__(row.window(), Qt.Popup); self.nick = nick or {}; self.short = short; self.row = row;      # short: show only this many sections, the favourites, until something is typed
        self.sections = sections
        self.setWindowFlag(Qt.FramelessWindowHint); self.setWindowFlag(Qt.NoDropShadowWindowHint); self.setAttribute(Qt.WA_TranslucentBackground)
        o = QVBoxLayout(self); o.setContentsMargins(0, 0, 0, 0); shell = QFrame(objectName="pop"); o.addWidget(shell)
        v = QVBoxLayout(shell); v.setContentsMargins(8, 8, 8, 8); v.setSpacing(5)
        self.search = QLineEdit(placeholderText="Type to search"); self.search.addAction(theme.icon("search"), QLineEdit.LeadingPosition); v.addWidget(self.search)
        self.list = QListWidget(objectName="plain"); self.list.setMouseTracking(True); self.list.setItemDelegate(PickDelegate(self.list)); v.addWidget(self.list)
        self.more = QPushButton("Show the whole list", objectName="link"); self.more.clicked.connect(self.show_all); v.addWidget(self.more); self.add = QPushButton(objectName="link"); theme.set_icon(self.add, "plus", "accent"); v.addWidget(self.add); self.new_text = new_text
        if mount_filter:
            c = QCheckBox("Show lenses for other mounts (adapter used)"); c.setChecked(mount_filter[0]); v.addWidget(c)
            c.toggled.connect(mount_filter[1])
        e = QPushButton("Edit this list…", objectName="link"); v.addWidget(e)
        e.clicked.connect(lambda: (self.close(), row.edit_list.emit(row.f)))
        self.search.textChanged.connect(self.fill); self.search.installEventFilter(self)
        self.list.viewport().installEventFilter(self)
        self.add.clicked.connect(self._add)
        self.fill("")

    def fill(self, q=""):
        q = q.lower().split(); self.list.clear(); first = part = None; short = self.short if not q else 0; self.more.setVisible(bool(short))
        for title, items in self.sections[:short or None]:
            if isinstance(title, Part): part = title; continue
            hit = [(t, fav) for t, fav in items if all(w in f"{t} {self.nick.get(t, '')}".lower() for w in q)]
            if not hit: continue
            for x, kind in ((part, "part"), (title, "head")):
                if x: h = QListWidgetItem(x); h.setData(Qt.UserRole + 1, kind); h.setFlags(Qt.NoItemFlags); self.list.addItem(h)
            part = None
            for t, fav in hit:
                i = QListWidgetItem(t); i.setData(Qt.UserRole + 2, fav); i.setData(Qt.UserRole + 3, self.nick.get(t, "")); self.list.addItem(i)
                first = first or i
        if first: self.list.setCurrentItem(first)
        known = {t.lower() for _, items in self.sections for t, _ in items}
        t = self.search.text().strip() or self.new_text
        self.add.setVisible(bool(t) and t.lower() not in known); self.add.setText(f"Add “{t}” to this list"); self._t = t

    def show_all(self): self.short = 0; self.fill(self.search.text()); self.search.setFocus()

    def _add(self): t = self._t; self.close(); self.row.add_to_list.emit(self.row.f, t)

    def eventFilter(self, o, e):
        if o is self.search and e.type() == QEvent.KeyPress:
            if e.key() in (Qt.Key_Down, Qt.Key_Up, Qt.Key_PageDown, Qt.Key_PageUp): self.list.event(e); return True
            if e.key() in (Qt.Key_Return, Qt.Key_Enter):
                i = self.list.currentItem()
                if i: self.choose(i.text())
                return True
        elif o is self.list.viewport() and e.type() == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton:
            i = self.list.itemAt(e.position().toPoint())
            if i and i.data(Qt.UserRole + 1) not in ("head", "part"):
                if e.position().x() > self.list.viewport().width() - 34:
                    self.row.star.emit(self.row.f, i.text()); fav = not i.data(Qt.UserRole + 2)
                    for _, items in self.sections:
                        for n, (t, _f) in enumerate(items):
                            if t == i.text(): items[n] = (t, fav)
                    i.setData(Qt.UserRole + 2, fav)
                else: self.choose(i.text())
            return True
        return super().eventFilter(o, e)

    def choose(self, t): self.close(); self.row.typed(t); self.row.show_text(t)


class FieldRow(QWidget):
    """[toggle] Label [value  v] [undo]"""
    changed = Signal(object)                # the row
    want_list = Signal(object); star = Signal(object, str); add_to_list = Signal(object, str); edit_list = Signal(object)
    want_map = Signal(object); settled = Signal(object)      # settled: finished typing a position

    def __init__(self, f):
        super().__init__(); self.f = f
        self.present, self.total, self.common = 0, 0, None     # what the selected files hold
        self.files = []; self.mixed = False                     # mixed: some of the photos have different unwritten values
        self.pending = False; self.value = None                # what the user wants: text, or None to remove
        self.opened = False; self.hint = f.hint; self.loading = False
        g = QGridLayout(self); g.setContentsMargins(0, 3, 0, 3); g.setHorizontalSpacing(8); g.setVerticalSpacing(2)
        self.toggle = Toggle(f.label); g.addWidget(self.toggle, 0, 0, Qt.AlignTop)
        self.label = QLabel(f.label); self.label.setFixedWidth(112); self.label.setMinimumHeight(32); self.label.setWordWrap(True)
        self.label.setToolTip("Stored as " + ", ".join(f.tags)); g.addWidget(self.label, 0, 1, Qt.AlignTop)
        self.box = QFrame(objectName="field"); box = QHBoxLayout(self.box); box.setContentsMargins(0, 0, 0, 0); box.setSpacing(0); g.addWidget(self.box, 0, 2); g.setColumnStretch(2, 1)
        if f.kind == "long":
            self.edit = QPlainTextEdit(); self.edit.setFixedHeight(62); self.edit.setTabChangesFocus(True)
            self.edit.textChanged.connect(self._edited)
        else:
            self.edit = QLineEdit(); self.edit.textEdited.connect(self._edited); self.edit.editingFinished.connect(self._tidy)
        self.edit.setMinimumWidth(60); self.edit.setAccessibleName(f.label); self.edit.installEventFilter(self); box.addWidget(self.edit)
        self.btn = None
        if f.kind == "gps" or f.list or f.kind == "date":
            self.btn = QToolButton(); self.btn.setFixedWidth(30); self.btn.setIconSize(QSize(18, 18)); self.btn.setCursor(Qt.PointingHandCursor); self.btn.setFocusPolicy(Qt.TabFocus)
            i, tip, fn = (("pin", "Choose on a map", lambda: self.want_map.emit(self)) if f.kind == "gps" else ("calendar", "Choose a date", self._calendar) if f.kind == "date"
                          else ("down", "Choose from the list", lambda: self.want_list.emit(self)))
            theme.set_icon(self.btn, i); self.btn.setToolTip(tip); self.btn.clicked.connect(fn)
            self.btn.setAccessibleName(f"{tip}: {f.label}"); self.btn.setFixedHeight(30); box.addWidget(self.btn, 0, Qt.AlignTop)
        self.undo = QToolButton(); theme.set_icon(self.undo, "undo", "accent"); self.undo.setToolTip("Undo the change to this field")
        self.undo.setAccessibleName(f"Undo change to {f.label}"); self.undo.setFixedSize(28, 32); self.undo.setIconSize(QSize(18, 18)); self.undo.clicked.connect(self.revert)
        g.addWidget(self.undo, 0, 3, Qt.AlignTop); p = self.undo.sizePolicy(); p.setRetainSizeWhenHidden(True); self.undo.setSizePolicy(p)
        self.msg = QLabel(objectName="error"); self.msg.setWordWrap(True); g.addWidget(self.msg, 1, 2)
        self.info = QLabel(objectName="small"); self.info.setWordWrap(True); g.addWidget(self.info, 2, 2); self.info.hide()
        self.toggle.clicked.connect(self._toggled); self.refresh()

    def eventFilter(self, o, e):
        if o is self.edit and e.type() in (QEvent.FocusIn, QEvent.FocusOut): restyle(self.box, focus=e.type() == QEvent.FocusIn)
        return super().eventFilter(o, e)

    # -- text helpers
    def text(self): return self.edit.toPlainText() if self.f.kind == "long" else self.edit.text()

    def show_text(self, t):
        if t != self.text():
            self.edit.blockSignals(True)
            self.edit.setPlainText(t) if self.f.kind == "long" else self.edit.setText(t)
            if self.f.kind != "long": self.edit.setCursorPosition(0)
            self.edit.blockSignals(False)

    # -- state
    def _base(self, values):
        self.total = len(values); have = [v for v in values if v is not None]; self.present = len(have)
        self.common = have[0] if have and len(have) == len(values) and len(set(have)) == 1 else None

    def set_files(self, values, loading=False, wants=None):
        """values: one entry per selected photo, None where the field is missing.
        wants: what is filled in for each of them but not written yet, as (yes or no, value)."""
        self.files, self.loading = values, loading; self.pending, self.value, self.mixed = False, None, False; self._base(values)
        if wants and any(on for on, _ in wants):
            after = [(w if on else v) or None for v, (on, w) in zip(values, wants)]
            if len(set(after)) == 1: self.pending, self.value = True, after[0]
            else: self.mixed = True; self._base(after)
        self.opened = False; self.refresh()

    def one_value(self):
        """The user changes the field now, so the photos no longer have different unwritten values."""
        if self.mixed: self.mixed = False; self._base(self.files)

    def set_pending(self, value): self.one_value(); self.pending, self.value = True, value; self.refresh()

    def problem(self):
        if self.pending and self.value:
            try: fl.normalise(self.f, self.value)
            except ValueError as e: return str(e)
        return ""

    def is_on(self): return (self.value is not None) if self.pending else (self.present > 0 or self.opened)

    def refresh(self, keep_text=False):
        on, bad = self.is_on(), self.problem()
        self.toggle.setChecked(on)
        if not keep_text: self.show_text((self.value or "") if self.pending else (self.common or ""))
        if self.loading: ph = "Reading…"
        elif self.pending and self.value is None: ph = "Will be removed"
        elif self.pending and not self.value: ph = "Will be cleared"
        elif self.present and self.common is None:
            ph = "Different values" if self.present == self.total else f"Only in {self.present} of {self.total} photos"
        else: ph = self.hint if on else "Not set"
        self.edit.setPlaceholderText(ph)
        restyle(self.box, state="bad" if bad else "changed" if self.pending or self.mixed else "on" if on else "off")
        restyle(self.label, changed=self.pending or self.mixed); f = self.label.font(); f.setWeight(QFont.DemiBold if self.pending or self.mixed else QFont.Normal); self.label.setFont(f)
        self.undo.setVisible(self.pending or self.mixed); self.msg.setText(bad); self.msg.setVisible(bool(bad))

    def typed(self, t):
        t = t.strip() if self.f.kind == "long" else t; self.one_value()
        blank = not t.strip()
        if (not blank and self.common == t) or (blank and not self.present): self.pending, self.value = False, None; self.opened = True
        elif blank: self.pending, self.value = True, ""
        else: self.pending, self.value = True, t
        self.refresh(keep_text=True); self.changed.emit(self)

    def put(self, t): self.show_text(t); self.typed(t)

    def _edited(self, *_): self.typed(self.text())

    def _tidy(self):
        if self.pending and self.value and not self.problem():
            t = fl.normalise(self.f, self.value)
            if t != self.value: self.typed(t); self.show_text(t)
            if self.f.kind == "gps": self.settled.emit(self)

    def _toggled(self, on):
        self.one_value()
        if on:
            self.pending, self.value = False, None; self.opened = True
        else:
            self.opened = False
            self.pending, self.value = (True, None) if self.present else (False, None)
        self.refresh(); self.changed.emit(self)
        if on: self.edit.setFocus()

    def revert(self):
        self.one_value(); self.pending, self.value, self.opened = False, None, False; self.refresh(); self.changed.emit(self)

    def lock(self, why):
        """Grey out fields that make no sense for a digital camera."""
        off = bool(why) and not self.present and not self.pending and not self.mixed; was = not self.edit.isEnabled()
        if was and not off: self.refresh()
        for w in (self.toggle, self.edit, self.btn, self.label):
            if w: w.setEnabled(not off)
        self.setToolTip(why if off else "")
        if off: self.edit.setPlaceholderText(why)

    # -- pop-ups
    def _place(self, w, width, height):
        w.resize(width, height); p = self.edit.mapToGlobal(QPoint(0, self.edit.height()))
        s = self.screen().availableGeometry()
        if p.y() + height > s.bottom(): p.setY(max(s.top(), self.edit.mapToGlobal(QPoint(0, 0)).y() - height))
        p.setX(max(s.left(), min(p.x(), s.right() - width))); w.move(p); w.show()

    def popup(self, sections, mount_filter=None, nick=None, short=0):
        self.picker = Picker(self, sections, self.text().strip() if self.pending else "", mount_filter, nick, short)
        self._place(self.picker, max(330, self.edit.width() + 26), 400); self.picker.search.setFocus()

    def _calendar(self):
        w = self.cal = QFrame(self.window(), Qt.Popup); w.setObjectName("pop"); v = QVBoxLayout(w)
        c = QCalendarWidget(); c.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader); v.addWidget(c)
        d = QDate.fromString(self.text()[:10], "yyyy-MM-dd")
        if d.isValid(): c.setSelectedDate(d)
        def pick(q):
            time = self.text()[10:] if d.isValid() else ""
            t = q.toString("yyyy-MM-dd") + time; w.close(); self.typed(t); self.show_text(t)
        c.clicked.connect(pick); self._place(w, 330, 290)
