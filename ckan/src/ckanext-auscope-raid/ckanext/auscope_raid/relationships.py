"""Validate S08–S11 and serialize their RAiD metadata fragments."""

from collections import Counter
import json
import re
from urllib.parse import urlsplit

from ckan.plugins import toolkit as tk
from ckanext.auscope_composite.navl import composite_repeating_validator
from ckanext.auscope_composite.validation import is_present, parse_json_or_list
from ckanext.scheming.validation import scheming_validator

from ckanext.auscope_core.services.identifiers import normalize_pid, pid_key
from ckanext.auscope_core.services.urls import website_url

OBJECTS = "raid_related_objects"
IDENTIFIERS = "raid_alternate_identifiers"
WEBSITES = "raid_alternate_urls"
ACTIVITIES = "raid_related_raids"
RAID_ID = "raid_id"
RAID_RESOLVER = "https://raid.org/"
RAID_NAME = re.compile(
    r"(?:(?:https?://)?(?:www\.)?(?:raid\.org|doi\.org|dx\.doi\.org|(?:hdl\.)?handle\.net)/)?"
    r"(10\.[0-9]+/[a-z0-9]+)", re.IGNORECASE | re.ASCII,
)
OBJECT_TYPE = "https://vocabulary.raid.org/relatedObject.type.schema/"
OBJECT_CATEGORY_SCHEMA = "https://vocabulary.raid.org/relatedObject.category.schemaUri/386"
RELATIONSHIP_TYPE = "https://vocabulary.raid.org/relatedRaid.type.schema/"

DATACITE_TYPES = {
    "Audiovisual": 273, "Book": 258, "BookChapter": 271, "ComputationalNotebook": 256,
    "ConferencePaper": 264, "ConferenceProceeding": 262, "DataPaper": 255, "Dataset": 269,
    "Dissertation": 253, "Event": 260, "Image": 257, "Instrument": 266,
    "JournalArticle": 250, "Model": 263, "OutputManagementPlan": 247, "PhysicalObject": 270,
    "Preprint": 254, "Report": 252, "Service": 274, "Software": 259, "Sound": 261,
    "Standard": 251, "Text": 265, "Workflow": 249,
}
CROSSREF_TYPES = {
    "book": 258, "book-chapter": 271, "proceedings-article": 264,
    "proceedings": 262, "dataset": 269, "dissertation": 253,
    "grant": 272, "journal-article": 250, "report": 252, "standard": 251,
}


def suggested_type(metadata):
    types = DATACITE_TYPES if metadata.provider == "DataCite" else CROSSREF_TYPES
    number = types.get(metadata.resource_type)
    return OBJECT_TYPE + str(number) if number else None


def clean_text(value):
    return value.strip() if isinstance(value, str) else ""


def raid_url(value):
    match = RAID_NAME.fullmatch(clean_text(value))
    return RAID_RESOLVER + match[1].lower() if match else None


def validate_raid_id(value):
    identifier = raid_url(value)
    if not identifier:
        raise tk.Invalid(tk._("Enter a valid RAiD identifier."))
    return identifier


def website_key(url):
    parsed = urlsplit(url)
    scheme = parsed.scheme
    port = parsed.port
    return (scheme, parsed.hostname, port or (443 if scheme == "https" else 80),
            parsed.path or "/", parsed.query, parsed.fragment)


def _required(row, name, message, issues):
    value = clean_text(row.get(name))
    if not value:
        issues.append(tk._(message))
    return value


def _check_row(name, row, choices):
    """Return the normalized row, duplicate comparison key and any issues."""
    row = dict(row)
    issues = []
    key = None
    if name == IDENTIFIERS:
        row["id"] = _required(row, "id", "Identifier: Required", issues)
        row["type"] = _required(row, "type", "Identifier type: Required", issues)
    elif name == WEBSITES:
        url = website_url(row.get("url"))
        if url:
            row["url"] = url
            key = website_key(url)
        else:
            issues.append(tk._("Enter a valid HTTP or HTTPS website URL."))
    elif name == ACTIVITIES:
        identifier = raid_url(row.get("id"))
        relation = clean_text(row.get("type"))
        if identifier:
            row["id"] = identifier
            key = (identifier, relation)
        else:
            issues.append(tk._("Enter a valid RAiD identifier."))
        if relation not in choices["type"]:
            issues.append(tk._("Relationship: Select an allowed value."))
        else:
            row["type"] = relation
    else:
        scheme = clean_text(row.get("scheme"))
        detected = normalize_pid(row.get("id"))
        # A bare DOI-shaped Handle is ambiguous; an explicit Handle choice resolves it.
        identifier = normalize_pid(row.get("id"), scheme or None)
        if row.get("scheme") not in (None, "") and scheme not in (*choices["scheme"], "https://dx.doi.org/"):
            identifier = None
            issues.append(tk._("Identifier scheme: Select an allowed value."))
        if identifier:
            row["id"], row["scheme"] = identifier
            key = pid_key(*identifier)
        elif not clean_text(row.get("id")):
            issues.append(tk._("Persistent identifier: Required"))
        elif detected and scheme and not issues:
            issues.append(tk._("Identifier URL must match the selected scheme."))
        elif not issues:
            issues.append(tk._("Enter a valid DOI, Handle, RRID or Web Archive snapshot identifier."))
        if not clean_text(row.get("type")):
            issues.append(tk._("Resource type: Required"))
        elif row.get("type") not in choices["type"]:
            issues.append(tk._("Resource type: Select an allowed value."))
        categories = row.get("categories")
        categories = categories if isinstance(categories, list) else [categories] if categories else []
        if not categories:
            issues.append(tk._("Categories: Required"))
        elif any(value not in choices["categories"] for value in categories):
            issues.append(tk._("Categories: Select allowed categories."))
        elif len(set(categories)) != len(categories):
            issues.append(tk._("Categories: Select each category once."))
        row["categories"] = categories
        if "title" in row:
            title = clean_text(row["title"])
            if len(title) > 500 or not isinstance(row["title"], str):
                issues.append(tk._("Resource title must be text of at most 500 characters."))
            if title:
                row["title"] = title
            else:
                row.pop("title")
    return row, key, issues


def _signature(row, subfields):
    # Form controls represent a missing value as an empty string.
    return json.dumps({key: value for key, value in row.items()
                       if value not in (None, "", []) or key not in subfields}, sort_keys=True)


@scheming_validator
def validate_rows(field, schema):
    composite = composite_repeating_validator(dict(field, subfields=[
        dict(item, required=False) for item in field["subfields"]
    ]), schema)
    name = field["field_name"]
    subfields = {item["field_name"] for item in field["subfields"]}
    choices = {item["field_name"]: tuple(choice["value"] for choice in item.get("choices", []))
               for item in field["subfields"]}

    def validate(key, data, errors, context):
        # Composite handles flattened forms and restores signed API-only row metadata.
        # Check required values after normalization and allow unchanged imported rows.
        raw = data.get(key)
        if raw is not None and raw is not tk.missing:
            api_rows, _ = parse_json_or_list(raw)
            if any(isinstance(row, dict) and not any(is_present(row.get(name)) for name in subfields)
                   for row in api_rows or []):
                errors.setdefault(key, []).append(tk._("Each entry must include its required fields."))
        composite(key, data, errors, context)
        if errors.get(key):
            return
        rows, _ = parse_json_or_list(data.get(key))
        if not rows:
            return
        package = context.get("package")
        extras = package.extras if package else {}
        previous, _ = parse_json_or_list(extras.get(name))
        saved = Counter(_signature(row, subfields) for row in previous or [] if isinstance(row, dict))
        own_id = raid_url(data.get((RAID_ID,))) or raid_url(extras.get(RAID_ID))
        seen = {}
        result = []
        for index, row in enumerate(rows, 1):
            updated, duplicate, issues = _check_row(name, row, choices)
            signature = _signature(row, subfields)
            unchanged = saved[signature] > 0
            if unchanged:
                saved[signature] -= 1
            if own_id and name == ACTIVITIES and updated.get("id") == own_id:
                errors.setdefault(key, []).append(tk._(
                    "Entry {row}: A research activity cannot relate to itself."
                ).format(row=index))
            if duplicate is not None:
                earlier = seen.get(duplicate)
                if earlier and not (unchanged and earlier[1]):
                    issues.append(tk._(
                        "Already listed in entry {entry}. Edit or remove the duplicate."
                    ).format(entry=earlier[0]))
                    unchanged = False
                if not earlier:
                    seen[duplicate] = (index, unchanged)
            if issues and not unchanged:
                errors.setdefault(key, []).extend(
                    tk._("Entry {row}: {message}").format(row=index, message=issue) for issue in issues
                )
            result.append(row if issues and unchanged else updated)
        data[key] = json.dumps(result, ensure_ascii=False)

    return validate


def serialize_relationships(record):
    """Map local rows to the canonical RAiD S08–S11 JSON structures."""
    def rows(name):
        values, issues = parse_json_or_list(record.get(name))
        if issues:
            raise ValueError(f"Invalid RAiD metadata in {name}")
        return values

    def term(value, schema):
        return {"id": value, "schemaUri": schema}

    sections = {
        "relatedObject": [
            {
                "id": row["id"], "schemaUri": row["scheme"],
                "type": term(row["type"], OBJECT_TYPE + "329"),
                "category": [term(value, OBJECT_CATEGORY_SCHEMA) for value in row["categories"]],
            }
            for row in rows(OBJECTS)
        ],
        "alternateIdentifier": [{"id": row["id"], "type": row["type"]} for row in rows(IDENTIFIERS)],
        "alternateUrl": [{"url": row["url"]} for row in rows(WEBSITES)],
        "relatedRaid": [
            {"id": row["id"], "type": term(row["type"], RELATIONSHIP_TYPE + "367")}
            for row in rows(ACTIVITIES)
        ],
    }
    return {name: values for name, values in sections.items() if values}

