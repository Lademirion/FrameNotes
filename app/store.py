# SPDX-License-Identifier: GPL-3.0-only
"""Settings, lists and presets: plain text files in the 'data' folder next to the program."""
import copy, json, os, shutil, stat, time
from pathlib import Path
import lists, presetfiles as pf, templates as tp

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FRAMENOTES_ROOT") or (HERE.parent.parent if HERE.parent.name == "program" else HERE.parent))      # the finished program, or a copy of the source code
DATA = ROOT / "data"
CACHE = DATA / "cache"
PRESETS = DATA / "presets"
DEFAULTS = HERE / "defaults"

APP, VERSION = "FrameNotes", "2.0.2"
OWNER, TAGLINE = "Lademirion's", "The easy EXIF editor"
CREDITS = (("Gustav Perslid (Lademirion)", "Concept and project management"), ("Claude Opus 5.6 by Anthropic", "Programming and visual design"))
SOURCE = ""          # address of the source code, shown in the About window when filled in

DEFAULT_SETTINGS = {
    "appearance": "system",
    "hover_preview": True,
    "hover_size": "medium",
    "info_on_hover": True,
    "info_in_viewer": True,
    "info_fields": ["camera", "lens", "film", "focal", "aperture", "shutter", "iso", "date"],
    "list_order": {},          # {list: "own", "name" or "series"}
    "make_backups": True,
    "backup_folder_name": "_originals",
    "preview_before_writing": True,
    "auto_description": True,
    "auto_description_digital": False,
    "description_preset": "Gear list",
    "tags_from_data": True,
    "tags_template": "#CAMERA#, #LENS#, #FILM#",
    "title_from_name": False,
    "rename_files": False,
    "file_name_preset": "Date and order",
    "order_restarts": True,
    "film_fields_for_digital": False,
    "camera_becomes_scanner": True,
    "focal_from_lens": True,
    "iso_from_film": True,
    "only_favourites": False,
    "lists_version": 1,
    "include_subfolders": False,
    "show_lenses_for_other_mounts": False,
    "default_preset": "",
    "zoom_percent": 100,
    "recent_folders": [],
    "closed_groups": [],
    "only_filled_in": False,
    "map_may_use_internet": False,
    "fill_in_location": True,
    "location_language": "en",
    "map_tiles": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    "map_last_position": [59.33, 18.07, 5],
    "window": [],
}
LISTS = ("cameras", "lenses", "films", "scanners")
FILES = LISTS + ("definitions", "values", "fields")
SPLIT = {"photographer": "photographers", "developer": "developers", "lab": "labs"}       # short lists with a file of their own
SHARED = {"film_format": "film_formats", "process": "film_processes"}                       # these drop-downs use the lists in definitions.json
RENAMED = json.loads((DEFAULTS / "renamed.json").read_text(encoding="utf-8"))            # {list: {name in an older version: name now}}
STARTERS = {"presets": {}, "descriptions": tp.DESCRIPTIONS, "filenames": tp.FILENAMES}


class Problem(Exception):
    """Something the user should be told about, in plain words."""


dump = lists.dump


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    replace_file(tmp, path)


WAITS = (.05, .15, .4, .8, 1.6)


def patiently(fn):
    """Tries again for a few seconds: virus scanners, the search index and Explorer hold files for a moment."""
    for w in WAITS:
        try: return fn()
        except PermissionError: time.sleep(w)
    return fn()


def replace_file(new, old):
    """Puts the finished file new in the place of old. Also works on Windows when old is read-only or open in another program."""
    new, old = Path(new), Path(old); mode = None
    if old.exists() and not os.stat(old).st_mode & stat.S_IWRITE: mode = os.stat(old).st_mode; os.chmod(old, mode | stat.S_IWRITE)
    try:
        try: patiently(lambda: os.replace(new, old))
        except PermissionError:
            if not old.exists(): raise
            # it can't be swapped, but most programs still allow writing into the file they have open
            with open(old, "r+b") as out, open(new, "rb") as src: shutil.copyfileobj(src, out, 1 << 20); out.truncate(); out.flush(); os.fsync(out.fileno())
            if old.stat().st_size != new.stat().st_size: raise OSError("The photo could not be written completely")
            new.unlink(missing_ok=True)
    finally:
        if mode is not None:
            try: os.chmod(old, mode)
            except OSError: pass


class Store:
    def __init__(self):
        self.broken = {}          # name -> message, for files with typing mistakes
        self.settings = {}
        self.index = {}
        self.warnings, self.stamps, self.notes, self.raw = [], {}, {}, {}
        self.load()

    def _read(self, name, default):
        p = DATA / f"{name}.json"; self.broken.pop(name, None)
        if not p.exists():
            return copy.deepcopy(default)
        try:
            got = lists.loads(p.read_text(encoding="utf-8-sig"))
            if type(got) is not type(default):
                raise ValueError("the outermost brackets were changed")
            if isinstance(default, list) and not all(isinstance(x, dict) for x in got):
                raise ValueError("every entry must be inside { }")
            return got
        except json.JSONDecodeError as e:
            self.broken[name] = f"{p.name}, {lists.plain_error(e)}"
        except UnicodeDecodeError:
            self.broken[name] = f"{p.name}: save it with the encoding UTF-8"
        except (ValueError, OSError) as e:
            self.broken[name] = f"{p.name}: {e}"
        return copy.deepcopy(default)

    def file_stamp(self, name):
        try: s = (DATA / f"{name}.json").stat(); return s.st_size, s.st_mtime_ns
        except OSError: return None

    def load_list(self, n):
        """Reads one of the list files. Odd values are fine; only what the program can't do without is put right."""
        self.file_stamps[n] = self.file_stamp(n); f = DEFAULTS / f"{n}.json"; default = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []; got = self._read(n, default); self.index.pop(n, None); self.nameless.pop(n, None)
        if n in LISTS or n in SPLIT.values():
            self.nameless[n] = [e for e in got if not str(e.get("name") or "").strip()]; got = [e for e in got if str(e.get("name") or "").strip()]
            for e in got:
                for k in ("make", "name"):
                    if k in e and not isinstance(e[k], str): e[k] = "" if e[k] is None else str(e[k])
                if n == "cameras" and isinstance(e.get("type"), str): e["type"] = e["type"].strip().lower()
        if n == "definitions": got, _ = lists.clean(got)
        if n == "values":
            got = {k: {**v, "options": lists.as_list(v.get("options")), "favorites": lists.as_list(v.get("favorites"))} for k, v in got.items() if isinstance(v, dict)}
            for k in SPLIT: self.old_values[k] = got.pop(k, None)
        if n == "values": self.old_choices = {k: got[k].pop("options", []) for k in SHARED if k in got}
        self.base[n] = copy.deepcopy(got); setattr(self, n if n not in SPLIT.values() else f"_{n}", got)

    def load_values(self):
        """Photographers, developers and labs have files of their own, but work like the other short lists."""
        for k, n in SPLIT.items():
            old = self.old_values.get(k); es = [] if isinstance(old, dict) and self.file_stamps.get(n) is None else getattr(self, f"_{n}")
            self.values[k] = {"options": [e["name"] for e in es], "favorites": [e["name"] for e in es if e.get("favorite")]}
            for part in ("options", "favorites") if isinstance(old, dict) else ():       # from version 1.x, where they were in values.json
                self.values[k][part] += [x for x in lists.as_list(old.get(part)) if x not in self.values[k][part]]
        for k, d in SHARED.items():
            have = self.definitions[d]; have += [x for x in map(self.format_name, self.old_choices.pop(k, [])) if x.lower() not in map(str.lower, have)]
            self.values[k] = {"options": list(have), "favorites": list(dict.fromkeys(map(self.format_name, self.values.get(k, {}).get("favorites", []))))}

    @staticmethod
    def format_name(x): return {"135": "35mm", "type 600": "Instant"}.get(str(x).lower(), str(x))       # what version 2.0.1 and older called them in one of the two lists

    def load(self):
        self.broken = {}; self.file_stamps, self.base, self.nameless, self.old_values = {}, {}, {}, {}
        got = self._read("settings", {})
        self.settings = {**copy.deepcopy(DEFAULT_SETTINGS), **{
            k: v for k, v in got.items()
            if k in DEFAULT_SETTINGS and isinstance(v, type(DEFAULT_SETTINGS[k]))}}
        if got.get("film_stock_in_description") is False and "auto_description" not in got: self.settings["auto_description"] = False      # chosen in version 1.1
        for n in FILES + tuple(SPLIT.values()): self.load_list(n)
        self.load_values(); self.load_presets()
        try: self.from_older(got)
        except Problem as e: self.warnings.append(str(e))

    def lists_changed_outside(self):
        """Reads list files again that were edited in another program. Returns their names."""
        out = [n for n in FILES + tuple(SPLIT.values()) if self.file_stamp(n) != self.file_stamps.get(n)]
        for n in out: self.load_list(n)
        if out: self.load_values()
        return out

    def rules(self): return lists.Rules(self.definitions, [self.label(c) for c in self.cameras])

    def to_check(self):
        """How many items in each list look wrong: {file: number}"""
        r = self.rules(); out = {n: sum(bool(r.problems(n, e, d)) for e in getattr(self, n)) for n in LISTS for d in [lists.doubles(getattr(self, n))]}; return {n: x for n, x in out.items() if x}

    # ---- presets -------------------------------------------------------------
    def field_label(self, k):
        """The name a field has on screen, unless two fields share it."""
        names = {**{f.id: f.label for f in fl.BUILTIN}, **{str(e.get("id") or f"my:{e.get('tag')}"): str(e["label"]) for e in self.fields if e.get("label")}}; n = names.get(k, k)
        return n if [x.lower() for x in names.values()].count(n.lower()) == 1 and "=" not in n else k

    def field_id(self, name):
        n = name.strip().lower(); ids = [str(e.get("id") or f"my:{e.get('tag')}") for e in self.fields] + [f.id for f in fl.BUILTIN]
        return next((k for k in ids if k.lower() == n), None) or next((k for k in ids if self.field_label(k).lower() == n), None) or next((f.id for f in fl.BUILTIN if f.label.lower() == n), None)

    def _stamp(self, kind):
        try: s = (PRESETS / pf.FILES[kind]).stat(); return s.st_size, s.st_mtime_ns
        except OSError: return None

    def _read_presets(self, kind):
        p = PRESETS / pf.FILES[kind]; self.broken.pop(kind, None)
        try: return pf.read(p)
        except FileNotFoundError: return pf.NOTES[kind], None
        except UnicodeDecodeError: self.broken[kind] = f"{p.name}: save it with the encoding UTF-8"
        except OSError as e: self.broken[kind] = f"{p.name}: {e.strerror or e}"
        return pf.NOTES[kind], None

    def load_presets(self):
        self.warnings = []
        for kind in pf.FILES:
            self.stamps[kind] = self._stamp(kind); self.notes[kind], got = self._read_presets(kind); name = pf.FILES[kind]
            if got is None: self.raw[kind] = None; setattr(self, kind, copy.deepcopy(STARTERS[kind])); continue
            self.raw[kind] = dict(got)
            if kind == "presets":
                out = {}
                for n, t in got.items(): out[n], bad = pf.text_to_fields(t, self.field_id); self.warnings += [f"{name}, [{n}]: {b}" for b in bad]
                self.presets = out
            else:
                if kind == "filenames": got = {n: " ".join(t.split("\n")).strip() for n, t in got.items()}
                self.warnings += [f"{name}, [{n}]: {b}" for n, t in got.items() for b in tp.problems(t, kind == "filenames")]
                setattr(self, kind, got)

    def presets_changed_outside(self):
        """Reads the preset files again if they were edited in another program."""
        if all(self._stamp(k) == self.stamps.get(k) for k in pf.FILES): return False
        self.load_presets(); return True

    def save_presets(self, kind, new, old=None):
        """Writes what is different from old (what the user started from). Edits made to the file in the meantime are kept."""
        old = getattr(self, kind) if old is None else old; first = self.raw.get(kind) is None; note, raw = self._read_presets(kind)
        if kind in self.broken: raise Problem(f"Not saved: {self.broken[kind]}")
        as_text = (lambda v: pf.fields_to_text(v, self.field_label)) if kind == "presets" else str
        if raw is None: raw = {n: as_text(v) for n, v in (old if first else {}).items()}
        for n in [n for n in old if n not in new]: raw.pop(n, None)
        for n, v in new.items():
            if n not in raw or old.get(n) != v: raw[n] = as_text(v)
        order = [n for n in new if n in raw]; raw = {**{n: raw[n] for n in order}, **raw}
        try: write_text(PRESETS / pf.FILES[kind], pf.write(note, raw))
        except OSError as e: raise Problem(f"Could not save {pf.FILES[kind]} in {PRESETS}:\n{e.strerror or e}")
        self.load_presets()

    def _chosen(self, kind, key, starters):
        """The text of the preset in use. If it was deleted, the first one takes over."""
        have = getattr(self, kind); return have.get(self.settings[key]) or next((t for t in have.values() if t), "") or next(iter(starters.values()))

    def description(self): return self._chosen("descriptions", "description_preset", tp.DESCRIPTIONS)
    def file_name(self): return self._chosen("filenames", "file_name_preset", tp.FILENAMES)

    def from_older(self, got):
        """Moves presets from version 1.2 and older into the text files."""
        old = DATA / "presets.json"; mine = {}
        if old.exists():
            try: mine = {pf.clean_name(k): v for k, v in json.loads(old.read_text(encoding="utf-8-sig")).items() if isinstance(v, dict)}
            except (ValueError, OSError, AttributeError): self.warnings.append("presets.json has a typing mistake, so its presets were not moved to the new file"); return
        if any(k in got for k in ("description_template", "name_template", "my_description_templates", "my_name_templates")):
            for kind, key, own, cur, was in (("descriptions", "description_preset", "my_description_templates", "description_template", ""), ("filenames", "file_name_preset", "my_name_templates", "name_template", "#YY#_#MM#_#DD#_#ORD#")):
                have = dict(getattr(self, kind)); have.update({pf.clean_name(k): str(v).strip("\n") for k, v in (got.get(own) if isinstance(got.get(own), dict) else {}).items()}); t = got.get(cur)
                if isinstance(t, str) and t.strip() and t != was:
                    n = next((n for n, x in have.items() if x == t.strip("\n")), None)
                    if not n: n = "My own text"; have[n] = t.strip("\n")
                    self.settings[key] = n
                if have != getattr(self, kind): self.save_presets(kind, have)
            self.save("settings")
        if mine: self.save_presets("presets", {**self.presets, **mine})
        if old.exists():
            if all(self.presets.get(k) is not None for k in mine): old.unlink()

    def save(self, name):
        if name in SPLIT: name = SPLIT[name]
        self.index.pop(name, None)
        if name == "values":
            for n in SPLIT.values(): self.save(n)
            for k, d in SHARED.items(): self.definitions[d] = list(self.values.get(k, {}).get("options", self.definitions[d]))
            if self.definitions != self.base["definitions"]: self.save("definitions")
        if name in SPLIT.values():
            k = next(k for k, n in SPLIT.items() if n == name); v = self.values.get(k, {"options": [], "favorites": []}); had = {e["name"]: e for e in getattr(self, f"_{name}")}
            obj = [{**had.get(x, {"name": x}), "favorite": x in v["favorites"]} for x in dict.fromkeys(map(str, v["options"] + v["favorites"]))]
            if obj == self.base.get(name) and self.file_stamp(name) and name not in self.broken: return
        elif name == "values": obj = {k: {"favorites": v["favorites"]} if k in SHARED else v for k, v in self.values.items() if k not in SPLIT}
        else: obj = getattr(self, name)
        if name in self.base and name not in self.broken and (now := self.file_stamp(name)) and now != self.file_stamps.get(name):      # edited elsewhere in the meantime: keep both changes
            self.load_and_merge(name, obj); return
        self._write(name, obj)

    def load_and_merge(self, name, obj):
        """Saves obj, together with what someone changed in the file since it was read."""
        base, values = self.base[name], self.values; self.load_list(name)
        if name not in self.broken:
            key = (lambda e: str(e.get("id") or e.get("tag"))) if name == "fields" else lambda e: self.label(e).lower()
            obj = lists.merge(base, obj, self.base[name], key)
        if name == "values": self.values = {**obj, **{k: values.get(k, {"options": [], "favorites": []}) for k in (*SPLIT, *SHARED)}}
        elif name in SPLIT.values(): k = next(k for k, n in SPLIT.items() if n == name); self.values[k] = {"options": [e["name"] for e in obj], "favorites": [e["name"] for e in obj if e.get("favorite")]}
        else: setattr(self, name, obj)
        self._write(name, obj)

    def _write(self, name, obj):
        if name in self.broken:    # never overwrite a file the user is half-way through editing
            raise Problem(f"Not saved, because the file has a typing mistake:\n{self.broken[name]}\n\n"
                          "Fix it in a text editor, then save again.")
        try:
            write_text(DATA / f"{name}.json", dump(obj + self.nameless.get(name, []) if isinstance(obj, list) else obj))
        except OSError as e:
            raise Problem(f"Could not save {name}.json in {DATA}:\n{e.strerror or e}")
        self.file_stamps[name] = self.file_stamp(name); self.base[name] = copy.deepcopy(obj)
        if name in SPLIT.values(): setattr(self, f"_{name}", copy.deepcopy(obj))

    def create_missing(self):
        old = {k: v for k, v in self.old_values.items() if v}       # these lists move out of values.json: first their own files, then values.json without them
        for n in FILES + ("settings",) + tuple(SPLIT.values()):
            if not (DATA / f"{n}.json").exists() and n not in ("values",): self.save(n)
        if old and "values" not in self.broken: self.save("values")
        elif not (DATA / "values.json").exists(): self.save("values")
        for kind in pf.FILES:
            if self._stamp(kind) is None: self.save_presets(kind, getattr(self, kind))

    def add_new_items(self):
        """Adds what is new in the starter lists to lists from an older version, once."""
        if self.settings["lists_version"] < 4: self.one_mount()
        if self.settings["lists_version"] < 3: self.to_version_2()
        news = json.loads((DEFAULTS / "news.json").read_text(encoding="utf-8")); last = max(map(int, news))
        if self.settings["lists_version"] >= last: return
        for k in sorted(news, key=int):
            for n, items in news[k].items() if int(k) > self.settings["lists_version"] else ():
                if n == "definitions": self.more_choices(items); continue
                new = [e for e in items if not self.known_as(n, e)]
                if new and n not in self.broken: getattr(self, n).extend(new); self.save(n)
        if self.settings["lists_version"] < 4 and "values" not in self.broken: self.save("values")          # without the choices that are in definitions.json now
        self.settings["lists_version"] = last; self.save("settings")

    def known_as(self, listname, e):
        """The item in your list that is the same as e, also if it has its older name or one of its other names there."""
        was = [o for o, now in RENAMED.get(listname, {}).items() if now == self.label(e)]
        return next((x for t in [self.label(e), *was, *(join(e.get("make"), a) for a in lists.words(e.get("nickname")))] if (x := self.find(listname, t))), None)

    def more_choices(self, new):
        """Adds what is missing to the definitions. new has the same shape as definitions.json."""
        was = copy.deepcopy(self.definitions)
        for k, v in new.items():
            have = self.definitions[k]
            for x in v:
                if isinstance(x, str): x.lower() in map(str.lower, have) or have.append(x); continue
                e = next((e for e in have if e["name"].lower() == x["name"].lower()), None)
                if not e: have.append(copy.deepcopy(x))
                elif x.get("mounts"): e["mounts"] = list(dict.fromkeys(as_list(e.get("mounts")) + x["mounts"]))
        if self.definitions != was and "definitions" not in self.broken: self.save("definitions")
        self.load_values()

    def one_mount(self):
        """Minolta A and Sony A are the same mount. Since version 2.0.2 it has one name."""
        new = "Minolta/Sony A"; d = self.definitions; had = {n: copy.deepcopy(getattr(self, n)) for n in ("definitions", "cameras", "lenses")}
        def one(e, k):
            v = as_list(e.get(k))
            if {"minolta a", "sony a"} & {x.lower() for x in v}: v = list(dict.fromkeys(new if x.lower() in ("minolta a", "sony a") else x for x in v)); e[k] = v if isinstance(e[k], list) and (len(v) > 1 or k != "mount") else v[0]
        old = [m for m in d["mounts"] if str(m["name"]).lower() in ("minolta a", "sony a")]
        if old:
            m = next((m for m in d["mounts"] if m["name"] == new), None)
            if not m: m = old[0]; m["name"] = new
            m["also_takes"] = as_list(m.get("also_takes")) + [x for o in old if o is not m for x in as_list(o.get("also_takes"))]; d["mounts"] = [x for x in d["mounts"] if x is m or not any(x is o for o in old)]
        for m in d["mounts"]:
            one(m, "also_takes")
            if m["name"] == new: m["also_takes"] = [x for x in as_list(m.get("also_takes")) if x != new]
        for e in d["camera_brands"] + d["lens_brands"]: one(e, "mounts")
        for e in self.cameras + self.lenses: one(e, "mount"); one(e, "adapts")
        for e in self.cameras:
            if new in as_list(e.get("mount")) and new in as_list(e.get("adapts")): e["adapts"] = [x for x in as_list(e["adapts"]) if x != new]
        for n, was in had.items():
            if getattr(self, n) != was and n not in self.broken: self.save(n)

    def to_version_2(self):
        """Lists from version 1.x: film tags, and what the definitions now say instead of every single camera."""
        r = self.rules(); start = {self.label(e).lower(): e for e in json.loads((DEFAULTS / "films.json").read_text(encoding="utf-8"))}; had = copy.deepcopy((self.films, self.cameras, self.definitions))
        for i, e in enumerate(self.films):
            s = start.get(self.label(e).lower())
            if "tags" not in e: f = {k: v for k, v in e.items() if k != "favorite"}; self.films[i] = {**f, "tags": list(s["tags"]) if s else lists.tags_of(e), "favorite": bool(e.get("favorite"))}
        for e in self.cameras:
            if (a := lists.as_list(e.get("adapts"))) and {x.lower() for x in a} <= {x.lower() for x in r.takes(e.get("mount"))}: e["adapts"] = []
        for n, k in (("cameras", "camera_brands"), ("lenses", "lens_brands")):       # brands you added yourself, with the mounts you gave them
            for e in getattr(self, n):
                b = next((b for b in self.definitions[k] if b["name"].lower() == e.get("make", "").lower()), None); new = b is None or b.get("mine")
                if not e.get("make") or not new: continue
                if b is None: b = {"name": e["make"], "mounts": [], "mine": True}; self.definitions[k].append(b)
                for m in lists.as_list(e.get("mount")):
                    if m not in b["mounts"] and m != lists.FIXED: b["mounts"].append(m)
        for k in ("camera_brands", "lens_brands"): [b.pop("mine", None) for b in self.definitions[k]]
        for n, was in zip(("films", "cameras", "definitions"), had):
            if getattr(self, n) != was and n not in self.broken: self.save(n)

    # ---- lists -------------------------------------------------------------
    @staticmethod
    def label(e):
        return join(e.get("make", ""), e.get("name", ""))

    def find(self, listname, text, exact=False):
        """The entry with this name, or else the one that is also known as this. Uses an index, so long lists stay quick."""
        es = getattr(self, listname); key = " ".join((text or "").split()).lower(); have = self.index.get(listname)
        if not key: return None
        for again in (0, 1):
            if again or not have or have[0] is not es or have[1] != len(es):
                names, other = {}, {}
                for e in es: names.setdefault(self.label(e).lower(), e)
                for e in es:
                    for a in lists.words(e.get("nickname")): a = loose(join(e.get("make"), a)); other[a] = e if other.get(a, e) is e else None      # None: two items share this other name
                for was, now in RENAMED.get(listname, {}).items():
                    if now.lower() in names: other.setdefault(loose(was), names[now.lower()])
                have = self.index[listname] = (es, len(es), names, other)
            e = have[2].get(key)
            if not e: return None if exact else have[3].get(loose(key))
            if self.label(e).lower() == key: return e      # otherwise it was renamed: make the index again

    def split(self, listname, text):
        """'Nikon F3' -> ('Nikon', 'F3')"""
        text = " ".join(text.split())
        e = self.find(listname, text) or (self.find("cameras", text) if listname == "scanners" else None)
        if e and self.label(e).lower() == text.lower():
            return str(e.get("make", "")), str(e["name"])
        if e and text.lower().startswith(str(e.get("make", "")).lower() + " "): return str(e["make"]), text[len(e["make"]) + 1:]      # one of its other names: that is what was typed, so it stays
        makes = sorted({str(e.get("make", "")) for l in LISTS for e in getattr(self, l)} - {""},
                       key=len, reverse=True)
        for m in makes:
            if text.lower().startswith(m.lower() + " "):
                return m, text[len(m) + 1:]
        a, _, b = text.partition(" ")
        return (a, b) if b else ("", text)

    def also_takes(self, mount):
        """Other mounts that fit with the usual adapter, from definitions.json."""
        want = [m.lower() for m in as_list(mount)]; return [x for e in self.definitions["mounts"] if str(e["name"]).lower() in want for x in as_list(e.get("also_takes"))] if want else []

    def lens_fits(self, lens, cam):
        """True if the lens mounts on the camera without an unlisted adapter."""
        if not cam:
            return True
        if self.label(cam) in as_list(lens.get("fits_cameras")):
            return True
        if "Fixed" in as_list(lens.get("mount")) or "Fixed" in as_list(cam.get("mount")):
            return False       # built-in lenses belong only to the cameras they name
        mounts = as_list(cam.get("mount")) + as_list(cam.get("adapts")) + self.also_takes(cam.get("mount"))
        if not mounts or not lens.get("mount"):
            return True
        return bool(set(m.lower() for m in as_list(lens["mount"])) & set(m.lower() for m in mounts))


as_list = lists.as_list
loose = lambda t: " ".join(str(t).replace("-", " ").split()).lower()


def join(make, name):
    make, name = str(make or "").strip(), str(name or "").strip()
    # cameras often repeat the brand: "NIKON CORPORATION" + "NIKON Z 6"
    if not make or name.lower() == make.lower() or (name.lower() + " ").startswith((make.lower() + " ", make.lower().split()[0] + " ")):
        return name or make
    return f"{make} {name}".strip()


import fields as fl      # at the end, because fields.py needs join() from here
