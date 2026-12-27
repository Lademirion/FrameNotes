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
                Col("adapts", "Also takes", "mounts", hint="Only what this camera takes besides the usual for its mount", table=False), Col("nickname", "Also known as", hint="For searching. Separate several with commas", table=False), Col("series", "Series", hint="Empty: made from the name", table=False)],
    "lenses": [Col("make", "Brand", "brand", "lens_brands"), Col("name", "Lens"), Col("mount", "Lens mount", "mounts", "lens_brands"), Col("fits_cameras", "Built into", "cameras", table=False), Col("series", "Series", hint="Empty: made from the name", table=False)],
    "films": [Col("make", "Brand", "brand"), Col("name", "Film"), Col("iso", "ISO", "number"), Col("process", "Process", "choice", "film_processes"), Col("tags", "Tags", "words", hint="Separate several with commas"), Col("nickname", "Also known as", hint="Other names in your photos. Separate several with commas", table=False), Col("series", "Series", hint="Empty: made from the name", table=False)],
    "scanners": [Col("make", "Brand", "brand"), Col("name", "Model"), Col("type", "Type", "choice", "scanner_types"), Col("series", "Series", hint="Empty: made from the name", table=False)],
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
    if [k for k in m if k in b] != [k for k in b if k in m]: t = {**{k: t[k] for k in m if k in t}, **t}      # mine was rearranged: keep that order
    return [m[k] if k in m and m[k] != b.get(k) else e for k, e in t.items() if k in m or k not in b] + [e for k, e in m.items() if k not in t and (k not in b or e != b[k])]


# ---- the order of a list ------------------------------------------------------
ORDERS = {"own": "My order", "name": "Alphabetical", "series": "By series"}


def natural(t):
    """For sorting: X-300 before X-1000, and XD 5 next to XD-5."""
    return [(0, int(x), "") if x.isdecimal() else (1, 0, x) for x in re.split(r"(\d+)", re.sub(r"[-_\s]+", " ", str(t)).strip().lower()) if x.strip()]


def all_series(es):
    """{id of the item: series}. Its own "series", or else what stands before the first number: SR-T 101 -> SR-T, XD-5 -> XD, MD 50mm -> MD.
    A name without a number joins a series of its brand that it starts with (XG-M -> XG), or else goes by its first word."""
    out, known, rest = {}, {}, []
    for e in es:
        own = str(e.get("series") or "").strip(); name = re.sub(r"^new\s+", "", str(e.get("name") or "").strip(), flags=re.I); m = re.search(r"\d", name)
        if own or m: out[id(e)] = s = own or name[:m.start()].strip(" -_/("); s and known.setdefault(low(e.get("make")), {}).setdefault(low(s), s)
        else: rest.append((e, name))
    for e, name in rest:
        n = low(name); fits = [s for k, s in known.get(low(e.get("make")), {}).items() if n == k or n.startswith(k) and not n[len(k)].isalnum()]; out[id(e)] = max(fits, key=len, default=name.split(" ")[0])
    return out


def ordered(es, how):
    """The items in the order someone chose. Items without a series come last."""
    if how == "name": return sorted(es, key=lambda e: natural(e.get("name")))
    if how == "series": s = all_series(es); return sorted(es, key=lambda e: (not s[id(e)], natural(s[id(e)]), natural(e.get("name"))))
    return list(es)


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


# ---- comparing with the lists that come with the program ----------------------
class Tip:
    """One thing that is different in the included lists. kind: add, rename, fill or differ. do(data) makes the change."""
    def __init__(self, kind, where, item, mine, theirs, do): self.kind, self.where, self.item, self.mine, self.theirs, self.do, self.on = kind, where, item, mine, theirs, do, kind != "differ"


def compare(mine, theirs, renamed, label, rename):
    """What the included lists (theirs) have that yours don't. Both: {list: [items]}. rename(list, old, new) makes other lists follow."""
    out = []; show = lambda v: ", ".join(as_list(v)); same = lambda a, b: sorted(map(low, as_list(a))) == sorted(map(low, as_list(b))); loose = lambda t: low(str(t).replace("-", " "))
    summary = lambda n, e: "; ".join(show(e.get(c.key)) for c in COLS[n] if c.key not in ("make", "name", "series", "adapts", "nickname") and as_list(e.get(c.key)))
    def add(n, e, at_brand):
        def do():
            es = mine[n]; at = [i for i, x in enumerate(es) if low(x.get("make")) == low(e.get("make"))] if at_brand else []; es.insert(at[-1] + 1 if at else len(es), json.loads(json.dumps(e)))
        return do
    def put(e, k, v): return lambda: e.__setitem__(k, json.loads(json.dumps(v)))
    def become(n, olds, e, new):
        def do():
            es = mine[n]; have = next((x for x in es if low(label(x)) == low(label(new)) and x not in olds), None); fav = any(x.get("favorite") for x in olds + ([have] if have else [])); names = [label(x) for x in olds]
            if have: have["favorite"] = fav; gone = olds
            else: first, gone = olds[0], olds[1:]; own = {k: v for k, v in first.items() if k not in new}; first.clear(); first.update({**json.loads(json.dumps(new)), **own, "favorite": fav})
            es[:] = [x for x in es if not any(x is g for g in gone)]
            for o in names: rename(n, o, label(new))
        return do
    for n in ("cameras", "lenses", "films", "scanners"):
        if n not in theirs: continue
        by = {}; [by.setdefault(low(label(e)), e) for e in mine[n]]; inc = {low(label(e)) for e in theirs[n]}; alias = {}; every = {}
        for e in theirs[n]:
            for a in words(e.get("nickname")): every.setdefault(loose(f"{e.get('make')} {a}"), []).append(e)
        for e in mine[n]:
            if low(label(e)) in inc: continue
            for a in [label(e)] + [f"{e.get('make')} {a}" for a in words(e.get("nickname"))]: alias.setdefault(loose(a), e)
        for e in theirs[n]:
            lab = label(e); have = by.get(low(lab)); olds = [by[low(o)] for o, now in renamed.get(n, {}).items() if now == lab and low(o) in by]
            for a in [lab] + [f"{e.get('make')} {a}" for a in words(e.get("nickname"))]:
                x = alias.get(loose(a))
                if x and not any(x is o for o in olds) and len(every.get(loose(a), [e])) == 1: olds.append(x)
            if olds:
                joined = have is not None or len(olds) > 1; out.append(Tip("rename", n, lab, " and ".join(map(label, olds)), (f"joined into {lab}" if joined else lab) + f"  ({summary(n, e)})", become(n, olds, e, e)))
            if have is None:
                if not olds: out.append(Tip("add", n, lab, "", summary(n, e), add(n, e, True)))
                continue
            for c in COLS[n]:
                a, b = have.get(c.key), e.get(c.key)
                if c.key in ("make", "name", "series") or not as_list(b): continue
                if c.key == "nickname":
                    extra = [w for w in words(b) if low(w) not in map(low, words(a))]
                    if extra: v = ", ".join(words(a) + extra); out.append(Tip("fill", n, f"{lab}, {c.label.lower()}", show(a), v, put(have, "nickname", v)))
                elif c.key == "tags" and same(tags_of(have), b): continue           # it already gets these
                elif not as_list(a): out.append(Tip("fill", n, f"{lab}, {c.label.lower()}", "", show(b), put(have, c.key, b)))
                elif not same(a, b): out.append(Tip("differ", n, f"{lab}, {c.label.lower()}", show(a), show(b), put(have, c.key, b)))
    for n in TABLES:
        for e in theirs.get(n, ()):
            have = next((x for x in mine[n] if low(x["name"]) == low(e["name"])), None); k = "also_takes" if n == "mounts" else "mounts"
            if not have: out.append(Tip("add", n, e["name"], "", show(e.get(k)), add(n, e, False))); continue
            extra = [m for m in as_list(e.get(k)) if low(m) not in map(low, as_list(have.get(k)))]
            if extra: v = as_list(have.get(k)) + extra; out.append(Tip("fill", n, e["name"], show(have.get(k)), show(v), put(have, k, v)))
    for n in [k for k in theirs if k in CHOICES or k.startswith("v:")]:
        by = {low(x["name"]): x for x in mine.get(n, ())}
        for e in theirs[n] if n in mine else ():
            have = by.get(low(e["name"]))
            if not have: out.append(Tip("add", n, e["name"], "", "", add(n, e, False)))
            elif have["name"] != e["name"]: out.append(Tip("rename", n, e["name"], have["name"], e["name"], put(have, "name", e["name"])))
    return out
