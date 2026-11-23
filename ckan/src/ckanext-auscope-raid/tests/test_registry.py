"""API and browser checks against a disposable RAiD Compose project."""

import json
import os
from uuid import uuid4

import pytest

URL = os.environ.get("RAID_TEST_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set RAID_TEST_URL for registry tests.")

OPEN = "https://vocabularies.coar-repositories.org/access_rights/c_abf2/"
EMBARGOED = "https://vocabularies.coar-repositories.org/access_rights/c_f1cf/"
POSITION = "https://vocabulary.raid.org/contributor.position.schema/307"
SHORT = "https://vocabulary.raid.org/title.type.schema/157"
METHODS = "https://vocabulary.raid.org/description.type.schema/8"
ROLE = "https://credit.niso.org/contributor-roles/investigation/"
SECOND_ROLE = "https://credit.niso.org/contributor-roles/supervision/"
ORCID = "https://orcid.org/0000-0002-1825-0097"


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
    assert json.loads(shown["raid_contributors"])[0]["roles"] == [ROLE, SECOND_ROLE]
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
    created = result(admin, "package_create", {
        **embargoed, "private": True, "raid_embargo_expiry": "2027-02-28",
        "raid_access_statement": "Release after review",
    })
    record_id = created["id"]
    assert created["raid_access_type"] == EMBARGOED
    assert created["raid_access_statement"] == "Release after review"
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
        created = result(admin, "package_create", {**record, "private": True})
        record_id = {"id": created["id"]}
        assert action(editor, "package_show", record_id).status in {403, 404}
        assert action(editor, "package_patch", {**record_id, "notes": "Denied"}).status in {403, 404}
        result(admin, "organization_member_create", {
            "id": organization["id"], "username": username, "role": "editor",
        })
        assert result(editor, "package_show", record_id)["private"]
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
        page.goto("/raid/new")
        page.locator("#field-title").fill(record["name"])
        page.locator("#field-organizations").select_option(organization["id"])
        access = page.locator("#field-raid_access_type")
        expiry = page.locator("#field-raid_embargo_expiry")
        page.get_by_role("button", name="Create research activity").click()
        expect(page.get_by_text("Enter the research activity start date.").first).to_be_visible()
        missing = action(clients[0], "package_show", {"id": record["name"]})
        assert missing.status == 404

        page.locator("#field-raid_start_date").fill("2024-02")
        page.get_by_role("button", name="Add Contributor", exact=True).click()
        page.locator('[name="raid_contributors-1-id"]').fill(ORCID)
        page.locator('[name="raid_contributors-1-position"]').select_option(POSITION)
        page.locator('[name="raid_contributors-1-leader"]').select_option("yes")
        page.locator('[name="raid_contributors-1-contact"]').select_option("yes")
        page.locator(f'[name="raid_contributors-1-roles"][value="{ROLE}"]').check()

        titles = page.locator('[data-module-field-name="raid_titles"]')
        for index, label in enumerate(("Browser first title", "Browser second title"), 1):
            titles.get_by_role("button", name="Add Title", exact=True).press("Enter")
            text = page.locator(f'[name="raid_titles-{index}-text"]')
            expect(text).to_be_focused()
            text.fill(label)
            page.locator(f'[name="raid_titles-{index}-type"]').select_option(SHORT)

        expect(expiry).to_be_hidden()
        access.select_option(EMBARGOED)
        expect(expiry).to_be_visible()
        expiry.fill("2027-08-28")
        page.locator("#field-raid_access_statement").fill("Hidden draft text")
        access.select_option(OPEN)
        expect(expiry).to_be_disabled()
        page.locator("#field-private").select_option("False")
        page.get_by_role("button", name="Create research activity").click()
        expect(page.get_by_text("Browser second title", exact=True)).to_be_visible()
        expect(page.get_by_role("link", name=ORCID)).to_be_visible()

        page.goto(f'/raid/edit/{record["name"]}')
        titles.locator("[data-composite-remove]").first.click()
        expect(page.locator('[name="raid_titles-1-text"]')).to_have_value("Browser second title")
        page.locator('.form-actions button[name="save"]').last.click()
        expect(page.get_by_text("Browser second title", exact=True)).to_be_visible()
        shown = result(clients[0], "package_show", {"id": record["name"]})
        assert [row["text"] for row in json.loads(shown["raid_titles"])] == ["Browser second title"]
        assert not shown.get("raid_access_statement") and shown["resources"] == []
        assert page_errors == []
    finally:
        browser.close()
