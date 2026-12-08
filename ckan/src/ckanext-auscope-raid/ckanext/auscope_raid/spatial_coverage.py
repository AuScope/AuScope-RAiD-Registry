"""CKAN validation and RAiD export for named research locations."""

import json
from collections.abc import Mapping

import ckan.plugins.toolkit as tk
from ckanext.auscope_composite.navl import composite_repeating_validator
from ckanext.auscope_composite.validation import parse_flattened, parse_json_or_list
from ckanext.auscope_core.services.vocabulary.base import InvalidVocabularyInput
from ckanext.auscope_raid.validators import _text, language
from ckanext.scheming.validation import scheming_validator

FIELD = "raid_spatial_coverages"
LANGUAGE_SCHEMA = "https://www.iso.org/standard/74575.html"


def _identifier(value):
    # The standard image still has an older Core pin. Empty coverage fields
    # can be processed there while development uses the local Core checkout.
    try:
        from ckanext.auscope_core.services.vocabulary.nominatim import (
            SCHEMA_URI,
            normalize_osm_id,
        )
    except ModuleNotFoundError as error:
        if error.name != "ckanext.auscope_core.services.vocabulary.nominatim":
            raise
        raise tk.Invalid(tk._("Geographic coverage requires the updated AuScope Core extension.")) from error
    try:
        return normalize_osm_id(value), SCHEMA_URI
    except InvalidVocabularyInput as error:
        raise tk.Invalid(tk._("Enter an OpenStreetMap node, way or relation URL.")) from error


def location_url(value):
    try:
        return _identifier(value)[0]
    except tk.Invalid:
        return None


def _form_places(row):
    places, consumed, issues = parse_flattened("place", row)
    return [place for index, place in places if index], consumed, issues


def place_form_rows(row):
    places, consumed, _ = _form_places(row)
    if consumed:
        return places
    saved, _ = parse_json_or_list(row.get("place"))
    return [place for place in saved or [] if isinstance(place, Mapping)]


def _nest_form_places(extras, issues):
    rows, _, _ = parse_flattened(FIELD, extras)
    for index, row in rows:
        places, consumed, errors = _form_places(row)
        if not consumed:
            continue
        if errors or "place" in row:
            issues.append(tk._("Location {row}: Invalid place description fields.").format(row=index))
        prefix = f"{FIELD}-{index}-"
        for name in consumed:
            extras.pop(prefix + name)
        places = [place for place in places if any(place.values())]
        if places:
            extras[prefix + "place"] = json.dumps(places, ensure_ascii=False)


def _place(place):
    if not isinstance(place, Mapping) or place.keys() - {"text", "language"}:
        raise tk.Invalid(tk._("Use place descriptions with text and optional language."))
    text = _text(place.get("text"))
    code = language(place.get("language"))
    if not text:
        if code:
            raise tk.Invalid(tk._("Enter a place description to specify its language."))
        return None
    return {"text": text, "language": code or "eng"}


@scheming_validator
def validate(field, schema):
    validate_composite = composite_repeating_validator(field, schema)

    def validator(key, data, errors, context):
        issues = []
        _nest_form_places(data.get(("__extras",), {}), issues)
        validate_composite(key, data, errors, context)
        if issues:
            errors.setdefault(key, []).extend(issues)
        if errors.get(key) or not data.get(key) or data[key] is tk.missing:
            return

        rows, _ = parse_json_or_list(data[key])
        seen = set()
        for index, row in enumerate(rows, 1):
            try:
                identifier, schema_uri = _identifier(row["id"])
                if _text(row.get("schema_uri")) not in ("", schema_uri):
                    raise tk.Invalid(tk._("Location schema must match the identifier."))
                if identifier in seen:
                    raise tk.Invalid(tk._("Location is already listed."))
                seen.add(identifier)
                row.update(id=identifier, schema_uri=schema_uri)
                row["label"] = _text(row.get("label"), 1000)
                places, place_issues = parse_json_or_list(row.pop("place", None))
                if place_issues:
                    raise tk.Invalid(tk._("Use an array of place descriptions."))
                descriptions = []
                for number, place in enumerate(places, 1):
                    try:
                        clean = _place(place)
                    except tk.Invalid as error:
                        raise tk.Invalid(tk._("Place description {number}: {error}").format(
                            number=number, error=error.error
                        )) from error
                    if clean:
                        descriptions.append(clean)
                if descriptions:
                    row["place"] = descriptions
            except tk.Invalid as error:
                errors.setdefault(key, []).append(tk._("Location {row}: {error}").format(row=index, error=error.error))
        if not errors.get(key):
            data[key] = json.dumps(rows, ensure_ascii=False)

    return validator


def serialize_spatial_coverage(dataset):
    """Build the spatial coverage fragment from a validated CKAN package."""
    rows, issues = parse_json_or_list(dataset.get(FIELD))
    if issues:
        raise ValueError("Invalid stored spatial coverage")
    coverage = []
    for row in rows:
        location = {"id": row["id"], "schemaUri": row["schema_uri"]}
        places = []
        for place in row.get("place", []):
            description = {"text": place["text"]}
            if place.get("language"):
                description["language"] = {"id": place["language"], "schemaUri": LANGUAGE_SCHEMA}
            places.append(description)
        if places:
            location["place"] = places
        coverage.append(location)
    return {"spatialCoverage": coverage} if coverage else {}
