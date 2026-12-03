# French → Anki vocab pipeline

ChatGPT generates cards, you paste them into `inbox.txt`, and `add.py` checks for duplicates and adds them to Anki.

Card: **front** = Vietnamese meaning + word type + Vietnamese example ·
**back** = French word + conjugation (verbs only) + French example.

## Requirements (every machine)

- Anki desktop, open while you run the scripts
- AnkiConnect add-on: Anki → Tools → Add-ons → Get Add-ons → code `2055492159`, then restart Anki
- Python 3.8+ (standard library only, nothing to install)

## First time on a machine

```sh
git clone <this repo> && cd <repo>
python3 setup.py
```

`setup.py` creates the deck, the `FR-VI` note type, the card style and the study settings.
It is safe to re-run at any time; it updates instead of duplicating.

## Daily use

1. In ChatGPT, use the prompt in `prompt.md` (e.g. as a Custom GPT / Project instructions), type a word.
2. Click **Copy** on the code block, paste it into `inbox.txt` (replace the old content).
3. Run:
   ```sh
   python3 add.py            # preview, answer y/n for ⚠️, confirm
   python3 add.py --dry-run  # only preview
   ```
4. Sync Anki (AnkiWeb) to get the new cards on your phone.

Preview legend: ✅ new · ⚠️ similar to an existing card (you decide) · ❌ exact duplicate (skipped).

Duplicate rules:
- exact: same French word (case, accents and le/la/l'/un/une ignored) **and** same word type
- similar: French spelling ≥ 85 % alike, same word with another type, or same Vietnamese meaning

## Customize

| What | Where |
|---|---|
| deck name, AnkiConnect URL, similarity threshold | `config.json` (or env vars `ANKI_DECK`, `ANKI_CONNECT_URL`) |
| card layout | `card/front.html`, `card/back.html` |
| card style (desktop + phone, light + dark) | `card/style.css` |
| study limits / learning steps | `setup_study_settings()` in `setup.py` |

After editing anything in `card/` or the study settings, run `python3 setup.py` again.

## Where your vocab lives

The cards live in your Anki collection, not in this repo. Use AnkiWeb sync to share them
between computers and phone. This repo only holds the tooling. `inbox.txt` is git-ignored.

## Updating safely (old cards)

- **Layout / style** (`card/*`): changes apply to all cards, old and new. Review progress is never touched.
- **New field**: add it to `FIELDS` in `common.py`, then run `setup.py`. Old cards get the field empty;
  use `{{#Field}}...{{/Field}}` in the templates so empty fields show nothing.
- **Never rename or delete a field** in `FIELDS`. Deleting a field erases that data on every card;
  renaming breaks the scripts on machines that are not updated.
- **Duplicate rules**: the key is recomputed from French + Type each run, so new rules apply to old cards too.
- **Study settings**: apply immediately to all cards in the deck; existing intervals are kept.
- **Prompt format**: `add.py` rejects lines in the old format with a clear message, so old ChatGPT output
  can't be imported into the wrong fields.
- Anki keeps automatic backups (Tools → Create Backup / File → Switch Profile → Open Backup)
  and logs every deleted note in `deleted.txt` in the profile folder.
