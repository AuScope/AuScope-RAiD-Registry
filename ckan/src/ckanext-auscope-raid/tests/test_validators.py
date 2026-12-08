from datetime import date

from pathlib import Path
from types import SimpleNamespace

import pytest
from jinja2 import Environment
from ckan.plugins.toolkit import Invalid

from ckanext.auscope_raid import validators as v
from ckanext.auscope_raid.title_description import serialize_title_description


@pytest.mark.parametrize(("validator", "limit"), [(v.title, 100), (v.description, 1000)])
def test_metadata_limits_count_unicode_characters(validator, limit):
    assert validator("𐐀" * limit) == "𐐀" * limit
    with pytest.raises(Invalid, match=f"at most {limit}"):
        validator("𐐀" * (limit + 1))


def test_description_limit_matches_textarea_line_endings():
    assert v.description("a" * 998 + "\r\nb") == "a" * 998 + "\nb"
    with pytest.raises(Invalid, match="at most 1000"):
        v.description("a" * 999 + "\r\nb")


def test_title_and_description_wire_objects():
    data = serialize_title_description({
        "title": "Ōkataina Caldera Seismic Imaging", "raid_title_start": "2025-11",
        "raid_title_language": "eng", "notes": "Summary", "raid_description_language": "fra",
        "raid_titles": '[{"text":"OCSI","type":"https://vocabulary.raid.org/title.type.schema/156",'
                       '"start":"2025","end":"2026-03","language":"eng"}]',
        "raid_descriptions": [{"text": "Objectives", "type": "https://vocabulary.raid.org/description.type.schema/7",
                               "language": "deu"}],
    })
    assert data["title"][0] == {
        "text": "Ōkataina Caldera Seismic Imaging", "startDate": "2025-11",
        "type": {"id": "https://vocabulary.raid.org/title.type.schema/5",
                 "schemaUri": "https://vocabulary.raid.org/title.type.schema/376"},
        "language": {"id": "eng", "schemaUri": "https://www.iso.org/standard/74575.html"},
    }
    assert data["title"][1]["endDate"] == "2026-03"
    assert data["title"][1]["startDate"] == "2025"
    assert data["description"][0]["type"]["id"] == "https://vocabulary.raid.org/description.type.schema/318"
    assert data["description"][1]["type"] == {
        "id": "https://vocabulary.raid.org/description.type.schema/7",
        "schemaUri": "https://vocabulary.raid.org/description.type.schema/320",
    }
    assert data["description"][0]["language"]["id"] == "fra"
    assert data["description"][1]["language"]["id"] == "deu"


@pytest.mark.parametrize(("value", "expected"), [
    (" FRA ", "fra"), ("eng", "eng"), ("yue", "yue"), ("", ""), (None, ""),
])
def test_language_normalizes_assigned_iso_639_3_codes(value, expected):
    assert v.language(value) == expected


@pytest.mark.parametrize("value", ["en", "en-AU", "fre", "zzz", "qaa", "bvs", "Kor", 123])
def test_language_rejects_values_outside_the_current_iso_639_3_register(value):
    with pytest.raises(v.tk.Invalid):
        v.language(value)


def test_title_history_checks_date_precision_and_current_title():
    today = date(2026, 6, 15)
    data = {("raid_title_start",): "2024-02"}
    rows = [
        {"type": v.PRIMARY_TITLE, "start": "2023", "end": "2024-01"},
        {"type": v.PRIMARY_TITLE, "start": "2020", "end": "2022"},
    ]
    errors = {}
    v._check_titles(data, errors, rows, False, today)
    assert errors == {}

    rows[0]["end"] = "2024-02"
    v._check_titles(data, errors, rows, False, today)
    assert "periods must not overlap" in str(errors[("raid_titles",)])

    errors = {}
    rows[0]["end"] = "2024-01"
    rows[1]["end"] = "2023"
    v._check_titles(data, errors, rows, False, today)
    assert "periods must not overlap" in str(errors[("raid_titles",)])


@pytest.mark.parametrize("value", ["2024", "2024-02", "2024-02-29", " 2024-02-29 "])
def test_activity_date_preserves_precision(value):
    assert v.activity_date(value) == value.strip()


@pytest.mark.parametrize("value", ["0000", "2024-00", "2024-01-00", "2023-02-29",
                                   "2024-2", "2024-01-01T00:00:00", 2024])
def test_invalid_activity_date(value):
    with pytest.raises(Invalid):
        v.activity_date(value)


POSITION = "https://vocabulary.raid.org/contributor.position.schema/307"
COLLABORATOR = "https://vocabulary.raid.org/contributor.position.schema/308"


@pytest.mark.parametrize(("first_end", "second_start", "overlap"), [
    ("2024-01", "2024-02", False),
    ("2024-02-01", "2024-02-01", False),
    ("2024", "2024-02", False),
    ("2024-02", "2024-01", True),
    ("", "2024", True),
])
def test_position_overlap_uses_date_precision(first_end, second_start, overlap):
    first = {"id": POSITION, "startDate": "2023", "endDate": first_end}
    second = {"id": COLLABORATOR, "startDate": second_start}
    errors = []
    # Submit in reverse chronological order.
    rows = v._check_position_history(
        [second, first], (POSITION, COLLABORATOR), set(),
        lambda row, message: errors.append((row, message)),
    )
    assert bool(errors) is overlap
    if overlap:
        assert errors == [(2, "Position periods must not overlap.")]
    assert rows[0]["startDate"] == second_start
    assert rows[0]["schemaUri"] == v.POSITION_SCHEMA
    assert rows[1].get("endDate", "") == first_end


@pytest.mark.parametrize("saved", [False, True])
def test_only_saved_undated_position_is_grandfathered(saved):
    errors = []
    rows = v._check_position_history(
        [{"id": POSITION, "endDate": "2025"}], (POSITION,),
        {(POSITION, "2025")} if saved else set(),
        lambda row, message: errors.append((row, message)),
    )
    if saved:
        assert errors == []
        assert rows == [{"id": POSITION, "schemaUri": v.POSITION_SCHEMA, "endDate": "2025"}]
    else:
        assert errors == [(1, "Enter the position start date.")]
        assert rows == []


@pytest.mark.parametrize("value", ["2024-01", "20240101", "2024-W01-1", "2024-02-30"])
def test_embargo_requires_a_full_calendar_date(value):
    with pytest.raises(Invalid):
        v.embargo_date(value)


def test_embargo_date():
    assert v.embargo_date(" 2024-02-29 ") == "2024-02-29"


@pytest.mark.parametrize("value", ["https://orcid.org/0000-0002-1825-0097",
                                  "https://orcid.org/0000-0002-1694-233X",
                                  "https://isni.org/isni/0000000121032683"])
def test_contributor_pid(value):
    assert v.contributor_id(value) == value


@pytest.mark.parametrize(("value", "canonical"), [
    ("0000000218250097", "https://orcid.org/0000-0002-1825-0097"),
    ("https://ORCID.ORG/0000-0002-1694-233x/", "https://orcid.org/0000-0002-1694-233X"),
    ("https://isni.org/0000000121032683", "https://isni.org/isni/0000000121032683"),
])
def test_contributor_pid_normalization(value, canonical):
    assert v.contributor_id(value) == canonical


def test_position_form_values_are_attached_to_card_index():
    extras = {
        "raid_contributors-1-id": "first",
        "raid_contributors-1-position-0-id": "",
        "raid_contributors-1-position-1-id": POSITION,
        "raid_contributors-1-position-1-startDate": "2024-02",
        "raid_contributors-2-id": "second",
        "raid_contributors-2-position-0-id": "",
    }
    errors = {}
    assert v._nest_position_form_values(extras, errors)
    assert errors == {}
    assert extras["raid_contributors-1-position"] == (
        '[{"id": "' + POSITION + '", "startDate": "2024-02"}]'
    )
    assert extras["raid_contributors-2-position"] == "[]"
    assert v.contributor_position_form_rows({
        "position-0-id": "", "position-1-id": POSITION, "position-1-startDate": "2024-99",
    }) == [{"id": POSITION, "startDate": "2024-99"}]


def test_contributor_details_are_bound_to_the_submitted_pid():
    row = {
        "id": "https://orcid.org/0000-0002-1694-233X",
        "contributor_details_pid": "0000-0002-1825-0097",
        "contributor_honoury_title": "Dr",
        "contributor_name": "Original contributor",
        "contributor_name_source": "orcid",
        "contributor_email": "original@example.test",
        "leader": "yes",
        "position": [{"id": POSITION, "startDate": "2024"}],
    }
    v._bind_contributor_details(row)
    assert set(row) == {"id", "position", "leader"}


def test_contributor_details_keep_equivalent_identifier_forms():
    row = {
        "id": "https://orcid.org/0000-0002-1694-233X",
        "contributor_details_pid": "000000021694233x",
        "contributor_name": "Selected researcher",
        "contributor_name_source": "orcid",
    }
    v._bind_contributor_details(row)
    assert row["contributor_name"] == "Selected researcher"
    assert row["contributor_name_source"] == "orcid"
    assert "contributor_details_pid" not in row


@pytest.mark.parametrize("value", ["https://orcid.org/0000-0002-1825-0098",
                                  "https://isni.org/isni/0000000121032689",
                                  "https://sandbox.orcid.org/0000-0002-1825-0097",
                                  "https://orcid.org/0000-0002-1825-0097?other=value",
                                  "https://example.test/0000-0002-1825-0097"])
def test_invalid_contributor_pid(value):
    with pytest.raises(Invalid):
        v.contributor_id(value)


def test_partial_dates_reject_only_definite_reversal():
    errors = {}
    v._check_order(errors, "end", "2024-04-30", "2024", "reversed")
    assert errors == {}
    v._check_order(errors, "end", "2024-05", "2024-04", "reversed")
    assert errors == {("end",): ["reversed"]}


@pytest.mark.parametrize(("validate", "size"), [(v.title, 100), (v.description, 1000)])
def test_text_limits(validate, size):
    assert validate(" " + "a" * size + " ") == "a" * size
    with pytest.raises(Invalid):
        validate("a" * (size + 1))


def test_role_history_allows_lead_handover_between_disjoint_periods():
    rows = [
        {"id": "https://ror.org/01nfmeh72", "role": v.LEAD_ORGANISATION,
         "role_start": "2020", "role_end": "2023-12"},
        {"id": "https://ror.org/01sf06y89", "role": v.LEAD_ORGANISATION,
         "role_start": "2024-01"},
    ]
    errors = {}
    v._check_organisations(errors, rows, False, date(2024, 2, 1))
    assert not errors
    rows[0]["role_end"] = "2024"
    v._check_organisations(errors, rows, False, date(2024, 2, 1))
    assert "periods must not overlap" in str(errors)


def test_current_lead_checks_role_periods():
    rows = [
        {"id": "https://ror.org/01nfmeh72", "role": v.LEAD_ORGANISATION,
         "role_start": "2020", "role_end": "2023"},
    ]
    errors = {}
    v._check_organisations(errors, rows, False, date(2024, 2, 1))
    assert not errors
    rows.append({
        "id": "https://ror.org/01sf06y89",
        "role": "https://vocabulary.raid.org/organisation.role.schema/184",
        "role_start": "2024",
    })
    v._check_organisations(errors, rows, False, date(2024, 2, 1))
    assert "current Lead Research Organisation" in str(errors)


@pytest.mark.parametrize("identifier", [
    "https://doi.org/10.1000/Example(1)%23",
    "https://dx.doi.org/10.1000.1/Example/2",
    "https://hdl.handle.net/20.500.12345/abc123",
    "https://scicrunch.org/resolver/RRID:AB_2298772",
    "https://scicrunch.org/resolver/RRID:IMSR_JAX:000664",
    "https://web.archive.org/web/20240229120000/http://example.org/docs?a=1&b=2",
])
def test_related_object_identifier_preserves_resolver_path(identifier):
    assert v.related_object_id(f"  {identifier}  ") == identifier


@pytest.mark.parametrize("identifier", [
    None, 10, " ", "10.1000/example", "http://doi.org/10.1000/example",
    "https://doi.org.evil.test/10.1000/example",
    "https://doi.org/10.1000/", "https://doi.org/10.1000/a b",
    "https://doi.org/10.1000/a%z1", "https://doi.org/10.1000/a?b",
    "https://hdl.handle.net/prefix/example", "https://hdl.handle.net/10794",
    "https://scicrunch.org/resolver/RRID:AB_",
    "https://web.archive.org/web/20230229120000/https://example.org",
    "https://web.archive.org/web/202402291200/https://example.org",
    "https://web.archive.org/web/20240229120000/example.org",
    "https://web.archive.org/web/20240229120000/https://",
    "https://web.archive.org/web/20240229120000/https://example.org:99999/",
])
def test_invalid_related_object_identifier(identifier):
    with pytest.raises(Invalid):
        v.related_object_id(identifier)


def test_ror_display_links_only_valid_stored_identifiers():
    from ckanext.auscope_raid.plugin import raid_ror_url

    path = (
        Path(v.__file__).with_name("templates") / "scheming" / "display_snippets"
        / "raid_organisation_ror.html"
    )
    template = Environment(autoescape=True).from_string(path.read_text(encoding="utf-8"))
    context = {"h": SimpleNamespace(raid_ror_url=raid_ror_url), "composite_row": {}}
    valid = template.render(value="01nfmeh72", **context)
    assert 'href="https://ror.org/01nfmeh72"' in valid
    invalid = template.render(value="https://example.test/<legacy>", **context)
    assert "<a " not in invalid
    assert "https://example.test/&lt;legacy&gt;" in invalid
