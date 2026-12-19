# bufah

Lint-style icc map checks for image metadata, implemented in Python with zero dependencies.

Icc map checks for image metadata (python, single file, no dependencies)


## Documentation

- [Usage guide](./USAGE.md): commands, flags and exit codes
- [Design notes](./DESIGN.md): scope and the decisions behind the output format
- [FAQ](./FAQ.md): common questions about icc map
- [Changelog](./CHANGELOG.md): what changed in each release
- [Examples](./EXAMPLES.md): sample inputs and the reports they produce
- [Releases](https://github.com/tahuq/bufah/releases) and [wiki](https://github.com/tahuq/bufah/wiki)

## The problem

What goes wrong in practice: resizing tools often drop metadata silently; and separately, metadata can leak location and device details when images are shared.

bufah reads a text dump of an image's metadata, the kind that `exiftool` prints, and checks it for the usual traps. It also reads out the embedded ICC color profile and maps it to a known color space, so you can see at a glance whether an image claims sRGB or a wide-gamut space.

## Setup

```sh
pip install git+https://github.com/tahuq/bufah
```

Zero dependencies; requires Python 3.10 or newer. The tool does not read image files itself. Produce a dump with your favourite tool, or write one by hand, and point bufah at it. To run from a checkout:

```sh
python3 src/main.py photo.exif
```

## Input format

One tag per line, written `Name: value`. Lines that start with `#` and lines without a colon followed by a space are skipped. Tags are numbered from 1 in the order they appear. Group prefixes such as `XMP-dc:Creator` are part of the name, and the separator is the first colon that is followed by a space. A sample `photo.exif`:

```
# photo dump
Make: Acme
Model: X100
SerialNumber: 8812-3341
Orientation: Rotate 90 CW
DateTimeOriginal: 2024:05:01 10:22:03
GPSLatitude: 37 deg 46' 29.70" N
GPSLongitude: 122 deg 25' 9.80" W
Profile Description: Display P3
XMP-dc:Creator: Ann Lee
IPTC:By-line: A. Lee
```

## Quick start

```sh
python -m bufah sample.exif
```

Running it on the dump above prints one line per tag, tagged `OK`, `WARN` or `FIXABLE`:

```
[OK] bufah tag=1 camera make recorded: Acme
[OK] bufah tag=2 camera model recorded: X100
[WARN] bufah tag=3 SerialNumber: metadata can leak location and device details when images are shared
[WARN] bufah tag=4 EXIF orientation Rotate 90 CW means stored pixels may be rotated relative to display
[WARN] bufah tag=5 EXIF date-time DateTimeOriginal has no time zone unless the offset tags are present
[FIXABLE] bufah tag=6 GPSLatitude is 37 deg 46' 29.70" N; metadata can leak location, strip it or keep decimal degrees 37.7749
[FIXABLE] bufah tag=7 GPSLongitude is 122 deg 25' 9.80" W; metadata can leak location, strip it or keep decimal degrees -122.4194
[OK] bufah tag=8 ICC profile Display P3 maps to Display P3 (wide gamut)
[OK] bufah tag=9 XMP-dc:Creator noted
[WARN] bufah tag=10 XMP and IPTC can hold conflicting values for the same field: XMP-dc:Creator='Ann Lee' vs IPTC:By-line='A. Lee'
```

Returns 0 if nothing was found, 1 if any check failed, 2 if the input could not be read. Any line that is not `OK` counts as a failed check, so this run returns 1.

## Checks

| Level | Tag | What bufah says |
|---|---|---|
| `WARN` | `Orientation` other than 1 or `Horizontal` | EXIF orientation means stored pixels may be rotated relative to display |
| `WARN` | `DateTimeOriginal`, `CreateDate`, `ModifyDate` | no time zone unless an `OffsetTime...` tag is present anywhere in the dump |
| `OK` | the same date tags with an offset tag | the time zone is known |
| `FIXABLE` | `GPSLatitude`, `GPSLongitude` | coordinates in degrees, minutes and seconds; the decimal value is given |
| `WARN` | `SerialNumber`, `BodySerialNumber`, `LensSerialNumber`, `OwnerName`, `CameraOwnerName` | leaks device details |
| `OK` | `ProfileDescription`, `ICCProfileName` naming sRGB, Display P3, Adobe RGB or ProPhoto | the profile is mapped to its color space |
| `WARN` | an ICC profile name that is not one of those | not a known standard profile |
| `WARN` | `XMP-dc:Creator` and `IPTC:By-line` that differ, and the same for Description and Title | XMP and IPTC hold conflicting values |
| `WARN` | no ICC tag anywhere | viewers will assume sRGB |
| `WARN` | none of `Make`, `Model`, `DateTimeOriginal`, `CreateDate` | resizing tools often drop metadata silently |

The last two checks are about the dump as a whole and are printed as `tag=all`. Tag names are matched without regard to case or spaces, so `Profile Description` and `ProfileDescription` are the same.

`FIXABLE` means the finding has a mechanical remedy: convert the coordinates to decimal degrees, or strip the tag with a metadata tool. bufah only reports; it never writes a file.

## Command-line options

| Option | Effect |
|---|---|
| `--first N` | check only the first N tags |
| `--stop` | halt after the first failing check |
| `--no-output` | only the exit status matters |
| `--json` | emit a JSON array of findings |

A lone `-` reads the dump from standard input.

### Limiting and stopping

`--stop` ends the run at the first tag that is not `OK`. The two whole-dump checks are skipped in that case:

```sh
python3 src/main.py --stop photo.exif
```

```
[OK] bufah tag=1 camera make recorded: Acme
[OK] bufah tag=2 camera model recorded: X100
[WARN] bufah tag=3 SerialNumber: metadata can leak location and device details when images are shared
```

`--first N` looks only at the first N tags, and the whole-dump checks then apply to that part alone. The dump above has no ICC profile in its first two tags, which is why `--first 2` ends with a `tag=all` warning.

### JSON output

```sh
python3 src/main.py --json --first 2 photo.exif
```

```
[
  {
    "tag": "1",
    "level": "OK",
    "message": "camera make recorded: Acme"
  },
  {
    "tag": "2",
    "level": "OK",
    "message": "camera model recorded: X100"
  },
  {
    "tag": "all",
    "level": "WARN",
    "message": "no ICC profile tag, viewers will assume sRGB"
  }
]
```

The array holds one object per finding, in the same order as the text lines. Tag numbers are strings so that `all` fits in the same field.

## From code

```python
import sys
sys.path.insert(0, "src")
from main import run, parse, judge, dms

code = run(["--json", "sample.exif"])
raise SystemExit(code)
```

`parse(text)` returns `(name, value)` pairs, `judge(tags, n)` returns the `(level, message)` findings for tag `n`, and `dms(text)` converts a degrees, minutes, seconds string to signed decimal degrees. `run(argv)` returns the exit code and never calls `sys.exit`.

## In pipelines

Pipe a dump straight in. This one has no ICC profile, so it ends with a whole-dump warning:

```sh
printf 'Make: Acme\nOrientation: 1\n' | python3 src/main.py -
```

```
[OK] bufah tag=1 camera make recorded: Acme
[OK] bufah tag=2 EXIF orientation 1: stored pixels are upright
[WARN] bufah tag=all no ICC profile tag, viewers will assume sRGB
```

Before publishing images, a shell step can run `exiftool photo.jpg | python3 src/main.py --no-output - || echo "check metadata"`, which uses only the exit status.

## Not supported

Regional variants are recognised but not normalised. Binary metadata is not read, and neither are image files. Time zone offsets are not validated. GPS reference tags such as `GPSLatitudeRef` are not combined with the coordinates; the hemisphere comes from the letter at the end of the value.

## Reporting issues

Please paste the exact input; most bugs are edge cases.

## Reference

Resizing tools often drop metadata silently. Metadata can leak location and device details when images are shared. EXIF orientation means stored pixels may be rotated relative to display. EXIF date-times have no time zone unless the offset tags are present. GPS coordinates in EXIF are rationals in degrees, minutes and seconds. XMP and IPTC can hold conflicting values for the same field.

## How it is tested

The tests are doctests in `src/main.py`:

```sh
python3 -m doctest src/main.py
```

No output means every example passed.

## Principles

Unclear input is flagged rather than interpreted. Fails closed; options open it up. Results on stdout, errors on stderr.

## Releases

- 0.1.0 published as a GitHub release.

## Scope

bufah only handles icc map for image metadata. Anything outside that, such as converting formats or fixing unrelated problems, is left to other tools so the output stays small and predictable.
