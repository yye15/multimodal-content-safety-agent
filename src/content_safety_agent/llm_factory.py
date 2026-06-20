from __future__ import annotations

import os


def _clean_env_value(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()
    return value or None


def get_llm_api_key() -> str | None:
    return _clean_env_value(os.getenv("OPENAI_API_KEY")) or _clean_env_value(os.getenv("LLM_API_KEY"))


def get_llm_base_url() -> str | None:
    return _clean_env_value(os.getenv("OPENAI_BASE_URL")) or _clean_env_value(os.getenv("LLM_BASE_URL"))


def get_default_text_model() -> str:
    model_id = _clean_env_value(os.getenv("CONTENT_SAFETY_TEXT_MODEL"))
    if model_id:
        return model_id
    legacy_model = _clean_env_value(os.getenv("LLM_MODEL_ID"))
    if legacy_model:
        return legacy_model if ":" in legacy_model else f"openai:{legacy_model}"
    return "openai:gpt-4o-mini"


def get_default_vision_model() -> str:
    model_id = _clean_env_value(os.getenv("CONTENT_SAFETY_VISION_MODEL"))
    if model_id:
        return model_id
    legacy_model = _clean_env_value(os.getenv("LLM_MODEL_ID"))
    if legacy_model and get_llm_base_url():
        return legacy_model if ":" in legacy_model else f"openai:{legacy_model}"
    return "openai:gpt-4o-mini"


def has_llm_credentials(model_name: str) -> bool:
    if model_name.startswith("openai:") or ":" not in model_name:
        return bool(get_llm_api_key())
    if model_name.startswith("groq:"):
        return bool(os.getenv("GROQ_API_KEY"))
    return bool(get_llm_api_key())


def init_content_safety_chat_model(model_name: str):
    if model_name.startswith("openai:") or ":" not in model_name:
        try:
            from langchain_openai import ChatOpenAI
        except Exception as exc:  # pragma: no cover - depends on optional dependency
            raise RuntimeError("langchain-openai is not installed") from exc

        model_id = model_name.split(":", 1)[1] if model_name.startswith("openai:") else model_name
        kwargs = {
            "model": model_id,
            "api_key": get_llm_api_key(),
        }
        base_url = get_llm_base_url()
        if base_url:
            kwargs["base_url"] = base_url
        return ChatOpenAI(**kwargs)

    from langchain.chat_models import init_chat_model

    if model_name.startswith("groq:"):
        return init_chat_model(model_name, api_key=os.getenv("GROQ_API_KEY"))
    return init_chat_model(model_name, api_key=get_llm_api_key())
