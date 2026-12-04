"""Project private contact values into authorised contributor objects."""

import json
from uuid import uuid4

import ckan.plugins.toolkit as tk
from ckan.model import Package
from ckanext.auscope_composite.validation import parse_json_or_list
from flask import has_request_context, request


CONTRIBUTORS = "raid_contributors"
EMAIL = "contributor_email"
REFERENCE = "_auscope_contact_ref"
STORE = "auscope_raid_contributor_contacts"
PRIVATE_RESPONSE = "auscope_raid.private_contact_response"


def mark_private_response():
    if has_request_context():
        request.environ["__no_cache__"] = True
        request.environ[PRIVATE_RESPONSE] = True


def protect_response(response):
    if request.environ.get(PRIVATE_RESPONSE):
        response.cache_control.public = False
        response.cache_control.private = True
        response.cache_control.no_store = True
    return response


def private_contacts(package):
    return (package.plugin_data or {}).get(STORE, {}) if package else {}


def collect_email(row, existing, contacts):
    """Keep cleartext in plugin data and record a changed value on the row."""
    original = existing.get(row["id"], {})
    email = row.pop(EMAIL, original.get("email", ""))
    row.pop(REFERENCE, None)
    if email:
        reference = original.get("reference") if email == original.get("email") else None
        reference = reference or uuid4().hex
        row[REFERENCE] = reference
        contacts[row["id"]] = {"email": email, "reference": reference}


def save_contacts(context, dataset):
    contacts = context.get(STORE, {}).get("contacts")
    if dataset.get("type") != "raid" or contacts is None:
        return
    package = Package.get(dataset["id"])
    plugin_data = dict(package.plugin_data or {})
    if contacts:
        plugin_data[STORE] = contacts
    else:
        plugin_data.pop(STORE, None)
    package.plugin_data = plugin_data


def _contributor_value(value, contacts):
    rows, issues = parse_json_or_list(value)
    if issues:
        return ""  # Fail closed on malformed contributor data.
    rows = list(rows)
    changed = False
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        row = rows[index] = dict(row)
        changed |= EMAIL in row or REFERENCE in row
        row.pop(EMAIL, None)
        row.pop(REFERENCE, None)
        contact = contacts.get(row.get("id")) if isinstance(row.get("id"), str) else None
        if contact:
            row[EMAIL] = contact["email"]
            changed = True
    if not changed:
        return value
    return rows if isinstance(value, list) else json.dumps(rows, ensure_ascii=False)


def redact(dataset, contacts=None):
    """Cover both Scheming's flattened representation and CKAN's extras."""
    contacts = contacts or {}
    for key in (CONTRIBUTORS, "extras_" + CONTRIBUTORS):
        if key in dataset:
            dataset[key] = _contributor_value(dataset[key], contacts)
    if "extras" in dataset:
        dataset["extras"] = [
            dict(extra, value=_contributor_value(extra["value"], contacts))
            if extra.get("key") == CONTRIBUTORS else extra
            for extra in dataset["extras"]
        ]
    if isinstance(dataset.get("plugin_data"), dict):
        dataset["plugin_data"] = {
            key: value for key, value in dataset["plugin_data"].items() if key != STORE
        }
    return dataset


def for_index(dataset):
    if dataset.get("type") != "raid":
        return dataset
    redact(dataset)
    for key in ("data_dict", "validated_data_dict"):
        if key in dataset:
            snapshot = json.loads(dataset[key])
            dataset[key] = json.dumps(redact(snapshot), ensure_ascii=False)
    return dataset


def editor_contacts(context, dataset):
    # Internal snapshots use ignore_auth. Do not add private values to them.
    if not context.get("user") or context.get("ignore_auth"):
        return {}
    try:
        tk.check_access("package_update", dict(context), {"id": dataset["id"]})
    except (tk.NotAuthorized, tk.ObjectNotFound):
        return {}
    return private_contacts(Package.get(dataset["id"]))


def project(context, dataset):
    if isinstance(dataset, dict) and dataset.get("type") == "raid":
        contacts = editor_contacts(context, dataset)
        if contacts:
            mark_private_response()
        redact(dataset, contacts)
    return dataset
