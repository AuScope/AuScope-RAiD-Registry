"""Form lookups for related resources and local research activities."""

from ckan import model
from ckan.plugins import toolkit as tk
from ckanext.auscope_core.services.vocabulary.base import VocabularyError
from flask import Blueprint, g, jsonify, request
from ckanext.auscope_composite.validation import parse_json_or_list
from sqlalchemy import func, or_

from ckanext.auscope_raid import relationships, title_description
from ckanext.auscope_core.services.doi import LookupBusy, doi_lookup
from ckanext.auscope_core.services.identifiers import DOI, normalize_pid

blueprint = Blueprint("auscope_raid_relationships", __name__, url_prefix="/raid/relationships")


def _reply(body, status=200):
    response = jsonify(body)
    response.status_code = status
    response.cache_control.no_store = True
    response.vary.add("Cookie")
    response.vary.add("Authorization")
    return response


@blueprint.get("/doi")
def lookup_doi():
    user = getattr(g, "user", None)
    if not user:
        return _reply({}, 403)
    package_id = request.args.get("package_id")
    action = "package_update" if package_id else "package_create"
    data = {"id": package_id} if package_id else {
        "type": "raid", "owner_org": request.args.get("owner_org"),
    }
    try:
        tk.check_access(action, {"user": user}, data)
    except (tk.NotAuthorized, tk.ObjectNotFound):
        return _reply({}, 403)
    raw = request.args.get("id", "")
    identifier = normalize_pid(raw, DOI) if len(raw) <= 512 else None
    if not identifier:
        return _reply({}, 400)
    try:
        metadata = doi_lookup.lookup(identifier[0])
    except LookupBusy:
        return _reply({}, 429)
    except VocabularyError:
        return _reply({}, 503)
    if not metadata:
        return _reply({"suggestion": None})
    return _reply({"suggestion": {
        "title": metadata.title, "provider": metadata.provider,
        "type": relationships.suggested_type(metadata),
    }})


def _matching_packages(query, exact, excluded, user):
    # Search literal substrings, including drafts and acronyms inside CKAN extras.
    # CKAN still authorizes each candidate before it can contribute to the response.
    package = model.Package
    term = query.lower()
    raid_id = func.lower(package.extras[relationships.RAID_ID].as_string())
    acronyms = func.lower(package.extras["raid_titles"].as_string())
    identifier = raid_id.contains(term, autoescape=True)
    if exact:
        identifier = or_(identifier, raid_id.contains(
            exact.removeprefix(relationships.RAID_RESOLVER), autoescape=True,
        ))
    candidates = model.Session.query(package.id).filter(
        package.type == "raid",
        package.state.in_(("active", "draft") if user else ("active",)),
        or_(func.lower(package.title).contains(term, autoescape=True),
            acronyms.contains(term, autoescape=True), identifier),
    )
    if excluded:
        candidates = candidates.filter(package.id != excluded)
    if not user:
        candidates = candidates.filter(package.private.is_(False))
    return candidates.order_by(package.title, package.id).yield_per(50)


def _matches(record, identifier, query, exact):
    if exact and identifier == exact:
        return True
    titles, _ = parse_json_or_list(record.get("raid_titles"))
    acronyms = [row.get("text", "") for row in titles or []
                if isinstance(row, dict) and row.get("type") == title_description.ACRONYM]
    return any(query in value.casefold() for value in [record["title"], identifier, *acronyms]
               if isinstance(value, str))


@blueprint.get("/activities")
def search_activities():
    query = request.args.get("q", "").strip()
    user = getattr(g, "user", None)
    if len(query) < 2 or len(query) > 160:
        return _reply({"results": []})
    exact = relationships.raid_url(query)
    results = []
    excluded = request.args.get("package_id")
    for (candidate,) in _matching_packages(query, exact, excluded, user):
        try:
            record = tk.get_action("package_show")({"user": user}, {"id": candidate})
        except (tk.NotAuthorized, tk.ObjectNotFound):
            continue
        identifier = relationships.raid_url(record.get(relationships.RAID_ID))
        if _matches(record, identifier, query.casefold(), exact):
            registered = bool(identifier) and record["state"] == "active"
            results.append({
                "id": identifier, "title": record["title"],
                "registration_status": "registered" if registered else "unregistered",
            })
        if len(results) == 10:
            break
    return _reply({"results": results})

