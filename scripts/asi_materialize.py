"""Materialize ASI narrative prompts from templates and validate ASI outputs."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = ROOT / "asi" / "templates"
IN_DIR = ROOT / "asi" / "in"
OUT_DIR = ROOT / "asi" / "out"
FACTS_DIR = ROOT / "reports" / "facts"

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?")
FENCED_JSON_RE = re.compile(r"```json\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_AMFI_PREFIX_RE = re.compile(
    r"(?:\bAMFI\b|\bcode\b|\bamfi_code\b|\bscheme_code\b)[:=\s#]*$",
    re.IGNORECASE,
)
_INDEX_NAME_NUMS = {"50", "100", "150", "250", "500"}
_INDEX_CTX_RE = re.compile(
    r"\b(?:NIFTY|Midcap|Large|BSE|Top|TRI|Sensex|Index)\b",
    re.IGNORECASE,
)
_CONF_WORDS = {"var", "cvar", "confidence"}


def materialize_all() -> list[Path]:
    """Replace <<FACTS:key>> placeholders in asi/templates/narr_*.md and write to asi/in/."""
    templates = sorted(TEMPLATES_DIR.glob("narr_*.md"))
    if not templates:
        raise FileNotFoundError(f"No templates found in {TEMPLATES_DIR}")

    IN_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for tpl_path in templates:
        key = tpl_path.stem.removeprefix("narr_")
        placeholder = f"<<FACTS:{key}>>"
        text = tpl_path.read_text(encoding="utf-8")
        if placeholder not in text:
            raise ValueError(f"Placeholder {placeholder!r} not found in {tpl_path}")

        facts_path = FACTS_DIR / f"{key}.json"
        if not facts_path.exists():
            raise FileNotFoundError(f"Missing facts JSON for key {key!r}: {facts_path}")

        facts_data = json.loads(facts_path.read_text(encoding="utf-8"))
        pretty_facts = json.dumps(facts_data, indent=2, ensure_ascii=False)
        materialized = text.replace(placeholder, pretty_facts)

        out_path = IN_DIR / tpl_path.name
        out_path.write_text(materialized, encoding="utf-8")
        written.append(out_path)

    return written


def _extract_fenced_json(text: str):
    """Extract and parse the single fenced ```json block from ASI output."""
    match = FENCED_JSON_RE.search(text)
    if not match:
        raise ValueError("No fenced ```json block found")
    return json.loads(match.group(1))


def _normalize_num(token: str) -> float | None:
    """Convert a numeric token (with optional commas and %) to float."""
    cleaned = token.replace(",", "").rstrip("%").strip()
    if not cleaned or cleaned == "-":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _collect_strings(obj) -> list[str]:
    """Recursively collect all string values from a parsed JSON structure."""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, list):
        out: list[str] = []
        for item in obj:
            out.extend(_collect_strings(item))
        return out
    if isinstance(obj, dict):
        out = []
        for val in obj.values():
            out.extend(_collect_strings(val))
        return out
    return []


def _collect_facts_numbers(obj) -> list[float]:
    """Flatten all numeric values and numeric tokens inside strings from a facts JSON."""
    nums: list[float] = []
    if isinstance(obj, bool):
        return nums
    if isinstance(obj, (int, float)):
        nums.append(float(obj))
    elif isinstance(obj, str):
        for tok in NUMBER_RE.findall(obj):
            val = _normalize_num(tok)
            if val is not None:
                nums.append(val)
    elif isinstance(obj, list):
        for item in obj:
            nums.extend(_collect_facts_numbers(item))
    elif isinstance(obj, dict):
        for val in obj.values():
            nums.extend(_collect_facts_numbers(val))
    return nums


def _should_ignore_token(text: str, start: int, end: int, tok: str) -> bool:
    """Return True if a matched numeric token is an age band, VaR confidence level, index/fund name number, or AMFI code."""
    # (a) age-band tokens like 26-35, 18-25, 56+
    if end < len(text) and text[end] == "+":
        return True
    if (start > 0 and text[start - 1] == "-" and start >= 2 and text[start - 2].isdigit()) or (
        end < len(text) and text[end] == "-" and end + 1 < len(text) and text[end + 1].isdigit()
    ):
        return True

    base = tok.replace(",", "").rstrip("%")

    # (b) confidence-level tokens 95% / 99% / 95 / 99 within 3 words of VaR, CVaR, confidence
    if base in ("95", "99"):
        before_words = [w.strip(".,:;()[]\"'").lower() for w in text[:start].split()[-3:]]
        after_words = [w.strip(".,:;()[]\"'").lower() for w in text[end:].split()[:3]]
        if any(w in _CONF_WORDS for w in before_words + after_words):
            return True

    # (c) numbers in index/fund names and AMFI codes
    if base in _INDEX_NAME_NUMS:
        ctx = text[max(0, start - 25):min(len(text), end + 15)]
        if _INDEX_CTX_RE.search(ctx):
            return True
    prefix = text[max(0, start - 25):start]
    if "." not in tok and _AMFI_PREFIX_RE.search(prefix):
        return True

    return False


def _is_allowed_number(val: float, facts_nums: list[float]) -> bool:
    """Return True if val is an allowed small/year integer or matches facts_nums (rel tol 1e-6 or 0-2 dp rounded)."""
    if val.is_integer():
        ival = int(val)
        if 1 <= ival <= 20 or 2022 <= ival <= 2026:
            return True
    for ref in facts_nums:
        if abs(val - ref) <= 1e-6 * max(1.0, abs(ref)):
            return True
        for dp in (0, 1, 2):
            if abs(val - round(ref, dp)) <= 1e-6:
                return True
    return False


def validate_outputs() -> int:
    """Validate all asi/out/narr_*.md files against reports/facts/*.json and print summary."""
    out_files = sorted(OUT_DIR.glob("narr_*.md"))
    rows: list[tuple[str, str, int, int]] = []
    details: list[tuple[str, list[str]]] = []
    has_failure = False

    for out_path in out_files:
        key = out_path.stem.removeprefix("narr_")
        facts_path = FACTS_DIR / f"{key}.json"
        if not facts_path.exists():
            rows.append((key, "NO (missing facts)", 0, 0))
            has_failure = True
            continue

        try:
            parsed = _extract_fenced_json(out_path.read_text(encoding="utf-8"))
        except Exception as exc:
            rows.append((key, f"NO ({exc})", 0, 0))
            has_failure = True
            continue

        facts_data = json.loads(facts_path.read_text(encoding="utf-8"))
        facts_nums = _collect_facts_numbers(facts_data)

        strings = _collect_strings(parsed)
        checked = 0
        unsupported: list[str] = []
        for s in strings:
            for m in NUMBER_RE.finditer(s):
                tok = m.group(0)
                if _should_ignore_token(s, m.start(), m.end(), tok):
                    continue
                val = _normalize_num(tok)
                if val is None:
                    continue
                checked += 1
                if not _is_allowed_number(val, facts_nums):
                    c_start = max(0, m.start() - 15)
                    c_end = min(len(s), m.end() + 15)
                    ctx = s[c_start:c_end].replace("\n", " ")
                    unsupported.append(f"{tok} | ...{ctx}...")

        if unsupported:
            has_failure = True
            details.append((key, unsupported))
        rows.append((key, "YES", checked, len(unsupported)))

    print(f"{'key':<20} | {'parse OK?':<18} | {'numbers checked':<15} | unsupported")
    print("-" * 75)
    for key, ok, checked, n_unsupp in rows:
        print(f"{key:<20} | {ok:<18} | {checked:<15} | {n_unsupp}")

    if details:
        print("\nUnsupported numbers with context:")
        for key, items in details:
            print(f"[{key}]")
            for item in items:
                print(f"  - {item}")

    return 1 if has_failure else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Materialize ASI narrative prompts or validate outputs.")
    parser.add_argument("--validate", action="store_true", help="Validate asi/out/narr_*.md against facts JSON.")
    args = parser.parse_args()

    if args.validate:
        return validate_outputs()

    written = materialize_all()
    print(f"Materialized {len(written)} prompt files to {IN_DIR}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
