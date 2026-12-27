# SPDX-License-Identifier: GPL-3.0-only
"""Talks to ExifTool, plans the changes, makes the backups and writes the files."""
import functools, json, os, queue, re, shutil, subprocess, sys, threading, time
from dataclasses import dataclass, field as dfield
from pathlib import Path
import lists, fields as fl, templates as tp
from store import CACHE, ROOT, Problem, patiently, replace_file, write_text

RAW = {".arw"}
TMP = "~framenotes "            # starts the name of a copy that isn't finished
EXT = {".jpg", ".jpeg", ".jpe", ".tif", ".tiff", ".png"} | RAW
WIN = sys.platform == "win32"
ANALOG = ("Film FilmMaker FilmAlias FilmType RollId Developer DevelopProcess DeveloperMaker DeveloperDilution DevelopTime "
          "Lab LabAddress Filter ScannerMaker Scanner ScannerSoftware LensSerialNumber").split()


def config_text(own_tags):
    q = lambda names: "".join(f"    {n} => {{ }},\n" for n in names)
    return ("# Made by FrameNotes each time it starts. Tells ExifTool about the film fields.\n"
        "%Image::ExifTool::UserDefined = ('Image::ExifTool::XMP::Main' => {\n"
        "  AnalogExif => { SubDirectory => { TagTable => 'Image::ExifTool::UserDefined::AnalogExif' } },\n"
        "  FrameNotes => { SubDirectory => { TagTable => 'Image::ExifTool::UserDefined::FrameNotes' } },\n});\n"
        "%Image::ExifTool::UserDefined::AnalogExif = (\n"
        "    GROUPS => { 0 => 'XMP', 1 => 'XMP-AnalogExif', 2 => 'Image' },\n"
        "    NAMESPACE => { 'AnalogExif' => 'http://analogexif.sourceforge.net/ns/' }, WRITABLE => 'string',\n"
        "    ExposureNumber => { Writable => 'integer' }, FilmGrain => { Writable => 'integer' },\n" + q(ANALOG) + ");\n"
        "%Image::ExifTool::UserDefined::FrameNotes = (\n"
        "    GROUPS => { 0 => 'XMP', 1 => 'XMP-FrameNotes', 2 => 'Image' },\n"
        "    NAMESPACE => { 'FrameNotes' => 'urn:framenotes:1.0/' }, WRITABLE => 'string',\n"
        + q(sorted(set(own_tags) | {"ScannerLens", "ScannerLensMaker", "DescriptionBlock"})) + ");\n1;\n")


class ExifTool:
    def __init__(self, own_tags=()):
        self.lock = threading.Lock()
        self.proc = None
        self.own = list(own_tags)

    def command(self):
        prog = ROOT / "program"
        if WIN:
            exe = prog / "exiftool" / "exiftool.exe"
            if exe.exists(): return [str(exe)]
        else:
            script, perl = prog / "exiftool" / "exiftool", prog / "perl" / "bin" / "perl"
            if script.exists():
                return [str(perl) if perl.exists() else shutil.which("perl") or "perl", str(script)]
        own = shutil.which("exiftool")          # running from the source code: use the one that is installed
        if own and not (prog / "app").exists(): return [own]
        raise Problem("ExifTool is missing from the 'program' folder. Unpack the download again.")

    def _start(self):
        cfg = CACHE / "exiftool.config"
        write_text(cfg, config_text(self.own))
        env = dict(os.environ, LC_ALL="C.UTF-8") if not WIN else dict(os.environ)
        for k in ("PERL5LIB", "PERL5OPT", "EXIFTOOL_HOME"): env.pop(k, None)
        self.proc = subprocess.Popen(self.command() + ["-config", str(cfg), "-stay_open", "True", "-@", "-"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # Warnings are listened to separately. Mixed into the answer they would break it.
        self.said = queue.Queue(); threading.Thread(target=self._listen, args=(self.proc.stderr, self.said), daemon=True).start()

    @staticmethod
    def _listen(pipe, q):
        try:
            for line in pipe: q.put(line)
        except (OSError, ValueError): pass
        q.put(None)

    def run(self, args, notes=None, binary=False):
        """Runs one command. notes: a list that receives ExifTool's warnings and errors."""
        with self.lock:
            if not self.proc or self.proc.poll() is not None: self._start()
            data = "\n".join(["-charset", "filename=UTF8", "-echo4", "{told}", *args, "-execute"]) + "\n"
            try:
                self.proc.stdin.write(data.encode("utf-8", "surrogateescape")); self.proc.stdin.flush()
                out = []
                while True:
                    line = self.proc.stdout.readline()
                    if not line: raise Problem("ExifTool stopped unexpectedly")
                    if line.rstrip().endswith(b"{ready}"):
                        out.append(line.rstrip()[:-7]); break
                    out.append(line)
            except OSError as e: raise Problem(f"ExifTool stopped unexpectedly: {e}")
            while True:                       # up to the end mark, so nothing is left over for the next command
                try: line = self.said.get(timeout=2 if notes is not None else .3)
                except queue.Empty: break
                if line is None or line.strip() == b"{told}": break
                if notes is not None and line.strip(): notes.append(line.decode("utf-8", "replace").strip())
            return b"".join(out) if binary else b"".join(out).decode("utf-8", "replace")

    def close(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                try:
                    self.proc.stdin.write(b"-stay_open\nFalse\n"); self.proc.stdin.flush(); self.proc.stdin.close()
                    self.proc.wait(5)
                except (OSError, subprocess.TimeoutExpired):
                    self.proc.kill()
            self.proc = None

    def read(self, paths):
        """{path: {'EXIF:Make': ..., '_size': (w, h)}}; '_error' if the file couldn't be read."""
        paths = list(paths); side = {p: x for p in paths if is_raw(p) and os.path.exists(x := sidecar(p))}; same = lambda p: os.path.normcase(os.path.normpath(str(p)))
        rows, notes = self._ask([*paths, *side.values()]); by = {same(r["SourceFile"]): r for r in rows if "SourceFile" in r}; out = {}
        for p in paths:
            r = by.get(same(p))
            if r is None:                     # ask about this one alone before giving up
                one, notes = self._ask([p]); r = one[0] if one else None
            out[p] = m = self._clean(r) if r is not None else {"_error": "; ".join(re.sub(r"\s+-\s+\S.*$", "", n) for n in notes[:2]) or "ExifTool gave no answer for this file"}
            if is_raw(p) and "_error" not in m: m["_side"] = self._clean(by[same(side[p])]) if p in side and same(side[p]) in by else {}
        return out

    def _ask(self, paths):
        notes = []
        if not paths: return [], notes
        out = self.run(["-j", "-G1", "-s", "-a", "-c", "%.7f", "-EXIF:All", "-XMP:All", "-IPTC:All", "-Photoshop:IPTCDigest", "-ImageWidth", "-ImageHeight", "-Error", *map(str, paths)], notes)
        a, b = out.find("[{"), out.rfind("}]")
        try: return (json.loads(out[a:b + 2], parse_int=str, parse_float=str, strict=False) if 0 <= a < b else []), notes
        except ValueError: return ([] if len(paths) == 1 else [r for p in paths for r in self._ask([p])[0]]), notes

    def preview(self, path):
        """The picture that a camera stores inside its raw files: (jpeg data, orientation 1-8)."""
        best = b""
        for t in ("JpgFromRaw", "PreviewImage", "OtherImage", "ThumbnailImage"):
            d = self.run(["-b", f"-{t}", str(path)], binary=True)
            if d[:2] == b"\xff\xd8" and len(d) > len(best): best = d
        o = self.run(["-s3", "-n", "-IFD0:Orientation", str(path)]).strip(); return best, int(o) if o in "12345678" and o else 1

    @staticmethod
    def _clean(row):
        if row is None: return {"_error": "Could not read this file"}
        m, size = {}, {}
        for k, v in row.items():
            g, _, n = k.partition(":")
            if n == "Error": m["_error"] = str(v); continue
            if n in ("ImageWidth", "ImageHeight") and g in ("File", "IFD0", "PNG", "SubIFD"):
                size[n] = v if g == "SubIFD" else size.get(n, v); continue
            if g in ("IFD0", "ExifIFD", "GPS"): k = "EXIF:" + n
            elif g == "IPTC" or g.startswith("XMP") or k == "Photoshop:IPTCDigest": pass
            else: continue
            if isinstance(v, str) and v.startswith("(Binary data"): continue
            m.setdefault(k, v)
        try: m["_size"] = (int(size["ImageWidth"]), int(size["ImageHeight"]))
        except (KeyError, ValueError): pass
        return m

    def write(self, path, tags):
        """ExifTool makes a complete new copy, which then takes the place of the photo. If that fails, the photo is still whole."""
        path = Path(os.path.realpath(path)); args = ["-m"] if any(t == "IPTC:Keywords" and len(v.encode()) > 64 for t, v in tags) else []      # allow tags longer than the old format's limit
        for t, v in tags:
            v = v.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"').replace("$", "\\$").replace("@", "\\@")
            args.append(f"#[CSTR]-{t}={v}")
        for x in (Path(f"{path}_exiftool_tmp"), tmp := path.with_name(TMP + path.name)):       # left behind if an earlier write was cut off
            if x.exists(): patiently(lambda x=x: x.unlink(missing_ok=True))
        new = not path.exists(); notes = []
        try:
            out = self.run([*args, str(path)] if new else [*args, "-o", str(tmp), str(path)], notes); out = "\n".join([out, *notes])
            if not re.search(r"\b1 (image )?files? (updated|unchanged|created|copied)", out) or not (new or tmp.exists()):
                raise Problem(re.sub(r"^Error:\s*|\s+-\s+\S.*$", "", next((l for l in out.splitlines() if l.startswith("Error")), out.strip() or "Unknown problem")))
            if not new:
                try: shutil.copymode(path, tmp); os.chmod(tmp, os.stat(tmp).st_mode | 0o200)
                except OSError: pass
                try: replace_file(tmp, path)
                except PermissionError: raise Problem("Another program has this photo open and won't let go of it. Close it there, then press Apply again. The photo is unchanged")
        finally:
            try: tmp.unlink(missing_ok=True)
            except OSError: pass
        return [l.strip() for l in out.splitlines() if l.startswith("Warning") and "IPTC in PNG" not in l]

    def whereabouts(self, lat, lon):
        """City, region and country from ExifTool's own list of places. Works without the internet."""
        def ask(*more):
            try: return json.loads(self.run(["-j", "-api", f"geolocation={lat},{lon}", *more]) or "[{}]")[0]
            except (ValueError, IndexError): return {}
        near = lambda g: float(str(g.get("GeolocationDistance", "9999")).split()[0]); g = c = ask()
        if g.get("GeolocationFeatureCode") == "PPLX":                 # a part of a large town: use the town's name
            c = ask("-api", "geolocfeature=-PPLX", "-api", "geolocminpop=100000"); c = c if near(c) <= 25 else g
        return {"city": c.get("GeolocationCity", "") if near(c) <= 25 else "", "region": g.get("GeolocationRegion", ""), "country": g.get("GeolocationCountry", "")} if near(g) <= 150 else {}

    def writable_tags(self):
        res = []
        for g in ("EXIF", "IPTC", "XMP-dc", "XMP-xmp", "XMP-xmpRights", "XMP-photoshop", "XMP-iptcCore", "XMP-iptcExt", "XMP-exifEX", "XMP-aux"):
            words = " ".join(l for l in self.run(["-listw", f"-{g}:All"]).splitlines() if l.startswith("  ")).split()
            res += [f"{g}:{w}" for w in words]
        return [t for t in res if not fl.TECHNICAL.search(t)]


# ---- working out what will change ---------------------------------------------
REMOVE = None


@dataclass
class Row:
    label: str
    old: str
    new: str            # "" = removed
    note: str = ""


@dataclass
class Plan:
    path: str
    rows: list = dfield(default_factory=list)
    tags: list = dfield(default_factory=list)
    check: list = dfield(default_factory=list)
    extra: str = ""     # scanner name found in the camera field
    new_path: str = ""
    get: object = None


BLOCK = "XMP-FrameNotes:DescriptionBlock"             # remembers which part of the description is ours
CAMERA_TEXT = re.compile(r"sony dsc|((olympus|minolta|konica minolta|kodak|samsung) )?digital camera|samsung|exif_jpeg_picture", re.I)     # what cameras write there by themselves


def new_description(old, before, block, old_film):
    """Swaps our part of the description and leaves the rest alone. Returns (text, note)."""
    t, note = (old or "").replace("\r", ""), ""
    if before and before in t: t = t.replace(before, "", 1)
    elif not before and old_film: t = re.sub(rf"^Film: {re.escape(old_film)}$", "", t, count=1, flags=re.M)      # the line that version 1.0 and 1.1 wrote
    if block and CAMERA_TEXT.fullmatch(t.strip()): note = f"replaces the camera's own text “{t.strip()}”"; t = ""
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if block and block in t: return t, note
    return (f"{t}\n\n{block}" if t and block else t or block), note


def after(meta, todo, catalog):
    """get(field id): the value a photo will have once the changes are written."""
    def get(k):
        f = catalog.get(k) or fl.BY_ID.get(k)
        if k in todo:
            try: return fl.normalise(f, todo[k]) if todo[k] else None
            except ValueError: return todo[k]                   # still being typed
        return fl.read(f, meta) if f else None
    return get


def camera_to_scanner(meta, draft, store):
    """Film scanned with a digital camera: when a film camera or a film stock is chosen, the old camera and lens are what it was scanned with.
    Without a film camera, Camera and Lens are emptied. Returns the extra changes: {field id: value, or None to remove}."""
    B = fl.BY_ID; new, old = draft.get("camera"), fl.read(B["camera"], meta)
    if not old or new == old or fl.read(B["scanner"], meta) or "camera" in draft and not new or not new and not draft.get("film"): return {}
    a, b = store.find("cameras", old), store.find("cameras", new); name = store.label(a) if a else old
    if draft.get("scanner", name) != name: return {}                # another scanner was chosen
    gone = {} if new else {"camera": None}
    if fl.looks_like_scanner(old, store): return {k: v for k, v in {"scanner": name, **gone}.items() if k not in draft}
    if not new: film = bool(a)                                      # a camera that isn't in the list may well be a film camera
    else: film = b.get("type") == "film" if b else bool(a) or bool(draft.get("film") or fl.read(B["film"], meta))
    if not film or a and a.get("type") != "digital": return {}
    out = {"scanner": name, **gone}; lens = fl.read(B["lens"], meta)
    if lens and lens != draft.get("lens"):
        if "scan_lens" not in draft and not fl.read(B["scan_lens"], meta): out["scan_lens"] = lens
        if "lens" not in draft: out["lens"] = None                  # it sat on the digital camera, not on the film camera
    out.update({k: None for k in SCAN_EXPOSURE if fl.read(B[k], meta)})      # how the scan was exposed, not the film
    return {k: v for k, v in out.items() if k not in draft}


SCAN_EXPOSURE = ("iso", "aperture", "shutter")


def iso_from_film(meta, draft, store):
    """The box speed of a film stock that was just chosen, or that the photo already has when the scan's ISO is cleared."""
    B = fl.BY_ID; old = fl.read(B["film"], meta); film = draft.get("film", old)
    if not film or film == old and draft.get("iso", "") is not None: return {}
    e = store.find("films", film)
    if e and old and film != old and draft.get("iso", "") is not None and store.find("films", old) is e: return {}        # the same film under another name
    iso = str((e or {}).get("iso") or "")
    return {"iso": fl.normalise(B["iso"], iso)} if iso.isdigit() and (iso != fl.read(B["iso"], meta) or draft.get("iso", "") is None) else {}


def lens_range(text):
    """'Nikkor 24-70mm f/2.8' -> (24.0, 70.0), a prime gives the same number twice. None if the name doesn't say."""
    m = re.search(r"(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?))?\s*mm\b", text or "", re.I); return (float(m[1]), float(m[2] or m[1])) if m else None


def focal_from_lens(meta, draft, store):
    """Focal length, 35mm equivalent and widest aperture that no longer fit after the lens was changed. {field id: value, or None to remove}"""
    B = fl.BY_ID; read = lambda k: fl.read(B[k], meta); out = {}
    if "lens" not in draft or draft["lens"] == read("lens"): return out
    lens, now = draft["lens"], read("focal"); r = lens_range(lens); num = lambda t: float(re.sub(r"[^\d.]", "", t or "") or 0)
    if lens and not r: return out                                  # the name doesn't tell, so nothing is known
    if not lens: new = None                                         # the old lens moved to Scanner lens, and its focal length with it
    elif r[0] == r[1]: new = fl.normalise(B["focal"], f"{r[0]:g}")
    else: new = now if now and r[0] - .5 <= num(now) <= r[1] + .5 else None
    if new != now: out["focal"] = new
    cam = store.find("cameras", draft.get("camera") or read("camera") or ""); focal = draft.get("focal", new)
    if read("focal35"):
        full = focal if cam and re.fullmatch(r"\s*(135|35 ?mm)\s*", str(cam.get("film_format", "")), re.I) else None
        if (full or new != now) and full != read("focal35"): out["focal35"] = full
    if read("max_aperture"):
        m = re.search(r"f/?\s?(\d+(?:\.\d+)?)(\s*-\s*\d)?", lens or "", re.I); wide = fl.normalise(B["max_aperture"], m[1]) if m and not m[2] else None
        if wide != read("max_aperture"): out["max_aperture"] = wide
    return {k: v for k, v in out.items() if k not in draft}


def film_tags(film, store):
    """Kodak Gold 200 -> Film, Kodak, Gold 200. The names come from "tags" in the list of film stocks."""
    if not film: return []
    e = store.find("films", film); make, name = (str(e.get("make") or ""), str(e["name"])) if e else store.split("films", film)
    if not e and make.lower() not in {str(x.get("make") or "").lower() for x in store.films}: make, name = "", film       # the first word isn't a brand
    return list(dict.fromkeys(x.replace(",", " ") for x in ("Film", make, *lists.tags_of(e or {"make": make, "name": name})) if x))


def tags_for(part, get, store):
    """The tags that one part of the tag list gives: [] if its data is missing."""
    if part.upper() == "#FILM#": return film_tags(get("film"), store)
    vals = [tp.value(m[1], get).replace(",", " ") for m in tp.TOKEN.finditer(part)]; it = iter(vals); t = " ".join(tp.TOKEN.sub(lambda m: next(it), part).split()); return [t] if t and all(vals) else []


@functools.lru_cache(4096)
def plain(t): return re.sub(r"[\W_]+", "", t).lower()


def other_film_tags(words, film, makers, store):
    """The words that are tags of another film stock: its brand, or its name written in any way ("Gold 200", "KodakGold200").
    makers: brands of the photo's camera and lens, which stay."""
    if not words: return set()
    mine = {plain(t) for t in film_tags(film, store)}; names, brands = set(), set()
    for e in store.films:
        make, name = str(e.get("make", "")), str(e.get("name", "")); names.add(plain(make + name)); brands.add(plain(make)); names |= {t for t in map(plain, lists.tags_of(e)) if len(t) > 2} | {plain(make + a) for a in lists.words(e.get("nickname"))}
        if len(plain(name)) > 4 and re.search(r"\d", name): names.add(plain(name))
    keep = {plain(m) for m in makers} | mine; return {w.lower() for w in words if (p := plain(w)) and p in names | brands and p not in keep}


def with_tags(meta, todo, get, store, everything=False, before=None, changed=None):
    """The keywords with tags such as camera, lens and film. Tags for old values are replaced. Returns (new list, list before).
    get and before: field id -> value after and before the change. changed: the fields that changed."""
    B = fl.BY_ID; before = before or (lambda k: fl.read(B[k], meta)); changed = set(todo) if changed is None else changed
    have = [k.strip() for k in (todo.get("keywords", fl.read(B["keywords"], meta)) or "").split(",") if k.strip()]; gone, new = set(), []
    for part in map(str.strip, store.settings["tags_template"].split(",")):
        if not part or not everything and tp.used(part) and not tp.used(part) & changed: continue
        gone |= {t.lower() for t in tags_for(part, before, store)}; new += tags_for(part, get, store)
        if part.upper() == "#FILM#":
            makers = [store.split(l, g(k))[0] for l, k in (("cameras", "camera"), ("lenses", "lens")) for g in (get, before) if g(k)]
            gone |= {(g("film") or "").replace(",", " ").lower() for g in (before, get)} | other_film_tags(have, get("film"), makers, store)
    keep = {t.lower() for t in new}; right = {t.lower(): t for t in (store.values.get("keywords", {}).get("options", []) if everything else [])} | {t.lower(): t for t in new}
    words = list(dict.fromkeys(right.get(w.lower(), w) for w in have if w.lower() not in gone - keep))       # "film" becomes "Film", so one tag is never written in two ways
    for t in new:
        if t.lower() not in map(str.lower, words): words.append(t)
    return words, have


def make_plan(path, meta, pending, catalog, store, move_scanner=False):
    """pending: {field id: text, or None to remove}. Only these fields are touched."""
    p = Plan(path); raw = is_raw(path); todo = dict(pending); why = {}; S = store.settings; B = fl.BY_ID
    cam_old = fl.read(B["camera"], meta)
    if todo.get("camera") and cam_old and todo["camera"] != cam_old and "scanner" not in todo and not fl.read(B["scanner"], meta):
        # the old camera may be what the film was scanned with: a scanner, or a digital camera
        old, new = store.find("cameras", cam_old), store.find("cameras", todo["camera"])
        by_camera = bool(new) and new.get("type") == "film" and (not old or old.get("type") == "digital")
        if fl.looks_like_scanner(cam_old, store) or by_camera:
            p.extra = cam_old
            if move_scanner:
                todo["scanner"] = store.label(old) if old else cam_old; why["scanner"] = "kept from the camera field"; lens = fl.read(B["lens"], meta)
                if by_camera and lens and lens != todo.get("lens") and "scan_lens" not in todo and not fl.read(B["scan_lens"], meta): todo["scan_lens"] = lens; why["scan_lens"] = "kept from the lens field"
    p.get = get = after(meta, todo, catalog); touched = tp.used(store.description()) & set(todo); before = str((meta.get("_side", {}) if raw else meta).get(BLOCK) or "")
    if S["auto_description"] and touched and todo.get("description", "") is not None:
        block = tp.describe(store.description(), get) if get("film") or S["auto_description_digital"] else ""
        if block or before:
            text, note = new_description(todo.get("description", fl.read(B["description"], meta)), before, block, fl.read(B["film"], meta))
            todo["description"] = text or None; why["description"] = note or ("gear added" if block else "gear taken out")
            if block != before: p.tags.append((BLOCK, block))
    elif before and "description" in todo and not todo["description"]: p.tags.append((BLOCK, ""))
    for fid, new in todo.items():
        f = catalog.get(fid) or B.get(fid)
        if not f: continue
        old = fl.read(f, meta); new = fl.normalise(f, new) if new is not None else None
        if (new or None) == old or (not new and old is None):
            if fid == "description" and old and not raw and meta.get("EXIF:ImageDescription"):       # written by version 1.3 or older
                p.tags += fl.writes(f, new, meta, store); p.check.append((f, new)); p.rows.append(Row(f.label, old, new, "same text, taken out of the field that Windows shows as Subject"))
            if fid == "keywords" and old and not fl.words_in_step(meta.get("_side", {}) if raw else meta, raw):      # the same tags, but not in every list yet
                p.tags += fl.side_writes(f, new, store, meta.get("_side")) if raw else fl.writes(f, new, meta, store); p.check.append((f, new)); p.rows.append(Row(f.label, old, new, "same tags, now also where Immich looks"))
            continue
        if raw:
            own = fl.read(f, {k: v for k, v in meta.items() if k != "_side"}); t = fl.side_writes(f, new or None, store, meta.get("_side"))
            if not t: p.rows.append(Row(f.label, old or "", old or "", "skipped: doesn't fit in an .xmp file")); continue
            if not new and own is not None and own == old: p.rows.append(Row(f.label, old, old, "skipped: it is inside the raw file")); continue
            p.tags += t; p.check.append((f, new or own))
        else: p.tags += fl.writes(f, new or None, meta, store); p.check.append((f, new or None))
        note = why.get(fid, "")
        if new and f.kind == "item" and not note: make, name = store.split(f.list, new); note = f"make: {make or 'none'}, model: {name}"
        p.rows.append(Row(f.label, old or "", new or "", note))
    if not p.check: p.tags = []
    if not raw: p.tags += fl.iptc_extras(p.tags, meta)
    return p


def add_names(plans, metas, catalog, store, everyone=False):
    """Works out new file names. everyone: number all of them again, not only those that don't fit the template."""
    S = store.settings; by = {p.path: p for p in plans}
    if not by or tp.problems(store.file_name(), True): return
    photos = [(p.path, p.get or after(metas[p.path], {}, catalog)) for p in plans]
    for old, new in tp.rename_plan(store.file_name(), photos, os.listdir, everyone, S["order_restarts"]).items():
        by[old].new_path = new; by[old].rows.insert(0, Row("File name", os.path.basename(old), os.path.basename(new)))


def add_titles(plans, metas, catalog, store):
    """Uses the file name as title for photos without one, if that is switched on. Follows the name when it changes."""
    f = fl.BY_ID["title"]
    for p in plans if store.settings["title_from_name"] else ():
        if not p.tags: continue
        stem = lambda x: os.path.splitext(os.path.basename(x))[0]; now = (p.get or after(metas[p.path], {}, catalog))("title"); new = stem(p.new_path or p.path)
        if now and now != stem(p.path) or now == new: continue
        meta = metas[p.path]; p.tags += fl.side_writes(f, new, store) if is_raw(p.path) else fl.writes(f, new, meta, store); p.check.append((f, new)); p.rows.append(Row(f.label, fl.read(f, meta) or "", new, "from the file name"))


def is_raw(p): return os.path.splitext(str(p))[1].lower() in RAW


def sidecar(p):
    """The .xmp file that belongs to a raw file: photo.xmp like Lightroom, or photo.arw.xmp like darktable if that one exists."""
    p = str(p); long = p + ".xmp"; return long if os.path.exists(long) else os.path.splitext(p)[0] + ".xmp"


# ---- backups and writing --------------------------------------------------------
def stamp(path):
    s = os.stat(path); return [s.st_size, s.st_mtime_ns]


class Backups:
    """Keeps the untouched original of each photo, once, under its original name.

    The log follows a photo when it is renamed, so a new name never leads to a new copy.
    A second copy is only made if another program has changed the picture itself."""
    def __init__(self, folder, name):
        self.src, self.dir = Path(folder), Path(folder) / name
        self.logfile = self.dir / "backup-log.json"
        try: self.log = json.loads(self.logfile.read_text(encoding="utf-8"))
        except (OSError, ValueError): self.log = {}

    def save(self): self.dir.mkdir(exist_ok=True); write_text(self.logfile, json.dumps(self.log, ensure_ascii=False, indent=1))

    def before_write(self, path, et=None):
        path = Path(path); e = self.log.get(path.name)
        if e and e.get("created"): return     # an .xmp file that FrameNotes made itself
        if e and (self.dir / e["backup"]).exists() and (e.get("written") == stamp(path) or et and self.same_picture(et, path, self.dir / e["backup"])): return
        self.dir.mkdir(exist_ok=True)
        dest, n = self.dir / path.name, 2
        while dest.exists():
            dest = self.dir / f"{path.stem} ({n}){path.suffix}"; n += 1
        tmp = dest.with_name(dest.name + ".part")
        try:
            shutil.copy2(path, tmp)
            if tmp.stat().st_size != path.stat().st_size: raise OSError("the copy is incomplete")
            patiently(lambda: os.replace(tmp, dest))
        except OSError as err:
            tmp.unlink(missing_ok=True)
            raise Problem(f"No backup could be made, so the photo was left alone ({err.strerror or err})")
        self.log[path.name] = {"backup": dest.name, "original": path.name}

    @staticmethod
    def same_picture(et, a, b):
        h = [et.run(["-s3", "-ImageDataHash", str(x)]).strip() for x in (a, b)]; return bool(h[0]) and h[0] == h[1]

    def after_write(self, path, created=False):
        n = Path(path).name
        if created: self.log[n] = {"created": True}
        if n in self.log: self.log[n]["written"] = stamp(path); self.save()

    def renamed(self, old, new):
        e = self.log.pop(Path(old).name, None)
        if e: e.setdefault("original", Path(old).name); self.log[Path(new).name] = e; self.save()

    def find(self, path):
        e = self.log.get(Path(path).name); return e if e and (e.get("created") or (self.dir / e["backup"]).exists()) else None

    def restore(self, path):
        """Puts the original back under its original name. Returns where it is now."""
        path = Path(path); e = self.find(path)
        if not e: raise Problem("There is no backup of this photo")
        if e.get("created"): path.unlink(missing_ok=True); self.log.pop(path.name); self.save(); return path
        to = path.with_name(e.get("original") or path.name)
        if to != path and to.exists() and not same_file(to, path): to = path                    # the old name is in use by another photo
        tmp = Path(str(path) + ".part"); shutil.copy2(self.dir / e["backup"], tmp); replace_file(tmp, path)
        if to != path: patiently(lambda: os.rename(path, to))
        self.log.pop(path.name); self.log[to.name] = {**e, "written": stamp(to)}; self.save(); return to


def same_file(a, b):
    try: return os.path.samefile(a, b)
    except OSError: return False


def restore(path, b):
    """Restores a photo and the files that belong to it. For a raw file only the .xmp file ever changed."""
    if not is_raw(path): return str(b.restore(path))
    x = Path(sidecar(path)); name = (b.find(x) or {}).get("raw"); b.restore(x)
    to = Path(path).with_name(name) if name else Path(path)
    if to != Path(path) and not to.exists():
        for u, v in companions(path, to) + [(Path(path), to)]: os.rename(u, v); b.renamed(u, v)
        return str(to)
    return str(path)


def can_restore(path, b): return bool(b.find(sidecar(path) if is_raw(path) else path))


def apply_plan(et, plan, store):
    """Backs up, writes, then reads the file again to be sure. Returns (fresh metadata, warnings)."""
    path = Path(plan.path); to = Path(sidecar(path)) if is_raw(path) else path; new = not to.exists(); b = None
    if store.settings["make_backups"]:
        b = Backups(path.parent, store.settings["backup_folder_name"])
        if not new: b.before_write(to, et)
    et.write(to, plan.tags)
    if b:
        try:
            b.after_write(to, new)
            if to != path and to.name in b.log and "raw" not in b.log[to.name]: b.log[to.name]["raw"] = path.name; b.save()
        except OSError: pass            # the photo itself is written; the log is only a shortcut for the next time
    meta = et.read([plan.path])[plan.path]
    if "_error" in meta: return meta, ["Written, but it could not be read again: " + meta["_error"]]
    bad = [f.label for f, want in plan.check if (fl.read(f, meta) or None) != want]
    return meta, ([f"Written, but reads back differently: {', '.join(bad)}"] if bad else [])


def companions(old, new):
    """Files that belong to a photo and must follow it: .xmp and RawTherapee's .pp3."""
    old, new = Path(old), Path(new); out = [(Path(str(old) + x), Path(str(new) + x)) for x in (".xmp", ".pp3")]
    if is_raw(old) or not any(old.with_suffix(x).exists() for r in RAW for x in (r, r.upper())): out.append((old.with_suffix(".xmp"), new.with_suffix(".xmp")))
    return [(a, b) for a, b in out if a.exists()]


def rename_all(moves, store):
    """moves: {old: new}. Never overwrites. Handles photos that swap names. Returns ({old: where it is now}, [(path, problem)])."""
    done, errs, left, logs, at, n = {}, [], dict(moves), {}, {o: o for o in moves}, 0; norm = os.path.normcase
    def move(a, b):
        both = companions(a, b) + [(Path(a), Path(b))]; d = os.path.dirname(a); log = logs.setdefault(d, None) or Backups(d, store.settings["backup_folder_name"]); logs[d] = log
        for x, y in both:
            if y.exists() and not same_file(x, y): raise Problem(f"“{y.name}” already exists")
        for x, y in both: patiently(lambda x=x, y=y: os.rename(x, y)); log.renamed(x, y)
    def attempt(o, t):
        try: move(at[o], t); at[o] = t; return True
        except (OSError, Problem) as e: errs.append((o, f"The data is written, but the photo kept its name: {'another program has it open' if isinstance(e, PermissionError) else getattr(e, 'strerror', None) or e}"))
    while left:
        here = {o: norm(at[o]) for o in left}; free = [o for o, t in left.items() if all(norm(t) != p for q, p in here.items() if q != o)]
        if free:
            for o in free: attempt(o, left.pop(o))
        else:                                 # a circle: move one out of the way
            o = next(iter(left)); n += 1; a = Path(at[o])
            if not attempt(o, str(a.with_name(f"{a.stem}.moving{n}{a.suffix}"))): left.pop(o)
    return {o: p for o, p in at.items() if o != p}, errs


def list_images(folder, store):
    skip = store.settings["backup_folder_name"].lower()
    natural = lambda p: [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(p))]
    found = []
    for d, dirs, names in os.walk(folder):
        dirs[:] = [x for x in dirs if x.lower() != skip and not x.startswith(".")] if store.settings["include_subfolders"] else []
        found += [os.path.join(d, n) for n in names
                  if os.path.splitext(n)[1].lower() in EXT and not n.startswith(("._", TMP)) and "\n" not in n]
    return sorted(found, key=natural)
