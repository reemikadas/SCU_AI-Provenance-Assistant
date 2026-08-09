from core.config import Settings


def test_default_llm_model_is_fixed_sql_coding_model() -> None:
    assert Settings().llm_model == "qwen/qwen3-coder"
    assert Settings().llm_fallback_model == "deepseek/deepseek-v3.2-20251201"


def test_sql_model_has_enough_output_budget_for_reasoning_and_sql() -> None:
    assert Settings().llm_max_tokens == 1024


def test_exports_have_a_separate_safety_limit() -> None:
    assert Settings().max_export_rows == 50_000
