# SPDX-License-Identifier: GPL-3.0-only
"""Themes: colours, shapes, pictures and icons.

A theme is a folder or a .zip in the "themes" folder, holding a theme.toml and its pictures.
Only a few colours are needed; the rest are worked out from them by derive().
"""
import configparser, hashlib, os, sys, tomllib, weakref, zipfile
from pathlib import Path
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame
from store import CACHE, ROOT

THEMES = ROOT / "themes"
LIGHT = dict(name="light", window="#f4f4f5", side="#ebebed", surface="#ffffff", well="#e4e4e7", field="#f1f1f3", hover="#e6e6e9", press="#dadade",
             line="#dedee2", edge="#c3c3ca", ink="#1c1c1f", muted="#5d5d66", faint="#85858f", accent="#1769c2", accent2="#0f58a8", onaccent="#ffffff",
             tint="#e2effc", danger="#b8322a", dangerbg="#fdeeec", star="#b57a00", knob="#ffffff", track="#b4b4bd")
DARK = dict(name="dark", window="#202023", side="#19191b", surface="#2a2a2e", well="#151517", field="#36363b", hover="#3e3e44", press="#4a4a51",
            line="#39393f", edge="#5a5a63", ink="#ededf0", muted="#aaaab4", faint="#84848e", accent="#6cb4f8", accent2="#8cc5fb", onaccent="#0b1c2c",
            tint="#22384d", danger="#ff958a", dangerbg="#44292a", star="#f0bb4a", knob="#ffffff", track="#5e5e68")
now = dict(LIGHT)                      # the colours in use
SHAPE = dict(buttons=7, fields=6, panels=10, photos=4)
SOLID = dict(sidebar=1.0, photos=1.0, panel=1.0)
AREAS = ("window", "sidebar", "photos", "panel")
BUTTONS = ("normal", "hover", "pressed", "disabled", "main", "main_hover", "main_pressed", "main_disabled")
look = {}                              # everything in the theme that isn't a colour


def plain():
    return dict(shape=dict(SHAPE), solid=dict(SOLID), images={}, buttons={}, slice=8, toggles={}, icons={}, empty="", font="", size=0.0)


look.update(plain())

PATHS = {
    "folder": '<path d="M2.5 5.2c0-.9.6-1.5 1.5-1.5h3.6l1.8 2h6.6c.9 0 1.5.6 1.5 1.5v7.3c0 .9-.6 1.5-1.5 1.5H4c-.9 0-1.5-.6-1.5-1.5z"/>',
    "down": '<path d="M5.5 8l4.5 4.5L14.500 8"/>', "right": '<path d="M8 5.500l4.500 4.500L8 14.500"/>',
    "minus": '<path d="M4.500 10h11"/>', "plus": '<path d="M4.500 10h11M10 4.500v11"/>',
    "search": '<circle cx="8.800" cy="8.800" r="5"/><path d="M12.600 12.600l4 4"/>',
    "undo": '<path d="M7.500 4L4 7.500 7.500 11"/><path d="M4.300 7.500h7.200a4.300 4.300 0 0 1 0 8.600H7.500"/>',
    "pin": '<path d="M10 17.500c3.700-3.900 5.300-6.500 5.300-9a5.300 5.300 0 0 0-10.600 0c0 2.500 1.600 5.100 5.300 9z"/><circle cx="10" cy="8.400" r="1.900"/>',
    "calendar": '<rect x="3" y="4.500" width="14" height="12.500" rx="2"/><path d="M3 8.500h14M7 2.800v3M13 2.800v3"/>',
    "image": '<rect x="2.800" y="4" width="14.400" height="12" rx="2"/><path d="M3.200 14l4-4.200 3 3 2.200-2.200 4.300 4"/>',
    "check": '<path d="M4.500 10.500l3.700 3.700 7.400-8"/>', "bookmark": '<path d="M5.500 3.500h9v13L10 13l-4.500 3.500z"/>',
    "left": '<path d="M12 5.500L7.500 10l4.500 4.500"/>', "close": '<path d="M5.500 5.500l9 9M14.500 5.500l-9 9"/>', "info": '<circle cx="10" cy="10" r="7"/><path d="M10 9.300v4.200M10 6.500v.1"/>',
    "strip": '<rect x="1" y="4" width="58" height="22" rx="2"/><path d="M5 7.500h2M11 7.500h2M17 7.500h2M23 7.500h2M29 7.500h2M35 7.500h2M41 7.500h2M47 7.500h2M53 7.500h2M5 22.500h2M11 22.500h2M17 22.500h2M23 22.500h2M29 22.500h2M35 22.500h2M41 22.500h2M47 22.500h2M53 22.500h2" stroke-width="1.600"/><rect x="4.500" y="10.500" width="15" height="9" rx=".8"/><rect x="22.500" y="10.500" width="15" height="9" rx=".8"/><rect x="40.500" y="10.500" width="15" height="9" rx=".8"/>',
}


# ---- colour arithmetic -------------------------------------------------------------
def mix(a, b, x):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(m + (n - m) * x) for m, n in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def lum(c):
    return sum(w * (v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), QColor(c).getRgbF()[:3]))


def contrast(a, b):
    x, y = sorted((lum(a), lum(b)))
    return (y + .05) / (x + .05)


def until(c, bg, toward, want):
    """Moves a colour towards another until it can be read on the background."""
    for i in range(21):
        d = mix(c, toward, i / 20)
        if contrast(d, bg) >= want: return d
    return toward


def derive(given):
    """The full set of colours from the ones a theme gives. Needs at least window, surface, ink and accent."""
    w, s, i, a = (given[k] for k in ("window", "surface", "ink", "accent")); dark = lum(w) < lum(i); base = DARK if dark else LIGHT
    c = dict(name="dark" if dark else "light", side=mix(w, "#000000", .16) if dark else mix(w, i, .045), well=mix(w, "#000000", .3) if dark else mix(w, i, .075),
             field=mix(s, i, .06), hover=mix(s, i, .10), press=mix(s, i, .16), line=mix(s, i, .10 if dark else .14), edge=mix(s, i, .27),
             muted=until(mix(i, s, .30), s, i, 4.6), faint=until(mix(i, s, .48), s, i, 3.1), accent2=mix(a, i, .18),
             onaccent=max(("#ffffff", "#0c0c10"), key=lambda x: contrast(x, a)), tint=mix(s, a, .24 if dark else .13),
             danger=base["danger"], star=base["star"], knob="#ffffff", track=mix(s, i, .32))
    c.update(given); c.setdefault("dangerbg", mix(c["surface"], c["danger"], .18 if dark else .09)); return c


# ---- the system's own colours --------------------------------------------------------
def kde_colours():
    """KDE keeps its colour scheme in text files."""
    home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    data = [Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")] + [Path(p) for p in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]

    def ini(p):
        c = configparser.RawConfigParser(strict=False, interpolation=None); c.optionxform = str
        try: c.read(p, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError): pass
        return c
    files = [ini(p) for p in (home / "kdeglobals", home / "kdedefaults/kdeglobals", Path("/etc/xdg/kdeglobals")) if p.is_file()]
    scheme = next((f.get("General", "ColorScheme") for f in files if f.has_option("General", "ColorScheme")), "")
    files += [ini(d / "color-schemes" / f"{scheme}.colors") for d in data if scheme and (d / "color-schemes" / f"{scheme}.colors").is_file()]

    def get(sec, key):
        for f in files:
            if f.has_option(sec, key):
                try:
                    r = [int(x) for x in f.get(sec, key).split(",")[:3]]
                    if len(r) == 3: return QColor(*r).name()
                except ValueError: pass
    w, s, i = get("Colors:Window", "BackgroundNormal"), get("Colors:View", "BackgroundNormal"), get("Colors:Window", "ForegroundNormal")
    a = get("General", "AccentColor") or get("Colors:Selection", "BackgroundNormal")
    return dict(window=w, surface=s, ink=i, accent=a) if w and s and i and a else None


def system_colours(app):
    app.setPalette(QPalette()); p = app.palette(); base = DARK if app.styleHints().colorScheme() == Qt.ColorScheme.Dark else LIGHT
    got = kde_colours() if "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() else None
    if not got:
        got = {k: base[k] for k in ("window", "surface", "ink")}; got["accent"] = p.color(QPalette.Active, QPalette.Accent).name()
    if contrast(got["ink"], got["window"]) < 4.5: got = {k: base[k] for k in ("window", "surface", "ink", "accent")}
    got["accent"] = until(got["accent"], got["surface"], got["ink"], 3)
    return derive(got)


# ---- theme files -----------------------------------------------------------------------
PICS = {".png", ".jpg", ".jpeg", ".svg"}
KEEP = PICS | {".toml", ".ttf", ".otf"}
FITS = ("cover", "contain", "stretch", "tile", "original")


class Theme:
    def __init__(self, path):
        self.path, self.id, self.name = Path(path), Path(path).name, Path(path).stem
        self.notes, self.author, self.about, self.colours, self.look = [], "", "", None, plain()

    def open(self):
        """The folder with the files. A zip is unpacked into the cache first."""
        if self.path.is_dir(): return self.path
        s = self.path.stat(); d = CACHE / "themes" / hashlib.sha1(f"{self.path}|{s.st_size}|{s.st_mtime_ns}".encode("utf-8", "surrogateescape")).hexdigest()[:16]
        if not (d / "done").exists():
            with zipfile.ZipFile(self.path) as z:
                names = [n for n in z.infolist() if not n.is_dir() and Path(n.filename).suffix.lower() in KEEP]
                tomls = [n.filename for n in names if Path(n.filename).name == "theme.toml"]
                if not tomls: raise ValueError("there is no theme.toml inside")
                if sum(n.file_size for n in names) > 200 << 20: raise ValueError("it is larger than 200 MB")
                top = min(tomls, key=lambda n: n.count("/"))[:-len("theme.toml")]
                for n in names:
                    if not n.filename.startswith(top): continue
                    to = (d / n.filename[len(top):]).resolve()
                    if d.resolve() not in to.parents: raise ValueError("it contains unsafe file names")
                    to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(z.read(n))
            (d / "done").write_text("")
        return d

    def load(self):
        say = self.notes.append
        try: d = self.open(); t = tomllib.loads((d / "theme.toml").read_text(encoding="utf-8-sig"))
        except tomllib.TOMLDecodeError as e: say(f"theme.toml has a typing mistake: {e}"); return self
        except (OSError, ValueError, zipfile.BadZipFile) as e: say(f"The theme can't be read: {getattr(e, 'strerror', None) or e}"); return self

        def part(name):
            v = t.get(name, {})
            if isinstance(v, dict): return v
            say(f"[{name}] must be a section of its own"); return {}

        def file(v, where, kinds=PICS):
            if not v: return ""
            p = (d / str(v)).resolve()
            if d.resolve() not in p.parents: say(f"{where}: files must be inside the theme")
            elif not p.is_file(): say(f"{where}: can't find the file “{v}”")
            elif p.suffix.lower() not in kinds: say(f"{where}: “{v}” must be {', '.join(sorted(k[1:] for k in kinds))}")
            else: return p.as_posix()
            return ""

        def number(v, lo, hi, default, where):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi: return v
            if v is not None: say(f"{where} must be a number from {lo} to {hi}")
            return default

        def known(got, names, where):
            for k in got:
                if k not in names: say(f"{where}: “{k}” isn't something a theme can set")
            return got
        known(t, ("theme", "colours", "colors", "shape", "font", "images", "see_through", "buttons", "toggles", "icons"), "theme.toml")
        i = known(part("theme"), ("name", "author", "description", "based_on"), "[theme]")
        self.name, self.author, self.about = str(i.get("name") or self.name), str(i.get("author", "")), str(i.get("description", ""))
        base = DARK if i.get("based_on") == "dark" else LIGHT; given = {}
        for k, v in {**part("colors"), **part("colours")}.items():
            if k not in LIGHT or k == "name": say(f"[colours]: “{k}” isn't a colour name")
            elif isinstance(v, str) and len(v) == 7 and v[0] == "#" and QColor(v).isValid(): given[k] = v.lower()
            else: say(f'[colours]: {k} must look like "#1769c2"')
        self.colours = derive({**{k: base[k] for k in ("window", "surface", "ink", "accent")}, **given}) if given else dict(base)
        L = self.look
        s = known(part("shape"), SHAPE, "[shape]"); L["shape"] = {k: int(number(s.get(k), 0, 40, v, f"[shape] {k}")) for k, v in SHAPE.items()}
        s = known(part("see_through"), SOLID, "[see_through]"); L["solid"] = {k: 1 - number(s.get(k), 0, 1, 0, f"[see_through] {k}") for k in SOLID}
        s = known(part("font"), ("family", "file", "size"), "[font]"); L["size"] = number(s.get("size"), 7, 20, 0, "[font] size"); L["font"] = str(s.get("family", ""))
        f = file(s.get("file"), "[font]", {".ttf", ".otf"})
        if f:
            n = QFontDatabase.addApplicationFont(f); fam = QFontDatabase.applicationFontFamilies(n) if n >= 0 else []
            if fam: L["font"] = L["font"] if L["font"] in fam else fam[0]
            else: say("[font]: the font file can't be used")
        s = known(part("images"), AREAS + ("empty",), "[images]"); L["empty"] = file(s.get("empty"), "[images] empty")
        for a in AREAS:
            v = s.get(a)
            if v is None: continue
            where = f"[images.{a}]"; v = known({"file": v} if isinstance(v, str) else v, ("file", "fit", "anchor", "strength"), where); f = file(v.get("file"), where)
            fit, anchor = v.get("fit", "cover"), str(v.get("anchor", "center")).split("-")
            if fit not in FITS: say(f"{where}: fit must be one of {', '.join(FITS)}"); fit = "cover"
            if not set(anchor) <= {"top", "bottom", "left", "right", "center"}: say(f"{where}: anchor must be words like bottom or top-left"); anchor = ["center"]
            if f: L["images"][a] = dict(file=f, fit=fit, anchor=anchor, strength=number(v.get("strength"), 0, 1, 1.0, f"{where} strength"))
        s = known(part("buttons"), BUTTONS + ("slice",), "[buttons]"); L["slice"] = int(number(s.get("slice"), 0, 40, 8, "[buttons] slice"))
        L["buttons"] = {k: f for k in BUTTONS if (f := file(s.get(k), f"[buttons] {k}"))}
        s = known(part("toggles"), ("on", "off"), "[toggles]"); L["toggles"] = {k: f for k in ("on", "off") if (f := file(s.get(k), f"[toggles] {k}"))}
        s = known(part("icons"), PATHS, "[icons]"); L["icons"] = {k: f for k in PATHS if (f := file(s.get(k), f"[icons] {k}"))}
        c = self.colours
        for a, b in (("ink", "window"), ("ink", "side"), ("ink", "surface"), ("ink", "field"), ("ink", "tint"), ("muted", "surface"), ("muted", "window"), ("onaccent", "accent"), ("danger", "surface")):
            r = contrast(c[a], c[b])
            if r < 4.4: say(f"Hard to read: {a} on {b} has contrast {r:.1f}, aim for 4.5 or more")
        return self


def installed():
    try: return sorted((Theme(p) for p in THEMES.iterdir() if not p.name.startswith((".", "_")) and (p.suffix.lower() == ".zip" or (p / "theme.toml").is_file())), key=lambda t: t.name.lower())
    except OSError: return []


def find(choice): return next((t for t in installed() if t.id == choice), None)


# ---- drawing ------------------------------------------------------------------------------
def col(k): return QColor(now[k])


def draw_file(q, file, r, color=None):
    """Draws a picture as large as fits in r. "currentColor" in an svg becomes the theme's colour."""
    if file.lower().endswith(".svg"):
        try: d = Path(file).read_bytes()
        except OSError: return
        x = QSvgRenderer(QByteArray(d.replace(b"currentColor", color.encode()) if color else d)); s = x.defaultSize(); draw = x.render
    else:
        x = QPixmap(file); s = x.size(); q.setRenderHint(QPainter.SmoothPixmapTransform); draw = lambda q, t: q.drawPixmap(t, x, QRectF(x.rect()))
    if s.isEmpty(): return
    s = s.toSizeF().scaled(r.size(), Qt.KeepAspectRatio); c = r.center()
    draw(q, QRectF(c.x() - s.width() / 2, c.y() - s.height() / 2, s.width(), s.height()))


def pixmap(name, color, w, h=None, box=(20, 20), scale=1.0):
    h = h or w; p = QPixmap(round(w * scale), round(h * scale)); p.fill(Qt.transparent); q = QPainter(p); q.setRenderHint(QPainter.Antialiasing)
    own = look["icons"].get(name) or (look["empty"] if name == "strip" else "")
    if own: draw_file(q, own, QRectF(p.rect()), color)
    else:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {box[0]} {box[1]}"><g fill="none" stroke="{color}" stroke-width="{1.5 if box == (20, 20) else .8}" stroke-linecap="round" stroke-linejoin="round">{PATHS[name]}</g></svg>'
        QSvgRenderer(QByteArray(svg.encode())).render(q, QRectF(p.rect()))
    q.end(); p.setDevicePixelRatio(scale); return p


def icon(name, role="muted"):
    i = QIcon()
    for s in (16, 18, 20, 24, 32, 40, 60):
        i.addPixmap(pixmap(name, now[role], s)); i.addPixmap(pixmap(name, now["faint"], s), QIcon.Disabled)
    return i


_users = []


def set_icon(w, name, role="muted"):
    """Gives a button an icon that follows the theme."""
    w._icon = (name, role); w.setIcon(icon(name, role))
    if not any(r() is w for r in _users): _users.append(weakref.ref(w))


class Area(QFrame):
    """A part of the main window that can have a picture behind it."""
    def __init__(self, area, colour, name):
        super().__init__(objectName=name); self.area, self.colour, self.kept = area, colour, (None, None)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()); rad = look["shape"]["panels"] if self.area in ("photos", "panel") else 0
        path = QPainterPath(); path.addRoundedRect(r.adjusted(.5, .5, -.5, -.5) if self.area == "panel" else r, rad, rad)
        c = col(self.colour); c.setAlphaF(look["solid"].get(self.area, 1.0)); p.fillPath(path, c); im = look["images"].get(self.area)
        if im:
            s = self.devicePixelRatioF(); k = (im["file"], im["fit"], tuple(im["anchor"]), self.width(), self.height(), s)
            if self.kept[0] != k: self.kept = (k, self.picture(im, s))
            p.save(); p.setClipPath(path); p.setOpacity(im["strength"]); p.drawPixmap(0, 0, self.kept[1]); p.restore()
        if self.area == "panel": p.setPen(QPen(col("line"), 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)

    def forget(self): self.kept = (None, None)

    def picture(self, im, s):
        w, h = self.width(), self.height(); out = QPixmap(max(1, round(w * s)), max(1, round(h * s))); out.fill(Qt.transparent); out.setDevicePixelRatio(s)
        svg = im["file"].lower().endswith(".svg"); src = QSvgRenderer(im["file"]) if svg else QPixmap(im["file"]); n = src.defaultSize() if svg else src.size()
        if n.isEmpty(): return out
        a, b = n.width(), n.height(); q = QPainter(out); q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        draw = (lambda t: src.render(q, t)) if svg else (lambda t: q.drawPixmap(t, src, QRectF(src.rect())))
        if im["fit"] == "tile":
            for x in range(0, w, a):
                for y in range(0, h, b): draw(QRectF(x, y, a, b))
        elif im["fit"] == "stretch": draw(QRectF(0, 0, w, h))
        else:
            f = {"cover": max(w / a, h / b), "contain": min(w / a, h / b), "original": 1}[im["fit"]]; a, b, k = a * f, b * f, im["anchor"]
            draw(QRectF(0 if "left" in k else w - a if "right" in k else (w - a) / 2, 0 if "top" in k else h - b if "bottom" in k else (h - b) / 2, a, b))
        q.end(); return out


def apply(app, choice="system"):
    """choice: system (light or dark like the computer), colours (the computer's own colours), light, dark, or a theme's file name.
    Returns the theme that was loaded, if any."""
    h = app.styleHints(); t = find(choice) if choice not in ("system", "colours", "light", "dark") else None; c = None; look.clear(); look.update(plain())
    if t and t.load().colours: c = t.colours; look.update(t.look)
    h.setColorScheme({"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}.get(c["name"] if c else choice, Qt.ColorScheme.Unknown))
    if not c: c = system_colours(app) if choice == "colours" else DARK if choice == "dark" or choice != "light" and h.colorScheme() == Qt.ColorScheme.Dark else LIGHT
    now.clear(); now.update(c); c = now; font(app); p = QPalette(QColor(c["window"]))
    for r, k in ((QPalette.Window, "window"), (QPalette.Base, "surface"), (QPalette.AlternateBase, "field"), (QPalette.Button, "surface"), (QPalette.Text, "ink"), (QPalette.WindowText, "ink"),
                 (QPalette.ButtonText, "ink"), (QPalette.Highlight, "accent"), (QPalette.HighlightedText, "onaccent"), (QPalette.PlaceholderText, "faint"), (QPalette.ToolTipBase, "surface"), (QPalette.ToolTipText, "ink"), (QPalette.Link, "accent")):
        p.setColor(r, QColor(c[k]))
    for r in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText): p.setColor(QPalette.Disabled, r, QColor(c["faint"]))
    app.setPalette(p); app.setStyleSheet(sheet())
    for r in list(_users):
        w = r()
        if w is None: _users.remove(r)
        else:
            try: w.setIcon(icon(*w._icon))
            except RuntimeError: _users.remove(r)
    for w in app.allWidgets():
        if isinstance(w, Area): w.forget()
        w.update()
    return t


_font = None


def font(app):
    """The system's font, unless the theme brings its own."""
    global _font
    if _font is None:
        f = QFont(app.font())
        if sys.platform == "win32": f = QFont("Segoe UI Variable Text" if "Segoe UI Variable Text" in set(QFontDatabase.families()) else "Segoe UI"); f.setPointSizeF(10)
        else: f.setPointSizeF(max(10, f.pointSizeF()))
        _font = f
    f = QFont(_font)
    if look["font"]: f.setFamily(look["font"])
    if look["size"]: f.setPointSizeF(look["size"])
    app.setFont(f)


def button_sheet():
    """Buttons made of pictures. The corners keep their size and the middle stretches."""
    b, n = look["buttons"], look["slice"]; out = ""
    if not b: return out
    url = lambda k: f'border-image: url("{b[k]}") {n} {n} {n} {n} stretch stretch; background: transparent;'
    size = f"border-radius: 0; border-width: {n}px; padding: {max(0, 7 - n)}px {max(2, 15 - n)}px;"
    if "normal" in b:
        out += f"QPushButton {{ {url('normal')} {size} }}\nQPushButton#quiet, QPushButton#link, QPushButton#group {{ border-image: none; border-width: 1px; border-radius: {min(look['shape']['buttons'], 15)}px; }}\nQPushButton:focus {{ text-decoration: underline; }}\nQPushButton#quiet, QPushButton#link {{ padding: 5px 9px; }}\nQPushButton#group {{ padding: 6px 4px; }}\n"
    for k in ("hover", "pressed", "disabled"):
        if k in b: out += f"QPushButton:{k} {{ {url(k)} }}\n" + ", ".join(f"QPushButton#{x}:{k}" for x in ("quiet", "link", "group")) + " { border-image: none; }\n"
    if "main" in b:
        out += f"QPushButton#main {{ {url('main')} {size} }}\n"
        for k in ("hover", "pressed", "disabled"): out += f"QPushButton#main:{k} {{ {url('main_' + k if 'main_' + k in b else 'main')} }}\n"
    return out


def sheet():
    c = now; ic = (Path(__file__).parent / "icons").as_posix(); n = c["name"]; s = look["shape"]; rb, rf, rp = min(s["buttons"], 15), min(s["fields"], 15), min(s["panels"], 14)
    return f"""
QMainWindow, QDialog, QMessageBox {{ background: {c['window']}; }}
QMenuBar {{ background: {c['side']}; padding: 3px 6px; border: none; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; border-radius: 5px; }}
QMenuBar::item:selected {{ background: {c['press']}; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['line']}; padding: 5px; }}
QMenu::item {{ padding: 6px 30px 6px 12px; border-radius: 5px; }}
QMenu::item:selected {{ background: {c['tint']}; }}
QMenu::item:disabled {{ color: {c['faint']}; }}
QMenu::separator {{ height: 1px; background: {c['line']}; margin: 5px 8px; }}
QFrame#pop {{ background: {c['surface']}; border: 1px solid {c['edge']}; border-radius: {rp}px; }}
QFrame#rule {{ background: {c['line']}; border: none; }}
QLabel {{ background: transparent; }}
QLabel#head {{ font-size: 15px; font-weight: 600; }}
QLabel#title {{ font-size: 18px; font-weight: 600; }}
QLabel#sidehead {{ color: {c['muted']}; font-weight: 600; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#small {{ color: {c['muted']}; font-size: 12px; }}
QLabel#warn {{ color: {c['star']}; font-weight: 600; }}
QDialog QPushButton#pick {{ background: {c['surface']}; border: 1px solid {c['edge']}; border-radius: {rf}px; text-align: left; padding: 5px 8px; }}
QDialog QPushButton#pick:hover {{ background: {c['hover']}; }}
QDialog QPushButton#pick:focus {{ border: 1px solid {c['accent']}; }}
QDialog QPushButton#pick:disabled {{ background: transparent; border: 1px solid {c['line']}; color: {c['faint']}; }}
QLabel#error {{ color: {c['danger']}; font-size: 12px; }}
QLabel#pending {{ color: {c['accent']}; padding: 0 2px; }}
QLabel#pending[bad="true"] {{ color: {c['danger']}; }}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{ background: {c['field']}; border: 1px solid transparent; border-radius: {rf}px; padding: 5px 8px; min-height: 18px; selection-background-color: {c['accent']}; selection-color: {c['onaccent']}; }}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {{ background: {c['hover']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ background: {c['surface']}; border: 1px solid {c['accent']}; }}
QDialog QLineEdit, QDialog QComboBox, QDialog QPlainTextEdit {{ background: {c['surface']}; border: 1px solid {c['edge']}; }}
QDialog QLineEdit:focus, QDialog QComboBox:focus, QDialog QPlainTextEdit:focus {{ border: 1px solid {c['accent']}; }}
QDialog QLineEdit:disabled, QDialog QComboBox:disabled {{ background: transparent; border: 1px solid {c['line']}; color: {c['faint']}; }}
QLineEdit#path {{ background: {c['surface']}; border: 1px solid {c['line']}; padding: 7px 8px; border-radius: {rf}px; }}
QLineEdit#path:focus {{ border: 1px solid {c['accent']}; }}
QFrame#field {{ background: {c['field']}; border: 1px solid transparent; border-radius: {rf}px; }}
QFrame#field:hover {{ background: {c['hover']}; }}
QFrame#field[state="off"] {{ background: transparent; border: 1px solid {c['line']}; }}
QFrame#field[state="off"]:hover {{ border: 1px solid {c['edge']}; }}
QFrame#field[state="changed"] {{ background: {c['tint']}; border: 1px solid {c['tint']}; }}
QFrame#field[state="bad"] {{ background: {c['dangerbg']}; border: 1px solid {c['danger']}; }}
QFrame#field[focus="true"] {{ border: 1px solid {c['accent']}; background: {c['surface']}; }}
QFrame#field[state="bad"][focus="true"] {{ border: 1px solid {c['danger']}; }}
QFrame#field QLineEdit, QFrame#field QPlainTextEdit {{ background: transparent; border: none; padding: 5px 8px; }}
QFrame#field QToolButton {{ background: transparent; border: none; border-radius: 5px; margin: 2px; }}
QFrame#field QToolButton:hover {{ background: {c['press']}; }}
QPushButton {{ background: {c['surface']}; border: 1px solid {c['edge']}; border-radius: {rb}px; padding: 6px 14px; min-height: 18px; }}
QPushButton:hover {{ background: {c['hover']}; }}
QPushButton:pressed {{ background: {c['press']}; }}
QPushButton:focus {{ border-color: {c['accent']}; }}
QPushButton:disabled {{ color: {c['faint']}; border-color: {c['line']}; background: transparent; }}
QPushButton#main {{ background: {c['accent']}; border-color: {c['accent']}; color: {c['onaccent']}; font-weight: 600; }}
QPushButton#main:hover, QPushButton#main:pressed {{ background: {c['accent2']}; border-color: {c['accent2']}; }}
QPushButton#main:focus {{ border-color: {c['ink']}; }}
QPushButton#main:disabled {{ background: {c['press']}; border-color: {c['press']}; color: {c['muted']}; }}
QPushButton#quiet, QPushButton#link {{ background: transparent; border: 1px solid transparent; padding: 5px 9px; }}
QPushButton#link {{ color: {c['accent']}; text-align: left; }}
QPushButton#quiet:hover, QPushButton#link:hover {{ background: {c['hover']}; }}
QPushButton#quiet:focus, QPushButton#link:focus {{ border-color: {c['accent']}; }}
QPushButton#quiet:disabled {{ color: {c['faint']}; }}
QPushButton#group {{ background: transparent; border: 1px solid transparent; border-radius: {rb}px; text-align: left; font-size: 14px; font-weight: 600; padding: 6px 4px; }}
QPushButton#group:hover {{ background: {c['field']}; }}
QPushButton#group:focus {{ border-color: {c['accent']}; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: {rb}px; padding: 4px; }}
QToolButton:hover {{ background: {c['hover']}; }}
QToolButton:focus {{ border-color: {c['accent']}; }}
QListWidget, QTreeWidget, QTableView {{ background: {c['surface']}; border: 1px solid {c['line']}; border-radius: {rp}px; outline: none; alternate-background-color: {c['window']}; gridline-color: {c['line']}; }}
QListWidget::item, QTreeWidget::item {{ padding: 5px 4px; }}
QListWidget::item:hover, QTreeWidget::item:hover {{ background: {c['field']}; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableView::item:selected {{ background: {c['tint']}; color: {c['ink']}; }}
QListWidget#recent {{ background: transparent; border: none; }}
QListWidget#recent::item {{ padding: 7px 6px; border-radius: {rb}px; margin: 1px 0; }}
QListWidget#recent::item:hover {{ background: {c['hover']}; }}
QListWidget#recent::item:selected {{ background: {c['press']}; }}
QListWidget#plain {{ border: none; background: transparent; }}
QListView#grid {{ background: transparent; border: none; outline: none; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {c['window']}; color: {c['muted']}; border: none; border-bottom: 1px solid {c['line']}; padding: 7px 6px; }}
QDialog QTableWidget QLineEdit, QDialog QListWidget QLineEdit {{ border: 1px solid {c['accent']}; border-radius: 0; padding: 0 4px; background: {c['surface']}; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {c['line']}; padding-top: 12px; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; color: {c['muted']}; border: none; border-bottom: 2px solid transparent; padding: 8px 4px; margin-right: 20px; }}
QTabBar::tab:hover {{ color: {c['ink']}; }}
QTabBar::tab:selected {{ color: {c['ink']}; border-bottom: 2px solid {c['accent']}; }}
QScrollArea, QWidget#rows {{ background: transparent; border: none; }}
QToolTip {{ background: {c['surface']}; color: {c['ink']}; border: 1px solid {c['edge']}; padding: 5px; }}
QProgressBar {{ border: none; border-radius: 4px; background: {c['press']}; max-height: 8px; min-height: 8px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 4px; }}
QSplitter::handle {{ background: transparent; }}
QDialogButtonBox {{ dialogbuttonbox-buttons-have-icons: 0; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{ic}/down-{n}.svg"); width: 16px; height: 16px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['edge']}; selection-background-color: {c['tint']}; selection-color: {c['ink']}; outline: none; padding: 4px; }}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QListWidget::indicator, QTableWidget::indicator {{ width: 16px; height: 16px; border: 1px solid {c['edge']}; border-radius: 4px; background: {c['surface']}; }}
QCheckBox::indicator:hover, QCheckBox::indicator:focus {{ border-color: {c['accent']}; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked, QTableWidget::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: url("{ic}/check-{n}.svg"); }}
QRadioButton::indicator {{ width: 14px; height: 14px; border: 1px solid {c['edge']}; border-radius: 8px; background: {c['surface']}; }}
QRadioButton::indicator:checked {{ width: 6px; height: 6px; border: 5px solid {c['accent']}; background: {c['surface']}; }}
QSlider::groove:horizontal {{ height: 4px; background: {c['press']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['muted']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: {c['ink'] if n == 'light' else c['muted']}; }}
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus {{ background: {c['accent']}; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; border: none; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; border: none; }}
QScrollBar::handle {{ background: {c['edge']}; border-radius: 4px; margin: 2px; min-height: 36px; min-width: 36px; }}
QScrollBar::handle:hover {{ background: {c['faint']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {c['surface']}; }}
QCalendarWidget QToolButton {{ color: {c['ink']}; padding: 5px 8px; }}
QCalendarWidget QAbstractItemView {{ background: {c['surface']}; selection-background-color: {c['accent']}; selection-color: {c['onaccent']}; outline: none; border: none; }}
""" + button_sheet()


if __name__ == "__main__":       # writes the few icons that the style sheet needs as files
    for n, t in (("light", LIGHT), ("dark", DARK)):
        for i, k in (("down", "muted"), ("check", "onaccent")):
            (Path(__file__).parent / "icons" / f"{i}-{n}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20"><g fill="none" stroke="{t[k]}" stroke-width="{2.2 if i == "check" else 1.6}" stroke-linecap="round" stroke-linejoin="round">{PATHS[i]}</g></svg>')

