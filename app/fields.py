# SPDX-License-Identifier: GPL-3.0-only
"""What each field means and which metadata tags it reads and writes.

tags  : always written; the first one with a value is what is shown
also  : older copies of the same information, updated only if the file already has them
"""
import re
from dataclasses import dataclass, field as dfield
from datetime import datetime
from store import join

AE, SN = "XMP-AnalogExif:", "XMP-FrameNotes:"
MAIN, SCAN, DESC, EXPO, FILM, CAM, PLACE, OWN, OTHER = (
    "Photo", "Film and scanning", "Description and rights", "More exposure details", "More film details",
    "Camera and lens details", "Location", "My own fields", "Other data in these files")


@dataclass
class Field:
    id: str
    label: str
    group: str
    kind: str = "text"
    tags: list = dfield(default_factory=list)
    also: list = dfield(default_factory=list)
    list: str = ""             # name of a list in cameras/lenses/films/scanners/values
    film_only: bool = False
    hint: str = ""
    custom: bool = False


def F(*a, **k): return Field(*a, **k)

BUILTIN = [
 F("camera", "Camera", MAIN, "item", ["EXIF:Make", "EXIF:Model"], ["XMP-tiff:Make", "XMP-tiff:Model"], "cameras"),
 F("lens", "Lens", MAIN, "item", ["EXIF:LensMake", "EXIF:LensModel", "XMP-microsoft:LensManufacturer", "XMP-microsoft:LensModel"],   # the last two are for Windows Explorer
   ["XMP-exifEX:LensMake", "XMP-exifEX:LensModel", "XMP-aux:Lens"], "lenses"),
 F("iso", "ISO", MAIN, "iso", ["EXIF:ISO"], ["XMP-exif:ISO"], "iso", hint="The speed you shot at"),
 F("aperture", "Aperture", MAIN, "fnumber", ["EXIF:FNumber"],
   ["EXIF:ApertureValue", "XMP-exif:FNumber", "XMP-exif:ApertureValue"], "aperture", hint="f/2.8"),
 F("shutter", "Shutter speed", MAIN, "exposure", ["EXIF:ExposureTime"],
   ["EXIF:ShutterSpeedValue", "XMP-exif:ExposureTime", "XMP-exif:ShutterSpeedValue"], "shutter", hint="1/125"),
 F("date", "Date taken", MAIN, "date", ["EXIF:DateTimeOriginal"],
   ["XMP-exif:DateTimeOriginal", "XMP-photoshop:DateCreated", "IPTC:DateCreated", "IPTC:TimeCreated"],
   hint="1998-07-24 or 1998-07-24 15:30"),
 F("photographer", "Photographer", MAIN, "names", ["EXIF:Artist", "XMP-dc:Creator"],
   ["IPTC:By-line", "XMP-tiff:Artist", "EXIF:XPAuthor"], "photographer"),
 F("notes", "Notes", MAIN, "long", ["EXIF:UserComment"], ["XMP-exif:UserComment", "EXIF:XPComment"]),
 F("gps", "GPS position", MAIN, "gps", ["EXIF:GPSLatitude"], ["XMP-exif:GPSLatitude"],
   hint="59.3293, 18.0686 or a Google Maps link"),

 F("film", "Film stock", SCAN, "named", [AE+"Film", AE+"FilmMaker"], [], "films", True),
 F("scanner", "Scanner", SCAN, "named", [AE+"Scanner", AE+"ScannerMaker"], [], "scanners", True, hint="A scanner or a digital camera"),
 F("scan_lens", "Scanner lens", SCAN, "named", [SN+"ScannerLens", SN+"ScannerLensMaker"], [], "lenses", True, hint="When scanned with a camera"),

 F("title", "Title", DESC, "text", ["XMP-dc:Title"], ["IPTC:ObjectName", "EXIF:XPTitle"]),
 F("description", "Description", DESC, "long", ["XMP-dc:Description"],      # what Flickr reads first. EXIF:ImageDescription is only read: Windows shows it as Subject
   ["EXIF:ImageDescription", "IPTC:Caption-Abstract", "XMP-tiff:ImageDescription"]),
 F("keywords", "Keywords", DESC, "words", ["XMP-dc:Subject", "IPTC:Keywords"], ["EXIF:XPKeywords", "XMP-digiKam:TagsList", "XMP-lr:HierarchicalSubject"], "keywords",
   hint="Separate with commas"),
 F("rating", "Rating (0-5)", DESC, "rating", ["XMP-xmp:Rating"], ["EXIF:Rating"], "rating"),
 F("copyright", "Copyright", DESC, "text", ["EXIF:Copyright", "XMP-dc:Rights"], ["IPTC:CopyrightNotice"], "copyright"),
 F("credit", "Credit line", DESC, "text", ["XMP-photoshop:Credit"], ["IPTC:Credit"]),

 F("focal", "Focal length (mm)", EXPO, "mm", ["EXIF:FocalLength"], ["XMP-exif:FocalLength"], "focal"),
 F("focal35", "35mm equivalent (mm)", EXPO, "mm", ["EXIF:FocalLengthIn35mmFormat"], ["XMP-exif:FocalLengthIn35mmFormat"], "focal"),
 F("max_aperture", "Widest aperture", EXPO, "fnumber", ["EXIF:MaxApertureValue"], ["XMP-exif:MaxApertureValue"], "aperture"),
 F("compensation", "Exposure comp. (EV)", EXPO, "ev", ["EXIF:ExposureCompensation"], ["XMP-exif:ExposureCompensation"], "compensation"),
 F("program", "Exposure program", EXPO, "enum", ["EXIF:ExposureProgram"], ["XMP-exif:ExposureProgram"], "exposure_program"),
 F("metering", "Metering", EXPO, "enum", ["EXIF:MeteringMode"], ["XMP-exif:MeteringMode"], "metering"),
 F("flash", "Flash", EXPO, "enum", ["EXIF:Flash"], [], "flash"),
 F("light", "Light source", EXPO, "enum", ["EXIF:LightSource"], ["XMP-exif:LightSource"], "light_source"),
 F("distance", "Subject distance (m)", EXPO, "metres", ["EXIF:SubjectDistance"], ["XMP-exif:SubjectDistance"]),
 F("filter", "Lens filter", EXPO, "text", [AE+"Filter"], [], "filter"),

 F("roll", "Roll ID", FILM, "text", [AE+"RollId"], [], "", True),
 F("frame", "Frame number", FILM, "int", [AE+"ExposureNumber"], [], "", True),
 F("film_format", "Film format", FILM, "text", [AE+"FilmType"], [], "film_format", True),
 F("process", "Process", FILM, "text", [AE+"DevelopProcess"], [], "process", True),
 F("developer", "Developer", FILM, "text", [AE+"Developer"], [], "developer", True),
 F("dilution", "Dilution", FILM, "text", [AE+"DeveloperDilution"], [], "dilution", True),
 F("dev_time", "Development time", FILM, "text", [AE+"DevelopTime"], [], "", True),
 F("lab", "Lab", FILM, "text", [AE+"Lab"], [], "lab", True),
 F("scan_software", "Scanning software", FILM, "text", [AE+"ScannerSoftware"], [], "scan_software", True),
 F("scan_date", "Date scanned", FILM, "date", ["EXIF:CreateDate"], ["XMP-xmp:CreateDate", "XMP-exif:DateTimeDigitized"]),
 F("source", "Image source", FILM, "enum", ["EXIF:FileSource"], ["XMP-exif:FileSource"], "file_source"),

 F("body_serial", "Camera serial no.", CAM, "text", ["EXIF:SerialNumber"], ["XMP-exifEX:SerialNumber", "XMP-aux:SerialNumber"]),
 F("lens_serial", "Lens serial no.", CAM, "text", ["EXIF:LensSerialNumber"], ["XMP-exifEX:LensSerialNumber"]),
 F("owner", "Camera owner", CAM, "text", ["EXIF:OwnerName"], ["XMP-aux:OwnerName", "XMP-exifEX:OwnerName"], "photographer"),
 F("software", "Software", CAM, "text", ["EXIF:Software"], []),

 F("altitude", "Altitude (m)", PLACE, "altitude", ["EXIF:GPSAltitude"], ["XMP-exif:GPSAltitude"]),
 F("place", "Place", PLACE, "text", ["XMP-iptcCore:Location"], ["IPTC:Sub-location"]),
 F("city", "City", PLACE, "text", ["XMP-photoshop:City"], ["IPTC:City"]),
 F("region", "Region", PLACE, "text", ["XMP-photoshop:State"], ["IPTC:Province-State"]),
 F("country", "Country", PLACE, "text", ["XMP-photoshop:Country"], ["IPTC:Country-PrimaryLocationName"]),
]
BY_ID = {f.id: f for f in BUILTIN}

# Tags that describe how the picture is stored. Changing them can make a file unreadable or look wrong.
TECHNICAL = re.compile(r":(CodedCharacterSet|EnvelopeRecordVersion|ApplicationRecordVersion|Image(Width|Height|SourceData|Size)|Exif(Image\w+|Version|ByteOrder)|BitsPerSample|Compress\w+|"
    r"Photometric\w+|Strip\w+|RowsPerStrip|SamplesPerPixel|SampleFormat|Planar\w+|Predictor|Tile\w+|ColorMap|ExtraSamples|"
    r"(Old)?SubfileType|FillOrder|JPEG\w+|JpgFrom\w+|Jpeg\w+|Thumbnail\w+|Preview\w+|OtherImage\w*|YCbCr\w+|ReferenceBlackWhite|"
    r"TransferFunction|ICC_?Profile\w*|IPTC-NAA|ApplicationNotes|PhotoshopSettings|MakerNote\w*|Padding|OffsetSchema|Interop\w+|"
    r"FlashpixVersion|ComponentsConfiguration|GPSVersionID|GPS(Latitude|Longitude|Altitude)Ref|InkSet|SubIFD\w*|EXIF|SEAL|PrintIM|"
    r"XMPToolkit|(Coded|Envelope|ApplicationRecord)\w*|MinSampleValue|MaxSampleValue|HalftoneHints|DNG\w+|Orientation|ColorSpace|"
    r"SubSecTime\w*|OffsetTime\w*|CurrentIPTCDigest|PageNumber|[XY]Resolution|ResolutionUnit|ModifyDate|MetadataDate|WhitePoint|PrimaryChromaticities|GPSMapDatum|DescriptionBlock|Flash(Fired|Function|Mode|RedEyeMode|Return))$", re.I)
SHOWN_SPACES = re.compile(r"^(EXIF|IPTC|XMP-(dc|xmp|xmpRights|photoshop|tiff|exif|exifEX|aux|iptcCore|iptcExt|AnalogExif|FrameNotes|lr|"
                          r"microsoft|MicrosoftPhoto|pdf|cc|plus)):")


def custom_field(e):
    return Field(e["id"], str(e.get("label") or e["id"]), OWN, "text", [str(e["tag"])], [], str(e.get("list", "")), custom=True)


def tag_name(label):
    """'Push / pull' -> 'PushPull'"""
    import unicodedata
    s = unicodedata.normalize("NFKD", label.replace("ø", "o").replace("Ø", "O").replace("ß", "ss")).encode("ascii", "ignore").decode()
    s = "".join(w[:1].upper() + w[1:] for w in re.split(r"[^A-Za-z0-9]+", s) if w)
    return ("Field" + s if s[:1].isdigit() else s)[:60]


# ---- reading ---------------------------------------------------------------
def first(meta, tags):
    for t in tags:
        v = meta.get(t)
        if v not in (None, "", []):
            return v


def txt(v):
    return "; ".join(map(str, v)) if isinstance(v, list) else str(v).strip()


# ---- keywords: the same list lives in several places ------------------------
TREES = {"XMP-digiKam:TagsList": "/", "XMP-lr:HierarchicalSubject": "|"}      # lists that can hold tags within tags


def words_of(meta, tag):
    v = meta.get(tag); v = v if isinstance(v, list) else [] if v in (None, "") else re.split(";", str(v)); return [w for w in (str(x).strip() for x in v) if w]


def read_words(meta):
    """Subject and the older IPTC list together, so nothing another program added gets lost. The other lists only if those are empty."""
    out = words_of(meta, "XMP-dc:Subject"); low = [w.lower() for w in out]
    for w in words_of(meta, "IPTC:Keywords"):
        if w.lower() not in low and not (len(w.encode()) >= 60 and any(x.startswith(w.lower()) for x in low)): out.append(w); low.append(w.lower())      # long ones may have been cut off there
    for t, sep in TREES.items(): out = out or list(dict.fromkeys(p.strip() for w in words_of(meta, t) for p in w.split(sep) if p.strip()))
    return out or words_of(meta, "EXIF:XPKeywords")


def word_tags(value, meta, side=False):
    """Writes the keywords everywhere other programs look. IPTC doesn't exist in .xmp files, there Immich reads TagsList."""
    words = [w.strip() for w in (value or "").split(",") if w.strip()]; low = {w.lower() for w in words}; out = []
    for t in ["XMP-dc:Subject"] if side else ["XMP-dc:Subject", "IPTC:Keywords"]: out += [(t, w) for w in words] or [(t, "")]
    for t, sep in TREES.items():
        old = words_of(meta, t)
        if not old and not (side and sep == "/"): continue
        keep = [w for w in old if w.split(sep)[-1].strip().lower() in low]; have = {p.strip().lower() for w in keep for p in w.split(sep)}      # "Places|Visby" stays a branch
        out += [(t, w) for w in keep + [w for w in words if w.lower() not in have]] or [(t, "")]
    if not side and words_of(meta, "EXIF:XPKeywords"): out.append(("EXIF:XPKeywords", ";".join(words)))
    return out


def words_in_step(meta, side=False):
    """False if the photo's keyword lists differ, or one is missing."""
    low = lambda t: sorted(w.lower() for w in words_of(meta, t)); want = low("XMP-dc:Subject")
    if low("XMP-digiKam:TagsList" if side else "IPTC:Keywords") != want and (side is False or not words_of(meta, "XMP-digiKam:TagsList")): return False
    return all(set(want) <= {p.strip().lower() for w in words_of(meta, t) for p in w.split(sep)} and {w.split(sep)[-1].strip().lower() for w in words_of(meta, t)} <= set(want) for t, sep in TREES.items() if words_of(meta, t))


def iptc_extras(out, meta):
    """What the older IPTC block needs besides the values: a note that its letters are UTF-8, and a new checksum for Photoshop."""
    mine = [(t, v) for t, v in out if t.startswith("IPTC:")]
    if not mine: return []
    more = [("Photoshop:IPTCDigest", "new")] if meta.get("Photoshop:IPTCDigest") else []
    if meta.get("IPTC:CodedCharacterSet") != "UTF8" and any(not str(v).isascii() for _, v in mine):
        done = {t for t, _ in mine}; more.append(("IPTC:CodedCharacterSet", "UTF8"))
        for t, v in meta.items():      # the other texts there were in an older alphabet: write them again
            if t.startswith("IPTC:") and t not in done and any(not str(x).isascii() for x in (v if isinstance(v, list) else [v])): more += [(t, str(x)) for x in (v if isinstance(v, list) else [v])]
    return more


def read(f, meta):
    """The field's value as shown to the user, or None if the file doesn't have it."""
    if "_side" in meta:                       # a raw file: what is in the .xmp file next to it comes first
        x = side_field(f); v = read(x, meta["_side"]) if x else None
        if v is not None: return v
        meta = {k: v for k, v in meta.items() if k != "_side"}
    if f.kind == "item":
        for ts in (f.tags[:2], f.also[:2]):
            if len(ts) < 2: continue
            make, name = (txt(meta.get(t, "")) for t in ts)
            if make or name:
                return join(make, name)
        return txt(meta["XMP-aux:Lens"]) if f.id == "lens" and meta.get("XMP-aux:Lens") else None
    if f.kind == "named":
        v = first(meta, f.tags[:1])
        return txt(v) if v is not None else None
    if f.kind == "gps":
        return read_gps(meta)
    if f.id == "keywords": return ", ".join(read_words(meta)) or None
    v = first(meta, f.tags + f.also)
    if v is None:
        return None
    if f.kind == "words":
        return ", ".join(v if isinstance(v, list) else [p.strip() for p in re.split(r"[;]", str(v)) if p.strip()])
    s = txt(v)
    if not s:
        return None
    if f.kind == "altitude":
        m = re.search(r"-?[\d.]+", s)
        if not m: return s
        n = m[0]
        below = "Below" in s or "Below" in str(meta.get("EXIF:GPSAltitudeRef", ""))
        return tidy(n if not below or n.startswith("-") else "-" + n)
    try:
        return normalise(f, s)
    except ValueError:
        return s


def read_gps(meta):
    lat, lon = meta.get("EXIF:GPSLatitude"), meta.get("EXIF:GPSLongitude")
    if lat not in (None, "") and lon not in (None, ""):
        try:
            a, b = float(lat), float(lon)
        except ValueError:
            return None
        if str(meta.get("EXIF:GPSLatitudeRef", "")).startswith("S"): a = -abs(a)
        if str(meta.get("EXIF:GPSLongitudeRef", "")).startswith("W"): b = -abs(b)
        return gps_text(a, b)
    lat, lon = meta.get("XMP-exif:GPSLatitude"), meta.get("XMP-exif:GPSLongitude")
    if lat and lon:
        try:
            return gps_text(*parse_gps(f"{lat} {lon}"))
        except ValueError:
            return None


def gps_text(a, b): return f"{a:.6f}, {b:.6f}"


# ---- checking what the user typed -------------------------------------------
def tidy(n):
    s = f"{float(n):.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def num(s, what="a number"):
    s = s.strip().replace(",", ".").replace("\u2212", "-")
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", s):
        raise ValueError(f"Needs to be {what}")
    return float(s)


DATE = re.compile(r"(\d{4})[-:./ ](\d{1,2})[-:./ ](\d{1,2})(?:[T ]+(\d{1,2})[:.](\d{2})(?:[:.](\d{2})(?:\.\d+)?)?)?\s*(?:Z|[+-]\d\d:?\d\d)?")


def normalise(f, s):
    """Tidy up typed text into one standard form. Raises ValueError with a helpful message."""
    s = s.strip()
    if f.kind == "long":
        return s.replace("\r\n", "\n")
    s = " ".join(s.split())
    if not s:
        return ""
    k = f.kind
    if k == "iso":
        s = re.sub(r"^(iso|ei|asa)\s*", "", s, flags=re.I)
        s = re.sub(r"\s*(iso|asa)$", "", s, flags=re.I)
        if not s.isdigit() or not 1 <= int(s) <= 65535:
            raise ValueError("Needs a whole number, like 400")
        return str(int(s))
    if k == "int":
        if not re.fullmatch(r"\d{1,9}", s): raise ValueError("Needs a whole number, like 12")
        return str(int(s))
    if k == "rating":
        if s not in "0 1 2 3 4 5".split(): raise ValueError("Needs a number from 0 to 5")
        return s
    if k == "fnumber":
        n = num(re.sub(r"^f\s*/?\s*", "", s, flags=re.I), "an aperture, like f/2.8")
        if not 0.5 <= n <= 1000: raise ValueError("Needs to be an aperture, like f/2.8")
        return "f/" + tidy(round(n, 2))
    if k == "exposure":
        t = re.sub(r"\s*(s|sec|secs|seconds?|\")$", "", s, flags=re.I).strip()
        m = re.fullmatch(r"(\d+)\s*/\s*(\d+(?:[.,]\d+)?)", t)
        if m:
            top, b = int(m[1]), num(m[2])
            if not top or not b: raise ValueError("Needs a time, like 1/125 or 2")
            return f"1/{tidy(b)}" if top == 1 and b != 1 else tidy(top / b)
        n = num(t, "a time, like 1/125 or 2 (B can't be stored, use the seconds)")
        if n <= 0: raise ValueError("Needs a time, like 1/125 or 2")
        return tidy(n)
    if k == "ev":
        t = re.sub(r"\s*ev$", "", s, flags=re.I)
        m = re.fullmatch(r"([+-]?)(?:(\d+)\s+)?(\d)/(\d)", t)
        if m and m[4] != "0":
            n = int(m[2] or 0) + int(m[3]) / int(m[4]); n = -n if m[1] == "-" else n
        else:
            n = num(t, "a number, like +1 or -0.7")
        r = round(n * 6) / 6
        n = r if abs(r - n) < .04 else n
        s = f"{n:.2f}".rstrip("0").rstrip(".")
        return "0" if s in ("0", "-0") else ("+" if n > 0 else "") + s
    if k in ("number", "mm", "metres", "altitude"):
        n = num(re.sub(r"\s*(mm|m)$", "", s, flags=re.I))
        if k != "altitude" and n <= 0: raise ValueError("Needs to be more than 0")
        return tidy(n)
    if k == "date":
        m = DATE.fullmatch(s)
        if not m:
            raise ValueError("Needs a full date, like 1998-07-24 (guess the day if you're unsure)")
        try:
            d = datetime(*(int(x or 0) for x in m.groups()))
        except ValueError:
            raise ValueError("That date doesn't exist")
        if not (d.hour or d.minute or d.second): return f"{d:%Y-%m-%d}".zfill(10)
        return (f"{d:%Y-%m-%d %H:%M:%S}" if d.second else f"{d:%Y-%m-%d %H:%M}")
    if k == "gps":
        return gps_text(*parse_gps(s))
    if k == "words":
        return ", ".join(dict.fromkeys(p.strip() for p in re.split(r"[,;]", s) if p.strip()))
    if k == "names":
        return "; ".join(p.strip() for p in s.split(";") if p.strip())
    return s


def parse_gps(s):
    """Accepts '59.3293, 18.0686', Swedish '59,3293; 18,0686', degrees/minutes/seconds and Google Maps or OpenStreetMap links."""
    s = s.strip()
    n = r"(-?\d{1,3}(?:\.\d+)?)"
    if re.match(r"https?://", s, re.I):
        from urllib.parse import unquote
        u = unquote(s)
        for p in (rf"!3d{n}!4d{n}", rf"[?&](?:q|query|ll|destination|center)=(?:loc:)?{n},\s*\+?{n}", rf"mlat={n}&mlon={n}",
                  rf"@{n},{n}", rf"#map=\d+/{n}/{n}", rf"/(?:place|search|dir)/{n},\s*\+?{n}"):
            m = re.search(p, u)
            if m: return in_range(float(m[1]), float(m[2]))
        raise ValueError("No position in that link. In Google Maps, right-click the spot and copy the numbers instead")
    s = s.replace("\u2212", "-").replace("′", "'").replace("’", "'").replace("″", '"').replace("”", '"').replace("''", '"')
    m = re.fullmatch(rf"\(?{n}°?\s*[,;\s]\s*{n}°?\)?", s)
    if m: return in_range(float(m[1]), float(m[2]))
    m = re.fullmatch(r"(-?\d{1,3},\d+)\s*[,;\s]\s*(-?\d{1,3},\d+)", s)
    if m: return in_range(*(float(x.replace(",", ".")) for x in m.groups()))
    part = r"(\d+(?:[.,]\d+)?)\s*°?\s*(?:(\d+(?:[.,]\d+)?)\s*')?\s*(?:(\d+(?:[.,]\d+)?)\s*\")?\s*"
    m = re.fullmatch(part + r"([NS])[,;\s]*" + part + r"([EWÖVO])", s, re.I)
    if m:
        g = m.groups(); f = lambda x: float((x or "0").replace(",", "."))
        a = f(g[0]) + f(g[1]) / 60 + f(g[2]) / 3600
        b = f(g[4]) + f(g[5]) / 60 + f(g[6]) / 3600
        return in_range(-a if g[3].upper() == "S" else a, -b if g[7].upper() in "WV" else b)
    raise ValueError("Needs a position, like 59.3293, 18.0686")


def in_range(a, b):
    if abs(a) > 90 or abs(b) > 180: raise ValueError("That position is outside the map")
    return a, b


# ---- turning a value into tags to write --------------------------------------
def writes(f, value, meta, store):
    """[(tag, value)] where an empty value deletes the tag. value None = remove the field."""
    out = []
    has = lambda t: meta.get(t) not in (None, "")
    if f.id == "keywords": return word_tags(value, meta)
    if f.kind == "gps":
        names = ["Latitude", "LatitudeRef", "Longitude", "LongitudeRef"]
        if value is None:
            out = [(f"EXIF:GPS{n}", "") for n in names]
            return out + [(f"XMP-exif:GPS{n}", "") for n in ("Latitude", "Longitude") if has(f"XMP-exif:GPS{n}")]
        a, b = parse_gps(value)
        ns, ew = "S" if a < 0 else "N", "W" if b < 0 else "E"
        out = list(zip((f"EXIF:GPS{n}" for n in names), (f"{abs(a):.7f}", ns, f"{abs(b):.7f}", ew)))
        if has("XMP-exif:GPSLatitude") or has("XMP-exif:GPSLongitude"):
            out += [("XMP-exif:GPSLatitude", f"{abs(a):.7f} {ns}"), ("XMP-exif:GPSLongitude", f"{abs(b):.7f} {ew}")]
        return out
    if value is None:
        out = [(t, "") for t in f.tags] + [(t, "") for t in f.also if has(t)]
        if f.id == "date": out += [(t, "") for t in ("EXIF:SubSecTimeOriginal", "EXIF:OffsetTimeOriginal") if has(t)]
        if f.id == "altitude": out.append(("EXIF:GPSAltitudeRef", ""))
        return out
    if f.kind == "item":
        make, name = store.split(f.list, value)
        for t in f.tags + [t for t in f.also if has(t)]:
            out.append((t, make if t.endswith(("Make", "LensManufacturer")) else name if t != "XMP-aux:Lens" else value))
        return out
    if f.kind == "named":
        return [(f.tags[0], value), (f.tags[1], store.split(f.list, value)[0])]
    if f.kind == "altitude":
        n = float(value)
        out = [("EXIF:GPSAltitude", tidy(abs(n))), ("EXIF:GPSAltitudeRef", "Below Sea Level" if n < 0 else "Above Sea Level")]
        return out + ([("XMP-exif:GPSAltitude", value)] if has("XMP-exif:GPSAltitude") else [])
    v = value
    if f.kind == "fnumber": v = value[2:]
    if f.kind == "date":
        d, _, t = value.partition(" ")
        v = d.replace("-", ":") + " " + ((t + ":00")[:8] if t else "00:00:00")
        out += [(t2, "") for t2 in ("EXIF:SubSecTimeOriginal", "EXIF:OffsetTimeOriginal") if f.id == "date" and has(t2)]
    for t in f.tags + [t for t in f.also if has(t)]:
        if f.kind == "words" and t.startswith(("XMP", "IPTC")): out += [(t, p.strip()) for p in value.split(",")]
        elif f.kind == "names" and t.startswith(("XMP-dc", "IPTC")): out += [(t, p.strip()) for p in value.split(";")]
        else: out.append((t, "" if t == "EXIF:ImageDescription" else v))
    return out


def side_field(f):
    """The same field, stored only in ways that fit in an .xmp file. None if that isn't possible."""
    x = f.also[:2] if f.id == "camera" else [t for t in f.tags + f.also if t.startswith("XMP-") and "microsoft" not in t]
    return Field(**{**f.__dict__, "tags": x, "also": []}) if x else None


def side_writes(f, value, store, side=None):
    """Like writes(), for an .xmp file next to a raw file. side: what that file holds now."""
    if f.id == "keywords": return word_tags(value, side or {}, True)
    if f.kind == "gps":
        if value is None: return [("XMP-exif:GPSLatitude", ""), ("XMP-exif:GPSLongitude", "")]
        a, b = parse_gps(value); return [("XMP-exif:GPSLatitude", f"{abs(a):.7f} {'S' if a < 0 else 'N'}"), ("XMP-exif:GPSLongitude", f"{abs(b):.7f} {'W' if b < 0 else 'E'}")]
    if f.kind == "altitude":
        return [("XMP-exif:GPSAltitude", "" if value is None else tidy(abs(float(value)))), ("XMP-exif:GPSAltitudeRef", "" if value is None else "Below Sea Level" if float(value) < 0 else "Above Sea Level")]
    x = side_field(f)
    if f.id == "lens": x.tags = f.also[:2] + (["XMP-aux:Lens"])
    return [(t, v) for t, v in writes(x, value, {}, store) if t.startswith("XMP-")] if x else []


SCANNERISH = re.compile(r"\b(epson|perfection|gt-?x?\d+|v[5-8][05]0|coolscan|ls-\d+|super coolscan|opticfilm|plustek|noritsu|qss|hs-1800|"
    r"frontier|sp-?\d{3,4}|flextight|pakon|f-?[123]35|canoscan|reflecta|pacific image|primefilm|dimage scan|microtek|artixscan|"
    r"silverfast|vuescan|imacon|scanmate|crystalscan|\w*scan(ner)?)\b", re.I)


def looks_like_scanner(text, store):
    return bool(text) and (store.find("scanners", text) is not None or
                           (store.find("cameras", text) is None and bool(SCANNERISH.search(text))))
