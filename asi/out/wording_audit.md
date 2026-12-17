```python
import re
import pandas as pd

_COLUMNS = ["location", "matched_word", "line_no", "snippet"]
_SNIPPET_LIMIT = 140


def _make_snippet(line: str) -> str:
    trimmed = line.strip()
    if len(trimmed) > _SNIPPET_LIMIT:
        return trimmed[:_SNIPPET_LIMIT] + "..."
    return trimmed


def audit_banned_words(texts: dict[str, str], banned: tuple[str, ...] = ("synthetic",)) -> pd.DataFrame:
    patterns = [re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE) for term in banned]
    records: list[dict] = []
    for location, content in texts.items():
        lines = content.splitlines() or [""]
        for line_no, line in enumerate(lines, start=1):
            for pattern in patterns:
                for match in pattern.finditer(line):
                    records.append(
                        {
                            "location": location,
                            "matched_word": match.group(0),
                            "line_no": line_no,
                            "snippet": _make_snippet(line),
                        }
                    )
    return pd.DataFrame(records, columns=_COLUMNS)
```

Notes:
- Patterns are compiled once per banned term (outside the line loop) for efficiency; `re.escape` keeps multi-word/regex-special terms safe.
- Empty content yields a single empty line (`[""]`), matching the spec; an empty result returns a DataFrame with the exact 4 columns.
- `matched_word` preserves original casing (e.g. `"Synthetic"`) via `match.group(0)`; snippets are trimmed and capped at 140 chars with `"..."`.
- Pure-Python record collection — no DataFrame row iteration, no prints, no docstrings; compatible with Python 3.11+ and pandas 3.x.
