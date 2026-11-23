from datetime import date

import pytest
from ckan.plugins.toolkit import Invalid

from ckanext.auscope_raid import validators as v


@pytest.mark.parametrize("value", ["2024", "2024-02", "2024-02-29", " 2024-02-29 "])
def test_activity_date_preserves_precision(value):
    assert v.activity_date(value) == value.strip()


@pytest.mark.parametrize("value", ["0000", "2024-00", "2024-01-00", "2023-02-29",
                                   "2024-2", "2024-01-01T00:00:00", 2024])
def test_invalid_activity_date(value):
    with pytest.raises(Invalid):
        v.activity_date(value)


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
