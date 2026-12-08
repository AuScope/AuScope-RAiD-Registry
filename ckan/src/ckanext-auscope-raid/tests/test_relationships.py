from collections import defaultdict
import json
from pathlib import Path
from types import SimpleNamespace

import yaml
from ckanext.auscope_core.services.doi import ResourceMetadata
from ckanext.auscope_core.services.identifiers import DOI

from ckanext.auscope_raid import relationships as r

SAMWISE = "10.7914/0zmj-7e94"
DATASET = r.OBJECT_TYPE + "269"
FUNDING = r.OBJECT_TYPE + "272"
INPUT = "https://vocabulary.raid.org/relatedObject.category.id/191"
OUTPUT = "https://vocabulary.raid.org/relatedObject.category.id/190"
IS_PART_OF = r.RELATIONSHIP_TYPE + "202"
TARGET = "https://raid.org/10.99999/1f0ab934"


def test_serializer_matches_schema_without_local_labels():
    saved = {
        r.OBJECTS: [{"id": DOI + SAMWISE, "scheme": DOI, "type": DATASET,
                     "categories": [INPUT, OUTPUT], "title": "SAMWISE"}],
        r.IDENTIFIERS: [{"id": "ANSIR-2025-001", "type": "ANSIR project code"}],
        r.WEBSITES: [{"url": "https://example.org/samwise"}],
        r.ACTIVITIES: [{"id": TARGET, "type": IS_PART_OF, "title": "local label"}],
    }
    assert r.serialize_relationships(saved) == {
        "relatedObject": [{
            "id": DOI + SAMWISE, "schemaUri": DOI,
            "type": {"id": DATASET, "schemaUri": r.OBJECT_TYPE + "329"},
            "category": [{"id": value, "schemaUri": r.OBJECT_CATEGORY_SCHEMA}
                         for value in [INPUT, OUTPUT]],
        }],
        "alternateIdentifier": [{"id": "ANSIR-2025-001", "type": "ANSIR project code"}],
        "alternateUrl": [{"url": "https://example.org/samwise"}],
        "relatedRaid": [{"id": TARGET, "type": {
            "id": IS_PART_OF, "schemaUri": r.RELATIONSHIP_TYPE + "367",
        }}],
    }


def _validator(name):
    schema = yaml.safe_load(Path(r.__file__).with_name("raid.yaml").read_text(encoding="utf-8"))
    field = next(field for field in schema["dataset_fields"] if field["field_name"] == name)
    return r.validate_rows(field, schema)


def test_preserves_a_legacy_row_and_rejects_a_new_copy():
    legacy = {"id": "https://old.example.org/resource", "scheme": "old-scheme",
              "type": "former type", "categories": ["former category"], "source": {"legacy": True}}
    context = {"package": SimpleNamespace(extras={r.OBJECTS: json.dumps([legacy])})}
    key = (r.OBJECTS,)
    data, errors = {key: [legacy]}, defaultdict(list)
    _validator(r.OBJECTS)(key, data, errors, context)
    assert not any(errors.values())
    assert json.loads(data[key]) == [legacy]
    data, errors = {key: [legacy, legacy]}, defaultdict(list)
    _validator(r.OBJECTS)(key, data, errors, context)
    assert "Entry 2" in str(errors[key])


def test_rejects_empty_api_rows_and_non_text():
    key = (r.IDENTIFIERS,)
    for rows in ([{}], [{"external_key": "value"}], [{"id": 1, "type": "Internal project ID"}]):
        data, errors = {key: rows}, defaultdict(list)
        _validator(r.IDENTIFIERS)(key, data, errors, {})
        assert errors[key]


def test_core_provider_types_are_mapped_to_raid_vocabulary():
    assert r.suggested_type(ResourceMetadata("SAMWISE", "DataCite", "Dataset")) == DATASET
    assert r.suggested_type(ResourceMetadata("Award", "Crossref", "grant")) == FUNDING
    assert r.suggested_type(ResourceMetadata("Unknown", "DataCite", "Other")) is None


def test_website_duplicate_key_has_raid_specific_comparison_rules():
    assert r.website_key("https://EXAMPLE.org:443") == r.website_key("https://example.org/")
