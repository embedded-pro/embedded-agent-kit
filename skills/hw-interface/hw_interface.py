#!/usr/bin/env python3
"""hw_interface.py: the firmware's side of the hardware interface (hardware-agent-kit board repos).

Usage:
  hw_interface.py ids [<repo_dir>]                       requirement IDs: format and duplicate definitions
  hw_interface.py check <pin-needs.txt> <board.json>     the firmware's pin needs against the board's pins

ids    Each REQ-* found in Markdown, YAML, JSON and text files. An ID that is not REQ-<AREA>-<NNN> (AREA: capital
       letters and digits, NNN: three digits) is an error. A definition is an ID in the first cell of a table row
       or at the start of a heading; one ID defined twice is an error. Exit 1 on an error.
check  pin-needs.txt: one function per line, `FUNCTION  SIGNALS  [GROUP]`; SIGNALS are alternatives separated by |:
       an alternate-function name with * and {x} placeholders, GPIO, EXTI, or an exact pin name (PA13).
       board.json: written by hardware-agent-kit's `pins.py export`.
       Errors: a need the board does not have; a pin whose signal matches none of the need's alternatives.
       Warning: a board function that no need names. Exit 1 on an error.
"""
import json
import pathlib
import re
import sys

REQ = re.compile(r"\bREQ-[A-Z0-9][A-Z0-9-]*\b")
REQ_FORMAT = re.compile(r"^REQ-[A-Z][A-Z0-9]*-\d{3}$")
DEFINITION = re.compile(r"^\s*(?:\|\s*|#+\s+)(?:\*\*)?(REQ-[A-Z0-9][A-Z0-9-]*)\b")
SUFFIXES = (".md", ".yaml", ".yml", ".json", ".txt")
SKIP = {".git", "build", "node_modules", ".claude", ".github"}
PIN = re.compile(r"^(?:P[A-Z]\d{1,2}|P\d\.\d{1,2}|GPIO\d{1,2})$")


def ids(repo_dir):
    errors, defined = [], {}
    for path in sorted(pathlib.Path(repo_dir).rglob("*")):
        if not path.is_file() or path.suffix not in SUFFIXES or SKIP & set(path.parts):
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for rid in REQ.findall(line):
                if not REQ_FORMAT.match(rid):
                    errors.append(f"{path}:{n}: {rid} is not REQ-<AREA>-<NNN>")
            m = DEFINITION.match(line)
            if m:
                rid = m.group(1)
                if rid in defined:
                    errors.append(f"{path}:{n}: {rid} is also defined at {defined[rid]}")
                defined.setdefault(rid, f"{path}:{n}")
    return sorted(defined), errors


def read_needs(path):
    needs = []
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) not in (2, 3):
            raise SystemExit(f"{path}:{n}: expected FUNCTION SIGNALS [GROUP], got {line!r}")
        needs.append(dict(function=parts[0], spec=parts[1].split("|"), line=n))
    return needs


def offers(alt, fn):
    """Whether the board's assignment of one function satisfies one alternative of its need."""
    signal, pin = fn.get("signal") or "", fn.get("pin") or ""
    if alt == "GPIO":
        return True
    if alt == "EXTI":
        return bool(fn.get("interrupt"))
    if PIN.match(alt):
        return pin == alt
    rx = re.escape(alt).replace(r"\*", ".*")
    rx = re.sub(r"\\\{\w+\\\}", "[A-Za-z0-9]+?", rx)
    return re.fullmatch(rx, signal) is not None


def check(needs_path, board_path):
    board = json.loads(pathlib.Path(board_path).read_text(encoding="utf-8"))
    functions = board.get("functions", {})
    errors, warnings = [], []
    named = set()
    for need in read_needs(needs_path):
        fn = need["function"]
        named.add(fn)
        got = functions.get(fn)
        if got is None:
            errors.append(f"{needs_path}:{need['line']}: {fn} is not on the board (board.json has no such function)")
        elif not any(offers(alt, got) for alt in need["spec"]):
            errors.append(f"{needs_path}:{need['line']}: {fn} is on {got.get('pin')} as {got.get('signal')}, "
                          f"which matches none of {'|'.join(need['spec'])}")
    for fn in sorted(set(functions) - named):
        warnings.append(f"{board_path}: {fn} is on the board but in no need")
    return board, errors, warnings


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("ids", "check"):
        print(__doc__)
        return 2
    if argv[0] == "ids":
        found, errors = ids(argv[1] if len(argv) > 1 else ".")
        for e in errors:
            print("error", e)
        print(f"{len(found)} requirement IDs defined; " + ("PASS" if not errors else f"FAIL: {len(errors)} error(s)"))
        return 1 if errors else 0
    if len(argv) != 3:
        print(__doc__)
        return 2
    board, errors, warnings = check(argv[1], argv[2])
    for e in errors:
        print("error", e)
    for w in warnings:
        print("warning", w)
    print(f"board {board.get('board')} rev {board.get('revision')} (hardware_id {board.get('hardware_id')}): "
          + ("PASS" if not errors else f"FAIL: {len(errors)} error(s)"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
