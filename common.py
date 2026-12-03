"""Shared helpers: config loading, AnkiConnect calls, text normalization."""
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))

# Field order of the Anki note type. Rules for future changes (see README):
# only ADD fields, never rename or delete one, or old cards lose data.
FIELDS = ["French", "English", "Type", "Vietnamese", "ExampleFR", "ExampleVI", "Conjugation", "Key"]


def load_config():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    # Environment variables override config.json (handy on another machine).
    cfg["anki_connect_url"] = os.environ.get("ANKI_CONNECT_URL", cfg["anki_connect_url"])
    cfg["deck"] = os.environ.get("ANKI_DECK", cfg["deck"])
    return cfg


def anki(cfg, action, **params):
    payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    req = urllib.request.Request(cfg["anki_connect_url"], payload, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            reply = json.load(resp)
    except (urllib.error.URLError, ConnectionError) as e:
        sys.exit(
            f"Cannot reach AnkiConnect at {cfg['anki_connect_url']} ({e}).\n"
            "Is Anki open, with the AnkiConnect add-on (code 2055492159) installed?"
        )
    if reply.get("error"):
        raise RuntimeError(f"AnkiConnect {action}: {reply['error']}")
    return reply["result"]


def read_text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


_ARTICLE = re.compile(r"^(le |la |les |l'|l’|un |une |des |du |de la |de l'|de l’)", re.I)


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm_fr(s):
    """'L’Oubli' -> 'oubli'. Used for duplicate detection."""
    s = s.strip().lower().replace("’", "'")
    s = _ARTICLE.sub("", s)
    s = strip_accents(s)
    s = re.sub(r"[^\w' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_vi(s):
    s = s.strip().lower()
    s = re.sub(r"[^\w ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def type_class(t):
    """Group word types so 'v.' and 'v. pron.' compare as the same class."""
    t = t.strip().lower()
    for prefix in ("v", "n", "adj", "adv", "prép", "prep", "conj", "pron", "interj", "expression"):
        if t.startswith(prefix):
            return prefix
    return t


def make_key(french, wtype):
    return f"{norm_fr(french)}|{type_class(wtype)}"
