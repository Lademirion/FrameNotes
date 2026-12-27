# SPDX-License-Identifier: GPL-3.0-only
"""Text built from a photo's data: file names and descriptions. #FILM# becomes "CineStill 400D"."""
import os, re
from collections import defaultdict

# token -> (field id, what it is)
TOKENS = {"CAMERA": ("camera", "Camera"), "LENS": ("lens", "Lens"), "FILM": ("film", "Film stock"), "SCANNER": ("scanner", "Scanner"), "SCANLENS": ("scan_lens", "Scanner lens"),
          "ISO": ("iso", "ISO"), "APERTURE": ("aperture", "Aperture"), "SHUTTER": ("shutter", "Shutter speed"), "FOCAL": ("focal", "Focal length"), "ROLL": ("roll", "Roll ID"), "FRAME": ("frame", "Frame number"),
          "FORMAT": ("film_format", "Film format"), "PROCESS": ("process", "Process"), "DEVELOPER": ("developer", "Developer"), "LAB": ("lab", "Lab"), "PHOTOGRAPHER": ("photographer", "Photographer"),
          "TITLE": ("title", "Title"), "PLACE": ("place", "Place"), "CITY": ("city", "City"), "REGION": ("region", "Region"), "COUNTRY": ("country", "Country")}
DATES = {"YYYY": "Year, 4 numbers", "YY": "Year, 2 numbers", "MM": "Month", "DD": "Day", "HH": "Hour", "MIN": "Minute"}
NAMES = {"ORD": "Order: 01, 02, 03. Write #ORD3# for 001", "NAME": "The old file name"}
TOKEN = re.compile(r"#([A-Za-z]+)(\d?)#")

DESCRIPTIONS = {"Gear list": "Gear:\n#CAMERA#\n#LENS#\n#FILM#\n#SCANNER#",
                "Gear list with labels": "-----GEAR-----\nCamera: #CAMERA#\nLens: #LENS#\nFilm: #FILM#\nScanner: #SCANNER#",
                "One line": "Gear: #CAMERA#, #LENS#, #FILM#, #SCANNER#"}
FILENAMES = {"Date and order": "#YYYY#_#MM#_#DD#_#ORD#", "Date and order, short year": "#YY#_#MM#_#DD#_#ORD#", "Film, date and order": "#FILM#_#YYYY#-#MM#-#DD#_#ORD#", "Roll and frame": "#ROLL#_#FRAME#", "Date and old name": "#YYYY#-#MM#-#DD#_#NAME#"}


def problems(text, for_name):
    known = {*TOKENS, *DATES, *(NAMES if for_name else ())}
    out = [f"{m[0]} isn't a data box" + (" for descriptions" if m[1].upper() in NAMES else "") for m in TOKEN.finditer(text) if m[1].upper() not in known or m[2] and m[1].upper() != "ORD"]
    return out + (["The file name can't be empty"] if for_name and not text.strip() else [])


def used(text): return {TOKENS[m[1].upper()][0] for m in TOKEN.finditer(text) if m[1].upper() in TOKENS}


def value(token, get):
    """get(field id) -> text or None"""
    t = token.upper()
    if t in DATES:
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)(?: (\d\d):(\d\d))?", get("date") or "")
        return "" if not m else {"YYYY": m[1], "YY": m[1][2:], "MM": m[2], "DD": m[3], "HH": m[4] or "", "MIN": m[5] or ""}[t]
    return " ".join((get(TOKENS[t][0]) or "").split()) if t in TOKENS else ""


GAP = "\x01"


def close_gaps(s, sep): return re.sub(f"(?:{sep}){GAP}|{GAP}(?:{sep})|{GAP}", "", s)


def describe(text, get):
    """Fills in a description. Lines whose data is missing are left out; "" if there was no data at all."""
    out, found = [], False
    for line in text.replace("\r", "").split("\n"):
        vals = [value(m[1], get) for m in TOKEN.finditer(line)]
        if vals and not any(vals): continue
        found |= bool(vals); out.append(close_gaps(TOKEN.sub(lambda m: value(m[1], get) or GAP, line), r", | \| | - | \+ |/").rstrip())
    return "\n".join(out).strip() if found else ""


BAD = re.compile(r'[<>:"/\\|?*\x02-\x1f]')


def safe(s): return BAD.sub("-", re.sub(r"\bf/(?=\d)", "f", s))          # f/2.8 -> f2.8, 1/125 -> 1-125


def stem(text, get, old):
    """The file name without its ending. A \\0 marks where the order number goes."""
    def fill(m):
        t = m[1].upper(); return "\0" if t == "ORD" else safe(old if t == "NAME" else value(t, get)) or GAP
    s = close_gaps(BAD.sub("-", TOKEN.sub(fill, text)), r"[ _.\-]+").strip(" .")
    return (s + "_" if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", s) else s)[:150]


def rename_plan(text, photos, taken, renumber=False, restart=True):
    """photos: [(path, get)]. taken(folder) -> names already there. Returns {old path: new path} for those that change.

    A photo that already fits the template keeps its name, so writing it again doesn't rename it again.
    A raw file and a JPEG with the same name stay together."""
    units = defaultdict(list); natural = lambda s: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", s)]
    for p, get in photos: units[(os.path.dirname(p), os.path.splitext(os.path.basename(p))[0].lower())].append((p, get))
    first = lambda u, k: next((v for _, g in u if (v := g(k))), "")

    def when(item):
        u = item[1]; frame = first(u, "frame"); return first(u, "date") or "9999", int(frame) if frame.isdigit() else 10 ** 9, natural(os.path.basename(u[0][0]))
    m = re.search(r"#ORD(\d?)#", text, re.I); width = max(int(m[1]) if m and m[1] else 2, len(str(len(units)))); keeps_name = re.search("#NAME#", text, re.I)
    mine = {os.path.normcase(p) for p, _ in photos}; reserved, out, todo = {}, {}, []

    def names(folder):
        if folder not in reserved: reserved[folder] = {os.path.splitext(n)[0].lower() for n in taken(folder) if os.path.normcase(os.path.join(folder, n)) not in mine}
        return reserved[folder]
    for (folder, _), u in sorted(units.items(), key=when):
        old = os.path.splitext(os.path.basename(u[0][0]))[0]; get = lambda k, u=u: first(u, k); s = stem(text, get, old)
        if not s.strip("\0 _-."): continue                      # no data to build a name from
        if keeps_name: fits = re.fullmatch(re.escape(stem(re.sub("#NAME#", "\x02", text, flags=re.I).replace("\x02", "OLDNAME"), get, "")).replace("OLDNAME", ".+").replace("\0", r"\d+"), old, re.I)
        elif "\0" in s: fits = not renumber and re.fullmatch(re.escape(s).replace("\0", r"\d+"), old, re.I)
        else: fits = re.fullmatch(re.escape(s) + r"(_\d+)?", old, re.I)
        if fits and old.lower() not in names(folder): names(folder).add(old.lower())
        else: todo.append((folder, u, old, s))
    count = defaultdict(int)
    for folder, u, old, s in todo:
        have = names(folder); new, n = s, 1; k = (folder, s.lower()) if restart else folder
        while "\0" in new or new.lower() in have:
            if "\0" in s:
                count[k] += 1; new = s.replace("\0", f"{count[k]:0{width}d}")
            else: n += 1; new = f"{s}_{n}"
        have.add(new.lower())
        for p, _ in u:
            to = os.path.join(folder, new + os.path.splitext(p)[1])
            if to != p: out[p] = to
    return out
