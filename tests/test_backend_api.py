from fastapi.testclient import TestClient

from backend import create_app


class RecordingService:
    def __init__(self):
        self.calls = []

    def ask(self, question, history, previous_sql=None, page_size=25):
        self.calls.append((question, history, previous_sql, page_size))
        return {
            "answer": "I found one matching artwork.",
            "columns": ["title"],
            "rows": [["Portrait of a woman"]],
            "row_count": 1,
            "truncated": False,
            "sql": "SELECT title FROM art_data LIMIT 101 OFFSET 0",
            "base_sql": "SELECT title FROM art_data",
            "page": 1,
            "page_size": page_size,
            "total_count": 1,
            "has_more": False,
        }

    def page(self, sql, page, page_size=25):
        self.calls.append((sql, page, page_size))
        return {
            "answer": "Showing records 101 to 120.",
            "columns": ["title"],
            "rows": [["Landscape"]],
            "row_count": 1,
            "truncated": False,
            "sql": "SELECT * FROM (SELECT title FROM art_data) AS paginated_results LIMIT 101 OFFSET 100",
            "base_sql": sql,
            "page": page,
            "page_size": page_size,
            "total_count": 120,
            "has_more": False,
        }

    def export(self, sql):
        self.calls.append(("export", sql))
        return {
            "columns": ["title", "artist"],
            "rows": iter([["Landscape", "Example Artist"]]),
            "row_count": 1,
            "sql": (
                "SELECT * FROM (SELECT title, artist FROM art_data) "
                "AS exported_results LIMIT 50001"
            ),
        }


def test_user_can_submit_a_question_and_receive_bounded_results():
    service = RecordingService()
    client = TestClient(create_app(service=service))

    response = client.post(
        "/api/query",
        json={
            "question": "Which artworks were restituted?",
            "history": [
                {
                    "role": "assistant",
                    "content": "Earlier answer",
                    "rows": [["raw data must not enter model history"]],
                }
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["rows"] == [["Portrait of a woman"]]
    assert service.calls == [
        (
            "Which artworks were restituted?",
            [{"role": "assistant", "content": "Earlier answer"}],
            None,
            25,
        )
    ]


def test_user_can_request_a_later_page_without_regenerating_sql():
    service = RecordingService()
    client = TestClient(create_app(service=service))

    response = client.post(
        "/api/page",
        json={"sql": "SELECT title FROM art_data", "page": 2, "page_size": 50},
    )

    assert response.status_code == 200
    assert response.json()["page"] == 2
    assert service.calls == [("SELECT title FROM art_data", 2, 50)]


def test_user_can_export_all_matching_rows_as_csv():
    service = RecordingService()
    client = TestClient(create_app(service=service))

    response = client.post(
        "/api/export",
        json={
            "sql": "SELECT title, artist FROM art_data",
            "question": "List all artworks and their artists",
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text == (
        "Research question: List all artworks and their artists\r\n"
        "Exported records: 1\r\n"
        '"Executed SQL: SELECT * FROM (SELECT title, artist FROM art_data) AS exported_results LIMIT 50001"\r\n'
        "\r\n"
        "title,artist\r\n"
        "Landscape,Example Artist\r\n"
    )
    assert service.calls == [("export", "SELECT title, artist FROM art_data")]


def test_page_size_must_be_one_of_the_supported_options():
    client = TestClient(create_app(service=RecordingService()))

    response = client.post(
        "/api/page",
        json={"sql": "SELECT title FROM art_data", "page": 1, "page_size": 30},
    )

    assert response.status_code == 422


def test_query_failures_return_a_safe_message_instead_of_a_traceback():
    class FailingService:
        def ask(self, question, history, previous_sql=None, page_size=25):
            raise ValueError("provider payload internals")

    client = TestClient(create_app(service=FailingService()), raise_server_exceptions=False)
    response = client.post("/api/query", json={"question": "Show every artwork"})

    assert response.status_code == 422
    assert response.json() == {
        "detail": "I could not safely translate that question. Please rephrase it or add a filter."
    }
    assert "provider payload internals" not in response.text


def test_provider_or_database_outages_return_a_retryable_error():
    class UnavailableService:
        def ask(self, question, history, previous_sql=None, page_size=25):
            raise ConnectionError("secret host details")

    client = TestClient(create_app(service=UnavailableService()), raise_server_exceptions=False)
    response = client.post("/api/query", json={"question": "Show restituted artworks"})

    assert response.status_code == 502
    assert response.json() == {
        "detail": "The database or model provider is temporarily unavailable. Please try again."
    }
