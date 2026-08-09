import frontend
from frontend import create_frontend_app


def test_frontend_serves_the_provenance_search_experience():
    client = create_frontend_app().test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b'<strong>AI Provenance Assistant</strong>' in response.data
    assert response.data.index(b"AI Provenance Assistant") < response.data.index(b"<main>")
    assert b"Trace the story behind every record." in response.data
    assert b'class="brand-copy"' in response.data
    assert b'class="hero"' not in response.data
    assert b"Research workspace" not in response.data
    assert b"Provenance Explorer" not in response.data
    guide_title = response.data.index(b"Start with a focused question")
    focused_copy = response.data.index(
        b"Ask focused questions about artists, collections, restitution, transfer history,"
    )
    assert focused_copy > guide_title
    assert b'class="hero-copy"' not in response.data
    assert b"Provenance Assistant" in response.data
    assert b"Investigate the records" in response.data
    assert b"Specific artists, places, dates, and collections" not in response.data
    assert b"Results are paginated for reliability" not in response.data
    assert b'class="eyebrow"' not in response.data
    assert b'class="provenance-logo"' in response.data
    assert b'/static/images/ai-provenance-logo.png' in response.data
    assert b'class="provenance-path"' not in response.data
    assert b'class="collection-seal"' not in response.data
    assert b">AP<" not in response.data
    assert b"AI generated SQL is displayed" not in response.data
    assert b'placeholder="Ask a question about provenance art data"' in response.data
    assert b'class="welcome-chat-button"' in response.data
    assert b'class="welcome-action"' in response.data
    assert b"Chat with Provenance Assistant" in response.data
    assert response.data.index(b'class="welcome-action"') > response.data.index(
        b"</article>"
    )
    assert b'<form id="question-form" class="composer" hidden>' in response.data
    assert b'<title>AI Provenance Research</title>' in response.data
    assert b'rel="icon"' in response.data
    assert b'/static/images/ai-provenance-logo.png' in response.data


def test_frontend_includes_searchable_field_guide_and_exact_movement_fields():
    client = create_frontend_app().test_client()

    response = client.get("/")

    assert b"Searchable fields" in response.data
    assert b"Field descriptions" in response.data
    assert b"Repatriated to France" in response.data
    assert b"Repatriated to Belgium" in response.data
    assert b"Repatriated to Holland" in response.data
    assert b"Name of the artist" in response.data
    assert b'<details class="field-guide">' in response.data
    assert response.data.count(b'<details class="field-group">') == 6
    for category in (
        b"Artwork details",
        b"Ownership and collection",
        b"Provenance and sources",
        b"Movement",
        b"Identifiers",
        b"Status and images",
    ):
        assert b'<span class="field-group-title">' + category + b"</span>" in response.data
    assert b'id="field-guide-slot"' in response.data
    assert response.data.index(b'id="assistant-title"') < response.data.index(
        b'id="field-guide-slot"'
    )


def test_frontend_includes_persistent_chat_controls():
    client = create_frontend_app().test_client()

    response = client.get("/")

    assert b'id="new-chat"' in response.data
    assert b'id="chat-history"' in response.data
    assert b"Clear current chat" in response.data


def test_frontend_javascript_supports_sql_display_and_pagination():
    client = create_frontend_app().test_client()

    response = client.get("/static/app.js")

    assert response.status_code == 200
    assert b"data.sql" in response.data
    assert b"/api/page" in response.data
    assert b"Previous" in response.data
    assert b"Next" in response.data
    assert b"PAGE_SIZE_OPTIONS = [25, 50, 100]" in response.data
    assert b"page_size: pageSize" in response.data
    assert b"totalCount: data.total_count" in response.data
    assert b"of ${totalCount.toLocaleString()}." in response.data
    assert b"Export all CSV" in response.data
    assert b'fetch("/api/export"' in response.data
    assert b"question: resultQuestion" in response.data
    assert b"Object.assign(resultMessage.options" in response.data
    assert b"localStorage" in response.data
    assert b"ai-provenance-chats-v1" in response.data
    assert b"renderChatHistory" in response.data
    assert b"fieldGuideSlot.appendChild(fieldGuide)" in response.data
    assert b"fieldGuide.open = true" not in response.data
    assert b'group.addEventListener("toggle"' in response.data
    assert b"otherGroup.open = false" in response.data
    assert b"group.open = Boolean(search && groupCount)" in response.data
    assert b"PROVENANCE_LOGO_HTML" in response.data
    assert b"PROVENANCE_PATH_SVG" not in response.data
    assert b"COLLECTION_SEAL_SVG" not in response.data
    assert b'avatar.textContent = "AP"' not in response.data
    assert b"renderWelcomeAction" in response.data
    assert b"composerOpen" in response.data
    assert b"form.hidden" in response.data
    assert b"form.scrollIntoView" in response.data
    assert b"input.focus({ preventScroll: true })" in response.data
    assert b"Chat with Provenance Assistant" in response.data


def test_empty_saved_chat_restores_the_welcome_button_after_refresh():
    client = create_frontend_app().test_client()

    response = client.get("/static/app.js")

    assert response.status_code == 200
    assert (
        b"chat.composerOpen && Array.isArray(chat.messages) && chat.messages.length"
        in response.data
    )


def test_chat_workspace_uses_available_viewport_height():
    client = create_frontend_app().test_client()

    response = client.get("/static/styles.css")

    assert response.status_code == 200
    assert b".conversation { flex: 1; min-height: 0; max-height: none" in response.data
    assert b".fixed-intro" in response.data
    assert b"position: sticky" in response.data
    assert b"top: 0" in response.data
    assert b"--workspace-height:" in response.data
    assert b"height: var(--workspace-height)" in response.data


def test_previous_chats_heading_stays_on_one_line():
    client = create_frontend_app().test_client()

    response = client.get("/static/styles.css")

    assert b".history-heading h2" in response.data
    assert b"font-size: 21px" in response.data
    assert b"white-space: nowrap" in response.data


def test_primary_action_and_project_footer_have_emphasized_typography():
    client = create_frontend_app().test_client()

    response = client.get("/static/styles.css")

    assert response.status_code == 200
    assert b'.brand strong { font-family: "Libre Caslon Display", serif; font-size: 27px; font-weight: 700' in response.data
    assert b".welcome-chat-button" in response.data
    assert b"padding: 13px 20px" in response.data
    assert b"font-size: 14px" in response.data
    assert b"footer { min-height: 78px; margin-top: 20px" in response.data


def test_frontend_displays_acknowledgment_and_disclaimer():
    client = create_frontend_app().test_client()

    response = client.get("/")
    normalized_html = b" ".join(response.data.split())

    assert response.status_code == 200
    assert b'<details class="disclaimer-card" open' in response.data
    assert b'<summary class="disclaimer-summary">' in response.data
    assert b'Acknowledgement &amp; Disclaimer' in response.data
    assert b'<span class="disclaimer-toggle when-open">Hide</span>' in response.data
    assert b'<span class="disclaimer-toggle when-closed">Show</span>' in response.data
    assert b"Source and use notice" not in response.data
    assert response.data.index(b'disclaimer-card') > response.data.index(b'research-grid')
    assert (
        b"Cultural Plunder by the Einsatzstab Reichsleiter Rosenberg: Database of Art Objects "
        b"at the Jeu de Paume" in normalized_html
    )
    assert b"Conference on Jewish Material Claims Against Germany" in normalized_html
    assert b"World Jewish Restitution Organization" in normalized_html
    assert b"hosted by the United States Holocaust Memorial Museum" in normalized_html
    assert b"Users should also review the terms and disclaimers" in normalized_html
    assert b"Jewish Digital Cultural Recovery Project" in normalized_html
    assert (
        b"The Assistant's data is refreshed periodically against the source database."
        in normalized_html
    )
    assert b"<strong>Data last refreshed: [7/16/2025].</strong>" in response.data
    assert (
        b"Corrections or updates made to the source database after that date may not yet be "
        b"reflected in the Assistant's responses." in normalized_html
    )
    assert (
        b"responses may contain inaccuracies, omissions, or misinterpretations"
        in normalized_html
    )
    assert b"intended solely for research and educational purposes" in normalized_html
    assert b'href="https://errproject.org/jeudepaume"' in response.data
    assert b'href="https://jdcrp.org/"' in response.data
    assert b'href="https://explorer.rjlegacy.org/"' in response.data
    assert b'target="_blank"' in response.data
    assert b'rel="noopener noreferrer"' in response.data

    styles = client.get("/static/styles.css")
    assert styles.status_code == 200
    assert b".disclaimer-card h2" in styles.data
    assert b"color: var(--rust)" in styles.data


def test_result_table_has_its_own_scroll_area_and_sticky_controls():
    client = create_frontend_app().test_client()

    response = client.get("/static/styles.css")

    assert b"max-height: 430px" in response.data
    assert b"position: sticky; top: 0" in response.data
    assert b".result-toolbar" in response.data


def test_frontend_proxies_questions_to_the_backend(monkeypatch):
    recorded = {}

    class BackendResponse:
        status_code = 200

        @staticmethod
        def json():
            return {
                "answer": "I found one matching record.",
                "columns": ["title"],
                "rows": [["Landscape"]],
                "row_count": 1,
                "truncated": False,
            }

    def fake_post(url, *, json, timeout):
        recorded.update(url=url, json=json, timeout=timeout)
        return BackendResponse()

    monkeypatch.setattr(frontend.requests, "post", fake_post)
    client = create_frontend_app().test_client()
    response = client.post(
        "/api/query",
        json={"question": "Find landscapes", "history": []},
    )

    assert response.status_code == 200
    assert response.get_json()["rows"] == [["Landscape"]]
    assert recorded["url"].endswith("/api/query")
    assert recorded["json"]["question"] == "Find landscapes"


def test_frontend_proxies_csv_exports_to_the_backend(monkeypatch):
    class BackendResponse:
        status_code = 200
        headers = {
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": 'attachment; filename="provenance-results.csv"',
        }

        @staticmethod
        def iter_content(chunk_size):
            assert chunk_size == 64 * 1024
            yield b"title\r\n"
            yield b"Landscape\r\n"

        @staticmethod
        def close():
            return None

    def fake_post(url, *, json, timeout, stream):
        assert url.endswith("/api/export")
        assert json == {
            "sql": "SELECT title FROM art_data",
            "question": "List artwork titles",
        }
        assert stream is True
        return BackendResponse()

    monkeypatch.setattr(frontend.requests, "post", fake_post)
    client = create_frontend_app().test_client()

    response = client.post(
        "/api/export",
        json={
            "sql": "SELECT title FROM art_data",
            "question": "List artwork titles",
        },
    )

    assert response.status_code == 200
    assert response.data == b"title\r\nLandscape\r\n"
    assert response.headers["Content-Disposition"].startswith("attachment")
