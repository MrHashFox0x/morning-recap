"""Shared HTTP client: every source goes through fetch()."""
import json
import time
import urllib.error
import urllib.request

# Yahoo and CNBC reject requests that have no User-Agent.
HEADERS = {"User-Agent": "Mozilla/5.0 (morning-recap)"}
RETRYABLE = {429, 500, 502, 503, 504}


def fetch(
    url: str,
    accept: str = "*/*",
    body: dict | None = None,
    timeout: float = 15,
    attempts: int = 3,
) -> str:
    """GET the URL, or POST the body as JSON when there is one."""
    headers = {**HEADERS, "Accept": accept}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            # A 403 or 404 will not fix itself, so only retry temporary failures.
            if error.code not in RETRYABLE or attempt == attempts:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == attempts:
                raise
        time.sleep(2 ** attempt)
    raise ValueError("attempts must be at least 1")
