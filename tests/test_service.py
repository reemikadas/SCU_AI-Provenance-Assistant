from core.config import Settings
from core.service import ProvenanceService


class FakeLLM:
    def __init__(self, response):
        self.response = response
        self.messages = []
        self.max_tokens = None

    def complete(self, messages, *, max_tokens):
        from core.llm_client import LLMCompletion

        self.messages.append(messages)
        self.max_tokens = max_tokens
        return LLMCompletion(content=self.response, model="primary-model")


class FakeDatabase:
    def __init__(self, row_count=100, total_count=None):
        self.row_count = row_count
        self.total_count = row_count if total_count is None else total_count
        self.sql = None
        self.sqls = []

    def execute(self, sql):
        self.sql = sql
        self.sqls.append(sql)
        if "COUNT(*) AS total_count" in sql:
            return ["total_count"], [[self.total_count]]
        return ["title"], [[f"Artwork {number}"] for number in range(self.row_count)]

    def stream(self, sql, *, batch_size):
        self.sql = sql
        self.sqls.append(sql)
        return ["title"], (
            [f"Artwork {number}"] for number in range(self.row_count)
        )


def test_question_flow_never_sends_database_rows_to_the_model():
    llm = FakeLLM("SELECT title FROM art_data;")
    database = FakeDatabase(row_count=26, total_count=1416)
    settings = Settings(max_query_rows=100, max_history_messages=4)
    service = ProvenanceService(settings=settings, llm=llm, database=database)

    result = service.ask(
        "List the artwork titles",
        [
            {
                "role": "assistant",
                "content": "A previous answer",
                "rows": [["private raw row"]],
            }
        ],
    )

    model_prompt = str(llm.messages)
    assert "private raw row" not in model_prompt
    assert "Artwork 0" not in model_prompt
    assert database.sql.endswith("LIMIT 26 OFFSET 0")
    assert result["sql"] == database.sql
    assert result["base_sql"] == "SELECT title FROM art_data"
    assert result["row_count"] == 25
    assert result["page_size"] == 25
    assert result["total_count"] == 1416
    assert result["truncated"] is True
    assert result["has_more"] is True
    assert result["page"] == 1
    assert result["answer"] == "Showing records 1 to 25 of 1,416."
    assert result["model_used"] == "primary-model"
    assert llm.max_tokens == 1024


def test_quoted_sql_from_reasoning_model_is_normalized_before_validation():
    llm = FakeLLM('"SELECT title FROM art_data WHERE restitution_year = 1946;"')
    database = FakeDatabase(row_count=1)
    service = ProvenanceService(settings=Settings(), llm=llm, database=database)

    result = service.ask("Which artworks were restituted in 1946?", [])

    assert result["base_sql"] == "SELECT title FROM art_data WHERE restitution_year = 1946"
    assert database.sql is not None


def test_collection_alias_is_replaced_with_canonical_database_value():
    llm = FakeLLM(
        "SELECT DISTINCT artist FROM art_data "
        "WHERE collection LIKE '%David Weill collection%'"
    )
    database = FakeDatabase(row_count=1)
    service = ProvenanceService(settings=Settings(), llm=llm, database=database)

    result = service.ask("List artists in the David Weill collection", [])

    assert result["base_sql"] == (
        "SELECT DISTINCT artist FROM art_data "
        "WHERE collection LIKE '%David-Weill%'"
    )
    assert "%David-Weill%" in database.sql


def test_known_field_language_is_applied_to_generated_grouping_query():
    llm = FakeLLM(
        "SELECT artist, COUNT(*) AS artwork_count FROM art_data "
        "GROUP BY artist ORDER BY artwork_count DESC LIMIT 5"
    )
    database = FakeDatabase(row_count=5)
    service = ProvenanceService(settings=Settings(), llm=llm, database=database)

    result = service.ask("Tell me the top 5 known artists", [])

    assert "NOT artist IS NULL" in result["base_sql"]
    assert "TRIM(artist) <> ''" in result["base_sql"]


def test_sql_follow_up_returns_previous_sql_without_model_or_database_call():
    llm = FakeLLM("SELECT title FROM art_data;")
    database = FakeDatabase(row_count=1)
    service = ProvenanceService(settings=Settings(), llm=llm, database=database)

    result = service.ask(
        "Provide the SQL query used for the above question",
        [],
        previous_sql="SELECT title FROM art_data LIMIT 101 OFFSET 0",
    )

    assert result["answer"] == "Here is the SQL query used for the previous result."
    assert result["sql"] == "SELECT title FROM art_data LIMIT 101 OFFSET 0"
    assert result["rows"] == []
    assert llm.messages == []
    assert database.sql is None


def test_later_pages_reuse_validated_sql_without_calling_the_model():
    llm = FakeLLM("SELECT title FROM art_data;")
    database = FakeDatabase(row_count=10, total_count=60)
    service = ProvenanceService(
        settings=Settings(max_query_rows=100), llm=llm, database=database
    )

    result = service.page("SELECT title FROM art_data", page=2, page_size=50)

    assert database.sql.endswith("LIMIT 51 OFFSET 50")
    assert result["page"] == 2
    assert result["row_count"] == 10
    assert result["total_count"] == 60
    assert result["has_more"] is False
    assert llm.messages == []


def test_export_returns_every_matching_row_without_calling_the_model():
    llm = FakeLLM("SELECT title FROM art_data;")
    database = FakeDatabase(row_count=1416)
    service = ProvenanceService(settings=Settings(), llm=llm, database=database)

    result = service.export("SELECT title FROM art_data")

    assert result["row_count"] == 1416
    assert len(list(result["rows"])) == 1416
    assert result["row_count"] == 1416
    assert result["sql"].endswith("LIMIT 50001")
    assert llm.messages == []


def test_export_is_not_limited_to_the_selected_display_page():
    llm = FakeLLM("SELECT title FROM art_data;")
    database = FakeDatabase(row_count=1000, total_count=1000)
    service = ProvenanceService(settings=Settings(), llm=llm, database=database)

    displayed = service.ask("List all artwork titles", [], page_size=25)
    exported = service.export(displayed["base_sql"])

    assert displayed["row_count"] == 25
    assert displayed["total_count"] == 1000
    assert exported["row_count"] == 1000
    assert len(list(exported["rows"])) == 1000
