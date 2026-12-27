# SPDX-License-Identifier: GPL-3.0-only
"""Presets as plain text files in data/presets: easy to read, edit, add to and delete from.

Everything above the first [name] is a note to the reader and is kept as it is."""
import re
from pathlib import Path

HEAD = re.compile(r"^\[(.+)\]\s*$")
FILES = {"presets": "field presets.txt", "descriptions": "descriptions.txt", "filenames": "file names.txt"}

HOW = """Each preset starts with its name in square brackets. Everything below it, up to the
next name, is the preset. Add, change or delete presets as you like, then save the file.
FrameNotes sees the change by itself. To get the starter presets back, delete this file
and start FrameNotes again.
"""
NOTES = {
    "descriptions": f"""DESCRIPTION PRESETS for FrameNotes
Choose which one to use under Settings > Names and descriptions.

{HOW}
Data boxes such as #CAMERA# are replaced by the photo's data. A line whose data is missing
is left out. A line of your own that starts with [ needs a \\ before it: \\[
Boxes: #CAMERA# #LENS# #FILM# #SCANNER# #SCANLENS# #ISO# #APERTURE# #SHUTTER# #FOCAL#
       #ROLL# #FRAME# #FORMAT# #PROCESS# #DEVELOPER# #LAB# #PHOTOGRAPHER# #TITLE#
       #PLACE# #CITY# #REGION# #COUNTRY# #YYYY# #YY# #MM# #DD# #HH# #MIN#
""",
    "filenames": f"""FILE NAME PRESETS for FrameNotes
Choose which one to use under Settings > Names and descriptions.

{HOW}
A file name preset is one line, without the ending (.jpg).
Boxes: #YYYY# year, 4 numbers   #YY# year, 2 numbers   #MM# month   #DD# day   #HH# hour   #MIN# minute
       #ORD# order 01, 02, 03   #ORD3# order 001, 002, 003   #NAME# the old file name
       and the same boxes as in descriptions.txt, for example #CAMERA# #FILM# #ROLL# #FRAME#
""",
    "presets": f"""FIELD PRESETS for FrameNotes
These fill in several fields at once. Choose one above the fields in the main window.

{HOW}
One field per line: the field's name as FrameNotes shows it, an equals sign, the value.
A longer text continues on the next line with 4 spaces in front. An example:

    [XD-5 with CineStill]
    Camera = Minolta XD-5
    Lens = Minolta MD 50mm f/1.7
    Film stock = CineStill 400D
    ISO = 400

(The example is moved in with spaces, so it doesn't count. Real presets start at the edge.)
""",
}


def read(path):
    """(the note at the top, {name: text})"""
    lines = path.read_text(encoding="utf-8-sig").splitlines(); note, out, name, body = [], {}, None, []

    def close():
        if name is not None: out[name] = "\n".join(x[1:] if x.startswith("\\[") else x for x in body).strip("\n")
    for x in lines:
        m = HEAD.match(x)
        if m: close(); name, body = m[1].strip(), []
        elif name is None: note.append(x)
        else: body.append(x.rstrip())
    close(); return "\n".join(note).rstrip("\n"), {k: v for k, v in out.items() if k}


def write(note, presets):
    """The text of a preset file."""
    out = [note.rstrip("\n"), ""]
    for n, t in presets.items(): out += [f"[{n}]", *("\\" + x if HEAD.match(x) or x.startswith("\\[") else x for x in t.strip("\n").split("\n")), ""]
    return "\n".join(out)


def clean_name(n): return " ".join(n.replace("[", "(").replace("]", ")").split())


# ---- field presets: "Camera = Nikon F3" -------------------------------------------------
def fields_to_text(vals, label):
    """label(field id) -> the name to write"""
    return "\n".join(f"{label(k)} = " + str(v).replace("\r", "").replace("\n", "\n    ") for k, v in vals.items())


def text_to_fields(text, find):
    """find(name) -> field id or None. Returns ({field id: value}, [mistakes])"""
    out, bad, last = {}, [], None
    for x in text.split("\n"):
        if not x.strip():
            if last: out[last] += "\n"
        elif x.startswith("    ") and last: out[last] += "\n" + x[4:]
        elif "=" in x:
            a, b = x.split("=", 1); last = find(a.strip())
            if last: out[last] = b.strip()
            else: bad.append(f"there is no field called “{a.strip()}”")
        else: last = None; bad.append(f"“{x.strip()}” needs an equals sign, such as ISO = 400")
    return {k: v.rstrip() for k, v in out.items()}, bad
