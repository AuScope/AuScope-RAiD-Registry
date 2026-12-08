"""Configure the Research Activity workflow for the RAiD Registry."""

import ckan.plugins as plugins
import ckan.plugins.toolkit as toolkit
from flask import Blueprint, g, jsonify, request
from ckan.model import Package

from ckanext.auscope_raid import (
    contributor_details, relationship_views, relationships, spatial_coverage, title_description, validators,
)
from ckanext.auscope_core.services.urls import website_url

contributor_blueprint = Blueprint("auscope_raid_contributors", __name__)


class AuscopeRaidPlugin(plugins.SingletonPlugin):
    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IValidators)
    plugins.implements(plugins.ITemplateHelpers)
    plugins.implements(plugins.IMiddleware, inherit=True)
    plugins.implements(plugins.IActions)
    plugins.implements(plugins.IBlueprint)
    plugins.implements(plugins.IPackageController, inherit=True)

    def update_config(self, config):
        toolkit.add_template_directory(config, "templates")
        toolkit.add_resource("assets", "auscope_raid")
        if config["ckan.default.package_type"] == "dataset":
            config["ckan.default.package_type"] = "raid"

    def get_helpers(self):
        return {
            "raid_relationship_url": website_url,
            "raid_title_description_form_rows": title_description.form_rows,
            "raid_spatial_place_form_rows": spatial_coverage.place_form_rows,
            "raid_spatial_location_url": spatial_coverage.location_url,
            "raid_title_type": {
                "primary": title_description.PRIMARY_TITLE,
                "acronym": title_description.ACRONYM,
                "alternative": title_description.ALTERNATIVE_TITLE,
                "objectives": title_description.OBJECTIVES,
            }.get,
            "raid_requires_resources": raid_requires_resources,
            "raid_ror_url": raid_ror_url,
            "raid_contributor_positions": validators.contributor_positions,
            "raid_contributor_position_form_rows": validators.contributor_position_form_rows,
            "raid_contributor_url": raid_contributor_url,
            "raid_contributor_orcid_host": validators.contributor_orcid_host,
            "raid_current_contributor_position": validators.current_contributor_position,
            "raid_contributor_form": contributor_form,
            "raid_contributor_form_email": contributor_form_email,
            "raid_orcid_email_available": orcid_email_available,
            "humanize_entity_type": humanize_entity_type,
        }

    def make_middleware(self, app, config):
        app.before_request(redirect_legacy_routes)
        app.after_request(contributor_details.protect_response)
        return app

    def get_actions(self):
        return {
            "package_create": package_create,
            "package_update": package_update,
            "package_show": package_show,
        }

    def get_blueprint(self):
        return [contributor_blueprint, relationship_views.blueprint]

    def after_dataset_create(self, context, dataset):
        contributor_details.save_contacts(context, dataset)

    def after_dataset_update(self, context, dataset):
        contributor_details.save_contacts(context, dataset)

    def before_dataset_index(self, dataset):
        return contributor_details.for_index(dataset)

    def get_validators(self):
        return {
            "raid_prepare": validators.prepare,
            "raid_validate_record": validators.validate_record,
            "raid_title": validators.title,
            "raid_description": validators.description,
            "raid_access_statement": validators.access_statement,
            "raid_title_description_rows": validators.title_description_rows,
            "raid_language": validators.language,
            "raid_date": validators.activity_date,
            "raid_embargo_date": validators.embargo_date,
            "raid_contributor_id": validators.contributor_id,
            "raid_contributor_email": validators.contributor_email,
            "raid_contributor_name": validators.contributor_name,
            "raid_honorific": validators.contributor_honorific,
            "raid_contributors": validators.contributors,
            "raid_roles": validators.choice_list,
            "raid_choice_list": validators.choice_list,
            "raid_organisation_id": validators.organisation_id,
            "raid_organisation_name": validators.organisation_name,
            "raid_related_object_id": validators.related_object_id,
            "raid_relationship_rows": relationships.validate_rows,
            "raid_registered_id": relationships.validate_raid_id,
            "raid_spatial_coverages": spatial_coverage.validate,
        }


def raid_requires_resources():
    return toolkit.config["ckan.dataset.create_on_ui_requires_resources"]


def raid_ror_url(value):
    try:
        return validators.organisation_id(value)
    except toolkit.Invalid:
        return None


def raid_contributor_url(value):
    try:
        return validators.contributor_id(value)
    except toolkit.Invalid:
        return None


def contributor_form(field, data):
    """Sign Composite's saved row before restoring the private email for editing."""
    package_id = data.get("id")
    if package_id and not any(key.startswith("raid_contributors-") for key in data):
        package = Package.get(package_id)
        if package:
            data = dict(data, raid_contributors=package.extras.get("raid_contributors"))
    email_field = contributor_details.EMAIL
    subfields = [
        dict(subfield, package_id=package_id) if subfield["field_name"] == email_field else subfield
        for subfield in field["subfields"]
    ]
    return dict(field, subfields=subfields), data


def contributor_form_email(field, row):
    if contributor_details.EMAIL in row:
        if row[contributor_details.EMAIL]:
            contributor_details.mark_private_response()
        return row[contributor_details.EMAIL]
    if field.get("package_id") and row.get(contributor_details.REFERENCE):
        contacts = contributor_details.editor_contacts(
            {"user": getattr(g, "user", None)}, {"id": field["package_id"]},
        )
        email = contacts.get(row.get("id"), {}).get("email", "")
        if email:
            contributor_details.mark_private_response()
        return email
    return ""


def orcid_email_available():
    try:
        from ckanext.auscope_core.views import contributors
    except ImportError:
        return False
    return hasattr(contributors, "lookup_public_email")


@contributor_blueprint.get("/raid/contributors/orcid-email")
def orcid_public_email():
    # Only an authenticated editor can import contact data. Do not cache the reply.
    def reply(body, status=200):
        contributor_details.mark_private_response()
        return jsonify(body), status

    user = getattr(g, "user", None)
    if not user:
        return reply({}, 403)
    package_id = request.args.get("package_id")
    if package_id:
        package = Package.get(package_id)
        if not package or package.type != "raid":
            return reply({}, 404)
        action, data = "package_update", {"id": package_id}
    else:
        action = "package_create"
        data = {"type": "raid", "owner_org": request.args.get("owner_org")}
    try:
        toolkit.check_access(action, {"user": user}, data)
    except toolkit.NotAuthorized:
        return reply({}, 403)
    if not orcid_email_available():
        return reply({}, 503)
    from ckanext.auscope_core.services.vocabulary.base import (
        InvalidVocabularyInput, VocabularyError, VocabularyNotFound,
    )
    from ckanext.auscope_core.views.contributors import lookup_public_email

    try:
        email = lookup_public_email(request.args.get("id"))
    except InvalidVocabularyInput:
        return reply({}, 400)
    except VocabularyNotFound:
        return reply({"email": None})
    except VocabularyError:
        return reply({}, 503)
    return reply({"email": email})


def raid_only():
    return {
        package_type
        for plugin in plugins.PluginImplementations(plugins.IDatasetForm)
        for package_type in plugin.package_types()
    } == {"raid"}


def redirect_legacy_routes():
    endpoint = toolkit.request.endpoint
    if endpoint not in {"dataset.search", "dataset.new"} or not raid_only():
        return

    if toolkit.request.method not in {"GET", "HEAD"}:
        toolkit.abort(405)

    route = "raid.new" if endpoint == "dataset.new" else "raid.search"
    url = toolkit.url_for(route)
    if toolkit.request.query_string:
        url += "?" + toolkit.request.query_string.decode("ascii", errors="replace")
    return toolkit.redirect_to(url)


@toolkit.chained_action
def package_create(next_action, context, data_dict):
    only_raid = raid_only()
    if only_raid:
        if data_dict.get("type", "raid") != "raid":
            toolkit.check_access("package_create", context, data_dict)
            raise toolkit.ValidationError({
                "type": [toolkit._("Only Research Activities (raid) can be created.")],
            })
    if only_raid or toolkit.config["ckan.default.package_type"] == "raid":
        data_dict.setdefault("type", "raid")
    return _write_with_contacts(next_action, context, data_dict)


@toolkit.chained_action
def package_update(next_action, context, data_dict):
    return _write_with_contacts(next_action, context, data_dict)


def _write_with_contacts(next_action, context, data_dict):
    # NAVL shallow-copies the action context. Share an initially empty holder.
    context[contributor_details.STORE] = {}
    try:
        return contributor_details.project(context, next_action(context, data_dict))
    finally:
        context.pop(contributor_details.STORE, None)


@toolkit.chained_action
def package_show(next_action, context, data_dict):
    return contributor_details.project(context, next_action(context, data_dict))


@toolkit.chained_helper
def humanize_entity_type(next_helper, entity_type, object_type, purpose):
    if entity_type == "package" and object_type == "raid":
        labels = {
            "add link": toolkit._("Create Research Activity"),
            "breadcrumb": toolkit._("Research Activities"),
            "create label": toolkit._("Create Research Activity"),
            "create title": toolkit._("Create Research Activity"),
            "edit label": toolkit._("Edit Research Activity"),
            "main nav": toolkit._("Research Activities"),
            "my label": toolkit._("My Research Activities"),
            "name placeholder": toolkit._("My research activity"),
            "page title": toolkit._("Research Activities"),
            "search placeholder": toolkit._("Search research activities..."),
            "update label": toolkit._("Update Research Activity"),
            "view label": toolkit._("View Research Activity"),
        }
        if purpose == "search_placeholder":
            purpose = "search placeholder"
        return labels.get(purpose) or next_helper(entity_type, object_type, purpose)
    return next_helper(entity_type, object_type, purpose)
