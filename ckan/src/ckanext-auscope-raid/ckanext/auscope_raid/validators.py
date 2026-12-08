"""Local RAiD metadata rules applied by Scheming on create and update."""

import calendar
import json
import os
import re
from collections.abc import Mapping
from datetime import date, datetime
from urllib.parse import unquote, urlsplit

import ckan.plugins.toolkit as tk
from ckanext.auscope_composite.navl import composite_repeating_validator
from ckanext.auscope_composite.validation import parse_flattened, parse_json_or_list
from ckanext.auscope_core.services.vocabulary.ror import (
    InvalidVocabularyInput,
    normalize_ror_id,
)
from ckanext.scheming.validation import scheming_validator
from iso639 import Language, LanguageNotFoundError

from ckanext.auscope_raid import contributor_details
from ckanext.auscope_raid import title_description


OPEN = "https://vocabularies.coar-repositories.org/access_rights/c_abf2/"
EMBARGOED = "https://vocabularies.coar-repositories.org/access_rights/c_f1cf/"
ORGANISATIONS = "raid_organisations"
RELATED_OBJECTS = "raid_related_objects"
LEAD_ORGANISATION = "https://vocabulary.raid.org/organisation.role.schema/182"
PRIMARY_TITLE = title_description.PRIMARY_TITLE
CONTRIBUTORS = "raid_contributors"
POSITION_SCHEMA = "https://vocabulary.raid.org/contributor.position.schema/305"
LEGACY_POSITION_FIELDS = ("position", "position_start", "position_end")
GROUPS = ("raid_titles", "raid_descriptions", ORGANISATIONS, RELATED_OBJECTS)
EMBARGO_FIELDS = ("raid_embargo_expiry", "raid_access_statement")
ACCESS_LANGUAGE = "raid_access_statement_language"
DATE_PATTERN = re.compile(r"([0-9]{4})(?:-([0-9]{2})(?:-([0-9]{2}))?)?")
ORCID = re.compile(
    r"(?:(?:https?://)?((?:sandbox\.)?orcid\.org)/)?"
    r"([0-9]{4}-?[0-9]{4}-?[0-9]{4}-?[0-9]{3}[0-9X])/?",
    re.IGNORECASE | re.ASCII,
)
ISNI = re.compile(r"(?:https?://)?isni\.org/(?:isni/)?([0-9]{15}[0-9X])/?",
                  re.IGNORECASE | re.ASCII)
DOI_RESOLVER = "https://doi.org/"
LEGACY_DOI_RESOLVER = "https://dx.doi.org/"
HANDLE_RESOLVER = "https://hdl.handle.net/"
RRID_RESOLVER = "https://scicrunch.org/resolver/"
ARCHIVE_RESOLVER = "https://web.archive.org/"
DOI_PATH = re.compile(r"10\.[0-9]+(?:\.[0-9]+)*/[^?#]+")
RELATED_OBJECT_FORMATS = {
    DOI_RESOLVER: DOI_PATH,
    LEGACY_DOI_RESOLVER: DOI_PATH,
    HANDLE_RESOLVER: re.compile(r"[0-9]+(?:\.[0-9]+)*/[^?#]+"),
    RRID_RESOLVER: re.compile(r"RRID:[A-Za-z0-9]+_[A-Za-z0-9_.:-]+"),
    ARCHIVE_RESOLVER: re.compile(r"web/([0-9]{14})/(https?://.+)"),
}
INVALID_URL_CHARACTERS = re.compile(r'[\s\x00-\x1f\x7f<>"\\]|%(?![0-9a-fA-F]{2})')


def _text(value, limit=None):
    if value is None or value is tk.missing:
        return ""
    if not isinstance(value, str):
        raise tk.Invalid(tk._("Enter text."))
    value = value.strip()
    if limit and len(value) > limit:
        raise tk.Invalid(tk._("Use at most {limit} characters.").format(limit=limit))
    return value


def title(value):
    return _text(value, 100)


def description(value):
    if isinstance(value, str):
        value = value.replace("\r\n", "\n").replace("\r", "\n")
    return _text(value, 1000)


def access_statement(value):
    return _text(value, 1000)


def language(value):
    value = _text(value)
    if not value:
        return value
    if re.fullmatch(r"[A-Za-z]{3}", value):
        value = value.lower()
        try:
            if Language.from_part3(value).status == "A":
                return value
        except LanguageNotFoundError:
            pass
    raise tk.Invalid(tk._("Enter an assigned ISO 639-3 language code."))


def _date_bounds(value):
    match = DATE_PATTERN.fullmatch(value)
    if not match:
        raise ValueError(value)
    year, month, day = (int(part) if part else None for part in match.groups())
    first = date(year, month if month is not None else 1, day if day is not None else 1)
    last_month = month if month is not None else 12
    last = date(
        year,
        last_month,
        day if day is not None else calendar.monthrange(year, last_month)[1],
    )
    return first, last


def activity_date(value):
    value = _text(value)
    if value:
        try:
            _date_bounds(value)
        except ValueError as exc:
            raise tk.Invalid(tk._("Enter a valid date as YYYY, YYYY-MM or YYYY-MM-DD.")) from exc
    return value


def embargo_date(value):
    value = _text(value)
    if value:
        try:
            date.fromisoformat(value)
            if not DATE_PATTERN.fullmatch(value) or len(value) != 10:
                raise ValueError(value)
        except ValueError as exc:
            raise tk.Invalid(tk._("Enter a valid embargo expiry as YYYY-MM-DD.")) from exc
    return value


def contributor_orcid_host():
    return "sandbox.orcid.org" if os.getenv("AUSCOPE_ORCID_ENVIRONMENT") == "sandbox" else "orcid.org"


def contributor_id(value):
    value = _text(value)
    if not value:
        return value
    orcid = ORCID.fullmatch(value)
    isni = ISNI.fullmatch(value)
    if orcid:
        default_host = contributor_orcid_host()
        host = (orcid[1] or default_host).lower()
        if host == "sandbox.orcid.org" and host != default_host:
            raise tk.Invalid(tk._("Sandbox ORCID iDs require the sandbox environment."))
        digits = orcid[2].replace("-", "").upper()
        canonical = f"https://{host}/" + "-".join(digits[i:i + 4] for i in range(0, 16, 4))
    elif isni:
        digits = isni[1].upper()
        canonical = f"https://isni.org/isni/{digits}"
    else:
        raise tk.Invalid(tk._("Enter an ORCID iD or ISNI URL."))
    total = 0
    for digit in digits[:-1]:
        total = (total + int(digit)) * 2
    check = (12 - total % 11) % 11
    if digits[-1] != ("X" if check == 10 else str(check)):
        raise tk.Invalid(tk._("The contributor identifier check digit is invalid."))
    return canonical


def contributor_email(value, context):
    value = _text(value, 254)
    try:
        return tk.get_validator("email_validator")(value, context)
    except tk.Invalid as error:
        raise tk.Invalid(tk._("Enter a valid email address.")) from error


def contributor_name(value):
    return _text(value, 200)


def contributor_honorific(value):
    return _text(value, 40)


def _bind_contributor_details(row):
    original = row.pop("contributor_details_pid", "")
    if original:
        try:
            matches = contributor_id(original) == row["id"]
        except tk.Invalid:
            matches = False
        if not matches:
            for field in ("contributor_honoury_title", "contributor_name",
                          "contributor_name_source", contributor_details.EMAIL):
                row.pop(field, None)
    if row.get("contributor_name"):
        row["contributor_name_source"] = "orcid" if row.get("contributor_name_source") == "orcid" else "manual"
    else:
        row.pop("contributor_name_source", None)
    for field in ("contributor_name", "contributor_honoury_title"):
        if not row.get(field):
            row.pop(field, None)


def choice_list(value):
    if value in (None, ""):
        return []
    return value if isinstance(value, list) else [value]


def organisation_id(value):
    value = _text(value)
    if not value:
        return value
    try:
        return normalize_ror_id(value)
    except InvalidVocabularyInput as exc:
        raise tk.Invalid(tk._("Enter a valid Research Organization Registry (ROR) ID.")) from exc


def organisation_name(value):
    return _text(value, 512)


def _valid_archive_snapshot(match):
    try:
        timestamp = match[1]
        datetime.fromisoformat(f"{timestamp[:8]}T{timestamp[8:]}")
        original = urlsplit(match[2])
        return bool(original.hostname and original.username is None
                    and (original.port is None or original.port > 0))
    except ValueError:
        return False


def related_object_id(value):
    value = _text(value)
    if not value:
        raise tk.Invalid(tk._("Enter a persistent identifier URL."))
    if not INVALID_URL_CHARACTERS.search(value):
        lower_value = value.lower()
        for resolver, pattern in RELATED_OBJECT_FORMATS.items():
            if not lower_value.startswith(resolver):
                continue
            suffix = value[len(resolver):]
            match = pattern.fullmatch(suffix)
            if match and (resolver != ARCHIVE_RESOLVER or _valid_archive_snapshot(match)):
                return resolver + suffix
            break
    raise tk.Invalid(tk._("Enter a valid HTTPS DOI, Handle, RRID or Web Archive snapshot URL."))


def prepare(key, data, errors, context):
    tk.get_validator("duplicate_extras_key")(key, data, errors, context)
    for extra_key, value in data.items():
        if extra_key[0] == "extras" and extra_key[-1] == "key" and str(value).startswith("raid_"):
            _issue(errors, "extras_validation", tk._("Supply RAiD metadata as named fields."))
            break
    access_key = ("raid_access_type",)
    if data.get(access_key) in (None, "", tk.missing):
        data[access_key] = OPEN
    if data[access_key] == OPEN:
        for field in (*EMBARGO_FIELDS, ACCESS_LANGUAGE):
            data[(field,)] = ""
    title_description.prepare_optional_rows(data.get(("__extras",), {}))
    package = context.get("package")
    previous = package.extras if package else {}
    for text_field, language_field in (("title", "raid_title_language"),
                                       ("notes", "raid_description_language")):
        supplied = _value(data, language_field)
        if _has_text(data, text_field) and isinstance(supplied, str) and not supplied.strip():
            data[(language_field,)] = previous.get(language_field) or _default_metadata_language()
    start = _value(data, "raid_title_start")
    if _has_text(data, "title") and isinstance(start, str) and not start.strip():
        data[("raid_title_start",)] = previous.get("raid_title_start") or _default_title_start(context)
    if package and package.notes and _value(data, "notes") == "" and (
        _value(data, "raid_description_language") == previous.get("raid_description_language")
    ):
        # CKAN patch merges the old language code even when its text is cleared.
        data[("raid_description_language",)] = ""


def _value(data, name):
    value = data.get((name,), tk.missing)
    return "" if value is tk.missing or value is None else value


def _has_text(data, name):
    value = _value(data, name)
    return isinstance(value, str) and bool(value.strip())


def _default_metadata_language():
    return language(tk.config.get("ckanext.auscope_raid.default_language", "eng"))


def _default_title_start(context):
    created = getattr(context.get("package"), "metadata_created", None)
    return (created.date() if created else date.today()).isoformat()


@scheming_validator
def title_description_rows(field, schema):
    validate_rows = composite_repeating_validator(field, schema)

    def validate(key, data, errors, context):
        validate_rows(key, data, errors, context)
        if errors.get(key) or not _value(data, key[-1]):
            return
        rows, issues = parse_json_or_list(data[key])
        if issues or not rows:
            return
        default_language = _default_metadata_language()
        default_start = _default_title_start(context)
        for row in rows:
            if default_language and not row.get("language"):
                row["language"] = default_language
            if key[-1] == "raid_titles" and row["type"] != PRIMARY_TITLE and not row.get("start"):
                row["start"] = default_start
        data[key] = json.dumps(rows, ensure_ascii=False)

    return validate


def _issue(errors, field, message):
    errors.setdefault((field,), []).append(message)


def _is_draft(data, context):
    return _value(data, "state") == "draft" and (
        not context.get("save") or tk.config["ckan.dataset.create_on_ui_requires_resources"]
    )


def _check_order(errors, field, start, end, message):
    if start and end and _date_bounds(end)[1] < _date_bounds(start)[0]:
        _issue(errors, field, message)


def _check_titles(data, errors, rows, draft, today):
    field = "raid_titles"
    start_field = "raid_title_start"
    current_start = None
    if not errors.get((start_field,)) and _value(data, start_field):
        current_start = _date_bounds(_value(data, start_field))[0]
        if current_start > today:
            _issue(errors, start_field, tk._("The current primary title cannot start in the future."))

    history = []
    for number, row in enumerate(rows, 1):
        start, end = row.get("start"), row.get("end")
        _check_order(errors, field, start, end, tk._(
            "Title {row}: End date precedes start date."
        ).format(row=number))
        if row["type"] != PRIMARY_TITLE:
            continue
        if not start or not end:
            _issue(errors, field, tk._(
                "Title {row}: Enter start and end dates for the historical primary title."
            ).format(row=number))
            continue
        first, last = _date_bounds(start)[0], _date_bounds(end)[1]
        if last >= today:
            _issue(errors, field, tk._(
                "Title {row}: A historical primary title must have ended before today."
            ).format(row=number))
        if first <= last:
            history.append((first, last, number))

    if history and not draft and current_start is None and not errors.get((start_field,)):
        _issue(errors, start_field, tk._("Enter the current primary title's start date when recording its history."))
    latest_end = None
    for first, last, number in sorted(history):
        if (latest_end is not None and first <= latest_end) or (current_start and last >= current_start):
            _issue(errors, field, tk._(
                "Title {row}: Primary title periods must not overlap."
            ).format(row=number))
        latest_end = max(latest_end, last) if latest_end is not None else last


def _check_group_choices(errors, field, rows, subfields):
    for number, row in enumerate(rows, 1):
        for subfield in subfields:
            choices = subfield.get("choices")
            if not choices:
                continue
            name = subfield["field_name"]
            value = row.get(name)
            allowed = [choice["value"] for choice in choices]
            if subfield.get("preset") == "multiple_checkbox":
                if value is None or value == "":
                    continue
                values = value if isinstance(value, list) else [value]
                if any(item not in allowed for item in values):
                    message = (tk._("{label} {row}: Select allowed categories.")
                               if field == RELATED_OBJECTS
                               else tk._("{label} {row}: Use CRediT roles."))
                    _issue(errors, field, message.format(label=subfield["label"], row=number))
                elif len(set(values)) != len(values):
                    message = (tk._("{label} {row}: Select each category once.")
                               if field == RELATED_OBJECTS
                               else tk._("{label} {row}: Select each role once."))
                    _issue(errors, field, message.format(label=subfield["label"], row=number))
            elif value not in (None, "") and value not in allowed:
                _issue(errors, field, tk._("{label} {row}: Select an allowed value.").format(
                    label=subfield["label"], row=number
                ))


def contributor_positions(row):
    """Read current storage and legacy scalar positions for form and display."""
    position = row.get("position")
    if isinstance(position, list):
        return position
    if not position:
        return []
    return [{
        "id": position,
        "schemaUri": POSITION_SCHEMA,
        "startDate": row.get("position_start") or "",
        "endDate": row.get("position_end") or "",
    }]


def contributor_position_form_rows(row):
    """Read submitted controls on redisplay, including an explicitly empty history."""
    positions, consumed, _issues = parse_flattened("position", row)
    if consumed:
        return [position for index, position in positions if index]
    return contributor_positions(row)


def current_contributor_position(row):
    today = date.today().isoformat()
    current = []
    for position in contributor_positions(row):
        if not isinstance(position, Mapping):
            continue
        start = position.get("startDate") or ""
        end = position.get("endDate") or ""
        if isinstance(start, str) and isinstance(end, str) and start <= today and (
            not end or end >= today[:len(end)]
        ):
            current.append(position)
    return max(current, key=lambda position: position.get("startDate") or "", default=None)


def _nest_position_form_values(extras, errors):
    """Convert indexed card controls to a single Composite subfield."""
    rows, _consumed, _issues = parse_flattened(CONTRIBUTORS, extras)
    nested = False
    for index, row in rows:
        positions, consumed, issues = parse_flattened("position", row)
        if not consumed:
            continue
        nested = True
        prefix = f"{CONTRIBUTORS}-{index}-"
        for name in consumed:
            extras.pop(prefix + name, None)
        history = [
            position for position_index, position in positions
            if position_index and any(position.values())
        ]
        if issues:
            _issue(errors, CONTRIBUTORS, tk._("Invalid position form fields."))
        if history or row.get("id"):
            extras[prefix + "position"] = json.dumps(history, ensure_ascii=False)
    return nested


def _check_position_history(history, allowed, undated, message):
    seen = set()
    periods = []
    positions = []
    for number, position in enumerate(history, 1):
        if not isinstance(position, Mapping) or position.keys() - {
            "id", "schemaUri", "startDate", "endDate",
        }:
            message(number, tk._("Use position objects with id, schemaUri, startDate and optional endDate."))
            continue
        identifier = position.get("id")
        schema = position.get("schemaUri", POSITION_SCHEMA)
        if identifier not in allowed or schema != POSITION_SCHEMA:
            message(number, tk._("Select an allowed project position and position schema URI."))
            continue
        try:
            start = activity_date(position.get("startDate"))
            end = activity_date(position.get("endDate"))
        except tk.Invalid as exc:
            message(number, str(exc))
            continue
        if not start and (identifier, end) not in undated:
            message(number, tk._("Enter the position start date."))
            continue
        signature = (identifier, start, end)
        if signature in seen:
            message(number, tk._("Position period is already listed."))
            continue
        seen.add(signature)
        if start:
            start_first, start_last = _date_bounds(start)
            end_first, end_last = _date_bounds(end) if end else (date.max, date.max)
            if end_last < start_first:
                message(number, tk._("Position end precedes its start."))
            else:
                # Strict comparisons permit a shared boundary and only reject
                # overlap that is unavoidable at the precision supplied.
                last_start = start_last.toordinal()
                first_end = end_first.toordinal() if end else date.max.toordinal() + 1
                if any(last_start < other_end and other_start < first_end
                       for other_start, other_end in periods):
                    message(number, tk._("Position periods must not overlap."))
                periods.append((last_start, first_end))
        clean = {"id": identifier, "schemaUri": schema}
        if start:
            clean["startDate"] = start
        if end:
            clean["endDate"] = end
        positions.append(clean)
    return positions


@scheming_validator
def contributors(field, schema):
    validate_contributors = composite_repeating_validator(field, schema)
    position_field = next(subfield for subfield in field["subfields"] if subfield["field_name"] == "position")
    allowed = tuple(choice["value"] for choice in position_field["choices"])
    contributor_fields = [subfield for subfield in field["subfields"] if subfield is not position_field]

    def validate(key, data, errors, context):
        extras = data.get(("__extras",), {})
        pending_contacts = context.get(contributor_details.STORE)
        form_rows = _nest_position_form_values(extras, errors)
        validate_contributors(key, data, errors, context)
        rows, issues = parse_json_or_list(_value(data, CONTRIBUTORS))
        if issues or errors.get(key):
            return
        draft = _is_draft(data, context)
        if not rows and not draft:
            _issue(errors, CONTRIBUTORS, tk._("Add at least one contributor."))
        _check_group_choices(errors, CONTRIBUTORS, rows, contributor_fields)
        _check_contributors(errors, rows, draft)
        if not rows:
            if (pending_contacts is not None and not errors.get(key)
                    and key in data and data[key] is not tk.missing):
                pending_contacts["contacts"] = {}
            return

        package = context.get("package")
        existing_contacts = contributor_details.private_contacts(package)
        contacts = {}
        old_rows, _ = parse_json_or_list(package.extras.get(CONTRIBUTORS)) if package else ([], [])
        undated = {}
        for old in old_rows or []:
            if not isinstance(old, Mapping) or not old.get("id"):
                continue
            try:
                old_id = contributor_id(old["id"])
            except tk.Invalid:
                old_id = old["id"]
            for position in contributor_positions(old):
                if (
                    isinstance(position, Mapping)
                    and isinstance(position.get("id"), str)
                    and not position.get("startDate")
                ):
                    undated.setdefault(old_id, set()).add(
                        (position["id"], position.get("endDate") or "")
                    )

        for number, row in enumerate(rows, 1):
            _bind_contributor_details(row)
            contributor_details.collect_email(row, existing_contacts, contacts)
            def message(position, detail):
                _issue(errors, CONTRIBUTORS, tk._(
                    "Contributor {row}, position {position}: {detail}"
                ).format(row=number, position=position, detail=detail))

            if form_rows and isinstance(row.get("position"), str):
                history, nested_issues = parse_json_or_list(row["position"])
                if nested_issues:
                    message(1, tk._("Use a position array."))
                    continue
            else:
                history = contributor_positions(row)
            if isinstance(row.get("position"), list):
                if row.get("position_start") or row.get("position_end"):
                    message(1, tk._("Supply dates inside the position array."))

            if not history:
                message(1, tk._("Add at least one project position."))
            for name in LEGACY_POSITION_FIELDS:
                row.pop(name, None)
            row["position"] = _check_position_history(history, allowed, undated.get(row["id"], ()), message)

        if not errors.get(key):
            if pending_contacts is not None:
                pending_contacts["contacts"] = contacts
            data[key] = json.dumps(rows, ensure_ascii=False)

    return validate


def _check_contributors(errors, rows, draft):
    field = CONTRIBUTORS
    identifiers = set()
    for number, row in enumerate(rows, 1):
        identifier = row["id"]
        if identifier in identifiers:
            _issue(errors, field, tk._("Contributor {row}: Identifier is already listed.").format(
                row=number
            ))
        identifiers.add(identifier)
    if not draft and rows:
        if not any(row.get("leader") == "yes" for row in rows):
            _issue(errors, field, tk._("Flag at least one contributor as project leader."))
        if not any(row.get("contact") == "yes" for row in rows):
            _issue(errors, field, tk._("Flag at least one contributor as project contact."))


def _check_access(data, errors, draft):
    if _value(data, "raid_access_type") != EMBARGOED:
        return
    if not _value(data, "private"):
        _issue(errors, "private", tk._("Embargoed records must have Private visibility."))
    if not draft:
        for field in EMBARGO_FIELDS:
            if not _value(data, field) and not errors.get((field,)):
                _issue(errors, field, tk._("Required for embargoed access."))


def _check_organisations(errors, rows, draft, today):
    periods = []
    for number, row in enumerate(rows, 1):
        start = _date_bounds(row["role_start"])[0]
        end = _date_bounds(row["role_end"])[1] if row.get("role_end") else date.max
        if end < start:
            _issue(errors, ORGANISATIONS, tk._(
                "Organisation {row}: Role end precedes its start."
            ).format(row=number))
            continue
        periods.append((start, end, number, row["id"], row["role"]))

    latest_end = {}
    latest_lead_end = date.min
    has_current_role = has_current_lead = has_lead = False
    for start, end, number, identifier, role in sorted(periods):
        lead = role == LEAD_ORGANISATION
        if identifier in latest_end and start <= latest_end[identifier]:
            _issue(errors, ORGANISATIONS, tk._(
                "Organisation {row}: The same ROR ID has a duplicate or overlapping role."
            ).format(row=number))
        elif lead and has_lead and start <= latest_lead_end:
            _issue(errors, ORGANISATIONS, tk._(
                "Organisation {row}: Lead Research Organisation periods must not overlap."
            ).format(row=number))
        latest_end[identifier] = max(end, latest_end.get(identifier, date.min))
        if lead:
            has_lead = True
            latest_lead_end = max(end, latest_lead_end)
        if start <= today <= end:
            has_current_role = True
            has_current_lead = has_current_lead or lead

    if rows and not draft and not errors.get((ORGANISATIONS,)):
        if has_current_role and not has_current_lead:
            _issue(errors, ORGANISATIONS, tk._("Select one current Lead Research Organisation."))
        elif not has_lead:
            _issue(errors, ORGANISATIONS, tk._("Select a Lead Research Organisation."))


def _check_related_objects(errors, rows):
    identifiers = set()
    for number, row in enumerate(rows, 1):
        identifier = row["id"]
        scheme = row["scheme"]
        if identifier.startswith(LEGACY_DOI_RESOLVER):
            identifier = DOI_RESOLVER + identifier.removeprefix(LEGACY_DOI_RESOLVER)
        if not identifier.startswith(scheme):
            _issue(errors, RELATED_OBJECTS, tk._(
                "Related object {row}: Identifier URL must match the selected scheme."
            ).format(row=number))
        # DOI names are case-insensitive. Preserve URL case in storage and links.
        key = identifier
        if scheme in (DOI_RESOLVER, HANDLE_RESOLVER):
            key = unquote(identifier, errors="surrogateescape")
        if scheme == DOI_RESOLVER:
            key = key.casefold()
        if key in identifiers:
            _issue(errors, RELATED_OBJECTS, tk._(
                "Related object {row}: Identifier is already listed."
            ).format(row=number))
        identifiers.add(key)


@scheming_validator
def validate_record(_field, schema):
    group_fields = {
        field["field_name"]: field["subfields"]
        for field in schema["dataset_fields"] if field["field_name"] in GROUPS
    }

    def validate(key, data, errors, context):
        draft = _is_draft(data, context)
        today = date.today()
        if not draft and not _value(data, "raid_start_date") and not errors.get(("raid_start_date",)):
            _issue(errors, "raid_start_date", tk._("Enter the research activity start date."))
        if not errors.get(("raid_start_date",)) and not errors.get(("raid_end_date",)):
            _check_order(errors, "raid_end_date", _value(data, "raid_start_date"),
                         _value(data, "raid_end_date"), tk._("End date precedes start date."))
        for name, subfields in group_fields.items():
            if errors.get((name,)):
                continue
            rows, issues = parse_json_or_list(_value(data, name))
            if issues:
                continue  # Composite owns structural errors.
            _check_group_choices(errors, name, rows, subfields)
            if name == "raid_titles" and not errors.get((name,)):
                _check_titles(data, errors, rows, draft, today)
            if name == ORGANISATIONS and not errors.get((name,)):
                _check_organisations(errors, rows, draft, date.today())
            if name == RELATED_OBJECTS and not errors.get((name,)):
                _check_related_objects(errors, rows)
        if _value(data, "raid_descriptions") and not _value(data, "notes") and not errors.get(("notes",)):
            _issue(errors, "notes", tk._("Enter a primary description when adding other descriptions."))
        for language_field, text_field in (
            ("raid_title_language", "title"),
            ("raid_description_language", "notes"),
            (ACCESS_LANGUAGE, "raid_access_statement"),
        ):
            if _value(data, language_field) and not _value(data, text_field) and not errors.get((language_field,)):
                _issue(errors, language_field, tk._("Enter the corresponding text to specify its language."))
        _check_access(data, errors, draft)

    return validate
