import pytest

from src.scout import llm


@pytest.fixture(autouse=True)
def clean_pause():
    llm.reset_pause()
    yield
    llm.reset_pause()


def test_daily_quota_pauses_at_once(monkeypatch):
    slept = []
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: slept.append(seconds))
    calls = {"n": 0}

    def quota():
        calls["n"] += 1
        raise RuntimeError("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier")

    with pytest.raises(RuntimeError):
        llm.call_with_retry(quota)
    assert calls["n"] == 1 and slept == []
    with pytest.raises(llm.LLMUnavailable):
        llm.call_with_retry(quota)
    assert calls["n"] == 1


def test_repeated_rate_limit_pauses_the_rest_of_the_run(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    calls = {"n": 0}

    def limited():
        calls["n"] += 1
        raise RuntimeError("429 too many requests")

    with pytest.raises(RuntimeError):
        llm.call_with_retry(limited)
    assert calls["n"] == len(llm.RATE_LIMIT_WAITS) + 1
    with pytest.raises(llm.LLMUnavailable):
        llm.call_with_retry(limited)
    assert calls["n"] == len(llm.RATE_LIMIT_WAITS) + 1


def test_reset_pause_allows_calls_again():
    llm.pause_llm()
    with pytest.raises(llm.LLMUnavailable):
        llm.call_with_retry(lambda: "ok")
    llm.reset_pause()
    assert llm.call_with_retry(lambda: "ok") == "ok"


def test_other_errors_do_not_pause():
    def bad():
        raise ValueError("bad schema")

    with pytest.raises(ValueError):
        llm.call_with_retry(bad)
    assert llm.call_with_retry(lambda: "ok") == "ok"


def test_invoke_llm_uses_fallback_model_on_rate_limit(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "main-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "backup-model")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    used = []

    class FakeModel:
        def __init__(self, name):
            self.name = name

        def invoke(self, prompt):
            used.append(self.name)
            if self.name == "main-model":
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return "ok"

    monkeypatch.setattr(llm, "get_llm", lambda name=None: FakeModel(name))
    assert llm.invoke_llm("hi") == "ok"
    assert used == ["main-model", "backup-model"]
    assert not llm.is_paused()


def test_invoke_llm_uses_fallback_when_main_model_not_found(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "main-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "backup-model")
    used = []

    class FakeModel:
        def __init__(self, name):
            self.name = name

        def invoke(self, prompt):
            used.append(self.name)
            if self.name == "main-model":
                raise RuntimeError("404 NOT_FOUND model is no longer available")
            return "ok"

    monkeypatch.setattr(llm, "get_llm", lambda name=None: FakeModel(name))
    assert llm.invoke_llm("hi") == "ok"
    assert used == ["main-model", "backup-model"]


def test_invoke_llm_uses_fallback_on_timeout(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "main-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "backup-model")
    used = []

    class FakeModel:
        def __init__(self, name):
            self.name = name

        def invoke(self, prompt):
            used.append(self.name)
            if self.name == "main-model":
                raise RuntimeError("504 DEADLINE_EXCEEDED")
            return "ok"

    monkeypatch.setattr(llm, "get_llm", lambda name=None: FakeModel(name))
    assert llm.invoke_llm("hi") == "ok"
    assert used == ["main-model", "backup-model"]


def test_structured_output_failure_tries_fallback_model(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "main-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "backup-model")
    llm.take_fallback_events()
    used = []

    class FakeModel:
        def __init__(self, name):
            self.name = name

        def with_structured_output(self, schema):
            return self

        def invoke(self, prompt):
            used.append(self.name)
            if self.name == "main-model":
                raise ValueError("invalid structured output")
            return {"ok": True}

    monkeypatch.setattr(llm, "get_llm", lambda name=None: FakeModel(name))
    assert llm.invoke_llm("hi", schema=object) == {"ok": True}
    assert used == ["main-model", "backup-model"]
    assert "fallback model 'backup-model'" in " ".join(llm.take_fallback_events())


def test_invoke_llm_does_not_switch_on_other_errors(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "main-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "backup-model")
    used = []

    class FakeModel:
        def __init__(self, name):
            self.name = name

        def invoke(self, prompt):
            used.append(self.name)
            raise ValueError("bad schema")

    monkeypatch.setattr(llm, "get_llm", lambda name=None: FakeModel(name))
    with pytest.raises(ValueError):
        llm.invoke_llm("hi")
    assert used == ["main-model"]
