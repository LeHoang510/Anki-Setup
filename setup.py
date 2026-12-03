#!/usr/bin/env python3
"""One-time (and safe to re-run) setup: deck, note type, card style, study settings.

Run it on any machine where Anki + AnkiConnect is open. Re-run it after editing
card/front.html, card/back.html or card/style.css to push the new style to Anki.
"""
from common import FIELDS, anki, load_config, read_text

CARD_NAME = "Viet -> French"


def setup_note_type(cfg):
    name = cfg["note_type"]
    front, back, css = read_text("card", "front.html"), read_text("card", "back.html"), read_text("card", "style.css")

    if name not in anki(cfg, "modelNames"):
        anki(
            cfg,
            "createModel",
            modelName=name,
            inOrderFields=FIELDS,
            css=css,
            isCloze=False,
            cardTemplates=[{"Name": CARD_NAME, "Front": front, "Back": back}],
        )
        print(f"Created note type '{name}'.")
        return

    existing = anki(cfg, "modelFieldNames", modelName=name)
    for i, field in enumerate(FIELDS):
        if field not in existing:
            anki(cfg, "modelFieldAdd", modelName=name, fieldName=field, index=i)
            print(f"Added missing field '{field}'.")
    template = anki(cfg, "modelTemplates", modelName=name)
    card_name = next(iter(template)) if template else CARD_NAME
    anki(cfg, "updateModelTemplates", model={"name": name, "templates": {card_name: {"Front": front, "Back": back}}})
    anki(cfg, "updateModelStyling", model={"name": name, "css": css})
    print(f"Updated templates and style of '{name}'.")


def setup_study_settings(cfg):
    deck = cfg["deck"]
    conf = anki(cfg, "getDeckConfig", deck=deck)

    # No daily caps: you decide how many new words to study each day.
    # Anki shows every new card available; stop whenever you want.
    conf["new"]["perDay"] = 9999
    conf["rev"]["perDay"] = 9999

    # New word: see it again after 1 min, then 10 min, then next day.
    conf["new"]["delays"] = [1.0, 10.0]
    # Forgot a word you knew: bring it back after 10 min, then again 1 h later,
    # so mistakes come back quickly in the same session.
    conf["lapse"]["delays"] = [10.0, 60.0]
    conf["lapse"]["minInt"] = 1
    # A word you keep failing (8 times) gets the tag "leech" but stays in rotation.
    conf["lapse"]["leechFails"] = 8
    conf["lapse"]["leechAction"] = 1

    # Show due reviews (incl. past mistakes) before new words, so skipped days
    # are caught up first, then new words.
    conf["newMix"] = 1
    conf["new"]["bury"] = False
    conf["rev"]["bury"] = False

    anki(cfg, "saveDeckConfig", config=conf)
    print(f"Study settings saved on preset '{conf['name']}' (used by deck '{deck}').")


def main():
    cfg = load_config()
    anki(cfg, "createDeck", deck=cfg["deck"])
    setup_note_type(cfg)
    setup_study_settings(cfg)
    print("Setup done.")


if __name__ == "__main__":
    main()
