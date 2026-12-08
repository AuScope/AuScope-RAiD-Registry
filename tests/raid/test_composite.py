"""Smoke tests for the opt-in, disposable RAiD Composite stack."""

import json
import os
from uuid import uuid4

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.fixture(scope="module")
def playwright():
    with sync_playwright() as runtime:
        yield runtime


@pytest.fixture(scope="module")
def api(playwright):
    base_url = os.environ["RAID_TEST_URL"]
    admin = playwright.request.new_context(
        base_url=base_url,
        extra_http_headers={"Authorization": os.environ["RAID_TEST_TOKEN"]},
    )
    anonymous = playwright.request.new_context(base_url=base_url)
    schemas = action(admin, "scheming_dataset_schema_list")
    assert "raid-composite-test" in schemas
    yield admin, anonymous
    admin.dispose()
    anonymous.dispose()


@pytest.fixture
def browser(playwright):
    chromium = playwright.chromium.launch(
        executable_path=os.environ.get("PLAYWRIGHT_BROWSER_PATH")
    )
    yield chromium
    chromium.close()


def action(client, name, data=None):
    url = f"/api/3/action/{name}"
    response = client.get(url) if data is None else client.post(url, data=data)
    payload = response.json()
    assert response.ok and payload["success"], payload
    return payload["result"]


@pytest.fixture(scope="module")
def organization(api):
    suffix = uuid4().hex[:12]
    return action(api[0], "organization_create", {"name": f"composite-{suffix}"})


@pytest.fixture
def dataset_payload(organization):
    return {
        "name": f"composite-test-{uuid4().hex[:12]}",
        "title": "Composite integration fixture",
        "type": "raid-composite-test",
        "owner_org": organization["id"],
        "notes": "Retain this description through edits.",
        "private": False,
        "test_labels": [{"text": "  First  "}, {}, {"text": "Second"}],
        "test_links": [{"label": "Original link", "kind": "local"}],
    }


def test_startup_plugins_and_branding(api):
    _, anonymous = api
    status = action(anonymous, "status_show")
    assert status["ckan_version"] == "2.12.1"
    assert status["site_title"] == "AuScope RAiD Registry"
    assert {"auscope_core", "auscope_composite", "scheming_datasets"} <= set(
        status["extensions"]
    )
    assert anonymous.get("/auscope_core/images/auscope-logo-icon.png").ok


def test_action_api_round_trip_and_edits(api, dataset_payload):
    admin, anonymous = api
    created = action(admin, "package_create", dataset_payload)
    record_id = created["id"]
    shown = action(anonymous, "package_show", {"id": record_id})
    assert json.loads(shown["test_labels"]) == [{"text": "First"}, {"text": "Second"}]
    assert json.loads(shown["test_links"])[0]["label"] == "Original link"

    updated = action(
        admin,
        "package_update",
        {
            **dataset_payload,
            "id": record_id,
            "test_labels": json.dumps([{"text": "Second edited"}, {"text": "Third"}]),
            "test_links": [{"label": "Retained link", "kind": "local"}],
        },
    )
    assert json.loads(updated["test_labels"]) == [
        {"text": "Second edited"},
        {"text": "Third"},
    ]
    patched = action(admin, "package_patch", {"id": record_id, "test_links": []})
    assert patched["test_links"] == ""
    assert patched["test_labels"] == updated["test_labels"]
    assert patched["notes"] == dataset_payload["notes"]


def test_nested_validation_and_conflicting_inputs(api, dataset_payload):
    admin, _ = api
    response = admin.post(
        "/api/3/action/package_create",
        data={
            **dataset_payload,
            "test_labels": [{"text": ""}],
            "test_links": [
                {"kind": "external"},
                {"label": "Broken link", "kind": "external", "address": "not a URL"},
            ],
        },
    )
    assert response.status == 409
    errors = response.json()["error"]
    assert errors["test_labels"]
    assert "Link label 1: Required" in errors["test_links"]
    assert "Reference URL 1: Required" in errors["test_links"]
    assert any(error.startswith("Reference URL 2: ") for error in errors["test_links"])
    created = action(
        admin,
        "package_create",
        {
            **dataset_payload,
            "test_labels-2-text": "Flattened second",
            "test_labels-1-text": "Flattened first",
        },
    )
    assert json.loads(created["test_labels"]) == [
        {"text": "Flattened first"},
        {"text": "Flattened second"},
    ]


def test_private_visibility_and_anonymous_write_denied(api, dataset_payload):
    admin, anonymous = api
    created = action(admin, "package_create", {**dataset_payload, "private": True})
    record_id = created["id"]
    assert action(admin, "package_show", {"id": record_id})["private"]
    denied = anonymous.post("/api/3/action/package_show", data={"id": record_id})
    assert denied.status in {403, 404}
    denied = anonymous.post(
        "/api/3/action/package_patch",
        data={"id": record_id, "test_labels": [{"text": "Unauthorized change"}]},
    )
    assert denied.status in {403, 404}
    shown = action(admin, "package_show", {"id": record_id})
    assert json.loads(shown["test_labels"])[0] == {"text": "First"}


def test_browser_create_edit_and_remove(api, browser, dataset_payload, organization):
    admin, _ = api
    name = dataset_payload["name"]
    page_errors = []
    asset_errors = []
    page = browser.new_page(base_url=os.environ["RAID_TEST_URL"])
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    def report_asset_error(response):
        if "auscope-composite." in response.url and response.status >= 400:
            asset_errors.append(response.url)

    page.on("response", report_asset_error)
    page.goto("/user/login")
    page.locator("#field-login").fill(os.environ["RAID_TEST_ADMIN_NAME"])
    page.locator("#field-password").fill(os.environ["RAID_TEST_ADMIN_PASSWORD"])
    page.get_by_role("button", name="Login", exact=True).click()
    expect(page.locator(".account.authed")).to_be_visible()
    page.goto("/raid-composite-test/new")
    expect(page.locator(".auscope-core-form-groups")).to_have_count(0)
    expect(page.locator(".auscope-core-form-page, .auscope-core-form-stages")).to_have_count(0)
    expect(page.locator(".auscope-core-form-compact")).to_have_count(0)
    expect(page.locator("ol.stages")).to_be_visible()
    expect(page.locator('[href*="auscope-core-form-page"]')).to_have_count(0)
    expect(page.locator('[href*="auscope-core-form-controls"]')).to_have_count(0)
    expect(page.locator('[src*="auscope-core-form-groups"]')).to_have_count(0)
    expect(page.locator('[data-auscope-partial-date], [href*="auscope-core-partial-date"], '
                        '[src*="auscope-core-partial-date"]')).to_have_count(0)
    page.locator("#field-title").fill(name)
    page.locator("#field-organizations").select_option(organization["id"])
    labels = page.locator('[data-module-field-name="test_labels"]')
    links = page.locator('[data-module-field-name="test_links"]')
    page.locator('[name="test_labels-1-text"]').fill("Browser first")
    labels.get_by_role("button", name="Add Label", exact=True).press("Enter")
    second = page.locator('[name="test_labels-2-text"]')
    expect(second).to_be_focused()
    expect(second).to_have_attribute("aria-required", "true")
    second.fill("Browser second")
    links.get_by_role("button", name="Add Reference link", exact=True).click()
    kind = page.locator('[name="test_links-1-kind"]')
    address = page.locator("#field-test_links-1-address")
    expect(address).to_be_hidden()
    kind.select_option("external")
    expect(address).to_be_visible()
    page.locator('[name="test_links-1-label"]').fill("Browser reference")
    page.locator('.form-actions button[name="save"]').click()
    expect(links.get_by_role("alert")).to_contain_text("Reference URL")
    address.fill("https://example.test/reference")
    page.locator('.form-actions button[name="save"]').click()
    expect(page).to_have_url(f"{os.environ['RAID_TEST_URL']}/raid-composite-test/{name}/resource/new")
    page.get_by_role("button", name="Link to a URL").click()
    page.locator("#field-resource-url").fill("https://example.test/resource")
    page.get_by_role("button", name="Publish", exact=True).click()

    page.goto(f"/raid-composite-test/{name}")
    expect(page.get_by_text("Browser second", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="https://example.test/reference")).to_be_visible()

    page.goto(f"/raid-composite-test/edit/{name}")
    expect(page.locator(".auscope-core-form-groups")).to_have_count(0)
    expect(page.locator(".form-actions.auscope-core-form-actions")).to_have_count(0)
    first = labels.locator("[data-composite-row]").first
    first.locator("[data-composite-remove]").click()
    expect(page.locator('[name="test_labels-1-text"]')).to_have_value("Browser second")
    links.locator("[data-composite-remove]").click()
    page.get_by_role("button", name="Update Raid-composite-test", exact=True).click()
    expect(page.get_by_text("Browser second", exact=True)).to_be_visible()
    shown = action(admin, "package_show", {"id": name})
    assert json.loads(shown["test_labels"]) == [{"text": "Browser second"}]
    assert shown["test_links"] == ""
    assert shown["state"] == "active"
    assert page_errors == []
    assert asset_errors == []
