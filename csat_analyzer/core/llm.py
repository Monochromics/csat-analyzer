import json
import sys
import time
import uuid

from openai import OpenAI
from pydantic import ValidationError

from ..config import Config
from .models import CaseAnalysis, CaseDossier
from .prompts import SYSTEM_PROMPT, build_user_prompt


class LLMError(RuntimeError):
    pass


def _strip_fences(content: str) -> str:
    """Some local models still wrap JSON in ```json fences. Tolerate that."""
    stripped = content.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.split("\n")
    if lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def estimate_tokens(text: str) -> int:
    """Rough token estimate for English text. Gemma uses a SentencePiece tokenizer
    with a ~256k vocab; the chars/4 heuristic is the standard rough approximation
    and is within ~15% for typical prose. Good enough for a console-printed
    sanity check; do not use for billing math."""
    return max(1, len(text) // 4)


def _log(message: str) -> None:
    print(f"[csat-llm] {message}", file=sys.stderr, flush=True)


def analyze_case(
    dossier: CaseDossier,
    service_description: str,
    config: Config,
) -> CaseAnalysis:
    client = OpenAI(
        base_url=config.llm_base_url,
        api_key="not-needed",
        timeout=config.llm_timeout,
    )
    user_prompt = build_user_prompt(
        dossier_json=dossier.model_dump_json(exclude_none=True),
        service_description=service_description,
    )
    request_id = uuid.uuid4().hex[:12]
    system_tokens = estimate_tokens(SYSTEM_PROMPT)
    user_tokens = estimate_tokens(user_prompt)
    total_estimate = system_tokens + user_tokens
    _log(
        f"request {request_id}  estimated input tokens: ~{total_estimate:,} "
        f"(system ~{system_tokens:,}, user ~{user_tokens:,})  "
        f"model={config.llm_model}  endpoint={config.llm_base_url}"
    )

    started = time.monotonic()
    try:
        completion = client.chat.completions.create(
            model=config.llm_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            user=f"csat-analyzer:{request_id}",
        )
    except Exception as exc:
        raise LLMError(f"LLM request {request_id} failed: {exc}") from exc

    elapsed = time.monotonic() - started
    usage = getattr(completion, "usage", None)
    server_id = getattr(completion, "id", None) or "n/a"
    if usage is not None:
        _log(
            f"request {request_id}  completed in {elapsed:.1f}s  "
            f"actual prompt={usage.prompt_tokens:,} completion={usage.completion_tokens:,} "
            f"server_id={server_id}"
        )
    else:
        _log(
            f"request {request_id}  completed in {elapsed:.1f}s  "
            f"server_id={server_id}  (no usage reported)"
        )

    raw = completion.choices[0].message.content or ""
    content = _strip_fences(raw)
    try:
        data = json.loads(content)
        return CaseAnalysis.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise LLMError(
            f"Failed to parse LLM response as CaseAnalysis (request {request_id}): {exc}\n"
            f"Raw response (first 1000 chars):\n{raw[:1000]}"
        ) from exc
