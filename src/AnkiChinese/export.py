import genanki
import csv
import os
from pathlib import Path
import re as regex
import base64
import tempfile

from .anki_connect import AnkiConnectError


NOTE_FIELDS = (
    "Hanzi",
    "Traditional",
    "Definition",
    "Pinyin",
    "Examples",
    "Formation",
    "Frequency Rank",
    "Frequency Score",
    "HSK",
    "Audio",
)


def get_full_path(relative_path):
    return os.path.join(os.path.dirname(__file__), relative_path)


def gen_csv(interface, results, output):
    interface.print("Started generating CSV")
    fields = list(dict.fromkeys(field for row in results for field in row))
    with open(output, "w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t")
        writer.writeheader()
        writer.writerows(results)
    interface.print("Finished generating " + os.path.basename(output))


def gen_model():
    templates = Path(__file__).parent / "card_template"
    writing = templates / "writing"
    reading = templates / "reading"

    return genanki.Model(
        1354988330,
        "AnkiChinese",
        fields=[{"name": field} for field in NOTE_FIELDS],
        templates=[
            {
                "name": "AnkiChinese Writing",
                "qfmt": (writing / "front.html").read_text(encoding="utf-8"),
                "afmt": (writing / "back.html").read_text(encoding="utf-8"),
            },
            {
                "name": "AnkiChinese Simplified Reading",
                "qfmt": (reading / "front.html").read_text(encoding="utf-8"),
                "afmt": (reading / "back.html").read_text(encoding="utf-8"),
            },
            {
                "name": "AnkiChinese Traditional Reading",
                "qfmt": (reading / "traditional_front.html").read_text(encoding="utf-8"),
                "afmt": (reading / "traditional_back.html").read_text(encoding="utf-8"),
            }
        ],
        css=(templates / "styles.css").read_text(encoding="utf-8"),
        sort_field_index=0,
    )


def gen_note(model, data):
    return genanki.Note(
        model=model,
        fields=[data[field] for field in NOTE_FIELDS],
        guid=genanki.guid_for(data["Hanzi"]),
    )


def audio_files(results, *, existing_names=()):
    names = sorted({
        name
        for result in results
        for name in regex.findall(r"\[sound:([^\]]+)\]", result.get("Audio") or "")
    })
    invalid = [
        name for name in names
        if name in (".", "..") or "/" in name or "\\" in name
        or os.path.basename(name) != name
    ]
    if invalid:
        raise ValueError("invalid audio filename(s): " + ", ".join(invalid))
    paths = [os.path.join("ankichinese_audio", name) for name in names if name not in existing_names]
    missing = [os.path.basename(path) for path in paths if not os.path.isfile(path)]
    if missing:
        raise ValueError(
            "local audio file(s) are missing: " + ", ".join(missing)
            + ". Run card generation again to recreate them."
        )
    return paths


def gen_anki(interface, results, output):
    if interface:
        interface.print("Started generating AnkiChinese deck")
    output_path = os.path.abspath(output)
    output_name = os.path.splitext(os.path.basename(output_path))[0]
    deck = genanki.Deck(2085137232, output_name)
    model = gen_model()
    for data in results:
        deck.add_note(gen_note(model, data))

    package = genanki.Package(deck)
    package.media_files.extend(audio_files(results))
    package.media_files.append(get_full_path("card_template/_CNstrokeorder.ttf"))
    package.write_to_file(output_path)
    if interface:
        interface.print("Finished generating " + output_name + ".apkg")


def plan_update(results, notes, model_fields):
    supported_fields = [field for field in model_fields if field in NOTE_FIELDS]
    if "Hanzi" not in model_fields:
        raise ValueError("Selected note type must contain a 'Hanzi' field.")

    notes_by_hanzi = {}
    for note in notes:
        value = note.get("fields", {}).get("Hanzi", {}).get("value", "")
        notes_by_hanzi.setdefault(value, []).append(note)

    updates = []
    additions = []
    for result in results:
        hanzi = result.get("Hanzi", "")
        fields = {name: str(result.get(name) or "") for name in supported_fields}
        if hanzi in notes_by_hanzi:
            for note in notes_by_hanzi[hanzi]:
                updated = {
                    name: value
                    for name, value in fields.items()
                    if (name not in {"Formation", "Audio"} or value)
                    and note.get("fields", {}).get(name, {}).get("value", "") != value
                }
                if updated:
                    updates.append((note["noteId"], updated))
        else:
            additions.append({name: str(result.get(name) or "") for name in model_fields})

    return updates, additions


def update_anki(interface, results, anki, deck_name: str, model_name: str):
    interface.print(
        "Started updating\n\tdeck:\t\t" + deck_name + "\n\tmodel:\t\t" + model_name
    )

    notes = anki.notes(deck_name, model_name)
    model_fields = anki.model_fields(model_name)
    updates, additions = plan_update(results, notes, model_fields)
    media_paths = []
    try:
        if "Audio" in model_fields and any(result.get("Audio") for result in results):
            media_paths = audio_files(results, existing_names=anki.media_filenames())
    except ValueError as exc:
        interface.print(f"Cannot update: {exc}")
        return

    interface.print("\nUpdate summary for {} / {}:".format(deck_name, model_name))
    interface.print("Notes to update: {}".format(len(updates)))
    interface.print("Notes to add: {}".format(len(additions)))
    interface.print("Audio files to upload: {}".format(len(media_paths)))
    if not interface.confirm("Apply these changes to Anki?"):
        interface.print("Update canceled")
        return

    apply_update(
        interface, anki, deck_name, model_name, model_fields, updates, additions, media_paths
    )


def apply_update(
    interface, anki, deck_name, model_name, model_fields, updates, additions, media_paths
):
    package_path = None
    applied = 0
    try:
        if additions:
            model_id = anki.model_ids().get(model_name)
            deck_id = anki.deck_ids().get(deck_name)
            templates = anki.model_templates(model_name)
            styling = anki.model_styling(model_name)
            if model_id is None or deck_id is None or not templates:
                raise AnkiConnectError(
                    "Could not read the selected Anki deck and note type to "
                    "prepare a safe package import."
                )

            package_templates = [
                {
                    "name": name,
                    "qfmt": template.get("Front", ""),
                    "afmt": template.get("Back", ""),
                }
                for name, template in templates.items()
            ]
            is_cloze = any(
                "{{cloze:" in (template["qfmt"] + template["afmt"]).lower()
                for template in package_templates
            )
            model = genanki.Model(
                model_id,
                model_name,
                fields=[{"name": field} for field in model_fields],
                templates=package_templates,
                css=styling.get("css", ""),
                model_type=1 if is_cloze else 0,
            )

            deck = genanki.Deck(deck_id, deck_name)
            for fields in additions:
                deck.add_note(
                    genanki.Note(
                        model=model,
                        fields=[str(fields.get(field) or "") for field in model_fields],
                        guid=genanki.guid_for(fields.get("Hanzi", "")),
                    )
                )
            package = genanki.Package(deck)
            package_file = tempfile.NamedTemporaryFile(
                prefix="ankichinese_update_", suffix=".apkg", delete=False
            )
            package_path = package_file.name
            package_file.close()
            package.write_to_file(package_path)

        with interface.progress("Uploading audio", len(media_paths), "file") as advance:
            for media_path in media_paths:
                with open(media_path, "rb") as media_file:
                    anki.invoke(
                        "storeMediaFile",
                        filename=os.path.basename(media_path),
                        data=base64.b64encode(media_file.read()).decode("ascii"),
                        deleteExisting=False,
                    )
                applied += 1
                advance(1)

        note_total = len(updates) + len(additions)
        with interface.progress("Applying note updates", note_total, "note") as advance:
            for note_id, fields in updates:
                anki.invoke("updateNoteFields", note={"id": note_id, "fields": fields})
                applied += 1
                advance(1)
            if additions:
                imported = anki.invoke("importPackage", path=package_path)
                if imported is False:
                    raise ValueError("AnkiConnect could not import the generated package.")
                imported_notes = anki.notes(deck_name, model_name)
                imported_by_hanzi = {
                    note.get("fields", {}).get("Hanzi", {}).get("value", ""): note
                    for note in imported_notes
                }
                missing_hanzi = [
                    fields.get("Hanzi", "")
                    for fields in additions
                    if fields.get("Hanzi", "") not in imported_by_hanzi
                    or not imported_by_hanzi[fields.get("Hanzi", "")].get("cards")
                ]
                if missing_hanzi:
                    raise ValueError(
                        "Could not verify imported notes for: {}. Run Check "
                        "Database before retrying.".format(", ".join(missing_hanzi))
                    )
                applied += len(additions)
                advance(len(additions))
    except (AnkiConnectError, OSError, ValueError) as exc:
        raise AnkiConnectError(
            "The update stopped after {} confirmed operation(s). Partial changes "
            "may be present; check Anki before retrying. {}".format(applied, exc)
        ) from exc
    finally:
        if package_path and os.path.exists(package_path):
            os.remove(package_path)

    interface.print(
        "Finished updating {} {} ({} updated, {} added).".format(
            deck_name, model_name, len(updates), len(additions)
        )
    )
