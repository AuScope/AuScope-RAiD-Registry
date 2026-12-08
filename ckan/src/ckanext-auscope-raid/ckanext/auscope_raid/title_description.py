"""Adapt the CKAN title and description fields to and from their form rows."""

from datetime import date

from ckanext.auscope_composite.row_metadata import composite_form_rows
from ckanext.auscope_composite.validation import parse_flattened, parse_json_or_list

TITLE_TYPE = "https://vocabulary.raid.org/title.type.schema/"
DESCRIPTION_TYPE = "https://vocabulary.raid.org/description.type.schema/"
LANGUAGE_SCHEMA = "https://www.iso.org/standard/74575.html"
PRIMARY_TITLE = TITLE_TYPE + "5"
ACRONYM = TITLE_TYPE + "156"
ALTERNATIVE_TITLE = TITLE_TYPE + "4"
PRIMARY_DESCRIPTION = DESCRIPTION_TYPE + "318"
OBJECTIVES = DESCRIPTION_TYPE + "7"
REPEATING_FIELDS = ("raid_titles", "raid_descriptions")


def prepare_optional_rows(extras):
    """A blank dedicated acronym or objectives control represents no row."""
    for field in REPEATING_FIELDS:
        rows, consumed, _issues = parse_flattened(field, extras)
        for index, row in rows:
            if row.get("dedicated") != "yes":
                continue
            prefix = f"{field}-{index}-"
            extras.pop(prefix + "dedicated", None)
            text = row.get("text", "")
            if isinstance(text, str) and not text.strip():
                for name in consumed:
                    if name.startswith(prefix):
                        extras.pop(name, None)


def form_rows(field, data):
    """Promote one suitable row to a dedicated control while retaining the rest."""
    name = field["field_name"]
    submitted_rows, consumed, _issues = parse_flattened(name, data)
    if consumed:
        rows = [(index, row) for index, row in submitted_rows if index]
    else:
        rows = list(enumerate(composite_form_rows(name, field["subfields"], data, 0), 1))
    titles = name == "raid_titles"
    identifier = ACRONYM if titles else OBJECTIVES
    dedicated = None
    additional = []
    history = []
    today = date.today().isoformat()
    for index, row in rows:
        is_dedicated = row.get("dedicated") == "yes"
        if not consumed and row.get("type") == identifier:
            end = row.get("end") or ""
            is_dedicated = not titles or (
                (not end or end >= today[:len(end)]) and (row.get("start") or "") <= today
            )
        if dedicated is None and is_dedicated:
            dedicated = (index, row)
        elif titles and row.get("type") == PRIMARY_TITLE:
            history.append((index, row))
        else:
            additional.append((index, row))
    next_index = max((index for index, _row in rows), default=0) + 1
    return {
        "dedicated": dedicated or (next_index, {}),
        "additional": additional,
        "history": history,
        "next_index": next_index if dedicated else next_index + 1,
    }


def serialize_title_description(record):
    """Return validated CKAN metadata in the RAiD title and description shape."""
    def entry(row, schema):
        result = {"text": row["text"], "type": {"id": row["type"], "schemaUri": schema}}
        if row.get("language"):
            result["language"] = {"id": row["language"], "schemaUri": LANGUAGE_SCHEMA}
        if schema == TITLE_TYPE + "376":
            for local, wire in (("start", "startDate"), ("end", "endDate")):
                if row.get(local):
                    result[wire] = row[local]
        return result

    titles, _ = parse_json_or_list(record.get("raid_titles"))
    descriptions, _ = parse_json_or_list(record.get("raid_descriptions"))
    primary = {
        "text": record["title"], "type": PRIMARY_TITLE,
        "start": record.get("raid_title_start"), "language": record.get("raid_title_language"),
    }
    summary = {
        "text": record.get("notes"), "type": PRIMARY_DESCRIPTION,
        "language": record.get("raid_description_language"),
    }
    return {
        "title": [entry(row, TITLE_TYPE + "376") for row in [primary, *titles]],
        "description": [
            entry(row, DESCRIPTION_TYPE + "320")
            for row in [summary, *descriptions] if row["text"]
        ],
    }
