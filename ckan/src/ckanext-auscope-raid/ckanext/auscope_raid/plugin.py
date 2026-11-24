"""Register the RAiD schema's templates, assets and validators."""

import ckan.plugins as plugins
import ckan.plugins.toolkit as toolkit

from ckanext.auscope_raid import validators


class AuscopeRaidPlugin(plugins.SingletonPlugin):
    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IValidators)
    plugins.implements(plugins.ITemplateHelpers)

    def update_config(self, config):
        toolkit.add_template_directory(config, "templates")
        toolkit.add_resource("assets", "auscope_raid")

    def get_helpers(self):
        return {"raid_requires_resources": raid_requires_resources}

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
            "raid_roles": validators.choice_list,
            "raid_choice_list": validators.choice_list,
            "raid_organisation_id": validators.organisation_id,
            "raid_organisation_name": validators.organisation_name,
            "raid_related_object_id": validators.related_object_id,
        }


def raid_requires_resources():
    return toolkit.config["ckan.dataset.create_on_ui_requires_resources"]
