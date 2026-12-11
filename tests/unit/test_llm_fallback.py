from src.core.config import settings
from src.providers.llm import OpenRouterLLM, model_chain


def _use(monkeypatch, primary: str, fallbacks: str) -> None:
    monkeypatch.setattr(settings, "LLM_MODEL", primary)
    monkeypatch.setattr(settings, "LLM_FALLBACK_MODELS", fallbacks)
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "test-key")


def test_ac_llm_01_model_chain(monkeypatch):
    _use(monkeypatch, "a/primary", " b/second , c/third,a/primary,,b/second")
    assert model_chain() == ["a/primary", "b/second", "c/third"]


def test_ac_llm_02_models_sent_with_fallbacks(monkeypatch):
    _use(monkeypatch, "a/primary", "b/second,c/third")
    llm = OpenRouterLLM()
    assert llm.model.model_name == "a/primary"
    assert llm.model.extra_body == {"models": ["a/primary", "b/second", "c/third"]}


def test_ac_llm_03_no_fallbacks_plain_request(monkeypatch):
    _use(monkeypatch, "a/primary", "")
    assert OpenRouterLLM().model.extra_body is None
