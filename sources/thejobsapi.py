"""Opt-in US remote security postings. The shared pipeline decides relevance."""
import config
from models import Job
from sources.http_utils import get_json
from sources.marketplace_sources import SourceResult
from sources.remote_feeds import _parse_iso


def fetch_thejobsapi() -> SourceResult:
    params = {"remote": "true", "title": "security", "limit": 25}
    headers = {}
    if config.THEJOBSAPI_MODE == "sample":
        url = "https://api.thejobsapi.com/v1/demo/jobs"
    elif config.THEJOBSAPI_MODE == "account" and config.ALLOW_API_KEY_SOURCES and config.THEJOBSAPI_KEY:
        url = "https://api.thejobsapi.com/v1/jobs"
        params.update(country="US", description="text")
        headers["Authorization"] = f"Bearer {config.THEJOBSAPI_KEY}"
    else:
        return SourceResult(status="empty")

    page = get_json(url, params=params, headers=headers, use_proxy=False)
    if page is None:
        return SourceResult(status="blocked", error_code="thejobsapi_unavailable")
    if not isinstance(page, dict) or not isinstance(page.get("jobs"), list):
        return SourceResult(status="parse_changed", error_code="thejobsapi_invalid_page")

    jobs = []
    for row in page["jobs"]:
        if not isinstance(row, dict) or row.get("remote") is not True or row.get("country") != "US":
            continue
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("title", "organization", "url")):
            continue
        if not row["url"].startswith(("https://", "http://")):
            continue
        jobs.append(Job(
            title=row["title"], company=row["organization"], url=row["url"],
            location="US (remote)", is_remote=True, description=row.get("description_text") or "",
            source="The Jobs API", source_key="thejobsapi", posted_date=_parse_iso(row.get("posted_at")),
        ))
    return SourceResult(jobs=jobs, status="success" if jobs else "empty")
