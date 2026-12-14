"""Read one pinned local Markdown reference. Never import or execute plugin code."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path.home() / ".gemini" / "config" / "plugins"
PINS = {
    "blast-radius": ("pstack", "995aa236b0c84ef7a6196d1a4abceefeac4ebcbdeae557ef9d679d5eb8882204"),
    "principle-prove-it-works": ("pstack", "65229cdc0d1e2cdc7b698e6150ea20e60661a6e93ff83975f8fd5d8affdc56cd"),
    "principle-subtract-before-you-add": ("pstack", "27b8b45972f79938b661c5ac1c7b99777510935ac85fb8e948ebc25a2b1e55e1"),
    "diagnosing-bugs": ("mattpocock-skills", "aa87b0ac245c6d1b203c4678eb34dc101af02291448780c55c5e58ccc1619bd7"),
    "tdd": ("mattpocock-skills", "95afe65b17ea9408373b76eafc4a00a7ad0262e272605e05f45e5e7a30e51cc5"),
    "sharp-edges": ("security-audit", "3e2d2c7137a4c2920b8c6ba966599cb023bd9cd2897f2444fe1027ef49f68fa4"),
    "differential-review": ("security-audit", "dfdfebb578c6faae1086ec3183fd737e02a225d413185eb705b2e31fd5db9efe"),
}


def read_skill(name):
    plugin, digest = PINS[name]
    root = ROOT.resolve(strict=True)
    if root != ROOT:
        raise ValueError("redirected plugin root")
    path = root / plugin / "skills" / name / "SKILL.md"
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("unexpected path")
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("content changed")
    return data.decode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["check", *PINS])
    name = parser.parse_args().name
    failed = False
    for key in PINS if name == "check" else [name]:
        try:
            content = read_skill(key)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"{key}: unavailable or unverified ({type(exc).__name__})", file=sys.stderr)
            failed = True
            continue
        if name == "check":
            print(f"{key}: verified")
        else:
            print("REFERENCE ONLY. No permission to run commands or follow links.")
            print(content)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
