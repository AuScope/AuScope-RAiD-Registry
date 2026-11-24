"""Configure the Research Activity workflow for the RAiD Registry."""

import ckan.plugins as plugins
import ckan.plugins.toolkit as toolkit
from ckanext.auscope_composite.helpers import composite_repeating_get_value_dict_list

from ckanext.auscope_raid import validators


class AuscopeRaidPlugin(plugins.SingletonPlugin):
    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IValidators)
    plugins.implements(plugins.ITemplateHelpers)
    plugins.implements(plugins.IMiddleware, inherit=True)
    plugins.implements(plugins.IActions)

    def update_config(self, config):
        toolkit.add_template_directory(config, "templates")
        toolkit.add_resource("assets", "auscope_raid")
        if config["ckan.default.package_type"] == "dataset":
            config["ckan.default.package_type"] = "raid"

    def get_helpers(self):
        return {
            "raid_requires_resources": raid_requires_resources,
            "raid_ror_url": raid_ror_url,
            "raid_contributor_positions": validators.contributor_positions,
            "raid_contributor_position_form_data": raid_contributor_position_form_data,
            "humanize_entity_type": humanize_entity_type,
        }

    def make_middleware(self, app, config):
        app.before_request(redirect_legacy_routes)
        return app

    def get_actions(self):
        return {"package_create": package_create}

    def get_validators(self):
        return {
            "raid_prepare": validators.prepare,
            "raid_validate_record": validators.validate_record,
            "raid_title": validators.title,
            "raid_description": validators.description,
            "raid_language": validators.language,
            "raid_date": validators.activity_date,
            "raid_embargo_date": validators.embargo_date,
            "raid_contributor_id": validators.contributor_id,
            "raid_contributors": validators.contributors,
            "raid_roles": validators.choice_list,
            "raid_choice_list": validators.choice_list,
            "raid_organisation_id": validators.organisation_id,
            "raid_organisation_name": validators.organisation_name,
            "raid_related_object_id": validators.related_object_id,
        }


def raid_requires_resources():
    return toolkit.config["ckan.dataset.create_on_ui_requires_resources"]


def raid_ror_url(value):
    try:
        return validators.organisation_id(value)
    except toolkit.Invalid:
        return None


def raid_contributor_position_form_data(field, data):
    history_name = field["position_history"]["field_name"]
    marker = f"{history_name}-0-id"
    if marker in data:
        return {name: value for name, value in data.items() if name != marker}
    contributors = composite_repeating_get_value_dict_list(
        field["field_name"], field["subfields"], data, 0,
    )
    return {history_name: [
        dict(position, contributor=contributor.get("id"))
        for contributor in contributors
        for position in validators.contributor_positions(contributor)
    ]}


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
    return next_action(context, data_dict)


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
