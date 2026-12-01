"""The personal-string check. Reads the private word list (local/private-words.json, never published) and finds any of
its strings in a piece of text. A hit in an answer, a search query, a search result or any public file stops the run.

    python3 privacy.py <file> [<file> ...]    print hits per file; exit 1 if any
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
LIST = HERE / "local" / "private-words.json"


class PrivacyStop(RuntimeError):
    pass


def load(path=LIST):
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    words = []
    for group in ("personal", "internal"):
        words += data.get(group, [])
    return {"words": sorted(set(words), key=len, reverse=True), "allow": data.get("allow", {})}


def _pattern(word):
    w = re.escape(word)
    if re.match(r"^[A-Za-z0-9]", word):
        w = r"(?<![A-Za-z0-9])" + w
    if re.search(r"[A-Za-z0-9]$", word):
        w = w + r"(?![A-Za-z0-9])"
    return re.compile(w, re.I)


def hits(text, lst=None, name=None):
    lst = lst if lst is not None else load()
    if lst is None:
        raise PrivacyStop("the private word list is missing; nothing can be checked")
    out = []
    for word in lst["words"]:
        if name and any(name.endswith(a) for a in lst["allow"].get(word, [])):
            continue
        if _pattern(word).search(text or ""):
            out.append(word)
    return out


def check(text, where, lst=None):
    found = hits(text, lst)
    if found:
        raise PrivacyStop(f"private string in {where}")
    return True


if __name__ == "__main__":
    lst = load()
    bad = 0
    for f in sys.argv[1:]:
        found = hits(pathlib.Path(f).read_text(errors="replace"), lst, name=f)
        if found:
            bad += 1
            print(f"{f}: {len(found)} private string(s)")
    sys.exit(1 if bad else 0)
