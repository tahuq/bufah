# bufah

bufah exists because pi strip on XML documents kept going wrong in our scripts.

Pi strip checks for XML documents (typescript, single file, no dependencies)

## Documentation

- [Usage](./USAGE.md)
- [Design](./DESIGN.md)

## The problem

An XML declaration's encoding must match the actual bytes. That alone justifies a check. Add the fact that CDATA sections and escaped text are equivalent after parsing.

## Setup

```sh
npm install github:tahuq/bufah
```

Zero dependencies; requires Node 20 or newer.

## Quick start

```sh
npx bufah sample.xml
```

From code:

```ts
import { run } from "./index";

process.exitCode = run(["--apply", "sample.xml"]);
```

Returns 0 if nothing was found, 1 if any check failed, 2 if the input could not be read.

## Command-line options

| Option | Effect |
|---|---|
| `--apply` | write fixes to a new file |
| `--first N` | check only the first N elements |
| `--no-output` | only the exit status matters |
| `--json` | emit a JSON array of findings |

## Checks

- Whitespace between elements may or may not be significant.
- Namespace prefixes are arbitrary; only the URI identifies the namespace.
- Attribute order is not significant, so canonical form needs sorting.
- External entities can read local files if the parser resolves them (XXE).

## Common questions

**Large inputs?**
It reads elements incrementally, so memory use stays low.

**Same input, same output?**
Yes, byte for byte.

**CI friendly?**
Yes; exit status plus optional JSON.


## Not supported

No automatic repair of broken elements; they are listed instead.

## Reporting issues

Please paste the exact input; most bugs are edge cases.

## Reference

An XML declaration's encoding must match the actual bytes. CDATA sections and escaped text are equivalent after parsing. Whitespace between elements may or may not be significant. Namespace prefixes are arbitrary; only the URI identifies the namespace. Attribute order is not significant, so canonical form needs sorting. External entities can read local files if the parser resolves them (XXE).

## Example run

```
[OK] bufah element=1 an XML declaration's encoding must match the actual bytes
[WARN] bufah element=2 CDATA sections and escaped text are equivalent after parsing
[FIXABLE] bufah element=3 whitespace between elements may or may not be significant
[WARN] bufah element=4 namespace prefixes are arbitrary; only the URI identifies th
[OK] bufah element=5 attribute order is not significant, so canonical form needs 
[FIXABLE] bufah element=6 external entities can read local files if the parser resolve
```

## How it is tested

Tests run every check against small inputs and compare the result with a golden file. Regressions get a new golden file.

## Principles

Stable ordering of results. Results on stdout, errors on stderr. Unclear input is flagged rather than interpreted.

## Releases

- No release yet.
