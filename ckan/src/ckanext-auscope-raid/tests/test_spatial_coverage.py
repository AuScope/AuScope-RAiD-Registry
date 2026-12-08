import json

import pytest
from ckanext.auscope_raid.spatial_coverage import FIELD, serialize_spatial_coverage


def test_serializes_only_raid_spatial_coverage_properties():
    schema = "https://www.openstreetmap.org/"
    dataset = {FIELD: json.dumps([
        {"id": schema + "relation/80500", "schema_uri": schema, "label": "Australia",
         "coordinates": [115.8, -31.9], "bbox": [113, -35, 129, -13],
         "geometry": {"type": "Polygon", "coordinates": []}, "crs": "EPSG:4326",
         "imported_from": "local", "place": [{"text": "Field sites", "language": "eng"},
                                            {"text": "Historical sites", "label": "Local", "geometry": {}}]},
        {"id": schema + "way/173530296", "schema_uri": schema, "label": "Kensington"},
    ])}
    assert serialize_spatial_coverage(dataset) == {"spatialCoverage": [
        {"id": schema + "relation/80500", "schemaUri": schema, "place": [
            {"text": "Field sites", "language": {"id": "eng", "schemaUri": "https://www.iso.org/standard/74575.html"}},
            {"text": "Historical sites"},
        ]},
        {"id": schema + "way/173530296", "schemaUri": schema},
    ]}


@pytest.mark.parametrize("dataset", [{}, {FIELD: ""}, {FIELD: []}])
def test_omits_empty_spatial_coverage(dataset):
    assert serialize_spatial_coverage(dataset) == {}
