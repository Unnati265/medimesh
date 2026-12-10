from app.ai.gemini import call_gemini_json
from app.ai.prompts import SYSTEM_PROMPT, build_chat_prompt, build_explain_prompt
from app.ai.provider import AIExplanation
from app.ai.template import render_template_explanation
from app.ai.validator import validate_explanation
from app.config import get_settings
from app.engine.facts import FactPack


def generate_grounded_explanation(fact_pack: FactPack, question: str = "") -> AIExplanation:
    cfg = get_settings()
    api_key = cfg.gemini_api_key.strip()
    if not api_key:
        return render_template_explanation(fact_pack, question=question)

    is_chat = fact_pack.subject_type == "chat"
    prompt = build_chat_prompt(fact_pack, question) if is_chat else build_explain_prompt(fact_pack)

    for attempt in range(2):
        candidate = call_gemini_json(
            api_key=api_key,
            model=cfg.gemini_model,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=prompt,
            timeout_seconds=15.0,
        )
        if candidate is None:
            break
        ok, err = validate_explanation(candidate, fact_pack)
        if ok:
            candidate.validation_passed = True
            return candidate
        if attempt == 0:
            prompt = (
                build_chat_prompt(fact_pack, question, correction_note=err)
                if is_chat
                else build_explain_prompt(fact_pack, correction_note=err)
            )

    return render_template_explanation(fact_pack, question=question)
