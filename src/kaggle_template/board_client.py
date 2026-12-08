import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Access credentials belong only to the configured origin.
        return None


def request_board(
    path: str,
    *,
    body: dict | None = None,
    allow_missing: bool = False,
    precondition: tuple[str, str] | None = None,
) -> dict | None:
    base = urlsplit(os.getenv("KAGGLE_BOARD_URL", ""))
    local = base.hostname in {"127.0.0.1", "localhost", "::1"}
    if (
        not base.hostname
        or (base.scheme != "https" and not (base.scheme == "http" and local))
        or base.username is not None
        or base.path not in {"", "/"}
        or base.query
        or base.fragment
    ):
        raise ValueError("set KAGGLE_BOARD_URL to an HTTPS origin or a local development URL")

    headers = {"Accept": "application/json"}
    client_id = os.getenv("CF_ACCESS_CLIENT_ID")
    client_secret = os.getenv("CF_ACCESS_CLIENT_SECRET")
    if not local or client_id or client_secret:
        if not client_id or not client_secret:
            raise ValueError("set CF_ACCESS_CLIENT_ID and CF_ACCESS_CLIENT_SECRET")
        headers.update({"CF-Access-Client-Id": client_id, "CF-Access-Client-Secret": client_secret})
    payload = None
    if body is not None:
        token = os.getenv("KAGGLE_BOARD_WRITE_TOKEN")
        if not token:
            raise ValueError("set KAGGLE_BOARD_WRITE_TOKEN for updates")
        headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        if precondition:
            headers[precondition[0]] = precondition[1]
        payload = json.dumps(body, ensure_ascii=False).encode()

    request = Request(
        base.geturl().rstrip("/") + "/api/v1/" + path,
        headers=headers,
        data=payload,
        method="PUT" if body is not None else "GET",
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            if response.headers.get_content_type() != "application/json":
                raise ValueError("Board API returned a non-JSON response")
            return json.load(response)
    except HTTPError as error:
        if allow_missing and error.code == 404:
            return None
        if error.code == 412:
            raise ValueError(
                "Card changed. Read its current revision and review the next action before retrying."
            ) from error
        raise ValueError(f"Board API returned HTTP {error.code}") from error
    except (URLError, TimeoutError) as error:
        raise ValueError("Could not reach the Board API") from error
