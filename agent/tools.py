# The tools the agent is allowed to use. Claude never touches the database
# directly - it asks for a tool, this code runs it and sends back the result.
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "medicare.db"
KNOWLEDGE_DIR = Path(__file__).resolve().parent / "knowledge"
MAX_ROWS = 50

# Tool definitions sent to Claude (name, what it does, what input it takes)
TOOL_DEFINITIONS = [
    {
        "name": "get_schema",
        "description": "Returns the tables and columns in the Medicare SQLite database. "
                       "Call this before writing SQL if you are not sure of the column names.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "run_sql",
        "description": "Runs ONE read-only SQLite query (SELECT or WITH ... SELECT) on the Medicare "
                       f"database and returns at most {MAX_ROWS} rows. Use aggregates (COUNT, SUM, AVG) "
                       "instead of pulling raw rows.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "A single SQLite SELECT query."}},
            "required": ["query"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "search_docs",
        "description": "Searches the project documentation (glossary, table definitions, data-quality "
                       "rules, how metrics are calculated). Use it to check definitions before answering.",
        "input_schema": {
            "type": "object",
            "properties": {"question": {"type": "string", "description": "What you want to look up."}},
            "required": ["question"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]


def get_schema() -> str:
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as con:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        lines = []
        for t in tables:
            cols = con.execute(f"PRAGMA table_info({t})").fetchall()
            lines.append(f"{t}(" + ", ".join(f"{c[1]} {c[2]}" for c in cols) + ")")
    return "\n".join(lines)


def check_query(query: str) -> str | None:
    # returns an error message if the query is not allowed, else None
    q = query.strip().rstrip(";").strip()
    if ";" in q:
        return "Only one statement is allowed."
    if not re.match(r"(?is)^\s*(select|with)\b", q):
        return "Only SELECT queries (optionally starting with WITH) are allowed."
    if re.search(r"(?i)\b(insert|update|delete|drop|alter|create|attach|pragma|replace|vacuum)\b", q):
        return "The query contains a keyword that is not allowed (read-only access)."
    return None


def run_sql(query: str) -> str:
    problem = check_query(query)
    if problem:
        return f"Error: {problem}"
    # read-only connection, so even a mistake cannot change the data
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as con:
        try:
            cur = con.execute(query.strip().rstrip(";"))
            cols = [d[0] for d in cur.description]
            rows = cur.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as e:
            return f"Error: SQL failed: {e}"
    more = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS]
    out = [" | ".join(cols)] + [" | ".join("" if v is None else str(v) for v in r) for r in rows]
    if more:
        out.append(f"... (only the first {MAX_ROWS} rows shown - use aggregates or LIMIT)")
    return "\n".join(out)


# ---------- retrieval (the "R" in RAG) ----------
WORD = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "of", "to", "is", "and", "in", "for", "what", "how", "are", "does", "do", "on", "by", "with", "it"}


def _words(text: str) -> list[str]:
    return [w for w in WORD.findall(text.lower()) if w not in STOP]


def load_sections() -> list[tuple[str, str]]:
    # split every knowledge file into sections at "## " headings
    sections = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        title, buf = path.stem, []
        for line in path.read_text().splitlines():
            if line.startswith("## "):
                if buf:
                    sections.append((title, "\n".join(buf).strip()))
                title, buf = line[3:].strip(), []
            else:
                buf.append(line)
        if buf:
            sections.append((title, "\n".join(buf).strip()))
    return sections


def search_docs(question: str, top_k: int = 3) -> str:
    q = set(_words(question))
    if not q:
        return "Error: the question has no searchable words."
    scored = []
    for title, body in load_sections():
        words = _words(title + " " + body)
        title_words = set(_words(title))
        # simple keyword score: matches in the text, title matches count extra
        score = sum(words.count(w) for w in q) + 3 * len(q & title_words)
        if score:
            scored.append((score, title, body))
    if not scored:
        return "No matching documentation found."
    scored.sort(reverse=True)
    return "\n\n".join(f"### {t}\n{b}" for _, t, b in scored[:top_k])


def execute_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    # returns (result text, is_error)
    try:
        if name == "get_schema":
            return get_schema(), False
        if name == "run_sql":
            result = run_sql(tool_input["query"])
        elif name == "search_docs":
            result = search_docs(tool_input["question"])
        else:
            return f"Error: unknown tool '{name}'", True
        return result, result.startswith("Error:")
    except Exception as e:  # never crash the loop because of one tool call
        return f"Error: {type(e).__name__}: {e}", True
