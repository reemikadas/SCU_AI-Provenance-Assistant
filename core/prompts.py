from __future__ import annotations

import json


SCHEMA = """
TABLE art_data (
  artwork_id INT PRIMARY KEY,
  archival_sources TEXT,
  artist VARCHAR(255),
  aussee_no VARCHAR(255),
  collection TEXT,
  description TEXT,
  framed VARCHAR(255),
  intake_date VARCHAR(20),
  intake_place TEXT,
  inventory_no VARCHAR(255),
  linz_no VARCHAR(255),
  literature TEXT,
  measurements TEXT,
  medium VARCHAR(255),
  munich_no VARCHAR(255),
  owner VARCHAR(255),
  provenance_and_comments TEXT,
  repatriated_to_belgium ENUM('Yes','No') NULL,
  repatriated_to_france ENUM('Yes','No') NULL,
  repatriated_to_holland ENUM('Yes','No') NULL,
  repatriation_date VARCHAR(20),
  restituted ENUM('Yes','No') NULL,
  restitution_date VARCHAR(20),
  shipment_no VARCHAR(255),
  signed VARCHAR(255),
  slated_for_destruction ENUM('Yes','No') NULL,
  title TEXT,
  transfer_date VARCHAR(20),
  transfer_place VARCHAR(255),
  intake_year INT NULL,
  intake_month INT NULL,
  repatriation_year INT NULL,
  repatriation_month INT NULL,
  restitution_year INT NULL,
  restitution_month INT NULL,
  transfer_year INT NULL,
  transfer_month INT NULL
);

TABLE artwork_images (
  id INT PRIMARY KEY,
  artwork_id INT NOT NULL REFERENCES art_data(artwork_id),
  image_id INT NULL,
  image_url VARCHAR(1024) NULL
);
""".strip()


SYSTEM_PROMPT = f"""
You convert natural language questions about Nazi era looted art into safe MySQL.

{SCHEMA}

Rules:
1. Return exactly one SELECT statement and nothing else.
2. Use only art_data and artwork_images.
3. Join artwork_images only when the user asks for an image, photo, or URL.
4. For every TEXT or VARCHAR filter, use LIKE with leading and trailing percent wildcards. Never use equals for those columns.
5. Use the numeric year and month columns for year or month filters.
6. Valid yes or no values are 'Yes', 'No', or NULL.
7. Never use write operations, system tables, file functions, comments, or multiple statements.
8. Prefer explicit columns instead of SELECT star.
9. Canonical collection value: natural language "David Weill" means collection LIKE '%David-Weill%'. Do not include the word "collection" inside that filter value.
10. "Known FIELD" means FIELD IS NOT NULL and, for TEXT or VARCHAR, TRIM(FIELD) is not empty.
11. "Unknown FIELD" means FIELD IS NULL or, for TEXT or VARCHAR, TRIM(FIELD) is empty.
""".strip()


def build_sql_messages(
    question: str,
    history: list[dict[str, str]],
    *,
    max_history_messages: int,
    max_prompt_chars: int,
) -> list[dict[str, str]]:
    safe_history = [
        {"role": item["role"], "content": item["content"]}
        for item in history[-max_history_messages:]
        if item.get("role") in {"user", "assistant"} and item.get("content")
    ]

    while True:
        user_content = (
            "Conversation context, which may be empty:\n"
            f"{json.dumps(safe_history, ensure_ascii=False)}\n\n"
            f"Current question:\n{question}\n\nSQL:"
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]
        if sum(len(item["content"]) for item in messages) <= max_prompt_chars:
            return messages
        if safe_history:
            safe_history.pop(0)
            continue
        raise ValueError("The question is too large to process safely.")
