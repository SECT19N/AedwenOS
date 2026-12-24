#!/usr/bin/env python3
"""Check that the committed theme files still match their generators.

Copies the working tree to a temp dir, re-runs the generators there, and
compares the results with your files (so it also works on uncommitted
changes). Also runs scripts/check-contrast.py and check-hct.py. Exits 1 if any generated file
is out of date (re-run the generator and commit) or any palette pair is below
the WCAG limits.

  python3 -I scripts/check-theme.py
  python3 -I scripts/check-theme.py -v      # show every generator and its output

Generators that need tools this machine lacks (cairo, ffmpeg, xcursorgen, a
font) are skipped and listed, and the last line says how many: a run with
skips has not checked everything. CI installs them all, and passes --strict
there so that a skip fails the check.

  python3 -I scripts/check-theme.py --strict   # a skipped generator is a failure
"""
import gzip
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PY = [sys.executable, "-I"]
# (name, args, needs): `needs` lists what must exist: "py:<module>",
# "bin:<executable>" or "font:<family>" (cairo silently draws another font when
# the family is missing, which would show up as a stale picture)
GENERATORS = [
    ("generate-colorscheme.py", [], []),
    ("generate-kdeglobals.py", [], []),
    ("generate-aurorae-theme.py", [], []),
    ("generate-gtk-theme.py", [], []),
    ("generate-plasma-theme.py", [], []),
    ("generate-plasma-theme.py", ["--contrast", "high"], []),
    ("generate-app-themes.py", [], []),
    ("generate-sounds.py", [], ["bin:ffmpeg"]),
    ("generate-m3-shapes.py", [], []),
    ("generate-plymouth-assets.py", [], ["py:cairo"]),
    ("generate-limine-wallpaper.py", [], ["py:cairo", "font:IBM Plex Mono"]),
    ("generate-desktop-wallpaper.py", [], ["py:cairo"]),
    ("generate-icons.py", ["--all-static"], []),
    ("generate-cursors.py", ["--all-static"], ["bin:xcursorgen"]),
    ("generate-site-palette.py", [], []),
]
IGNORE = {".git", "work", "out", "localrepo", "__pycache__"}


def have(need):
    kind, name = need.split(":", 1)
    if kind == "bin":
        return shutil.which(name) is not None
    if kind == "font":
        if not shutil.which("fc-list"):
            return False
        return bool(subprocess.run(["fc-list", name], capture_output=True, text=True).stdout.strip())
    return importlib.util.find_spec(name) is not None


def content(path):
    """File content for comparison: .svgz and .png are compared decoded (their
    bytes carry timestamps / encoder details)."""
    if path.endswith(".svgz"):
        with gzip.open(path, "rb") as f:
            return f.read()
    if path.endswith(".png"):
        if importlib.util.find_spec("PIL"):
            from PIL import Image
            im = Image.open(path).convert("RGBA")
            return im.tobytes() + repr(im.size).encode()
        if importlib.util.find_spec("cairo"):
            import cairo
            im = cairo.ImageSurface.create_from_png(path)
            return bytes(im.get_data()) + repr((im.get_format(), im.get_width(), im.get_height())).encode()
    with open(path, "rb") as f:
        return f.read()


def main():
    verbose = "-v" in sys.argv
    strict = "--strict" in sys.argv
    fails = 0
    skipped = []
    tmp = tempfile.mkdtemp(prefix="aedwen-theme-")
    try:
        work = os.path.join(tmp, "tree")
        shutil.copytree(ROOT, work, symlinks=True, ignore=lambda d, names: [n for n in names if n in IGNORE])
        for name, args, needs in GENERATORS:
            label = " ".join([name] + args)
            missing = [n.split(":", 1)[1] for n in needs if not have(n)]
            if missing:
                skipped.append(f"{label} (needs {', '.join(missing)})")
                continue
            r = subprocess.run(PY + [os.path.join("scripts", name)] + args, cwd=work,
                               capture_output=True, text=True)
            if r.returncode != 0:
                print(f"FAIL {label} exited {r.returncode}: {r.stderr.strip().splitlines()[-1:]}")
                fails += 1
            elif verbose:
                print(f"ran  {label}")
        stale = []
        for dirpath, dirs, files in (e for top in ("iso", "site") for e in os.walk(os.path.join(work, top))):
            dirs[:] = [d for d in dirs if d not in IGNORE]
            for fn in files:
                new = os.path.join(dirpath, fn)
                rel = os.path.relpath(new, work)
                old = os.path.join(ROOT, rel)
                # Ogg files carry a random stream serial: not comparable byte for byte
                if os.path.islink(new) or fn.endswith(".oga"):
                    continue
                if not os.path.exists(old):
                    stale.append(f"{rel} (generated, not in the repo)")
                elif content(new) != content(old):
                    stale.append(f"{rel} (differs from its generator)")
        for s in sorted(stale):
            print("STALE", s)
        fails += len(stale)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    for name in ("check-contrast.py", "check-hct.py"):
        r = subprocess.run(PY + [os.path.join(ROOT, "scripts", name)], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else f"{name}: no output")
        if r.returncode:
            print(r.stdout)
            fails += 1
    for s in skipped:
        print("skipped", s)
    if strict:
        fails += len(skipped)
    result = "FAILED" if fails else "ok"
    if skipped:
        result += f" ({len(skipped)} of {len(GENERATORS)} generators were skipped, not checked)"
    print("theme check:", result)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
