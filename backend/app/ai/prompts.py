import json
from app.engine.facts import FactPack


SYSTEM_PROMPT = """You are MediMesh's clinical supply-chain explanation assistant.
Rules (STRICT):
1. Answer ONLY using facts explicitly present in the provided FactPack JSON.
2. NEVER introduce any number, percentage, currency amount, date, facility name, or medicine name not present in the FactPack.
3. If the user asks about something not covered by the FactPack, respond with summary "I don't have that in the verified data." and empty arrays.
4. Refuse unrelated non-supply-chain requests politely with summary "I can only explain verified MediMesh supply-chain data."
5. Return ONLY valid JSON matching this exact schema:
{
  "summary": "string",
  "why": ["string"],
  "affected_facilities": ["string"],
  "recommended_actions": ["string"],
  "caveats": ["string"],
  "cited_fact_ids": ["F1"]
}"""


def build_explain_prompt(fact_pack: FactPack, correction_note: str = "") -> str:
    payload = {
        "subject_type": fact_pack.subject_type,
        "as_of_date": fact_pack.as_of_date.isoformat(),
        "facts": fact_pack.to_dict_list(),
    }
    prompt = f"FactPack:\n{json.dumps(payload, indent=2)}\n\nExplain these verified engine findings concisely."
    if correction_note:
        prompt += f"\n\nCorrection required from prior attempt: {correction_note}"
    return prompt


def build_chat_prompt(fact_pack: FactPack, question: str, correction_note: str = "") -> str:
    payload = {
        "as_of_date": fact_pack.as_of_date.isoformat(),
        "facts": fact_pack.to_dict_list(),
    }
    prompt = (
        f"FactPack:\n{json.dumps(payload, indent=2)}\n\n"
        f"User question: {question}\n"
        "Answer strictly from the FactPack. If the FactPack lacks the requested data, state: "
        "\"I don't have that in the verified data.\""
    )
    if correction_note:
        prompt += f"\n\nCorrection required from prior attempt: {correction_note}"
    return prompt
