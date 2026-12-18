"""bufah: icc map.

Lint-style checks for an image metadata dump in ``Name: value`` form (the
layout exiftool prints). Maps the embedded ICC profile and flags orientation,
time zone, GPS, device and conflicting-field problems.

>>> dms("37 deg 46' 29.7\\" N")
37.7749
>>> dms("122 deg 25' 9.8\\" W")
-122.4194
>>> parse("Make: Acme\\n# c\\nModel : X1\\nXMP-dc:Creator: Ann")
[('Make', 'Acme'), ('Model', 'X1'), ('XMP-dc:Creator', 'Ann')]
>>> [lv for lv, _ in judge(parse("Orientation: 6"), 1)]
['WARN']
>>> judge(parse("Profile Description: Display P3"), 1)[0][1]
'ICC profile Display P3 maps to Display P3 (wide gamut)'
>>> judge([("Orientation", "1")], 1)
[('OK', 'EXIF orientation 1: stored pixels are upright')]
>>> run([])
2
"""
import json
import re
import sys

VERSION = "0.3.6"

PROFILES = {"srgb": "sRGB (standard gamut)", "display p3": "Display P3 (wide gamut)",
            "adobe rgb": "Adobe RGB (1998) (wide gamut)", "prophoto": "ProPhoto RGB (very wide gamut)"}
DEVICE = ("serialnumber", "bodyserialnumber", "lensserialnumber", "ownername", "cameraownername")
TIMES = ("datetimeoriginal", "createdate", "modifydate")
CONFLICT = (("XMP-dc:Creator", "IPTC:By-line"), ("XMP-dc:Description", "IPTC:Caption-Abstract"), ("XMP-dc:Title", "IPTC:ObjectName"))


def dms(v):
    """Convert 'D deg M' S\" N' to signed decimal degrees."""
    m = re.match(r"(\d+(?:\.\d+)?) deg (\d+)' ([\d.]+)\"?\s*([NSEW])?", v)
    if not m:
        return None
    n = float(m.group(1)) + int(m.group(2)) / 60 + float(m.group(3)) / 3600
    return round(-n if m.group(4) in ("S", "W") else n, 4)


def parse(text):
    """Return [(name, value)] from 'Name: value' lines; '#' lines are comments."""
    out = []
    for line in text.splitlines():
        m = re.match(r"([^\s#].*?)\s*:\s+(.*?)\s*$", line)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def judge(tags, n):
    """Return [(level, message)] for tag number n (1-based) of the list."""
    name, val = tags[n - 1]
    low = name.lower().replace(" ", "")
    names = {t[0].lower().replace(" ", "") for t in tags}
    if low == "orientation":
        if val.split()[0] == "1" or val.lower().startswith("horizontal"):
            return [("OK", "EXIF orientation 1: stored pixels are upright")]
        return [("WARN", "EXIF orientation %s means stored pixels may be rotated relative to display" % val)]
    if low in TIMES:
        if any(x.startswith("offsettime") for x in names):
            return [("OK", "%s has an offset tag, so the time zone is known" % name)]
        return [("WARN", "EXIF date-time %s has no time zone unless the offset tags are present" % name)]
    if low in ("gpslatitude", "gpslongitude"):
        d = dms(val)
        if d is None:
            return [("WARN", "%s is not in degrees, minutes, seconds form" % name)]
        return [("FIXABLE", "%s is %s; metadata can leak location, strip it or keep decimal degrees %s" % (name, val, d))]
    if low in DEVICE:
        return [("WARN", "%s: metadata can leak location and device details when images are shared" % name)]
    if low in ("make", "model"):
        return [("OK", "camera %s recorded: %s" % (low, val))]
    if low in ("profiledescription", "iccprofilename", "profilename"):
        hit = next((v for k, v in PROFILES.items() if k in val.lower()), None)
        return [("OK", "ICC profile %s maps to %s" % (val, hit))] if hit else [("WARN", "ICC profile %s is not a known standard profile" % val)]
    for a, b in CONFLICT:
        if name in (a, b):
            other = b if name == a else a
            ov = dict(tags).get(other)
            if ov is not None and ov != val and name == b:
                return [("WARN", "XMP and IPTC can hold conflicting values for the same field: %s=%r vs %s=%r" % (a, ov, b, val))]
    return [("OK", "%s noted" % name)]


def run(argv):
    """Check the inputs named in argv and return an exit code."""
    first, stop, quiet, as_json, stdin = None, False, False, False, False
    files, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--first":
            i += 1
            if i >= len(argv) or not argv[i].isdigit() or int(argv[i]) < 1:
                print("bufah: --first needs a positive integer", file=sys.stderr)
                return 2
            first = int(argv[i])
        elif a == "--stop":
            stop = True
        elif a == "--no-output":
            quiet = True
        elif a == "--json":
            as_json = True
        elif a == "-":
            stdin = True
        elif a.startswith("--"):
            print("bufah: unknown option " + a, file=sys.stderr)
            return 2
        else:
            files.append(a)
        i += 1
    if not files and not stdin:
        print("usage: bufah FILE", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if stdin else open(files[0], encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        print("bufah: cannot read " + ("stdin" if stdin else files[0]), file=sys.stderr)
        return 2
    tags = parse(text)[:first]
    findings = []
    for n in range(1, len(tags) + 1):
        findings += [(str(n), lv, msg) for lv, msg in judge(tags, n)]
        if stop and findings[-1][1] != "OK":
            break
    else:
        have = {t[0].lower().replace(" ", "") for t in tags}
        if tags and not have & {"profiledescription", "iccprofilename", "profilename"}:
            findings.append(("all", "WARN", "no ICC profile tag, viewers will assume sRGB"))
        if tags and not have & {"make", "model", "datetimeoriginal", "createdate"}:
            findings.append(("all", "WARN", "no camera metadata: resizing tools often drop metadata silently"))
    if not quiet:
        if as_json:
            print(json.dumps([{"tag": t, "level": lv, "message": m} for t, lv, m in findings], indent=2))
        else:
            for t, lv, m in findings:
                print("[%s] bufah tag=%s %s" % (lv, t, m))
    return 1 if any(lv != "OK" for _, lv, _ in findings) else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
