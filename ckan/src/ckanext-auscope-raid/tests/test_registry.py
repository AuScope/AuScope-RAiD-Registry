"""API and browser checks against a disposable RAiD Compose project."""

import json
import os
from pathlib import Path
from uuid import uuid4

import pytest

URL = os.environ.get("RAID_TEST_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set RAID_TEST_URL for registry tests.")

OPEN = "https://vocabularies.coar-repositories.org/access_rights/c_abf2/"
EMBARGOED = "https://vocabularies.coar-repositories.org/access_rights/c_f1cf/"
POSITION = "https://vocabulary.raid.org/contributor.position.schema/307"
COLLABORATOR = "https://vocabulary.raid.org/contributor.position.schema/308"
POSITION_SCHEMA = "https://vocabulary.raid.org/contributor.position.schema/305"
SHORT = "https://vocabulary.raid.org/title.type.schema/157"
PRIMARY = "https://vocabulary.raid.org/title.type.schema/5"
ACRONYM = "https://vocabulary.raid.org/title.type.schema/156"
METHODS = "https://vocabulary.raid.org/description.type.schema/8"
OBJECTIVES = "https://vocabulary.raid.org/description.type.schema/7"
ROLE = "https://credit.niso.org/contributor-roles/investigation/"
SECOND_ROLE = "https://credit.niso.org/contributor-roles/supervision/"
ORCID = "https://orcid.org/0000-0002-1825-0097"
ROR = "https://ror.org/01nfmeh72"
SECOND_ROR = "https://ror.org/01sf06y89"
ORG_ROLE = "https://vocabulary.raid.org/organisation.role.schema/"
LEAD = ORG_ROLE + "182"
PARTNER = ORG_ROLE + "184"
RELATED_OBJECTS = "raid_related_objects"
DOI = "https://doi.org/"
HANDLE = "https://hdl.handle.net/"
RRID = "https://scicrunch.org/resolver/"
ARCHIVE = "https://web.archive.org/"
DATASET = "https://vocabulary.raid.org/relatedObject.type.schema/269"
INPUT = "https://vocabulary.raid.org/relatedObject.category.id/191"
OUTPUT = "https://vocabulary.raid.org/relatedObject.category.id/190"
PROCESS = "https://vocabulary.raid.org/relatedObject.category.id/192"
SPATIAL = "raid_spatial_coverages"
OSM = "https://www.openstreetmap.org/"


def action(client, name, data=None):
    route = f"/api/3/action/{name}"
    return client.get(route) if data is None else client.post(route, data=data)


def result(client, name, data=None):
    response = action(client, name, data)
    payload = response.json()
    assert response.ok and payload["success"], payload
    return payload["result"]


def errors(client, name, data):
    response = action(client, name, data)
    assert response.status == 409, response.text()
    return response.json()["error"]


@pytest.fixture(scope="module")
def runtime():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="module")
def clients(runtime):
    admin = runtime.request.new_context(
        base_url=URL, extra_http_headers={"Authorization": os.environ["RAID_TEST_TOKEN"]}
    )
    anonymous = runtime.request.new_context(base_url=URL)
    yield admin, anonymous
    admin.dispose()
    anonymous.dispose()


@pytest.fixture(scope="module")
def organization(clients):
    return result(clients[0], "organization_create", {"name": f"raid-{uuid4().hex[:12]}"})


@pytest.fixture
def record(organization):
    slug = f"raid-{uuid4().hex[:12]}"
    return {
        "name": slug,
        "title": f"Research activity {slug}",
        "type": "raid",
        "owner_org": organization["id"],
        "private": False,
        "raid_start_date": "2024-02",
        "raid_end_date": "2025",
        "notes": "Main description",
        "raid_titles": [{"text": "A short title", "type": SHORT, "start": "2024"}],
        "raid_descriptions": [{"text": "Field observations", "type": METHODS}],
        "raid_contributors": [
            {
                "id": ORCID, "position": POSITION, "position_start": "2024",
                "leader": "yes", "contact": "yes", "roles": [ROLE, SECOND_ROLE],
            },
        ],
    }


def test_title_and_description_defaults_and_cardinality(clients, record):
    admin, _ = clients
    payload = {
        "name": record["name"], "owner_org": record["owner_org"], "type": "raid",
        "raid_start_date": "2024", "title": "Ōkataina Caldera Seismic Imaging",
        "raid_contributors": record["raid_contributors"],
    }
    created = result(admin, "package_create", payload)
    start = created["metadata_created"][:10]
    assert created["raid_title_start"] == start
    assert created["raid_title_language"] == "eng"
    assert not created.get("raid_descriptions")
    assert not created.get("raid_description_language")
    query = {"id": created["id"]}
    objectives = [{"text": "Characterise seismic structure", "type": OBJECTIVES}]
    assert "primary description" in str(errors(admin, "package_patch", {
        **query, "raid_descriptions": objectives,
    })["notes"])
    updated = result(admin, "package_patch", {
        **query, "notes": "Summary", "title": "x" * 100,
        "raid_titles": [{"text": "OCSI", "type": ACRONYM},
                        {"text": "Other acronym", "type": ACRONYM, "start": "2025", "language": "mri"}],
        "raid_descriptions": [*objectives, {"text": "x" * 1000, "type": OBJECTIVES}],
    })
    assert updated["raid_title_start"] == start
    assert updated["raid_description_language"] == "eng"
    first, second = json.loads(updated["raid_titles"])
    assert (first["start"], first["language"]) == (start, "eng")
    assert (second["start"], second["language"]) == ("2025", "mri")
    assert len(json.loads(updated["raid_descriptions"])) == 2
    invalid = errors(admin, "package_patch", {
        **query, "title": "x" * 101, "raid_descriptions": [{"text": "x" * 1001, "type": OBJECTIVES}],
    })
    assert "100 characters" in str(invalid["title"])
    assert "1000 characters" in str(invalid["raid_descriptions"])
    cleared = result(admin, "package_patch", {**query, "notes": "", "raid_descriptions": []})
    assert not cleared["notes"]
    assert not cleared.get("raid_description_language")
    assert not cleared.get("raid_descriptions")
    renamed = result(admin, "package_patch", {
        **query, "title": "Monitoring Maunakea and Kilauea volcanos using DAS",
    })
    assert renamed["raid_title_start"] == start
    assert len(json.loads(renamed["raid_titles"])) == 2


def test_spatial_coverage_api_round_trip(clients, record):
    admin, _ = clients
    locations = [
        {"id": "http://openstreetmap.org/relation/80500/", "label": "Australia",
         "place": [{"text": "Southwest coastal catchments"}, {"text": "Étude locale", "language": " FRA "}]},
        {"id": "way/173530296"},
    ]
    created = result(admin, "package_create", {**record, SPATIAL: locations})
    key = {"id": created["id"]}
    shown = result(admin, "package_show", key)
    saved = json.loads(shown[SPATIAL])
    assert saved == [
        {"id": OSM + "relation/80500", "label": "Australia", "schema_uri": OSM,
         "place": [{"text": "Southwest coastal catchments", "language": "eng"},
                   {"text": "Étude locale", "language": "fra"}]},
        {"id": OSM + "way/173530296", "label": "", "schema_uri": OSM},
    ]
    changed = result(admin, "package_patch", {**key, "title": "Revised title", "notes": "Revised description"})
    assert json.loads(changed[SPATIAL]) == saved
    updated = result(admin, "package_patch", {**key, SPATIAL: json.dumps(list(reversed(saved)))})
    assert (updated["title"], updated["notes"]) == (changed["title"], changed["notes"])
    assert json.loads(updated[SPATIAL]) == list(reversed(saved))
    cleared = result(admin, "package_patch", {**key, SPATIAL: []})
    assert not cleared.get(SPATIAL)


@pytest.mark.parametrize(("locations", "message"), [
    ([{"id": "relation/80500"}, {"id": OSM + "relation/80500"}], "already listed"),
    ([{"id": "https://nominatim.openstreetmap.org/123"}], "OpenStreetMap node, way or relation"),
    ([{"id": "node/123", "schema_uri": "https://www.geonames.org/"}], "schema must match"),
    ([{"id": "node/123", "place": [{"language": "eng"}]}], "specify its language"),
    ([{"id": "node/123", "place": [{"text": "Local area", "language": "en-AU"}]}], "ISO 639-3"),
    ([{"id": "node/123", "place": {"text": "Local area"}}], "array of place descriptions"),
])
def test_spatial_coverage_api_validation(clients, record, locations, message):
    invalid = errors(clients[0], "package_create", {**record, SPATIAL: locations})
    assert message in str(invalid[SPATIAL])


def test_browser_geographic_coverage(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    search_items = [
        {"id": OSM + "relation/123", "schema_uri": OSM, "label": "Perth",
         "type": "city", "region": "Scotland", "country": "United Kingdom"},
        {"id": OSM + "relation/456", "schema_uri": OSM, "label": "Perth",
         "type": "city", "region": "Western Australia", "country": "Australia"},
    ]
    created = result(admin, "package_create", {**record, "title": "Coastal catchment study"})
    endpoint = "**/api/auscope-core/v1/geography/search?*"
    lookups = []

    def search(route):
        lookups.append(route.request.url)
        if "Unavailable" in route.request.url:
            route.fulfill(status=503, json={"error": {}})
        else:
            route.fulfill(json={"items": search_items})

    screenshots = os.environ.get("RAID_GEOGRAPHY_SCREENSHOTS")
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL, viewport={"width": 1220, "height": 1000})
    page.route(endpoint, search)
    page.context.route("https://www.openstreetmap.org/**", lambda route: route.fulfill(body="OpenStreetMap"))
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        edit_url = f"/raid/edit/{created['name']}"
        page.goto(edit_url)
        page.locator("#raid-form-geographic-coverage > summary").click()
        coverage = page.locator('[data-module="raid-spatial-coverage"]')
        rows = coverage.locator("[data-composite-row]")
        add_location = coverage.locator("[data-composite-add]")
        expect(rows).to_have_count(0)
        attribution = coverage.get_by_role("link", name="OpenStreetMap contributors")
        expect(attribution).to_have_count(1)
        expect(attribution).to_have_attribute("target", "_blank")
        expect(attribution).to_have_attribute("rel", "noopener noreferrer")
        add_location.click()
        query = rows.first.locator("[data-location-query]")
        query.fill("Perth")
        assert not lookups
        assert not query.evaluate("input => input.checkValidity()")
        search_button = rows.first.locator("[data-location-search]")
        picker = rows.first.locator("[data-search-endpoint]")
        expect(search_button).to_be_visible()
        expect(rows.first.get_by_label("OpenStreetMap link", exact=True)).to_be_hidden()
        boxes = picker.evaluate("""picker => ['query', 'search'].map(type => {
          const control = picker.querySelector(`[data-location-${type}]`);
          const {y, height} = control.getBoundingClientRect();
          const {marginTop, transform, position, top, alignSelf} = getComputedStyle(control);
          return {y, height, marginTop, transform, position, top, alignSelf};
        })""")
        assert (boxes[0]["y"], boxes[0]["height"]) == (boxes[1]["y"], boxes[1]["height"]), json.dumps(boxes)
        if not picker.get_attribute("data-search-endpoint"):
            search_button.click()
            expect(rows.first.locator("[data-location-status]")).to_contain_text("not configured")
            assert not lookups
            # Keep the browser test independent of an upstream configuration.
            query.evaluate("input => input.closest('[data-search-endpoint]').dataset.searchEndpoint = "
                           "'/api/auscope-core/v1/geography/search'")
        search_button.click()
        choice = rows.first.get_by_role("button", name="Western Australia", exact=False)
        expect(choice).to_be_visible()
        expect(rows.first.get_by_role("button", name="Scotland", exact=False)).to_be_visible()
        assert len(lookups) == 1
        if screenshots:
            coverage.screenshot(path=Path(screenshots) / "location-search.png")
        choice.press("Enter")
        object_link = rows.first.locator("[data-location-object]")
        expect(object_link).to_have_attribute("href", search_items[1]["id"])
        expect(object_link).to_have_attribute("target", "_blank")
        expect(object_link).to_have_attribute("rel", "noopener noreferrer")
        expect(rows.first.locator("[data-location-remove]")).to_have_count(0)
        expect(rows.first.locator("[data-location-context]")).to_have_text("city · Western Australia · Australia")
        rows.first.get_by_role("button", name="Add place description").click()
        description_field = rows.first.get_by_label("Place description", exact=True)
        description_field.fill("Coastal fieldwork around Perth")
        assert description_field.bounding_box()["y"] > object_link.bounding_box()["y"]
        for external_link in (object_link, attribution):
            with page.expect_popup() as opened:
                external_link.click()
            popup = opened.value
            expect(popup).to_have_url(external_link.get_attribute("href"))
            popup.close()
            expect(page).to_have_url(URL + edit_url)
            expect(description_field).to_have_value("Coastal fieldwork around Perth")
        add_location.click()
        expect(attribution).to_have_count(1)
        rows.last.get_by_text("Use an OpenStreetMap link", exact=True).click()
        uri = rows.last.get_by_label("OpenStreetMap link", exact=True)
        uri.fill("arbitrary text")
        rows.last.get_by_role("button", name="Use link").click()
        expect(rows.last.locator("[data-location-status]")).to_contain_text("OpenStreetMap node, way or relation")
        expect(rows.last.locator("[data-location-value]")).to_have_value("")
        uri.fill("relation/80500")
        rows.last.get_by_role("button", name="Use link").click()
        rows.last.get_by_role("button", name="Move location up").press("Enter")
        expect(rows.first.locator("[data-location-value]")).to_have_value(OSM + "relation/80500")
        expect(rows.last.get_by_label("Place description", exact=True)).to_have_value("Coastal fieldwork around Perth")
        rows.first.locator("[data-composite-toggle]").press("Enter")
        expect(rows.first.locator("[data-location-object]")).to_be_hidden()
        rows.first.locator("[data-composite-toggle]").press("Enter")
        rows.last.get_by_role("button", name="Add place description").click()
        rows.last.get_by_label("Place description", exact=True).last.fill("Archived survey sites")
        if screenshots:
            coverage.screenshot(path=Path(screenshots) / "geographic-coverage-edit.png")
        page.set_viewport_size({"width": 390, "height": 900})
        expect(rows.last.get_by_label("Place description", exact=True).last).to_be_visible()
        if screenshots:
            coverage.screenshot(path=Path(screenshots) / "geographic-coverage-mobile.png")
        assert coverage.evaluate("section => section.scrollWidth <= section.clientWidth")
        page.set_viewport_size({"width": 1220, "height": 1000})
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        link = page.get_by_role("link", name="Perth, Western Australia, Australia")
        expect(link).to_have_attribute("href", search_items[1]["id"])
        expect(page.get_by_text("Archived survey sites")).to_be_visible()
        if screenshots:
            link.locator("xpath=ancestor::ol").first.screenshot(path=Path(screenshots) / "geographic-coverage-record.png")
        saved = json.loads(result(admin, "package_show", {"id": created["id"]})[SPATIAL])
        assert [row["id"] for row in saved] == [OSM + "relation/80500", search_items[1]["id"]]
        assert [place["language"] for place in saved[1]["place"]] == ["eng", "eng"]

        page.goto(edit_url)
        page.locator("#raid-form-geographic-coverage > summary").click()
        expect(rows.last.locator("[data-location-name]")).to_have_text("Perth")
        expect(rows.last.locator("[data-location-context]")).to_have_text("Western Australia, Australia")
        assert len(lookups) == 1
        rows.last.get_by_role("button", name="Change", exact=True).click()
        query = rows.last.locator("[data-location-query]")
        query.evaluate("input => input.closest('[data-search-endpoint]').dataset.searchEndpoint = "
                       "'/api/auscope-core/v1/geography/search'")
        query.fill("Unavailable")
        query.press("Enter")
        expect(rows.last.locator("[data-location-status]")).to_contain_text("unavailable")
        rows.last.get_by_text("Use an OpenStreetMap link", exact=True).click()
        rows.last.get_by_label("OpenStreetMap link", exact=True).fill("node/123")
        rows.last.get_by_role("button", name="Use link").click()
        rows.last.get_by_role("button", name="Remove description").last.click()
        rows.first.locator("[data-composite-remove]").click()
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        final = json.loads(result(admin, "package_show", {"id": created["id"]})[SPATIAL])
        assert [row["id"] for row in final] == [OSM + "node/123"]
        assert final[0]["place"] == [{"text": "Coastal fieldwork around Perth", "language": "eng"}]
        assert not page_errors
    finally:
        browser.close()


def test_plugins_schema_and_core_branding(clients):
    _, anonymous = clients
    status = result(anonymous, "status_show")
    assert status["ckan_version"] == "2.12.1"
    assert status["site_title"] == "AuScope RAiD Registry"
    assert {"auscope_core", "auscope_composite", "auscope_raid", "scheming_datasets"} <= set(
        status["extensions"]
    )
    assert "pidinst_theme" not in status["extensions"]
    assert result(anonymous, "scheming_dataset_schema_list") == ["raid"]
    assert anonymous.get("/auscope_core/images/auscope-logo-icon.png").ok


def test_action_api_round_trip_update_and_search(clients, record):
    admin, anonymous = clients
    created = result(admin, "package_create", record)
    record_id = created["id"]
    shown = result(anonymous, "package_show", {"id": record_id})
    assert shown["raid_start_date"] == "2024-02"
    contributor = json.loads(shown["raid_contributors"])[0]
    assert contributor["roles"] == [ROLE, SECOND_ROLE]
    assert contributor["position"] == [{
        "id": POSITION, "schemaUri": POSITION_SCHEMA, "startDate": "2024",
    }]
    assert {"position_start", "position_end"}.isdisjoint(contributor)
    assert shown["raid_access_type"] == OPEN
    updated = result(admin, "package_update", {
        **record, "id": record_id, "raid_titles": json.dumps([
            {"text": "Updated title", "type": SHORT},
        ]),
    })
    assert json.loads(updated["raid_titles"])[0]["text"] == "Updated title"
    patched = result(admin, "package_patch", {"id": record_id, "raid_titles": []})
    assert not patched.get("raid_titles")
    assert patched["raid_contributors"] == shown["raid_contributors"]
    assert patched["notes"] == record["notes"]
    search = result(anonymous, "package_search", {"fq": f'type:raid AND name:{record["name"]}'})
    assert [item["id"] for item in search["results"]] == [record_id]
    assert action(anonymous, "package_patch", {"id": record_id, "title": "Changed"}).status in {
        401, 403, 404,
    }


def test_action_api_contributor_position_history(clients, record):
    admin, anonymous = clients
    previous = {"id": COLLABORATOR, "startDate": "2022", "endDate": "2024-01"}
    ongoing = {"id": POSITION, "schemaUri": POSITION_SCHEMA, "startDate": "2024-02"}
    contributor = {
        "id": ORCID, "leader": "yes", "contact": "yes", "roles": [ROLE],
        "position": [ongoing, previous], "imported": {"source": "test"},
    }
    created = result(admin, "package_create", {**record, "raid_contributors": [contributor]})
    record_id = created["id"]
    expected = {**contributor, "position": [ongoing, {**previous, "schemaUri": POSITION_SCHEMA}]}
    assert json.loads(created["raid_contributors"]) == [expected]
    updated = result(admin, "package_update", {
        **created, "raid_contributors": json.dumps([{**expected, "roles": [SECOND_ROLE]}]),
    })
    expected["roles"] = [SECOND_ROLE]
    assert json.loads(updated["raid_contributors"]) == [expected]
    patched = result(admin, "package_patch", {"id": record_id, "notes": "New description"})
    assert json.loads(patched["raid_contributors"]) == [expected]
    replacement = {**expected, "position": [ongoing]}
    result(admin, "package_patch", {"id": record_id, "raid_contributors": [replacement]})
    shown = result(anonymous, "package_show", {"id": record_id})
    assert json.loads(shown["raid_contributors"]) == [replacement]


def test_action_api_rejects_contributors_with_equivalent_pids(clients, record):
    person = record["raid_contributors"][0]
    invalid = errors(clients[0], "package_create", {
        **record, "raid_contributors": [person, {**person, "id": "0000000218250097"}],
    })
    assert "Identifier is already listed" in str(invalid["raid_contributors"])


def test_contributor_contact_is_private_and_can_be_edited(runtime, clients, record):
    admin, anonymous = clients
    email = "private-contributor-42@example.test"
    person = {
        **record["raid_contributors"][0],
        "contributor_honoury_title": "Dr",
        "contributor_name": "Alex Taylor",
        "contributor_email": email,
    }
    invalid = errors(admin, "package_create", {
        **record, "raid_contributors": [{**person, "contributor_email": "two@bad addresses"}],
    })
    assert "Enter a valid email address" in str(invalid)
    created = result(admin, "package_create", {**record, "raid_contributors": [person]})
    assert json.loads(created["raid_contributors"])[0]["contributor_email"] == email
    reader_name = f"reader-{uuid4().hex[:12]}"
    user = result(admin, "user_create", {
        "name": reader_name, "email": f"{reader_name}@example.test",
        "password": uuid4().hex,
    })
    token = result(admin, "api_token_create", {"user": user["name"], "name": "read"})["token"]
    reader = runtime.request.new_context(base_url=URL, extra_http_headers={"Authorization": token})
    try:
        for client in (anonymous, reader):
            raw = action(client, "package_show", {"id": created["id"], "use_default_schema": True})
            assert raw.ok and email not in raw.text() and "_auscope_contact_ref" not in raw.text()
            public = result(client, "package_show", {"id": created["id"]})
            shown = json.loads(public["raid_contributors"])[0]
            assert shown["contributor_name"] == "Alex Taylor"
            assert "contributor_email" not in shown
            assert email not in client.get(f"/raid/{created['name']}").text()
            assert client.get(f"/raid/contributors/orcid-email?package_id={created['id']}").status == 403
        for client in (anonymous, admin):
            found = result(client, "package_search", {"fq": f"name:{created['name']}"})
            assert found["count"] == 1 and email not in json.dumps(found)
            assert "_auscope_contact_ref" not in json.dumps(found)
            assert result(client, "package_search", {"q": f'"{email}"'})["count"] == 0
        result(admin, "organization_member_create", {
            "id": record["owner_org"], "username": user["name"], "role": "editor",
        })
        editable = result(reader, "package_show", {"id": created["id"]})
        assert json.loads(editable["raid_contributors"])[0]["contributor_email"] == email
        editor_response = action(reader, "package_show", {"id": created["id"]})
        assert "no-store" in editor_response.headers["cache-control"]
        assert email not in reader.get(f"/raid/{created['name']}").text()
        patched = result(admin, "package_patch", {"id": created["id"], "notes": "Unrelated edit"})
        assert json.loads(patched["raid_contributors"])[0]["contributor_email"] == email
        changed = "new-editor-address@example.test"
        patched = result(admin, "package_patch", {
            "id": created["id"], "raid_contributors": [{**person, "contributor_email": changed}],
        })
        assert json.loads(patched["raid_contributors"])[0]["contributor_email"] == changed
        reloaded = result(admin, "package_show", {"id": created["id"]})
        assert json.loads(reloaded["raid_contributors"])[0]["contributor_email"] == changed
        result(admin, "package_patch", {
            "id": created["id"], "raid_contributors": [{**person, "contributor_email": ""}],
        })
        reloaded = result(admin, "package_show", {"id": created["id"]})
        assert "contributor_email" not in json.loads(reloaded["raid_contributors"])[0]
    finally:
        reader.dispose()


@pytest.mark.parametrize(("positions", "message"), [
    ([], "Add at least one project position"),
    ([{"id": POSITION}], "Enter the position start date"),
    ([{"id": POSITION, "startDate": "2024", "schemaUri": "invalid"}], "allowed project position"),
    ([{"id": "Consultant", "startDate": "2024"}], "allowed project position"),
    ([{"id": POSITION, "startDate": "2023-02-29"}], "Enter a valid date"),
    ([{"id": POSITION, "startDate": "2024", "endDate": "2023"}], "end precedes its start"),
    ([{"id": POSITION, "startDate": "2024"}] * 2, "already listed"),
    ([{"id": POSITION, "startDate": "2024"}, {"id": COLLABORATOR, "startDate": "2025"}],
     "periods must not overlap"),
    ([None], "Use position objects"),
])
def test_action_api_rejects_invalid_position_history(clients, record, positions, message):
    contributor = {"id": ORCID, "position": positions, "leader": "yes", "contact": "yes"}
    invalid = errors(clients[0], "package_create", {**record, "raid_contributors": [contributor]})
    assert message in str(invalid["raid_contributors"])


def test_research_activity_routes_and_action_permissions(runtime, clients, record):
    admin, anonymous = clients
    slug = record["name"]
    username = f"outsider-{uuid4().hex[:12]}"
    other_user = result(admin, "user_create", {
        "name": username,
        "email": f"{username}@example.test",
        "password": uuid4().hex,
    })
    token = result(admin, "api_token_create", {"user": other_user["name"], "name": "workflow"})["token"]
    outsider = runtime.request.new_context(base_url=URL, extra_http_headers={"Authorization": token})
    try:
        for client in (anonymous, outsider):
            assert client.get("/raid/new").status == 403
            assert client.get("/dataset/new").status == 403
            assert action(client, "package_create", record).status == 403

        legacy_search = anonymous.get(f"/dataset?q={slug}&sort=title_string+asc", max_redirects=0)
        assert legacy_search.status == 302
        assert legacy_search.headers["location"].endswith(f"/raid/?q={slug}&sort=title_string+asc")
        legacy_create = admin.get(f'/dataset/new?group={record["owner_org"]}', max_redirects=0)
        assert legacy_create.status == 302
        assert legacy_create.headers["location"].endswith(f'/raid/new?group={record["owner_org"]}')
        assert admin.post("/dataset/new", form={"name": slug, "title": record["title"]}).status == 405
        assert action(admin, "package_show", {"id": slug}).status == 404

        for unsupported in ("dataset", "unsupported"):
            assert "type" in errors(admin, "package_create", {**record, "type": unsupported})
        implicit_type = {key: value for key, value in record.items() if key != "type"}
        created = result(admin, "package_create", implicit_type)
        assert created["type"] == "raid"

        for route in (f"/raid/{slug}", f"/dataset/{slug}", f"/raid/{created['id']}"):
            page = anonymous.get(route)
            assert page.ok and record["title"] in page.text()
        assert slug in anonymous.get(f"/raid/?q={slug}").text()
        for client in (anonymous, outsider):
            for prefix in ("/raid/edit/", "/dataset/edit/"):
                assert client.get(prefix + slug).status == 403
            assert action(client, "package_update", created).status == 403
            assert action(client, "package_patch", {"id": slug, "title": "Forbidden"}).status == 403

        result(admin, "package_patch", {"id": slug, "private": True})
        for client in (anonymous, outsider):
            assert client.get(f"/raid/{slug}").status == 404
            assert client.get(f"/dataset/{slug}").status == 404
            assert action(client, "package_show", {"id": slug}).status == 403
            assert f'href="/raid/{slug}"' not in client.get(f"/raid/?q={slug}").text()
            assert result(client, "package_search", {"fq": f"name:{slug}"})["count"] == 0
        for prefix in ("/raid/edit/", "/dataset/edit/"):
            assert 'id="field-raid_start_date"' in admin.get(prefix + slug).text()

        result(admin, "organization_member_create", {
            "id": record["owner_org"], "username": other_user["name"], "role": "editor",
        })
        assert outsider.get("/raid/new").ok
        assert result(outsider, "package_patch", {"id": slug, "notes": "Updated by editor"})[
            "notes"
        ] == "Updated by editor"
        assert result(outsider, "package_create", {
            **record, "name": f"raid-{uuid4().hex[:12]}",
        })["type"] == "raid"
    finally:
        outsider.dispose()


def test_active_record_validation(clients, record):
    admin, _ = clients
    invalid = errors(admin, "package_create", {
        **record, "title": "a" * 101, "raid_start_date": "2024-02-30", "notes": " ",
        "raid_contributors": [{**record["raid_contributors"][0], "roles": ["invented"]}],
    })
    assert {"title", "raid_start_date", "notes", "raid_contributors"} <= invalid.keys()
    assert "Use CRediT roles" in str(invalid["raid_contributors"])
    invalid = errors(admin, "package_create", {
        **record, "raid_end_date": "2023",
        "raid_titles": [{"text": "Reversed", "type": SHORT, "start": "2025", "end": "2024"}],
        "raid_contributors": [
            {**record["raid_contributors"][0], "leader": "", "contact": "",
             "roles": [ROLE, ROLE], "position_end": "2023"},
        ],
    })
    assert {"raid_end_date", "raid_titles", "raid_contributors"} <= invalid.keys()
    assert "project leader" in str(invalid["raid_contributors"])
    assert "project contact" in str(invalid["raid_contributors"])
    assert "Select each role once" in str(invalid["raid_contributors"])
    assert "Position end precedes its start" in str(invalid["raid_contributors"])
    invalid = errors(admin, "package_create", {
        **record, "raid_start_date": "", "raid_contributors": [],
    })
    assert {"raid_start_date", "raid_contributors"} <= invalid.keys()


def test_title_history_and_language_round_trip(clients, record):
    admin, anonymous = clients
    created = result(admin, "package_create", {
        **record, "raid_title_start": "2023", "raid_title_language": " FRA ",
        "raid_description_language": "fra",
        "raid_descriptions": [{**record["raid_descriptions"][0], "language": "deu"}],
    })
    record_id = {"id": created["id"]}
    assert created["raid_title_language"] == "fra"
    assert created["raid_description_language"] == "fra"
    assert json.loads(created["raid_descriptions"])[0]["language"] == "deu"
    short_title = json.loads(created["raid_titles"])[0]
    assert short_title["language"] == "eng"
    previous = {
        "text": created["title"], "type": PRIMARY, "start": "2023",
        "end": "2024-01", "language": created["raid_title_language"],
    }
    new_title = "Quartz biogeochemistry survey"
    edited = result(admin, "package_patch", {
        **record_id, "title": new_title, "raid_title_start": "2024-02", "raid_title_language": "deu",
        "raid_titles": [previous, short_title],
    })
    assert edited["title"] == new_title
    assert edited["raid_title_language"] == "deu"
    patched = result(admin, "package_patch", {**record_id, "notes": "Updated description"})
    assert json.loads(patched["raid_titles"])[0] == previous
    shown = result(anonymous, "package_show", record_id)
    assert shown["raid_titles"] == patched["raid_titles"]
    search = result(anonymous, "package_search", {
        "fq": f'name:{record["name"]}', "q": f'title:"{new_title}"',
    })
    assert [(item["id"], item["title"]) for item in search["results"]] == [
        (created["id"], new_title),
    ]
    old_title_search = result(anonymous, "package_search", {
        "fq": f'name:{record["name"]}', "q": f'title:"{created["title"]}"',
    })
    assert old_title_search["count"] == 0
    removed = result(admin, "package_patch", {**record_id, "raid_titles": [previous]})
    assert json.loads(removed["raid_titles"]) == [previous]


@pytest.mark.parametrize(("changes", "field", "message"), [
    ({"start": "", "end": "2023"}, "raid_titles", "Enter start and end dates"),
    ({"end": ""}, "raid_titles", "Enter start and end dates"),
    ({"end": "9999"}, "raid_titles", "must have ended before today"),
    ({"end": "2024"}, "raid_titles", "periods must not overlap"),
    ({"type": "Primary"}, "raid_titles", "Select an allowed value"),
    ({"text": "x" * 101}, "raid_titles", "Use at most 100 characters"),
    ({"language": "en-AU"}, "raid_titles", "ISO 639-3"),
])
def test_historical_title_api_validation(clients, record, changes, field, message):
    invalid = errors(clients[0], "package_create", {
        **record, "raid_title_start": "2024-02",
        "raid_titles": [{"text": "Previous title", "type": PRIMARY, "start": "2023", "end": "2023",
                         **changes}],
    })
    assert message in str(invalid[field])


def test_title_history_draft_activation_and_language_validation(clients, record):
    admin, _ = clients
    historical = {"text": "Previous title", "type": PRIMARY, "start": "2023", "end": "2023"}
    draft = result(admin, "package_create", {**record, "state": "draft", "raid_titles": [historical]})
    active = result(admin, "package_patch", {"id": draft["id"], "state": "active"})
    assert active["raid_title_start"] == draft["metadata_created"][:10]
    invalid = errors(admin, "package_patch", {
        "id": draft["id"], "state": "active", "raid_title_start": "9999",
        "raid_title_language": "zzz", "raid_description_language": "fr",
        "raid_descriptions": [{**record["raid_descriptions"][0], "language": "fre"}],
    })
    assert "cannot start in the future" in str(invalid["raid_title_start"])
    assert {"raid_title_language", "raid_description_language", "raid_descriptions"} <= invalid.keys()
    invalid = errors(admin, "package_patch", {
        "id": draft["id"], "notes": "", "raid_description_language": "fra",
    })
    assert "corresponding text" in str(invalid["raid_description_language"])
    assert result(admin, "package_patch", {
        "id": draft["id"], "state": "active", "raid_title_start": "2024",
    })["state"] == "active"


def test_organisation_api_canonicalises_preserves_and_clears(clients, record):
    admin, anonymous = clients
    rows = [
        {"id": "ror.org/01nfmeh72", "name": "Research University", "role": PARTNER,
         "role_start": "2020", "role_end": "2023-12"},
        {"id": "01nfmeh72", "role": LEAD, "role_start": "2024-01"},
        {"id": SECOND_ROR, "role": PARTNER, "role_start": "2024"},
    ]
    created = result(admin, "package_create", {**record, "raid_organisations": rows})
    saved = json.loads(created["raid_organisations"])
    assert [row["id"] for row in saved] == [ROR, ROR, SECOND_ROR]
    assert saved[0]["role_end"] == "2023-12" and saved[1]["role_start"] == "2024-01"
    assert saved[0]["name"] == "Research University"
    assert created["owner_org"] == record["owner_org"]
    patched = result(admin, "package_patch", {"id": created["id"], "notes": "Updated"})
    assert json.loads(patched["raid_organisations"]) == saved
    assert json.loads(result(anonymous, "package_show", {
        "id": created["id"],
    })["raid_organisations"]) == saved
    cleared = result(admin, "package_patch", {"id": created["id"], "raid_organisations": []})
    assert not cleared.get("raid_organisations")


@pytest.mark.parametrize(("changes", "message"), [
    ({"id": "01nfmeh73"}, "valid Research Organization Registry"),
    ({"role": "Lead Research Organisation"}, "allowed value"),
    ({"role_start": ""}, "Role start date"),
    ({"role_start": "2024-02-30"}, "valid date"),
    ({"role_end": "2023-12"}, "precedes its start"),
    ({"role": PARTNER}, "current Lead Research Organisation"),
])
def test_organisation_api_validation(clients, record, changes, message):
    rows = [{"id": ROR, "role": LEAD, "role_start": "2024", **changes}]
    invalid = errors(clients[0], "package_create", {**record, "raid_organisations": rows})
    assert message in str(invalid["raid_organisations"])


def test_organisation_draft_checks_overlaps_and_activation_checks_lead(clients, record):
    admin, _ = clients
    partner = {"id": ROR, "role": PARTNER, "role_start": "2024"}
    draft = result(admin, "package_create", {
        **record, "state": "draft", "raid_organisations": [partner],
    })
    invalid = errors(admin, "package_patch", {
        "id": draft["id"], "raid_organisations": [
            partner, {**partner, "id": "01nfmeh72", "role_start": "2025"},
        ],
    })
    assert "duplicate or overlapping role" in str(invalid["raid_organisations"])
    invalid = errors(admin, "package_patch", {"id": draft["id"], "state": "active"})
    assert "current Lead Research Organisation" in str(invalid["raid_organisations"])


@pytest.fixture
def related_objects():
    return [
        {"id": DOI + "10.1000/Example", "scheme": DOI, "type": DATASET,
         "categories": [INPUT, OUTPUT]},
        {"id": HANDLE + "10794/12345", "scheme": HANDLE, "type": DATASET,
         "categories": [INPUT]},
        {"id": RRID + "RRID:IMSR_JAX:000664", "scheme": RRID, "type": DATASET,
         "categories": [INPUT]},
        {"id": ARCHIVE + "web/20260219073130/https://example.org/?a=1", "scheme": ARCHIVE,
         "type": DATASET, "categories": [PROCESS]},
    ]


def test_related_objects_api_round_trip_update_and_clear(clients, record, related_objects):
    admin, anonymous = clients
    created = result(admin, "package_create", {
        **record,
        "raid_organisations": [{"id": ROR, "role": LEAD, "role_start": "2024"}],
        RELATED_OBJECTS: related_objects,
    })
    query = {"id": created["id"]}
    assert json.loads(result(anonymous, "package_show", query)[RELATED_OBJECTS]) == related_objects
    patched = result(admin, "package_patch", {**query, "notes": "Updated notes"})
    assert json.loads(patched[RELATED_OBJECTS]) == related_objects

    edited = [dict(related_objects[-1], categories=[INPUT, OUTPUT, PROCESS])]
    updated = result(admin, "package_update", {
        **patched, RELATED_OBJECTS: json.dumps(edited),
    })
    assert json.loads(updated[RELATED_OBJECTS]) == edited
    assert updated["notes"] == "Updated notes"
    for field in ("raid_organisations", "raid_contributors", "raid_titles", "raid_start_date",
                  "raid_end_date", "raid_access_type", "private"):
        assert updated[field] == created[field]
    assert updated["resources"] == []

    cleared = result(admin, "package_patch", {**query, RELATED_OBJECTS: []})
    assert not cleared.get(RELATED_OBJECTS)
    assert not result(anonymous, "package_show", query).get(RELATED_OBJECTS)


@pytest.mark.parametrize(("changes", "message"), [
    ({"id": ""}, "Required"),
    ({"type": ""}, "Required"),
    ({"categories": []}, "Categories: Required"),
    ({"categories": [INPUT, INPUT]}, "Select each category once"),
    ({"categories": ["Input"]}, "Select allowed categories"),
    ({"type": "Dataset"}, "Select an allowed value"),
    ({"scheme": "https://arks.org/"}, "Select an allowed value"),
    ({"scheme": "https://www.isbn-international.org/"}, "Select an allowed value"),
    ({"id": HANDLE + "10794/12345"}, "must match the selected scheme"),
    ({"id": "https://example.org/10.1000/example"}, "Enter a valid DOI"),
])
def test_related_objects_api_rejects_invalid_rows(clients, record, related_objects, changes, message):
    invalid = errors(clients[0], "package_create", {
        **record, "state": "draft", RELATED_OBJECTS: [dict(related_objects[0], **changes)],
    })
    assert message in str(invalid[RELATED_OBJECTS])


def test_related_objects_api_rejects_duplicate_identifier(clients, record, related_objects):
    first = related_objects[0]
    duplicate = dict(first, id="https://dx.doi.org/10.1000/%65xample", categories=[PROCESS])
    invalid = errors(clients[0], "package_create", {
        **record, RELATED_OBJECTS: [first, duplicate],
    })
    assert "Already listed in entry 1" in str(invalid[RELATED_OBJECTS])


def test_embargo_is_private_and_open_access_clears_hidden_values(clients, record):
    admin, anonymous = clients
    embargoed = {**record, "raid_access_type": EMBARGOED}
    invalid = errors(admin, "package_create", embargoed)
    assert {"private", "raid_embargo_expiry", "raid_access_statement"} <= invalid.keys()
    invalid = errors(admin, "package_create", {
        **embargoed, "private": True, "raid_embargo_expiry": "2027-02",
        "raid_access_statement": "Release after review",
    })
    assert "raid_embargo_expiry" in invalid
    invalid = errors(admin, "package_create", {
        **embargoed, "private": True, "raid_embargo_expiry": "2027-02-28",
        "raid_access_statement": "Release after review", "raid_access_statement_language": "en-AU",
    })
    assert "ISO 639-3" in str(invalid["raid_access_statement_language"])
    created = result(admin, "package_create", {
        **embargoed, "private": True, "raid_embargo_expiry": "2027-02-28",
        "raid_access_statement": "Release after review", "raid_access_statement_language": " ENG ",
    })
    record_id = created["id"]
    assert created["raid_access_type"] == EMBARGOED
    assert created["raid_access_statement"] == "Release after review"
    assert created["raid_access_statement_language"] == "eng"
    assert "private" in errors(admin, "package_patch", {"id": record_id, "private": False})
    assert action(anonymous, "package_show", {"id": record_id}).status in {403, 404}
    search = result(anonymous, "package_search", {"fq": f'name:{record["name"]}'})
    assert search["count"] == 0
    invalid = errors(admin, "package_patch", {
        "id": record_id, "extras": [{"key": "raid_access_type", "value": OPEN}],
    })
    assert "extras_validation" in invalid
    opened = result(admin, "package_patch", {
        "id": record_id, "raid_access_type": OPEN, "private": False,
        "raid_embargo_expiry": "a stale invalid date",
    })
    assert not opened.get("raid_embargo_expiry") and not opened.get("raid_access_statement")
    shown = result(anonymous, "package_show", {"id": record_id})
    assert shown["raid_access_type"] == OPEN
    assert not shown.get("raid_access_statement")
    assert not shown.get("raid_access_statement_language")


def test_organization_editor_can_edit_private_record(runtime, clients, organization, record):
    admin, _ = clients
    username = f"raid-editor-{uuid4().hex[:12]}"
    result(admin, "user_create", {
        "name": username, "email": f"{username}@example.test",
        "password": f"Raid-test-{uuid4().hex}",
    })
    token = result(admin, "api_token_create", {"user": username, "name": "raid-permissions"})
    editor = runtime.request.new_context(base_url=URL,
                                         extra_http_headers={"Authorization": token["token"]})
    try:
        raid_id = "https://raid.org/10.99999/" + uuid4().hex[:8]
        created = result(admin, "package_create", {**record, "private": True, "raid_id": raid_id})
        draft = result(admin, "package_create", {
            **record, "name": record["name"] + "-draft", "title": "Project1 " + uuid4().hex[:8],
            "state": "draft", "private": True,
        })
        record_id = {"id": created["id"]}
        search = "/raid/relationships/activities"
        assert editor.get(search, params={"q": raid_id}).json() == {"results": []}
        assert editor.get(search, params={"q": draft["title"]}).json() == {"results": []}
        assert action(editor, "package_show", record_id).status in {403, 404}
        assert action(editor, "package_patch", {**record_id, "notes": "Denied"}).status in {403, 404}
        result(admin, "organization_member_create", {
            "id": organization["id"], "username": username, "role": "editor",
        })
        assert result(editor, "package_show", record_id)["private"]
        assert editor.get(search, params={"q": raid_id}).json() == {
            "results": [{"id": raid_id, "title": created["title"], "registration_status": "registered"}],
        }
        assert editor.get(search, params={"q": draft["title"]}).json() == {
            "results": [{"id": None, "title": draft["title"], "registration_status": "unregistered"}],
        }
        updated = result(editor, "package_patch", {**record_id, "notes": "Edited by member"})
        assert updated["notes"] == "Edited by member"
        assert updated["private"]
    finally:
        editor.dispose()



def test_incomplete_draft_requires_metadata_to_activate(clients, record):
    admin, anonymous = clients
    minimal = {key: record[key] for key in ("name", "title", "type", "owner_org")}
    draft = result(admin, "package_create", {**minimal, "state": "draft", "private": False})
    assert draft["state"] == "draft"
    assert action(anonymous, "package_show", {"id": draft["id"]}).status in {403, 404}
    search = result(anonymous, "package_search", {"fq": f'name:{record["name"]}'})
    assert search["count"] == 0
    invalid = errors(admin, "package_patch", {"id": draft["id"], "state": "active"})
    assert {"raid_start_date", "raid_contributors"} <= invalid.keys()
    shown = result(admin, "package_show", {"id": draft["id"]})
    assert shown["state"] == "draft"
    active = result(admin, "package_patch", {**record, "id": draft["id"], "state": "active"})
    assert active["state"] == "active"


def assert_responsive_form_page(page):
    from playwright.sync_api import expect

    layout = page.locator(".auscope-core-form-page.no-nav")
    main = layout.locator(":scope > .primary")
    expect(layout.locator(":scope > .secondary")).to_have_count(0)
    expect(page.get_by_role("navigation", name="Breadcrumb").locator(".breadcrumb")).to_be_visible()
    original_viewport = page.viewport_size
    for width in (1200, 390, 320):
        page.set_viewport_size({"width": width, "height": 960})
        layout_box = layout.bounding_box()
        main_box = main.bounding_box()
        assert page.evaluate("document.documentElement.scrollWidth") == width
        assert main_box["x"] == pytest.approx(layout_box["x"], abs=1)
        assert main_box["width"] == pytest.approx(layout_box["width"], abs=2)
        for selector in (".auscope-core-form-header", ".auscope-core-form-actions"):
            box = layout.locator(selector).bounding_box()
            assert 0 <= box["x"] < box["x"] + box["width"] <= width
    page.set_viewport_size(original_viewport)


def test_browser_partial_dates_round_trip(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    created = result(admin, "package_create", {
        **record,
        "raid_organisations": [{"id": ROR, "name": "Research University", "role": LEAD,
                                "role_start": "2024-02"}],
    })
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL, viewport={"width": 1200, "height": 960})
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    screenshots = os.environ.get("RAID_PARTIAL_DATE_SCREENSHOTS")

    def open_picker(field, mode, keyboard=False):
        field.evaluate("(input) => input.scrollIntoView({ block: 'center', behavior: 'instant' })")
        trigger = field.locator("..").locator("[data-partial-date-toggle]")
        if keyboard:
            field.focus()
            page.keyboard.press("Tab")
            expect(trigger).to_be_focused()
            page.keyboard.press("Enter")
        else:
            trigger.click()
        dialog = page.get_by_role("dialog", name="Calendar for", exact=False)
        expect(dialog.get_by_role("button", name=mode, exact=True)).to_have_attribute("aria-pressed", "true")
        return dialog

    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        edit_url = f"/raid/edit/{created['name']}"
        page.goto(edit_url)
        start = page.locator("#field-raid_start_date")
        end = page.locator("#field-raid_end_date")
        title = page.locator("#field-raid_title_start")
        history = page.locator(".raid-title-history > summary")
        history.click()
        save = page.get_by_role("button", name="Update Research Activity")
        date_format = "YYYY, YYYY-MM or YYYY-MM-DD"
        for field in (start, end, title):
            expect(field).to_have_attribute("placeholder", date_format)
        expect(page.get_by_text(date_format, exact=True)).to_have_count(0)
        expect(page.get_by_text("Defaults to the date this research activity record was created.")).to_be_visible()
        expect(page.locator("#field-raid_embargo_expiry")).to_have_attribute("type", "date")
        expect(start).to_have_value("2024-02")
        dialog = open_picker(start, "Month", keyboard=True)
        mode = dialog.get_by_role("button", name="Month", exact=True)
        expect(mode).to_be_focused()
        if screenshots:
            page.screenshot(path=Path(screenshots) / "month-desktop.png")
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(start.locator("..").locator("[data-partial-date-toggle]")).to_be_focused()
        expect(start).to_have_value("2024-02")

        dialog = open_picker(end, "Year")
        expect(dialog.locator('[data-calendar-cell="2025"]')).to_be_visible()
        if screenshots:
            page.screenshot(path=Path(screenshots) / "year-desktop.png")
        dialog.get_by_role("button", name="Clear", exact=True).click()
        expect(end).to_have_value("")

        for invalid in ("1900-02-29", "2024-02-30", "2024-13", "2024-2"):
            start.fill(invalid)
            save.click()
            expect(page.get_by_text("Enter a valid date as YYYY, YYYY-MM or YYYY-MM-DD.").first).to_be_visible()
            expect(start).to_have_value(invalid)

        # A precision switch keeps the typed value until a calendar cell is chosen.
        start.fill("2024-02")
        dialog = open_picker(start, "Month")
        dialog.get_by_role("button", name="Full date", exact=True).click()
        expect(start).to_have_value("2024-02")
        expect(dialog.locator("[data-calendar-cell][aria-current]:visible")).to_have_count(0)
        for _ in range(4):
            page.keyboard.press("Tab")
        expect(dialog.locator('[data-calendar-cell="2024-02-01"]')).to_be_focused()
        for _ in range(4):
            page.keyboard.press("ArrowDown")
        expect(dialog.locator('[data-calendar-cell="2024-02-29"]')).to_be_focused()
        page.keyboard.press("Enter")
        expect(start).to_have_value("2024-02-29")

        if not title.is_visible():
            history.click()
        title.fill("0004-02")
        dialog = open_picker(title, "Month")
        dialog.get_by_role("button", name="Full date", exact=True).click()
        dialog.locator('[data-calendar-cell="0004-02-29"]').click()
        expect(title).to_have_value("0004-02-29")
        title.fill("2024")
        dialog = open_picker(title, "Year")
        dialog.locator('[data-calendar-cell="2024"]').click()
        expect(title).to_have_value("2024")

        titles = page.locator('[data-module-field-name="raid_titles"]')
        titles.get_by_role("button", name="Add another title").click()
        new_title = titles.locator('[data-raid-card]').last
        new_title.get_by_label("Title text").fill("Reindexed title")
        new_title.get_by_label("Title type").select_option(SHORT)
        new_title.get_by_text("Title dates (advanced)").click()
        second_start = new_title.get_by_role("textbox", name="Title start date")
        second_start.fill("2024-03")
        dialog = open_picker(second_start, "Month")
        dialog.locator('[data-calendar-cell="2024-04"]').click()
        titles.locator("[data-raid-remove]").first.click()
        title_start = new_title.get_by_role("textbox", name="Title start date")
        expect(title_start).to_have_value("2024-04")
        open_picker(title_start, "Month").get_by_role("button", name="Close", exact=True).click()

        contributors = page.locator(".raid-contributors [data-composite-row]")
        contributors.first.locator("[data-composite-toggle]").click()
        position_start = contributors.first.locator('[data-position-field="startDate"]')
        open_picker(position_start, "Year").locator('[data-calendar-cell="2024"]').click()
        positions = contributors.first.locator("[data-position-editor]")
        positions.get_by_role("button", name="Add position").click()
        nested_end = positions.locator('[data-position-field="endDate"]').last
        nested_end.fill("2026")
        open_picker(nested_end, "Year").get_by_role("button", name="Clear", exact=True).click()
        expect(nested_end).to_have_value("")
        positions.locator("[data-position-remove]").last.click()

        page.locator("#raid-form-organisations summary").click()
        role_start = page.locator('[name="raid_organisations-1-role_start"]')
        dialog = open_picker(role_start, "Month")
        dialog.locator("[data-period]").click()
        dialog.locator('[data-calendar-cell="2024"]').click()
        dialog.locator('[data-calendar-cell="2024-03"]').click()
        expect(role_start).to_have_value("2024-03")

        save.click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        stored = result(admin, "package_show", {"id": created["id"]})
        assert stored["raid_start_date"] == "2024-02-29"
        assert not stored.get("raid_end_date")
        assert stored["raid_title_start"] == "2024"
        assert json.loads(stored["raid_titles"])[0]["start"] == "2024-04"
        assert json.loads(stored["raid_organisations"])[0]["role_start"] == "2024-03"
        assert json.loads(stored["raid_contributors"])[0]["position"][0]["startDate"] == "2024"

        page.goto(edit_url)
        expect(start).to_have_value("2024-02-29")
        expect(end).to_have_value("")
        expect(title).to_have_value("2024")
        new_title.locator("details > summary").first.click()
        new_title.get_by_text("Title dates (advanced)").click()
        expect(title_start).to_have_value("2024-04")
        open_picker(title_start, "Month").get_by_role("button", name="Close", exact=True).click()
        for width in (390, 320):
            page.set_viewport_size({"width": width, "height": 740})
            dialog = open_picker(start, "Full date")
            box = dialog.bounding_box()
            assert 0 <= box["x"] and box["x"] + box["width"] <= width
            assert 0 <= box["y"] and box["y"] + box["height"] <= 740
            assert page.evaluate("document.documentElement.scrollWidth") == width
            if screenshots and width == 390:
                page.screenshot(path=Path(screenshots) / "full-date-mobile.png")
            dialog.get_by_role("button", name="Close", exact=True).click()
        assert not page_errors
    finally:
        browser.close()


def test_browser_create_display_edit_and_remove(runtime, clients, organization, record):
    from playwright.sync_api import expect

    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        page.goto("/")
        expect(page.locator("form.site-search")).to_have_attribute("action", "/raid/")
        expect(page.locator("form.search-form")).to_have_attribute("action", "/raid/")
        page.locator(".main-navbar").get_by_role("link", name="Research Activities").click()
        expect(page).to_have_url(f"{URL}/raid/")
        expect(page.locator(".wrapper > aside.secondary")).to_be_visible()
        page.get_by_role("link", name="Create Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/new")
        expect(page).to_have_title("Create Research Activity - AuScope RAiD Registry")
        expect(page.get_by_role("heading", name="Create Research Activity", level=1)).to_be_visible()
        stages = page.get_by_role("list", name="Form progress")
        expect(stages.get_by_role("listitem")).to_have_count(1)
        expect(stages.locator('[aria-current="step"]')).to_have_text("1 Research activity metadata")
        expect(stages.locator("a, button")).to_have_count(0)
        expect(page.locator(".auscope-core-form-actions button[name=save]")).to_have_count(1)
        assert_responsive_form_page(page)
        expect(page.locator(".auscope-core-form-group > summary")).to_have_text([
            "Title and alternative titles", "Description and objectives", "Research activity dates",
            "Contributors", "Research organisations",
            "Related research resources (0)", "Alternate identifiers (0)", "Project websites (0)",
            "Related research activities (0)", "Geographic coverage", "Ownership and access",
        ])
        expect(page.locator(".auscope-core-form-group[open]")).to_have_count(4)
        access_summary = page.locator("#raid-form-access summary")
        page.locator(".auscope-core-form-group > summary").nth(-2).focus()
        page.keyboard.press("Tab")
        expect(access_summary).to_be_focused()
        assert access_summary.evaluate("(el) => getComputedStyle(el).outlineStyle") == "solid"
        page.keyboard.press("Enter")
        expect(page.locator("#raid-form-access")).to_have_attribute("open", "")
        expect(page.locator("#field-raid_start_date")).to_be_visible()
        expect(page.locator(".slug-preview")).to_be_visible()
        page.locator("#field-title").fill(record["name"])
        expect(page.locator("#field-name")).to_have_value(record["name"])
        page.locator("#field-organizations").select_option(organization["id"])
        access = page.locator("#field-raid_access_type")
        expiry = page.locator("#field-raid_embargo_expiry")
        page.get_by_role("button", name="Create research activity").click()
        expect(page.get_by_text("Enter the research activity start date.").first).to_be_visible()
        missing = action(clients[0], "package_show", {"id": record["name"]})
        assert missing.status == 404

        page.locator("#field-raid_start_date").fill("2024-02")
        page.locator(".raid-title-history > summary").click()
        page.locator("#field-raid_title_start").fill("2024-02")
        page.locator("#field-notes").fill("Description du projet")
        page.get_by_role("button", name="Add Contributor", exact=True).click()
        expect(page.locator("[data-contributor-search] .select2-selection")).to_be_focused()
        identifier = page.locator('[name="raid_contributors-1-id"]')
        expect(identifier).to_be_hidden()
        assert not identifier.evaluate("(el) => el.reportValidity()")
        expect(identifier).to_be_focused()
        identifier.fill(ORCID)
        for label in ("Project leader", "Project contact"):
            checkbox = page.get_by_role("checkbox", name=label)
            expect(checkbox).not_to_be_checked()
            checkbox.check()
        page.locator('[name="raid_contributors-1-roles"]').select_option(ROLE, force=True)
        if page.locator(".auscope-core-form-compact").count():
            roles_widget = page.locator('[data-contributor-roles] + .select2-container')
            chip = roles_widget.locator(".select2-selection__choice")
            expect(chip).to_contain_text("Investigation")
            assert roles_widget.locator(".select2-selection").bounding_box()["height"] <= 40
        positions = page.locator('[data-position-editor]').first
        add_position = positions.get_by_role("button", name="Add position", exact=True)
        for index, (position, start, end) in enumerate(
            [(COLLABORATOR, "2022", "2024-04"), (POSITION, "2024-02", "")], 1,
        ):
            add_position.press("Enter")
            choice = page.locator(f'[name="raid_contributors-1-position-{index}-id"]')
            expect(choice).to_be_focused()
            choice.select_option(position)
            page.locator(f'[name="raid_contributors-1-position-{index}-startDate"]').fill(start)
            page.locator(f'[name="raid_contributors-1-position-{index}-endDate"]').fill(end)

        titles = page.locator('[data-module-field-name="raid_titles"]')
        titles.get_by_role("button", name="Add another title", exact=True).press("Enter")
        additional = titles.locator("[data-raid-card]").first
        expect(additional.get_by_label("Title text")).to_be_focused()
        additional.get_by_label("Title text").fill("Browser first title")
        additional.get_by_label("Title type").select_option(SHORT)
        titles.get_by_role("button", name="Add historical title").press("Enter")
        historical = titles.locator(".raid-title-history [data-raid-card]").first
        historical.get_by_label("Title text").fill("Browser second title")
        historical.get_by_role("textbox", name="Title start date").fill("2023")
        historical.get_by_role("textbox", name="Title end date").fill("2024-02")

        objects = page.locator('[data-module-field-name="raid_related_objects"]')
        related_summary = page.locator("#raid-form-related-objects summary")
        related_summary.press("Space")
        for index, (identifier, scheme) in enumerate(
            ((DOI + "10.1000/browser", DOI), (HANDLE + "10794/browser", HANDLE)), 1
        ):
            objects.get_by_role("button", name="Add related object").press("Enter")
            row = objects.locator("[data-composite-row]").nth(index - 1)
            row.get_by_label("Persistent identifier URL").fill(identifier)
            expect(row.get_by_label("Identifier scheme")).to_have_value(scheme)
            row.get_by_label("Resource type").select_option(label="Dataset")
        objects.locator("[data-composite-row]").first.get_by_label("Input", exact=True).check()
        objects.locator("[data-composite-row]").first.get_by_label("Output", exact=True).check()
        related_url = objects.locator("[data-composite-row]").first.get_by_label(
            "Persistent identifier URL",
        )
        if page.locator(".auscope-core-form-compact").count():
            expect(related_url).to_have_css("font-size", "14px")
            expect(objects.get_by_role("button", name="Add related object")).to_have_css(
                "font-size", "14px",
            )
        related_url.fill("not a URL")
        related_toggle = objects.locator("[data-composite-row]").first.locator("[data-composite-toggle]")
        related_toggle.press("Enter")
        expect(related_toggle).to_have_attribute("aria-expanded", "false")
        related_summary.click()
        assert not related_url.evaluate("(el) => el.reportValidity()")
        expect(related_toggle).to_have_attribute("aria-expanded", "true")
        expect(related_url).to_be_focused()
        related_url.fill(DOI + "10.1000/browser")

        access_summary.click()
        expect(expiry).to_be_hidden()
        access.select_option(EMBARGOED)
        expect(expiry).to_be_visible()
        access_summary.click()
        page.get_by_role("button", name="Create research activity").click()
        expect(page.locator("#raid-form-access")).to_have_attribute("open", "")
        expect(expiry).to_be_visible()
        expect(page.locator("#raid-form-access").get_by_text(
            "Required for embargoed access.",
        ).first).to_be_visible()
        expiry.fill("2027-08-28")
        page.locator("#field-raid_access_statement").fill("Hidden draft text")
        statement_language = page.locator("#field-raid_access_statement_language")
        statement_language.fill("fra")
        access.select_option(OPEN)
        expect(expiry).to_be_disabled()
        expect(statement_language).to_be_disabled()
        page.locator("#field-private").select_option("False")
        related_summary.click()
        page.get_by_role("button", name="Create research activity").click()
        expect(page.locator("#raid-form-related-objects")).to_have_attribute("open", "")
        expect(objects.get_by_text("Entry 2: Categories: Required", exact=True)).to_be_visible()
        expect(titles.get_by_text("Title 2: Primary title periods must not overlap.", exact=True)).to_be_visible()
        expect(page.locator("#raid-form-contributors").get_by_text(
            "Contributor 1, position 2: Position periods must not overlap.", exact=True,
        )).to_be_visible()
        expect(page.get_by_role("checkbox", name="Project leader")).to_be_checked()
        expect(page.get_by_role("checkbox", name="Project contact")).to_be_checked()
        page.locator('[name="raid_contributors-1-position-1-endDate"]').fill("2024-01")
        historical.get_by_role("textbox", name="Title end date").fill("2024-01")
        objects.locator("[data-composite-row]").last.get_by_label("Internal process").check()
        page.get_by_role("button", name="Create research activity").click()
        expect(page.get_by_text("Browser second title", exact=True)).to_be_visible()
        expect(page.locator(".wrapper > aside.secondary")).to_be_visible()
        expect(page.get_by_role("link", name="Research Activity")).to_be_visible()
        expect(page.get_by_role("link", name=ORCID)).to_be_visible()
        expect(page.get_by_text("Co-investigator or Collaborator (2022 – 2024-01)")).to_be_visible()
        expect(page.get_by_text("Principal or Chief Investigator (2024-02 – Ongoing)")).to_be_visible()
        expect(page.get_by_role("link", name=DOI + "10.1000/browser")).to_be_visible()
        expect(page.get_by_text("Input, Output", exact=True)).to_be_visible()

        page.goto(f'/raid/edit/{record["name"]}')
        expect(page).to_have_title("Edit Research Activity - AuScope RAiD Registry")
        expect(page.get_by_role("heading", name="Edit Research Activity", level=1)).to_be_visible()
        expect(page.get_by_role("list", name="Form progress")).to_have_count(0)
        assert_responsive_form_page(page)
        navigation = page.get_by_role("navigation", name="Research activity management")
        edit_link = navigation.get_by_role("link", name="Edit metadata")
        expect(edit_link).to_have_attribute("href", f'/raid/edit/{record["name"]}')
        expect(edit_link).to_have_attribute("aria-current", "page")
        view_link = page.locator(".auscope-core-form-header-actions").get_by_role(
            "link", name="View Research Activity",
        )
        expect(view_link).to_have_attribute("href", f'/raid/{record["name"]}')
        view_link.focus()
        page.keyboard.press("Tab")
        expect(edit_link).to_be_focused()
        assert edit_link.evaluate("(el) => getComputedStyle(el).outlineStyle") == "solid"
        expect(page.get_by_role("button", name="Update Research Activity")).to_be_visible()
        titles.locator("[data-raid-remove]").first.click()
        expect(historical.get_by_label("Title text")).to_have_value("Browser second title")
        positions.locator("xpath=ancestor::fieldset[@data-composite-row]").locator(
            "[data-composite-toggle]",
        ).click()
        positions.locator("[data-position-remove]").first.click()
        expect(page.locator('[name="raid_contributors-1-position-1-startDate"]')).to_have_value("2024-02")
        page.locator("#field-title").fill("Current browser title")
        page.locator('.form-actions button[name="save"]').last.click()
        expect(page.get_by_text("Browser second title", exact=True)).to_be_visible()
        shown = result(clients[0], "package_show", {"id": record["name"]})
        assert shown["title"] == "Current browser title"
        contributor = json.loads(shown["raid_contributors"])[0]
        assert contributor["position"] == [{
            "id": POSITION, "schemaUri": POSITION_SCHEMA, "startDate": "2024-02",
        }]
        assert contributor["id"] == ORCID and contributor["roles"] == [ROLE]
        assert contributor["leader"] == contributor["contact"] == "yes"
        assert shown["raid_title_language"] == shown["raid_description_language"] == "eng"
        assert json.loads(shown["raid_titles"]) == [{
            "text": "Browser second title", "type": PRIMARY,
            "start": "2023", "end": "2024-01", "language": "eng",
        }]
        assert [row["categories"] for row in json.loads(shown[RELATED_OBJECTS])] == [
            [INPUT, OUTPUT], [PROCESS],
        ]
        assert not shown.get("raid_access_statement") and shown["resources"] == []
        assert not shown.get("raid_access_statement_language")

        page.goto(f'/raid/edit/{record["name"]}')
        related_summary.click()
        objects.locator("[data-composite-remove]").first.click()
        remaining = objects.locator("[data-composite-row]")
        expect(remaining.get_by_label("Persistent identifier URL")).to_have_attribute(
            "name", "raid_related_objects-1-id",
        )
        remaining.locator("[data-composite-toggle]").click()
        remaining.get_by_label("Resource type").select_option(label="Software")
        page.locator('.form-actions button[name="save"]').last.click()
        expect(page.get_by_text("Software", exact=True)).to_be_visible()
        shown = result(clients[0], "package_show", {"id": record["name"]})
        assert [row["id"] for row in json.loads(shown[RELATED_OBJECTS])] == [HANDLE + "10794/browser"]

        page.goto(f'/raid/edit/{record["name"]}')
        related_summary.click()
        objects.locator("[data-composite-remove]").click()
        page.locator('.form-actions button[name="save"]').last.click()
        expect(page.get_by_text("Browser second title", exact=True)).to_be_visible()
        shown = result(clients[0], "package_show", {"id": record["name"]})
        assert not shown.get(RELATED_OBJECTS)

        page.goto(f'/raid/edit/{record["name"]}')
        access_summary.click()
        access.select_option(EMBARGOED)
        page.locator("#field-private").select_option("True")
        expiry.fill("2027-08-28")
        page.locator("#field-raid_access_statement").fill("Release after review")
        statement_language.fill("en-AU")
        access_summary.click()
        page.locator('.form-actions button[name="save"]').last.click()
        expect(page.locator("#raid-form-access")).to_have_attribute("open", "")
        expect(page.get_by_text("Enter an assigned ISO 639-3 language code.").first).to_be_visible()
        statement_language.fill("deu")
        page.locator('.form-actions button[name="save"]').last.click()
        shown = result(clients[0], "package_show", {"id": record["name"]})
        assert shown["raid_access_statement_language"] == "deu"
        assert page_errors == []
    finally:
        browser.close()


def test_browser_title_description_controls(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    created = result(admin, "package_create", {
        **record,
        "title": "Southern Alps Monitoring of Weather-Influenced Seismicity and Erosion",
        "raid_title_language": "mri", "raid_title_start": "2025-11",
        "notes": "Existing project description.", "raid_description_language": "fra",
        "raid_descriptions": [
            {"type": OBJECTIVES, "text": "Measure seismicity after storms.", "language": "mri"},
            {"type": OBJECTIVES, "text": "Compare erosion rates.", "language": "deu"},
        ],
        "raid_titles": [
            {"type": ACRONYM, "text": "SAMWISE", "start": "2025-11", "language": "fra"},
            {"type": ACRONYM, "text": "SAM", "start": "2025-11-05", "language": "deu"},
            {"type": PRIMARY, "text": "Southern Alps seismic and erosion monitoring", "start": "2024", "end": "2025-10"},
        ],
    })
    screenshots = os.environ.get("RAID_TITLE_DESCRIPTION_SCREENSHOTS")
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    try:
        page = browser.new_page(base_url=URL, viewport={"width": 1200, "height": 950})
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        edit_url = f"/raid/edit/{created['name']}"
        page.goto(edit_url)
        primary = page.locator("#field-title")
        notes = page.locator("#field-notes")
        acronym = page.get_by_label("Acronym (optional)", exact=True)
        objectives = page.get_by_label("Research objectives (optional)", exact=True)
        history = page.locator(".raid-title-history")
        titles = page.locator("#raid-form-titles")
        descriptions = page.locator("#raid-form-descriptions")

        def check_limit(control, limit):
            identifier = control.get_attribute("id")
            counter = page.locator(f"#{identifier}-count")
            error = page.locator(f"#{identifier}-client-error")
            original = control.input_value()
            boundary = "𐐀" * limit if limit == 100 else "𐐀" * (limit - 2) + "\nb"
            control.fill(f" {boundary} ")
            expect(counter).to_have_text(f"{limit:,} / {limit:,}")
            expect(error).to_be_hidden()
            control.fill(boundary + "𐐀")
            expect(counter).to_have_text(f"{limit + 1:,} / {limit:,}")
            expect(error).to_have_text(f"Use at most {limit:,} characters.")
            expect(control).to_have_attribute("aria-invalid", "true")
            control.fill(original)
            expect(error).to_be_hidden()

        expect(acronym).to_have_value("SAMWISE")
        expect(page.locator('input[name="raid_title_language"], input[name="raid_description_language"]')).to_have_count(0)
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        unchanged = result(admin, "package_show", {"id": created["id"]})
        for field in ("title", "notes", "raid_title_start", "raid_title_language", "raid_description_language",
                      "raid_start_date", "raid_end_date"):
            assert unchanged[field] == created[field]
        for field in ("raid_titles", "raid_descriptions"):
            assert json.loads(unchanged[field]) == json.loads(created[field])
        page.goto(edit_url)
        for control, limit in ((primary, 100), (acronym, 100), (notes, 1000), (objectives, 1000)):
            check_limit(control, limit)
        primary.fill("x" * 101)
        expect(page.locator("#field-title-count")).to_have_text("101 / 100")
        expect(page.get_by_text("Use at most 100 characters.", exact=True)).to_be_visible()
        primary.fill(created["title"])
        notes.fill("")
        objectives.fill("Track relationships between weather, seismicity and erosion.")
        expect(notes).to_have_attribute("required", "")
        expect(page.get_by_text("Enter a primary description when adding other descriptions.", exact=True)).to_be_visible()
        notes.fill("x" * 1338)
        expect(notes).to_have_value("x" * 1338)
        expect(page.locator("#field-notes-count")).to_have_text("1,338 / 1,000")
        expect(page.get_by_text("Use at most 1,000 characters.", exact=True)).to_be_visible()
        notes.fill("")
        objectives.fill("x" * 1338)
        expect(objectives).to_have_value("x" * 1338)
        expect(descriptions.get_by_text("1,338 / 1,000", exact=True)).to_be_visible()
        if screenshots:
            descriptions.screenshot(path=Path(screenshots) / "validation.png")
        objectives.fill("Track relationships between weather, seismicity and erosion.")
        notes.fill("Monitor the links between weather, seismic activity and landscape change in the Southern Alps.")
        descriptions.get_by_role("button", name="Add another description").click()
        methods = descriptions.locator("[data-raid-card]").last
        methods.get_by_label("Description type").select_option(METHODS)
        methods_text = methods.get_by_role("textbox", name="Description", exact=False)
        assert not methods_text.evaluate("(input) => input.reportValidity()")
        expect(methods.get_by_text("Enter text.", exact=True)).to_be_visible()
        methods_text.fill("Compare continuous seismic observations with weather and erosion measurements.")
        check_limit(methods_text, 1000)
        expect(methods.locator("summary")).to_have_text("Methods")
        titles.get_by_role("button", name="Add another title").click()
        alternative = titles.locator("[data-raid-card]").nth(1)
        expect(alternative.get_by_label("Title type").locator("option:checked")).to_have_text("Alternative")
        alternative_text = alternative.get_by_label("Title text")
        alternative_text.fill("Weather, seismicity and erosion in the Southern Alps")
        check_limit(alternative_text, 100)
        history.locator(":scope > summary").click()
        historical = history.locator("[data-raid-card]").first
        historical.locator("summary").click()
        historical_text = historical.get_by_label("Title text")
        historical_text.fill("Southern Alps seismic and erosion study")
        check_limit(historical_text, 100)
        dates = page.locator("#raid-form-activity-dates .raid-metadata")
        grid_columns = "(el) => getComputedStyle(el).gridTemplateColumns.split(' ').length"
        assert dates.evaluate(grid_columns) == 2
        if screenshots:
            page.locator(".auscope-core-form-groups").screenshot(path=Path(screenshots) / "desktop.png")
        page.set_viewport_size({"width": 390, "height": 850})
        assert dates.evaluate(grid_columns) == 1
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        if screenshots:
            page.locator(".auscope-core-form-groups").screenshot(path=Path(screenshots) / "mobile.png")
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        saved = result(admin, "package_show", {"id": created["id"]})
        assert saved["raid_title_start"] == "2025-11"
        assert saved["raid_title_language"] == "mri"
        assert saved["raid_description_language"] == "fra"
        rows = json.loads(saved["raid_titles"])
        assert [(row["text"], row["language"]) for row in rows[:3]] == [
            ("SAMWISE", "fra"), ("SAM", "deu"), ("Southern Alps seismic and erosion study", "eng"),
        ]
        saved_descriptions = json.loads(saved["raid_descriptions"])
        assert [row["type"] for row in saved_descriptions] == [OBJECTIVES, OBJECTIVES, METHODS]
        assert saved_descriptions[1] == json.loads(created["raid_descriptions"])[1]
        page.goto(edit_url)
        methods.locator("summary").click()
        methods.get_by_role("textbox", name="Description", exact=False).fill("Edited field methods")
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        saved = result(admin, "package_show", {"id": created["id"]})
        assert json.loads(saved["raid_descriptions"])[-1]["text"] == "Edited field methods"
        page.goto(edit_url)
        methods.get_by_role("button", name="Remove additional description").click()
        acronym.fill("")
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        saved = result(admin, "package_show", {"id": created["id"]})
        assert [row["type"] for row in json.loads(saved["raid_descriptions"])] == [OBJECTIVES, OBJECTIVES]
        assert [row["text"] for row in json.loads(saved["raid_titles"]) if row["type"] == ACRONYM] == ["SAM"]
    finally:
        browser.close()


def test_browser_edit_preserves_api_only_composite_metadata(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    titles = [
        {"text": f"Title {number}", "type": SHORT, "imported": {"source": f"origin-{number}"}}
        for number in (1, 2, 3)
    ]
    contributor = {**record["raid_contributors"][0], "imported": {"source": "contributor import"}}
    created = result(admin, "package_create", {
        **record, "raid_titles": titles, "raid_contributors": [contributor],
    })
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    try:
        page = browser.new_page(base_url=URL)
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        page.goto(f"/raid/edit/{created['name']}")
        group = page.locator('[data-module-field-name="raid_titles"]')
        rows = group.locator("[data-raid-card]")
        assert "origin-3" not in group.inner_html()
        rows.nth(1).get_by_role("button", name="Remove additional title").click()
        rows.nth(1).get_by_text("Title 3", exact=True).click()
        rows.nth(1).get_by_role("textbox", name="Title text").fill("Edited title")
        group.get_by_role("button", name="Add another title", exact=True).click()
        rows.last.get_by_role("textbox", name="Title text").fill("New title")
        rows.last.get_by_label("Title type").select_option(SHORT)
        page.locator("#field-raid_start_date").fill("invalid")
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page.get_by_text("Enter a valid date as", exact=False).first).to_be_visible()
        rows.nth(1).get_by_text("Edited title", exact=True).click()
        expect(rows.nth(1).get_by_role("textbox", name="Title text")).to_have_value("Edited title")
        page.locator("#field-raid_start_date").fill(record["raid_start_date"])
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page.get_by_text("Edited title", exact=True)).to_be_visible()
        saved = result(admin, "package_show", {"id": created["id"]})
        assert json.loads(saved["raid_contributors"]) == json.loads(created["raid_contributors"])
        assert json.loads(saved["raid_titles"]) == [
            {**titles[0], "start": created["metadata_created"][:10], "end": "", "language": "eng"},
            {**titles[2], "text": "Edited title", "start": created["metadata_created"][:10],
             "end": "", "language": "eng"},
            {"text": "New title", "type": SHORT, "start": created["metadata_created"][:10],
             "end": "", "language": "eng"},
        ]
        page.goto(f"/raid/edit/{created['name']}")
        while rows.count():
            rows.last.locator("[data-raid-remove]").click()
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        assert not result(admin, "package_show", {"id": created["id"]}).get("raid_titles")
    finally:
        browser.close()


@pytest.mark.parametrize("width", [1200, 390, 320])
def test_browser_edit_contributor_flags(runtime, clients, record, width):
    from playwright.sync_api import expect

    admin, _ = clients
    first = record["raid_contributors"][0]
    second = {
        "id": "https://orcid.org/0000-0002-1694-233X",
        "position": [{"id": COLLABORATOR, "startDate": "2024"}],
    }
    created = result(admin, "package_create", {
        **record, "raid_contributors": [first, second],
    })
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL, viewport={"width": width, "height": 960})
    page.route("**/api/auscope-core/v1/contributors/orcid/lookup?*", lambda route: route.fulfill(
        status=503, json={"error": {}},
    ))
    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        edit_url = f"/raid/edit/{created['name']}"
        page.goto(edit_url)
        group = page.locator(".raid-contributors")
        rows = group.locator("[data-composite-row]")
        toggle = rows.first.locator("[data-composite-toggle]")
        toggle.click()
        flags = rows.first.get_by_role("group", name="Project responsibilities")
        leader = flags.get_by_role("checkbox", name="Project leader")
        contact = flags.get_by_role("checkbox", name="Project contact")
        expect(leader).to_be_checked()
        expect(contact).to_be_checked()
        leader_box = leader.bounding_box()
        contact_box = contact.bounding_box()
        if width >= 390:
            assert contact_box["y"] == leader_box["y"]
            assert contact_box["x"] > leader_box["x"]
        else:
            assert contact_box["y"] >= leader_box["y"]
        assert page.evaluate("document.documentElement.scrollWidth") == width
        expect(toggle).to_contain_text("Leader")
        expect(toggle).to_contain_text("Contact")
        leader.uncheck()
        contact.uncheck()
        expect(toggle).not_to_contain_text("Leader")
        expect(toggle).not_to_contain_text("Contact")
        save = page.get_by_role("button", name="Update Research Activity")
        save.click()
        expect(group.get_by_text("Flag at least one contributor as project leader.", exact=True)).to_be_visible()
        expect(group.get_by_text("Flag at least one contributor as project contact.", exact=True)).to_be_visible()
        expect(leader).to_be_visible()
        expect(leader).not_to_be_checked()
        expect(contact).not_to_be_checked()

        expect(rows.last.locator('[data-contributor-roles] + .select2-container')).to_be_visible()
        for label in ("Project leader", "Project contact"):
            checkbox = rows.last.get_by_role("checkbox", name=label)
            expect(checkbox).not_to_be_checked()
            checkbox.check()
        rows.last.get_by_role("button", name="Move contributor up").click()
        expect(rows.first.locator("[data-contributor-input]")).to_have_value(second["id"])
        expect(leader).to_have_attribute("name", "raid_contributors-1-leader")
        expect(leader).to_be_checked()
        expect(contact).to_be_checked()
        save.click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        shown = result(admin, "package_show", {"id": created["id"]})
        saved = json.loads(shown["raid_contributors"])
        assert [row["id"] for row in saved] == [second["id"], first["id"]]
        assert saved[0]["leader"] == saved[0]["contact"] == "yes"
        assert saved[1]["leader"] == saved[1]["contact"] == ""

        page.goto(edit_url)
        rows.first.locator("[data-composite-toggle]").click()
        rows.last.locator("[data-composite-toggle]").click()
        expect(leader).to_be_checked()
        expect(contact).to_be_checked()
        expect(rows.last.get_by_role("checkbox", name="Project leader")).not_to_be_checked()
        expect(rows.last.get_by_role("checkbox", name="Project contact")).not_to_be_checked()
    finally:
        browser.close()


def test_browser_contributor_picker_and_card_reordering(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    first = {**record["raid_contributors"][0], "imported": {"source": "legacy"}}
    second = {
        "id": "https://orcid.org/0000-0002-1694-233X", "label": "Alex Taylor",
        "description": "Example Research Institute",
    }
    created = result(admin, "package_create", {**record, "raid_contributors": [first]})
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL, viewport={"width": 1220, "height": 1000})
    lookup_errors = []
    page.on("pageerror", lambda error: lookup_errors.append(str(error)))
    endpoint = "**/api/auscope-core/v1/contributors/orcid?*"
    page.route(endpoint, lambda route: route.fulfill(json={"items": [
        {"id": ORCID, "label": "Alex Taylor", "description": "Example University"}, second,
    ]}))
    page.route("**/api/auscope-core/v1/contributors/orcid/lookup?*", lambda route: route.fulfill(
        json={"item": second if "233X" in route.request.url else {"id": ORCID, "label": "Alex Taylor"}},
    ))
    screenshots = os.environ.get("RAID_CONTRIBUTOR_SCREENSHOTS")
    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        page.goto(f"/raid/edit/{created['name']}")
        group = page.locator('.raid-contributors')
        if not group.locator('[data-vocabulary-input]').count():
            pytest.skip("Requires the Core contributor picker development override.")
        rows = group.locator('[data-composite-row]')
        group.get_by_role("button", name="Add Contributor", exact=True).click()
        rows.last.locator(".auscope-core-contributor-picker .select2-selection").click()
        search = page.locator(".select2-container--open .select2-search__field")
        search.fill("Alex Taylor")
        option = page.get_by_role("option", name="Example Research Institute", exact=False)
        expect(option).to_be_visible()
        expect(rows.last.locator("[data-contributor-input]")).to_have_value("")
        if screenshots:
            page.screenshot(path=Path(screenshots) / "contributor-lookup.png")
        search.press("ArrowDown")
        search.press("Enter")
        expect(rows.last.locator("[data-contributor-input]")).to_have_value(second["id"])
        summary = rows.last.locator("[data-contributor-summary]")
        expect(summary).to_be_visible()
        expect(summary.locator("[data-contributor-profile-name]")).to_have_text(second["label"])
        expect(summary.locator("[data-contributor-profile-id]")).to_have_text(second["id"])
        expect(summary.locator("[data-contributor-affiliation]")).to_have_text(second["description"])
        expect(rows.last.locator("[data-contributor-input]")).to_be_hidden()
        rows.last.get_by_role("button", name="Add position", exact=True).press("Enter")
        rows.last.locator('[data-position-field="id"]').select_option(COLLABORATOR)
        rows.last.locator('[data-position-field="startDate"]').fill("2024-02")
        roles = rows.last.locator('[data-contributor-roles] + .select2-container')
        roles.locator(".select2-search__field").fill("Investigation")
        page.get_by_role("option", name="Investigation", exact=True).click()
        roles.locator(".select2-search__field").fill("Supervision")
        page.get_by_role("option", name="Supervision", exact=True).click()
        expect(roles).to_contain_text("Investigation")
        expect(roles).to_contain_text("Supervision")
        rows.last.get_by_role("button", name="Move contributor up").click()
        expect(rows.first.locator("[data-contributor-input]")).to_have_value(second["id"])
        moved_start = rows.first.locator('[data-position-field="startDate"]')
        expect(moved_start).to_have_value("2024-02")
        moved_start.locator("..").locator("[data-partial-date-toggle]").click()
        calendar = page.get_by_role("dialog", name="Calendar for Start date")
        expect(calendar.get_by_role("button", name="Month", exact=True)).to_have_attribute("aria-pressed", "true")
        calendar.locator('[data-calendar-cell="2024-02"]').click()
        expect(moved_start).to_have_value("2024-02")
        if screenshots:
            group.screenshot(path=Path(screenshots) / "contributor-management.png")
            page.set_viewport_size({"width": 380, "height": 880})
            group.screenshot(path=Path(screenshots) / "contributor-management-mobile.png")
            page.set_viewport_size({"width": 1220, "height": 1000})
        page.get_by_role("button", name="Update Research Activity").click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        saved = json.loads(result(admin, "package_show", {"id": created["id"]})["raid_contributors"])
        assert [row["id"] for row in saved] == [second["id"], first["id"]]
        assert saved[0]["roles"] == [ROLE, SECOND_ROLE]
        assert saved[0]["position"][0]["startDate"] == "2024-02"
        assert saved[1]["imported"] == first["imported"]
        assert all("label" not in row for row in saved)
        page.unroute(endpoint)
        page.route(endpoint, lambda route: route.fulfill(status=503, json={"error": {}}))
        page.goto(f"/raid/edit/{created['name']}")
        rows.first.locator("[data-composite-toggle]").click()
        expect(rows.first.locator("[data-contributor-input]")).to_have_value(second["id"])
        rows.first.get_by_role("button", name="Change contributor identifier").click()
        rows.first.locator(".auscope-core-contributor-picker .select2-selection").click()
        search.fill("Unavailable")
        expect(rows.first.locator("[data-vocabulary-status]")).to_contain_text("temporarily unavailable")
        assert not lookup_errors
    finally:
        browser.close()


def test_browser_contributor_details_are_saved_privately(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    person = {
        **record["raid_contributors"][0], "contributor_honoury_title": "Dr",
        "contributor_name": "Original name", "contributor_email": "old-address@example.test",
        "imported": {"source": "example"},
    }
    created = result(admin, "package_create", {**record, "raid_contributors": [person]})
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL, viewport={"width": 1240, "height": 1000})
    pid = "https://orcid.org/0000-0002-1694-233X"
    researcher = {"id": pid, "label": "Alex Taylor", "description": "Example Research Institute"}
    page.route("**/api/auscope-core/v1/contributors/orcid?*", lambda route: route.fulfill(
        json={"items": [researcher]},
    ))
    page.route("**/api/auscope-core/v1/contributors/orcid/lookup?*", lambda route: route.fulfill(
        status=503, json={"error": {}},
    ))
    page.route("**/raid/contributors/orcid-email?*", lambda route: route.fulfill(
        json={"email": "alex.taylor@example.test"},
    ))
    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        edit_url = f"/raid/edit/{created['name']}"
        page.goto(edit_url)
        card = page.locator('.raid-contributors [data-composite-row]').first
        if not card.locator("[data-vocabulary-input]").count():
            pytest.skip("Requires local Core contributor picker.")
        scoped_lookup = page.request.get(
            f"/raid/contributors/orcid-email?package_id={created['id']}&id=invalid",
        )
        assert scoped_lookup.status in (400, 503)
        cache = scoped_lookup.headers["cache-control"]
        assert "no-store" in cache and "private" in cache and "public" not in cache
        card.locator("[data-composite-toggle]").click()
        expect(card.get_by_label("Contributor email")).to_have_value(person["contributor_email"])
        expect(card.get_by_label("Contributor name", exact=True)).to_have_value(person["contributor_name"])
        name_help = card.get_by_label("About the contributor name", exact=True)
        name_help.press("Enter")
        expect(card.get_by_text("You can correct the displayed name without changing the identifier.")).to_be_visible()
        name_help.press("Enter")
        card.get_by_role("button", name="Change contributor identifier").click()
        card.get_by_role("button", name="Enter identifier").click()
        identifier = card.locator("[data-contributor-input]")
        expect(identifier).to_be_focused()
        expect(identifier).to_have_value(ORCID)
        identifier.fill("https://isni.org/isni/0000000121359341")
        page.once("dialog", lambda dialog: dialog.dismiss())
        identifier.evaluate("(el) => el.form.requestSubmit()")
        expect(page).to_have_url(URL + edit_url)
        expect(identifier).to_have_value(ORCID)
        card.get_by_role("button", name="Search ORCID").click()
        expect(identifier).to_be_hidden()
        expect(card.get_by_label("Contributor name", exact=True)).to_have_value(person["contributor_name"])
        expect(card.get_by_label("Contributor email")).to_have_value(person["contributor_email"])
        expect(card.get_by_label("Honorific title")).to_have_value("Dr")
        card.locator(".auscope-core-contributor-picker .select2-selection").click()
        search = page.locator(".select2-container--open .select2-search__field")
        search.fill("Taylor")
        page.once("dialog", lambda dialog: dialog.accept())
        page.get_by_role("option", name="Alex Taylor", exact=False).click()
        expect(card.get_by_label("Contributor name", exact=True)).to_have_value("Alex Taylor")
        expect(card.get_by_label("Honorific title")).to_have_value("")
        expect(card.get_by_label("Contributor email")).to_have_value("")
        expect(card.get_by_text("From ORCID.")).to_be_visible()
        card.get_by_label("Honorific title").fill("Prof")
        card.get_by_role("button", name="Use public ORCID email").click()
        expect(card.get_by_label("Contributor email")).to_have_value("alex.taylor@example.test")
        screenshots = os.environ.get("RAID_CONTRIBUTOR_DETAILS_SCREENSHOTS")
        if screenshots:
            card.screenshot(path=Path(screenshots) / "contributor-details.png")
            page.set_viewport_size({"width": 390, "height": 900})
            card.screenshot(path=Path(screenshots) / "contributor-details-mobile.png")
            page.set_viewport_size({"width": 1240, "height": 1000})
        save = page.get_by_role("button", name="Update Research Activity")
        save.click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        expect(page.get_by_text("Alex Taylor", exact=True)).to_be_visible()
        assert "alex.taylor@example.test" not in page.content()
        page.goto(edit_url)
        card.locator("[data-composite-toggle]").click()
        expect(card.get_by_label("Contributor name", exact=True)).to_have_value("Alex Taylor")
        expect(card.get_by_label("Contributor email")).to_have_value("alex.taylor@example.test")
        card.get_by_label("Contributor name", exact=True).fill("Alexandra Taylor")
        expect(card.get_by_text("Entered manually.")).to_be_visible()
        card.get_by_label("Contributor email").fill("contact@example.test")
        save.click()
        expect(page.get_by_text("Alexandra Taylor", exact=True)).to_be_visible()
        saved = json.loads(result(admin, "package_show", {"id": created["id"]})["raid_contributors"])[0]
        assert saved["id"] == pid
        assert saved["contributor_honoury_title"] == "Prof"
        assert saved["contributor_email"] == "contact@example.test"
        assert saved["contributor_name_source"] == "manual"
        assert saved["imported"] == person["imported"]
        assert saved["roles"] == person["roles"]
        assert saved["position"][0]["id"] == person["position"]

        page.goto(edit_url)
        card.locator("[data-composite-toggle]").click()
        card.get_by_role("button", name="Change contributor identifier").click()
        card.get_by_role("button", name="Enter identifier").click()
        identifier.fill("https://isni.org/0000000121032683")
        page.once("dialog", lambda dialog: dialog.accept())
        identifier.press("Tab")
        expect(card.get_by_role("button", name="Use public ORCID email")).to_be_hidden()
        card.get_by_label("Contributor name", exact=True).fill("ISNI contributor")
        save.click()
        expect(page).to_have_url(f"{URL}/raid/{created['name']}")
        saved = json.loads(result(admin, "package_show", {"id": created["id"]})["raid_contributors"])[0]
        assert saved["id"] == "https://isni.org/isni/0000000121032683"
        assert saved["contributor_name"] == "ISNI contributor"
        assert saved["roles"] == person["roles"]
        assert saved["leader"] == saved["contact"] == "yes"
    finally:
        browser.close()


def test_browser_organisation_picker_reindexes_and_survives_outage(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    result(admin, "package_create", record)
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    page = browser.new_page(base_url=URL)
    endpoint = "**/api/auscope-core/v1/vocabularies/ror?*"
    choices = [
        {"id": SECOND_ROR, "label": "Partner Institute", "description": "Australia"},
        {"id": ROR, "label": "Lead University", "description": "Australia"},
    ]
    page.route(endpoint, lambda route: route.fulfill(json={
        "items": [item for item in choices if item["label"].split()[0] in route.request.url],
    }))
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        page.goto("/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        expect(page.locator(".account.authed")).to_be_visible()
        edit_url = f'/raid/edit/{record["name"]}'
        page.goto(edit_url)
        section_summary = page.locator("#raid-form-organisations summary")
        section_summary.press("Enter")
        group = page.locator('[data-module-field-name="raid_organisations"]')
        rows = group.locator("[data-composite-row]")
        save = page.locator('.form-actions button[name="save"]').last
        for index, (item, role) in enumerate(zip(choices, (PARTNER, LEAD))):
            group.get_by_role("button", name="Add organisation role").press("Enter")
            row = rows.nth(index)
            row.locator(".select2-selection").click()
            search = page.locator(".select2-container--open .select2-search__field")
            search.fill(item["label"].split()[0])
            expect(page.locator(".select2-results__option").first).to_contain_text(item["label"])
            if page.locator(".auscope-core-form-compact").count():
                expect(page.locator(".select2-results__option--highlighted")).to_have_css(
                    "background-color", "rgb(40, 37, 114)",
                )
            search.press("Enter")
            expect(row.locator("[data-vocabulary-input]")).to_have_value(item["id"])
            expect(row.locator("[data-composite-row-title]")).to_have_text(item["label"])
            row.locator('[name$="-role"]').select_option(role)
            row.locator('[name$="-role_start"]').fill("2024-01")

        rows.first.locator("[data-composite-remove]").click()
        lead_input = page.locator('[name="raid_organisations-1-id"]')
        expect(lead_input).to_have_value(ROR)
        expect(rows.first.locator("[data-composite-row-title]")).to_have_text("Lead University")
        expect(rows.first.locator(".select2-selection")).to_have_attribute(
            "aria-describedby", "field-raid_organisations-1-id-status",
        )
        save.click()
        expect(page.get_by_role("link", name="Lead University")).to_be_visible()

        page.unroute(endpoint)
        page.route(endpoint, lambda route: route.fulfill(status=503, json={"error": {}}))
        page.goto(edit_url)
        section_summary.click()
        picker = rows.first.locator(".select2-selection")
        expect(picker).to_contain_text("Lead University")
        picker.click()
        page.locator(".select2-container--open .select2-search__field").fill("Offline")
        expect(rows.first.locator("[data-vocabulary-status]")).to_contain_text(
            "temporarily unavailable"
        )
        expect(lead_input).to_have_value(ROR)
        page.keyboard.press("Escape")
        save.click()
        expect(page.get_by_role("link", name="Lead University")).to_be_visible()
        shown = result(admin, "package_show", {"id": record["name"]})
        assert json.loads(shown["raid_organisations"])[0]["name"] == "Lead University"

        page.goto(edit_url)
        section_summary.click()
        rows.first.locator(".select2-selection__clear").click()
        expect(lead_input).to_have_value("")
        expect(page.locator('[name="raid_organisations-1-name"]')).to_have_value("")
        page.keyboard.press("Escape")
        rows.first.locator("[data-composite-remove]").click()
        expect(rows).to_have_count(0)
        save.click()
        expect(page.get_by_role("link", name="Lead University")).to_have_count(0)
        shown = result(admin, "package_show", {"id": record["name"]})
        assert not shown.get("raid_organisations")
        assert not page_errors
    finally:
        browser.close()


def test_relationships_action_round_trip_and_search_permissions(clients, record):
    admin, anonymous = clients
    handle = "10.99999/" + uuid4().hex[:8]
    related = "https://raid.org/" + handle
    relation = "https://vocabulary.raid.org/relatedRaid.type.schema/"
    alternate = [{"id": "1", "type": "Internal project ID"},
                 {"id": "ANSIR-2025-001", "type": "ANSIR project code"}]
    group = {
        RELATED_OBJECTS: [{"id": "10.7914/0zmj-7e94", "type": DATASET, "categories": [INPUT, OUTPUT]}],
        "raid_alternate_identifiers": alternate,
        "raid_alternate_urls": [{"url": "https://example.org/samwise"}, {"url": "http://example.net/"}],
        "raid_related_raids": [{"id": handle, "type": relation + "204"},
                              {"id": related, "type": relation + "202"}],
    }
    created = result(admin, "package_create", {**record, **group, "raid_id": "10.99999/abcdef13"})
    key = {"id": created["id"]}
    shown = result(admin, "package_show", key)
    assert shown["raid_id"] == "https://raid.org/10.99999/abcdef13"
    assert json.loads(shown[RELATED_OBJECTS])[0]["id"] == DOI + "10.7914/0zmj-7e94"
    assert json.loads(shown[RELATED_OBJECTS])[0]["scheme"] == DOI
    assert json.loads(shown["raid_alternate_identifiers"]) == alternate
    assert json.loads(shown["raid_related_raids"])[0]["id"] == related
    assert not result(admin, "package_patch", {**key, "raid_alternate_urls": []}).get("raid_alternate_urls")
    assert "already listed" in str(errors(admin, "package_patch", {**key, "raid_alternate_urls": [
        {"url": "https://EXAMPLE.org:443"}, {"url": "https://example.org/"},
    ]})).lower()
    assert "already listed" in str(errors(admin, "package_patch", {**key,
        "raid_related_raids": [group["raid_related_raids"][0]] * 2,
    })).lower()
    assert "cannot relate to itself" in str(errors(admin, "package_patch", {**key,
        "raid_related_raids": [{"id": "https://doi.org/10.99999/ABCDEF13", "type": relation + "202"}],
    }))
    assert "Identifier type: Required" in str(errors(admin, "package_patch", {**key,
        "raid_alternate_identifiers": [{"id": "ANSIR-2025-001"}],
    }))
    assert "required fields" in str(errors(admin, "package_patch", {**key,
        "raid_alternate_identifiers": [{"external_key": "preserve me when attached to a valid row"}],
    }))
    assert "valid HTTP or HTTPS" in str(errors(admin, "package_patch", {**key,
        "raid_alternate_urls": [{"url": "javascript:alert(1)"}],
    }))

    acronym = "SAM" + uuid4().hex[:8]
    private = result(admin, "package_create", {
        **record, "name": record["name"] + "-private", "title": "Private companion " + uuid4().hex[:8],
        "private": True, "raid_id": related,
        "raid_titles": [{"text": acronym, "type": ACRONYM}],
    })
    route = "/raid/relationships/activities"
    for query in (private["title"].upper(), acronym[1:-1].lower(), related, handle, handle[5:-1].upper()):
        assert anonymous.get(route, params={"q": query}).json() == {"results": []}
        assert admin.get(route, params={"q": query}).json() == {
            "results": [{"title": private["title"], "id": related, "registration_status": "registered"}],
        }, query
    assert admin.get(route, params={"q": related, "package_id": private["id"]}).json() == {"results": []}
    assert anonymous.get("/raid/relationships/doi", params={"id": "10.7914/0zmj-7e94"}).status == 403
    anonymous_search = anonymous.get(route, params={"q": created["title"]})
    assert {"id": shown["raid_id"], "title": created["title"],
            "registration_status": "registered"} in anonymous_search.json()["results"]
    assert "no-store" in anonymous_search.headers["cache-control"]
    local = result(admin, "package_create", {
        **record, "name": record["name"] + "-local", "title": "Project1 " + uuid4().hex[:8],
    })
    assert anonymous.get(route, params={"q": local["title"][3:].upper()}).json() == {
        "results": [{"id": None, "title": local["title"], "registration_status": "unregistered"}],
    }


def test_relationship_forms_browser(runtime, clients, record):
    from playwright.sync_api import expect

    admin, _ = clients
    suffix = uuid4().hex[:8]
    target = "https://raid.org/10.99999/" + suffix
    acronym = "SAFC" + suffix[:4]
    samwise_title = "Southern Alps Monitoring of Weather-Influenced Seismicity and Erosion"
    project = result(admin, "package_create", {
        **record, "name": record["name"] + "-target", "title": "Seismic Array Field Campaign",
        "raid_id": target, "raid_titles": [{"text": acronym, "type": ACRONYM}],
    })
    draft = result(admin, "package_create", {
        **record, "name": record["name"] + "-draft", "title": "Project1 " + suffix,
        "state": "draft", "private": True,
    })
    current = result(admin, "package_create", {
        **record, "title": "SAMWISE research activity", "raid_id": "10.99999/6543abcd",
    })
    browser = runtime.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH"))
    try:
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.set_default_timeout(8000)
        page.goto(URL + "/user/login")
        page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
        page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
        page.get_by_role("button", name="Login", exact=True).click()
        edit = f'{URL}/raid/edit/{current["name"]}'
        page.goto(edit)
        objects = page.locator("#raid-form-related-objects")
        alternates = page.locator("#raid-form-alternate-identifiers")
        websites = page.locator("#raid-form-project-websites")
        activities = page.locator("#raid-form-related-raids")
        for group in (objects, alternates, websites, activities):
            group.locator("summary").click()
            expect(group.locator("[data-composite-row]")).to_have_count(0)
        page.route("**/raid/relationships/doi?*", lambda route: route.fulfill(json={
            "suggestion": {"title": samwise_title, "type": DATASET, "provider": "DataCite"},
        }))
        objects.get_by_role("button", name="Add related object").click()
        objects.get_by_label("Persistent identifier URL").fill("10.7914/0zmj-7e94")
        expect(objects.get_by_text("Detected scheme: DOI")).to_be_visible()
        expect(objects.get_by_label("Identifier scheme")).to_be_hidden()
        expect(objects.get_by_label("Identifier scheme")).to_have_value(DOI)
        objects.get_by_role("button", name="Change scheme").click()
        expect(objects.get_by_label("Identifier scheme")).to_be_focused()
        objects.get_by_role("button", name="Hide scheme").click()
        objects.get_by_role("button", name="Look up DOI").click()
        panel = objects.locator("[data-pid-doi-result]")
        expect(panel.get_by_text("DataCite", exact=True)).to_be_visible()
        expect(panel.get_by_text(samwise_title, exact=True)).to_be_visible()
        expect(panel.get_by_text("Dataset", exact=True)).to_be_visible()
        expect(objects.get_by_label("Resource title")).to_have_value("")
        expect(objects.get_by_label("Resource type")).to_have_value("")
        objects.get_by_role("button", name="Dismiss", exact=True).click()
        expect(panel).to_be_hidden()
        expect(objects.get_by_label("Resource title")).to_have_value("")
        expect(objects.get_by_label("Resource type")).to_have_value("")
        expect(objects.get_by_role("button", name="Look up DOI")).to_be_focused()
        objects.get_by_role("button", name="Look up DOI").click()
        objects.get_by_role("button", name="Apply suggestions").click()
        expect(panel).to_be_hidden()
        expect(objects.get_by_text("Suggestions applied.")).to_be_visible()
        expect(objects.get_by_label("Resource title")).to_have_value(samwise_title)
        expect(objects.get_by_label("Resource type")).to_have_value(DATASET)
        assert objects.get_by_role("checkbox", name="Input", exact=True).count() == 1, objects.aria_snapshot()
        objects.get_by_role("checkbox", name="Input", exact=True).check()
        objects.get_by_role("checkbox", name="Output", exact=True).check()
        expect(objects.get_by_role("link", name="Open link")).to_have_attribute("rel", "noopener noreferrer")
        objects.get_by_role("button", name="Add related object").click()
        duplicate = objects.locator("[data-composite-row]").last
        duplicate.get_by_label("Persistent identifier URL").fill("unknown identifier")
        expect(duplicate.get_by_label("Identifier scheme")).to_be_visible()
        duplicate.get_by_label("Identifier scheme").select_option(HANDLE)
        duplicate.get_by_label("Persistent identifier URL").fill("10794/browser")
        expect(duplicate.get_by_text("Selected scheme: Handle")).to_be_visible()
        expect(duplicate.get_by_role("button", name="Look up DOI")).to_be_hidden()
        duplicate.get_by_label("Identifier scheme").select_option("")
        duplicate.get_by_label("Persistent identifier URL").fill("http://dx.doi.org/10.7914/0ZMJ-7E94")
        expect(duplicate.get_by_text("Already listed in entry 1.")).to_be_visible()
        duplicate.get_by_role("button", name="Remove related object").click()

        for identifier, kind in [("1", "Internal project ID"), ("ANSIR-2025-001", "ANSIR project code")]:
            alternates.get_by_role("button", name="Add alternate identifier").click()
            row = alternates.locator("[data-composite-row]").last
            row.get_by_role("textbox", name="Identifier", exact=True).fill(identifier)
            row.get_by_label("Identifier type").fill(kind)
        websites.get_by_role("button", name="Add website").click()
        websites.get_by_label("Website URL").fill("https://example.org/samwise")
        activities.get_by_role("button", name="Add related activity").click()
        field = activities.get_by_label("Search the registry")
        field.fill(draft["title"][3:].upper())
        draft_result = activities.get_by_role("button", name=draft["title"], exact=False)
        expect(draft_result).to_be_disabled()
        expect(draft_result).to_contain_text("Unregistered")
        expect(activities.get_by_label("RAiD identifier")).to_have_value("")
        field.fill(acronym[1:].lower())
        registered = activities.get_by_role("button", name=project["title"], exact=False)
        expect(registered).to_contain_text("Registered")
        field.press("ArrowDown")
        expect(registered).to_be_focused()
        registered.press("Enter")
        expect(activities.locator("[data-raid-selected]")).to_contain_text(project["title"])
        expect(activities.get_by_label("RAiD identifier")).to_have_value(target)
        relationship = activities.get_by_label("Relationship", exact=False)
        assert relationship.locator("option[value]:not([value=''])").count() == 8
        relationship.select_option(label="Is part of")
        expect(activities.get_by_text("This activity is part of the selected activity.")).to_be_visible()
        page.locator('.form-actions button[name="save"]').last.click()
        expect(page.get_by_text("ANSIR-2025-001", exact=True)).to_be_visible()
        shown = result(admin, "package_show", {"id": current["id"]})
        assert json.loads(shown[RELATED_OBJECTS])[0]["categories"] == [INPUT, OUTPUT]
        assert json.loads(shown["raid_related_raids"]) == [{
            "id": target, "type": "https://vocabulary.raid.org/relatedRaid.type.schema/202",
        }]

        page.goto(edit)
        for group in (objects, alternates, websites, activities):
            group.locator("summary").click()
        for group in (objects, activities):
            toggle = group.locator("[data-composite-toggle]")
            expect(toggle).to_have_attribute("aria-expanded", "false")
            toggle.click()
        expect(activities.locator("[data-raid-selected]")).to_contain_text(project["title"])
        expect(objects.get_by_label("Resource title")).to_have_value(samwise_title)
        screenshots = os.environ.get("RAID_TEST_SCREENSHOTS")
        if screenshots:
            directory = Path(screenshots)
            directory.mkdir(parents=True, exist_ok=True)
            for name, width in [("desktop", 1440), ("mobile", 390)]:
                page.set_viewport_size({"width": width, "height": 1000})
                page.evaluate("document.fonts.ready")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                # Capture just the four consecutive sections, including the gaps between them.
                objects.scroll_into_view_if_needed()
                first = objects.bounding_box()
                last = activities.bounding_box()
                page.screenshot(path=directory / f"raid-s08-s11-{name}.png", full_page=True, clip={
                    "x": first["x"], "y": first["y"] + page.evaluate("scrollY"),
                    "width": first["width"], "height": last["y"] + last["height"] - first["y"],
                })

        page.unroute("**/raid/relationships/doi?*")
        page.route("**/raid/relationships/doi?*", lambda route: route.fulfill(json={"suggestion": None}))
        objects.get_by_role("button", name="Look up DOI").click()
        expect(objects.get_by_text("No DOI metadata found.")).to_be_visible()
        expect(panel).to_be_hidden()
        page.unroute("**/raid/relationships/doi?*")
        held_lookups = []
        page.route("**/raid/relationships/doi?*", lambda route: held_lookups.append(route))
        with page.expect_request("**/raid/relationships/doi?*"):
            objects.get_by_role("button", name="Look up DOI").click()
        expect(objects.get_by_text("Looking up…", exact=True)).to_be_visible()
        held_lookups[0].fulfill(status=503, json={})
        expect(objects.get_by_text("DOI lookup is unavailable.")).to_be_visible()
        expect(objects.get_by_label("Resource title")).to_have_value(samwise_title)
        activities.get_by_role("button", name="Add related activity").click()
        manual = activities.locator("[data-composite-row]").last
        manual.get_by_label("RAiD identifier").fill(current["raid_id"])
        expect(manual.get_by_text("A research activity cannot relate to itself.")).to_be_visible()
        manual.get_by_label("RAiD identifier").fill("10.99999/b76543ef")
        manual.get_by_label("Relationship").select_option(label="Continues")
        expect(manual.get_by_role("link", name="Open link")).to_have_attribute(
            "href", "https://raid.org/10.99999/b76543ef",
        )
        websites.get_by_label("Website URL").fill("javascript:alert(1)")
        expect(websites.get_by_text("Enter a valid HTTP or HTTPS website URL.")).to_be_visible()
    finally:
        browser.close()
