import re
from typing import List, Set, Tuple

from app.ai.provider import AIExplanation
from app.engine.facts import FactPack


NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])[-+]?\d+(?:,\d{3})*(?:\.\d+)?%?")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _extract_numbers_and_dates(text: str) -> Tuple[List[float], Set[str]]:
    dates = set(DATE_RE.findall(text))
    # Remove ISO dates before extracting standalone numbers so YYYY, MM, DD aren't parsed as numbers
    stripped = DATE_RE.sub(" ", text)
    # Remove fact IDs like F1, F12
    stripped = re.sub(r"\bF\d+\b", " ", stripped)
    nums: List[float] = []
    for raw in NUMBER_RE.findall(stripped):
        cleaned = raw.replace(",", "").rstrip("%")
        try:
            nums.append(float(cleaned))
        except ValueError:
            continue
    return nums, dates


def validate_explanation(explanation: AIExplanation, fact_pack: FactPack) -> Tuple[bool, str]:
    valid_ids = {f.id for f in fact_pack.facts}
    for cid in explanation.cited_fact_ids:
        if cid not in valid_ids:
            return False, f"Cited unknown fact id '{cid}'."

    # Build allowed number set & date set from FactPack text + numeric_values
    allowed_nums: Set[float] = set()
    allowed_dates: Set[str] = {fact_pack.as_of_date.isoformat()}
    for f in fact_pack.facts:
        for n in f.numeric_values:
            allowed_nums.add(abs(float(n)))
        for d in f.dates:
            allowed_dates.add(d)
        txt_nums, txt_dates = _extract_numbers_and_dates(f"{f.label} {f.value}")
        for n in txt_nums:
            allowed_nums.add(abs(n))
        allowed_dates.update(txt_dates)

    all_text = " ".join(
        [explanation.summary]
        + explanation.why
        + explanation.recommended_actions
        + explanation.caveats
    )
    resp_nums, resp_dates = _extract_numbers_and_dates(all_text)

    for d in resp_dates:
        if d not in allowed_dates:
            return False, f"Response contained unverified date '{d}'."

    for num in resp_nums:
        abs_num = abs(num)
        # Ignore small integers 0..10 used as counts or ordinals
        if abs_num <= 10.0 and float(int(abs_num)) == abs_num:
            continue
        matched = False
        for allowed in allowed_nums:
            if allowed == 0.0:
                if abs_num <= 0.01:
                    matched = True
                    break
            else:
                if abs(abs_num - allowed) <= max(0.05, 0.005 * allowed):
                    matched = True
                    break
        if not matched:
            return False, f"Response contained unverified number '{num}'."

    return True, "ok"
