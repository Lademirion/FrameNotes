# SPDX-License-Identifier: GPL-3.0-only
"""The lists of cameras, lenses, films and so on: which data an item has, what the definitions allow, and what looks wrong.
A list never has to be right. Mistakes are pointed out in the list editor, and the program works on with what is there."""
import json, re

FIXED = "Fixed"          # a lens that is part of the camera. Every brand can have those


class Col:
    """One piece of data. kind: text, words, brand, number, choice (from the definitions), mount, mounts, cameras."""
    def __init__(self, key, label, kind="text", of="", hint="", table=True): self.key, self.label, self.kind, self.of, self.hint, self.table = key, label, kind, of, hint, table


COLS = {
    "cameras": [Col("make", "Brand", "brand", "camera_brands"), Col("name", "Model"), Col("type", "Film or digital", "choice", "camera_types"), Col("film_format", "Film format", "choice", "film_formats"), Col("mount", "Lens mount", "mount", "camera_brands"),
                Col("adapts", "Also takes", "mounts", hint="Only what this camera takes besides the usual for its mount", table=False), Col("nickname", "Also known as", hint="Another name to search for, such as A7 IV", table=False)],
    "lenses": [Col("make", "Brand", "brand", "lens_brands"), Col("name", "Lens"), Col("mount", "Lens mount", "mounts", "lens_brands"), Col("fits_cameras", "Built into", "cameras", table=False)],
    "films": [Col("make", "Brand", "brand"), Col("name", "Film"), Col("iso", "ISO", "number"), Col("process", "Process", "choice", "film_processes"), Col("tags", "Tags", "words", hint="Separate several with commas")],
    "scanners": [Col("make", "Brand", "brand"), Col("name", "Model"), Col("type", "Type", "choice", "scanner_types")],
    "mounts": [Col("name", "Mount"), Col("also_takes", "Cameras with it also take", "mounts")],
    "camera_brands": [Col("name", "Brand"), Col("mounts", "Mounts on its cameras", "mounts")],
    "lens_brands": [Col("name", "Brand"), Col("mounts", "Mounts it makes lenses for", "mounts")],
}
ONE = {"cameras": "camera", "lenses": "lens", "films": "film stock", "scanners": "scanner", "mounts": "mount", "camera_brands": "camera brand", "lens_brands": "lens brand"}
TABLES = ("mounts", "camera_brands", "lens_brands")                        # parts of definitions.json with one item per line
CHOICES = ("film_formats", "film_processes", "scanner_types")              # parts that are plain lists of words
CAMERA_TYPES = ["film", "digital"]
ABOUT = ["What the drop-downs in the list editor offer, and what gets marked there as incompatible.", "mounts: also_takes lists other mounts that fit with the usual adapter.",
         "camera_brands and lens_brands: the mounts each brand makes. A built-in lens (Fixed) is always allowed.", "Nothing here stops you from writing something else in cameras.json or lenses.json."]

as_list = lambda v: [] if v in (None, "") else [str(x) for x in v if x not in (None, "")] if isinstance(v, list) else [str(v)]
low = lambda v: " ".join(str(v or "").split()).lower()


# ---- reading and writing the files -------------------------------------------
PLAIN = {"Expecting ',' delimiter": "a comma is probably missing just before this", "Expecting property name enclosed in double quotes": "a name in \"quotes\" was expected here", "Expecting value": "something is missing here, or a word has no \"quotes\"",
         "Expecting ':' delimiter": "a colon is missing here", "Extra data": "there is text after the last bracket", "Unterminated string starting at": "a closing \" is missing"}


def loads(text):
    """JSON, but a comma too many at the end of a list is fine."""
    try: return json.loads(text)
    except json.JSONDecodeError as first:
        try: return json.loads(re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[\]}])', lambda m: m[1] or "", text))
        except json.JSONDecodeError: raise first


def plain_error(e): return f"line {e.lineno}: {PLAIN.get(e.msg, e.msg)}"


def dump(obj):
    """JSON with one item per line, so the files are pleasant to edit by hand."""
    one = lambda o: json.dumps(o, ensure_ascii=False); many = lambda v, pad: "[\n" + ",\n".join(pad + one(o) for o in v) + "\n" + pad[:-2] + "]"
    if isinstance(obj, list): return many(obj, "  ") + "\n" if obj else "[\n]\n"
    return "{\n" + ",\n".join(f"  {one(k)}: {many(v, '    ') if isinstance(v, list) and (k == 'about' or v and all(isinstance(x, dict) for x in v)) else one(v)}" for k, v in obj.items()) + "\n}\n"


def clean(d):
    """definitions.json with everything in the shape the program expects. Returns it and what was left out."""
    out, bad = dict(d), []
    for k in TABLES:
        v = out.get(k); v = v if isinstance(v, list) else []; out[k] = [e for e in v if isinstance(e, dict) and str(e.get("name") or "").strip()]
        if len(out[k]) != len(v) or not isinstance(out.get(k), list): bad.append(k)
    for k in CHOICES: out[k] = as_list(out.get(k))
    return out, bad


def merge(base, mine, theirs, name):
    """Two people edited the same list: base is what both started from. Takes every change; mine wins where both changed the same item."""
    if isinstance(mine, dict) and isinstance(theirs, dict) and isinstance(base, dict): return {k: merge(base.get(k), mine.get(k), theirs.get(k), name) for k in [*theirs, *(k for k in mine if k not in theirs)] if not (k in base and (k not in mine or k not in theirs))}
    if not all(isinstance(x, list) and all(isinstance(e, dict) for e in x) for x in (base, mine, theirs)): return mine if mine != base else theirs
    def keyed(es):
        out, n = {}, {}
        for e in es: k = name(e); n[k] = n.get(k, 0) + 1; out[k, n[k]] = e
        return out
    b, m, t = keyed(base), keyed(mine), keyed(theirs)
    return [m[k] if k in m and m[k] != b.get(k) else e for k, e in t.items() if k in m or k not in b] + [e for k, e in m.items() if k not in t and (k not in b or e != b[k])]


# ---- film names as tags ------------------------------------------------------
def film_tag(make, name):
    """A tag for a film that has none of its own. A name that is only a code gets its brand: CineStill 800T."""
    return name if re.search(r"[^\W\d_]{3}", name) or not make else f"{make} {name}"


words = lambda v: [w for x in as_list(v) for w in (p.strip() for p in x.split(",")) if w]


def tags_of(e):
    """The tags of a film: its own, or else one made from the name."""
    make, name = str(e.get("make") or ""), str(e.get("name") or ""); return words(e.get("tags")) or ([film_tag(make, name)] if name else [])


# ---- what the definitions allow ----------------------------------------------
class Rules:
    def __init__(self, defs, cameras=()):
        self.mounts = {low(e["name"]): str(e["name"]) for e in defs["mounts"]}; self.mounts.setdefault(low(FIXED), FIXED)
        self.also = {low(e["name"]): as_list(e.get("also_takes")) for e in defs["mounts"]}
        self.brands = {k: {low(e["name"]): as_list(e.get("mounts")) for e in defs[k]} for k in ("camera_brands", "lens_brands")}
        self.names = {k: [str(e["name"]) for e in defs[k]] for k in ("camera_brands", "lens_brands")}
        self.choices = {**{k: list(defs[k]) for k in CHOICES}, "camera_types": CAMERA_TYPES}; self.cameras = {low(c) for c in cameras}

    def allowed(self, brands, make):
        """The mounts a brand can have, or None if the brand isn't known."""
        m = self.brands.get(brands, {}).get(low(make)); return None if m is None else list(dict.fromkeys(m + [FIXED]))

    def takes(self, mount):
        """Every mount a camera with this one takes, itself included."""
        return as_list(mount) + [x for m in as_list(mount) for x in self.also.get(low(m), [])]

    def problems(self, listname, e, twice=()):
        """[(what looks wrong, None or (button text, action, ...))]"""
        out, get = [], lambda k: str(e.get(k) or "").strip(); make = get("make"); kinds = {c.key: c for c in COLS.get(listname, ())}
        if not get("name"): return [("The name is empty.", None)]
        if low(f"{make} {get('name')}") in twice: out.append(("There is more than one with this name. Only the first is used.", None))
        for k, c in kinds.items():
            if c.kind == "choice":
                v = get(k); have = self.choices[c.of]
                if k == "type" and listname == "cameras" and low(v) not in CAMERA_TYPES: out.append(("Choose film or digital.", None))
                elif v and low(v) not in map(low, have) and not (k == "film_format" and get("type") == "digital"): out.append((f"“{v}” isn't one of the choices for {c.label.lower()}.", None if c.of == "camera_types" else (f"Add “{v}” to the choices", "choice", c.of, v)))
            elif c.kind == "number" and get(k) and not get(k).isdigit(): out.append((f"{c.label} should be a number.", None))
            elif c.kind in ("mount", "mounts"):
                vals = as_list(e.get(k)); strange = [m for m in vals if low(m) not in self.mounts]
                for m in strange: out.append((f"“{m}” isn't among the mounts.", (f"Add “{m}” to the mounts", "mount", m)))
                if not c.of: continue
                ok = self.allowed(c.of, make)
                if not vals: out.append(("No lens mount yet, so FrameNotes can't match lenses and cameras.", None))
                if ok is None and make: out.append((f"{make} isn't among the {'camera' if c.of == 'camera_brands' else 'lens'} brands.", (f"Add {make}", "brand", c.of, make, [m for m in vals if m != FIXED])))
                elif ok is not None:
                    for m in vals:
                        if m not in strange and low(m) not in map(low, ok): out.append((f"Incompatible: {make} has no {'cameras' if c.of == 'camera_brands' else 'lenses'} with {m}.", (f"Allow {m} for {make}", "allow", c.of, make, m)))
            elif c.kind == "cameras":
                fits = as_list(e.get(k))
                if low(FIXED) in map(low, as_list(e.get("mount"))) and not fits: out.append(("Choose the camera this lens is built into.", None))
                out += [(f"“{x}” isn't in the camera list.", None) for x in fits if low(x) not in self.cameras]
        return out


def doubles(es):
    """Names that occur more than once."""
    seen, out = set(), set()
    for e in es: k = low(f"{e.get('make') or ''} {e.get('name') or ''}"); (out if k in seen else seen).add(k)
    return out
