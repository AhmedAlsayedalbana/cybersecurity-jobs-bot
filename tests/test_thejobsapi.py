import config
from sources import thejobsapi
from sources.source_registry import get_source_specs


def enabled():
    return any(spec.key == "thejobsapi" for spec in get_source_specs())


def test_explicit_opt_in(monkeypatch):
    monkeypatch.setattr(config, "THEJOBSAPI_KEY", "test")
    monkeypatch.setattr(config, "THEJOBSAPI_MODE", "")
    assert not enabled()
    monkeypatch.setattr(config, "THEJOBSAPI_MODE", "account")
    monkeypatch.setattr(config, "ALLOW_API_KEY_SOURCES", False)
    assert not enabled()
    monkeypatch.setattr(config, "ALLOW_API_KEY_SOURCES", True)
    assert enabled()
    monkeypatch.setattr(config, "THEJOBSAPI_KEY", "")
    assert not enabled()


def test_sample_never_sends_key(monkeypatch):
    monkeypatch.setattr(config, "THEJOBSAPI_MODE", "sample")
    monkeypatch.setattr(config, "THEJOBSAPI_KEY", "unused")
    monkeypatch.setattr(config, "ALLOW_API_KEY_SOURCES", False)
    assert enabled()
    row = dict(title="Security Engineer", organization="Example", remote=True,
               country="US", url="https://example.org/job", description_text="Cloud security")

    def sample(url, *, params, headers, use_proxy):
        assert url == "https://api.thejobsapi.com/v1/demo/jobs"
        assert not headers and not use_proxy
        assert params == {"remote": "true", "title": "security", "limit": 25}
        return {"jobs": [None, {}, dict(row, remote=False), dict(row, url=""), row]}

    monkeypatch.setattr(thejobsapi, "get_json", sample)
    result = thejobsapi.fetch_thejobsapi()
    job, = result.jobs
    assert job.is_remote and job.source_key == "thejobsapi"
    assert job.description == row["description_text"] and job.posted_date is None


def test_account_distinguishes_empty_from_failure(monkeypatch):
    monkeypatch.setattr(config, "THEJOBSAPI_MODE", "account")
    monkeypatch.setattr(config, "THEJOBSAPI_KEY", "test")
    monkeypatch.setattr(config, "ALLOW_API_KEY_SOURCES", True)
    responses = iter([{"jobs": []}, None, {"error": "bad schema"}])

    def account(url, *, params, headers, use_proxy):
        assert url == "https://api.thejobsapi.com/v1/jobs"
        assert not use_proxy and headers == {"Authorization": "Bearer test"}
        assert params["country"] == "US" and params["description"] == "text"
        return next(responses)

    monkeypatch.setattr(thejobsapi, "get_json", account)
    assert [thejobsapi.fetch_thejobsapi().status for _ in range(3)] == [
        "empty", "blocked", "parse_changed",
    ]
