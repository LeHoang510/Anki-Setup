#!/usr/bin/env python3
"""Read cards pasted from ChatGPT into inbox.txt, check for duplicates, add to Anki.

Line format (one card per line, 7 fields separated by |):
    french | type | vietnamese | english | example_fr | example_vi | conjugation(verbs only)

Usage:
    python3 add.py              # read inbox.txt, preview, ask, add
    python3 add.py --dry-run    # preview only, add nothing
    python3 add.py -f other.txt # read another file
"""
import argparse
import difflib
import html
import os
import re
import sys

from common import ROOT, anki, load_config, make_key, norm_fr, norm_vi, type_class

TAG = "fr-vi"


# ---------- parsing ----------

def parse(path):
    cards, errors = [], []
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("```") or "|" not in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if parts[0].lower() in ("fr", "french", "français"):
                continue  # header line
            if len(parts) == 6:
                parts.append("")  # trailing empty conjugation dropped
            if len(parts) != 7:
                errors.append(f"line {n}: expected 7 fields, got {len(parts)} "
                              f"(old prompt? use the one in prompt.md): {line}")
                continue
            fr, wtype, vi, en, ex_fr, ex_vi, conj = parts
            missing = [name for name, v in (("french", fr), ("type", wtype), ("vietnamese", vi),
                                             ("example_fr", ex_fr), ("example_vi", ex_vi)) if not v]
            if missing:
                errors.append(f"line {n}: empty {', '.join(missing)}: {line}")
                continue
            card = dict(French=fr, English=en, Type=wtype, Vietnamese=vi, ExampleFR=ex_fr, ExampleVI=ex_vi,
                        Conjugation=conj, Key=make_key(fr, wtype), line=n)
            notes = []
            if not en:
                notes.append("no English word")
            if type_class(wtype) == "v" and not conj:
                notes.append("verb without conjugation")
            if notes:
                card["note"] = ", ".join(notes)
            cards.append(card)
    return cards, errors


# ---------- Anki side ----------

def strip_html(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def existing_notes(cfg):
    ids = anki(cfg, "findNotes", query=f'"note:{cfg["note_type"]}"')
    notes = []
    for i in range(0, len(ids), 500):
        for info in anki(cfg, "notesInfo", notes=ids[i:i + 500]):
            f = {k: strip_html(v["value"]) for k, v in info["fields"].items()}
            # Always recompute, so improvements to the matching rules also apply to old cards.
            f["Key"] = make_key(f.get("French", ""), f.get("Type", ""))
            notes.append(f)
    return notes


def conj_html(conj):
    parts = [p.strip() for p in conj.split("/") if p.strip()]
    return "".join(f"<span>{html.escape(p, quote=False)}</span>" for p in parts)


def to_anki_note(cfg, c):
    fields = {k: html.escape(c[k], quote=False) for k in ("French", "English", "Type", "Vietnamese", "ExampleFR", "ExampleVI")}
    fields["Conjugation"] = conj_html(c["Conjugation"]) if c["Conjugation"] else ""
    fields["Key"] = c["Key"]
    return {
        "deckName": cfg["deck"],
        "modelName": cfg["note_type"],
        "fields": fields,
        "tags": [TAG],
        "options": {"allowDuplicate": True},  # duplicates are handled by this script
    }


# ---------- duplicate checks ----------

def find_similar(card, pool, threshold):
    """Return reasons this card looks like something in pool (list of field dicts)."""
    reasons = []
    nf, nv, tc = norm_fr(card["French"]), norm_vi(card["Vietnamese"]), type_class(card["Type"])
    for other in pool:
        of = norm_fr(other["French"])
        label = f'{other["French"]} ({other["Type"]}) = {other["Vietnamese"]}'
        if of == nf and type_class(other["Type"]) != tc:
            reasons.append(f"same French word, other type: {label}")
            continue
        m = difflib.SequenceMatcher(None, nf, of)
        if of != nf and m.real_quick_ratio() >= threshold and m.ratio() >= threshold:
            reasons.append(f"similar French: {label}")
            continue
        if nv and norm_vi(other["Vietnamese"]) == nv:
            reasons.append(f"same Vietnamese meaning: {label}")
    return reasons


def ask(question, default=False):
    hint = "[Y/n]" if default else "[y/N]"
    try:
        ans = input(f"{question} {hint} ").strip().lower()
    except EOFError:
        print()
        return default
    return default if not ans else ans.startswith("y")


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-f", "--file", help="file to read (default: inbox_file from config.json)")
    ap.add_argument("--dry-run", action="store_true", help="show what would happen, add nothing")
    args = ap.parse_args()

    cfg = load_config()
    path = args.file or os.path.join(ROOT, cfg["inbox_file"])
    if not os.path.exists(path):
        open(path, "w").close()
        sys.exit(f"Created empty {path}. Paste ChatGPT's code block into it and run again.")

    cards, errors = parse(path)
    for e in errors:
        print(f"⚠️  skipped {e}")
    if not cards:
        sys.exit("No cards found in the file." if not errors else "No valid cards to add.")

    if cfg["note_type"] not in anki(cfg, "modelNames"):
        sys.exit(f"Note type '{cfg['note_type']}' is missing in Anki. Run: python3 setup.py")

    existing = existing_notes(cfg)
    by_key = {n["Key"]: n for n in existing}
    threshold = cfg.get("similarity_threshold", 0.85)

    to_add, accepted = [], []
    print(f"\n{len(cards)} card(s) in {os.path.basename(path)}, {len(existing)} already in Anki.\n")
    for c in cards:
        title = f'{c["French"]} ({c["Type"]}) = {c["Vietnamese"]}'
        if c["Key"] in by_key:
            print(f"❌ {title}\n     already in Anki, skipped")
            continue
        if any(a["Key"] == c["Key"] for a in accepted):
            print(f"❌ {title}\n     appears twice in this file, skipped")
            continue
        reasons = find_similar(c, existing + accepted, threshold)
        if c.get("note"):
            reasons.append(c["note"])
        if reasons:
            print(f"⚠️  {title}")
            for r in reasons:
                print(f"     {r}")
            if args.dry_run or not ask("     Add anyway?"):
                print("     skipped" if not args.dry_run else "     (would ask)")
                continue
        else:
            print(f"✅ {title}")
        accepted.append(c)
        to_add.append(to_anki_note(cfg, c))

    if not to_add:
        print("\nNothing new to add.")
        return
    if args.dry_run:
        print(f"\nDry run: {len(to_add)} card(s) would be added.")
        return
    if not ask(f"\nAdd {len(to_add)} card(s) to deck '{cfg['deck']}'?", default=True):
        print("Nothing added.")
        return

    result = anki(cfg, "addNotes", notes=to_add)
    added = sum(1 for r in result if r)
    print(f"Added {added} card(s).")
    if added < len(to_add):
        print(f"⚠️  {len(to_add) - added} card(s) were rejected by Anki.")


if __name__ == "__main__":
    main()
