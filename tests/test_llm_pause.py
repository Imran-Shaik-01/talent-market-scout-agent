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
