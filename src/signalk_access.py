import json
import os
import time
import uuid
from pathlib import Path
from urllib import error, request


class SignalKAccess:
    """SignalK device access-request provisioning and credential storage."""

    def __init__(
        self,
        host,
        port=3000,
        secure=False,
        config_dir=None,
        description="SDM230 EV Energy Meter",
        poll_seconds=2.0,
        http_timeout=5.0,
    ):
        self.host = host
        self.port = port
        self.secure = secure
        self.description = description
        self.poll_seconds = poll_seconds
        self.http_timeout = http_timeout

        if config_dir is None:
            config_dir = Path.home() / ".config" / "sdm230-signalk"

        self.config_dir = Path(config_dir)
        self.client_id_path = self.config_dir / "client-id"
        self.token_path = self.config_dir / "token"

    @property
    def base_url(self):
        scheme = "https" if self.secure else "http"
        return f"{scheme}://{self.host}:{self.port}"

    def _ensure_config_dir(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.config_dir, 0o700)
        except OSError:
            pass

    def load_token(self):
        try:
            token = self.token_path.read_text().strip()
        except FileNotFoundError:
            return None
        return token or None

    def save_token(self, token):
        if not token:
            raise ValueError("Cannot save an empty SignalK token")
        self._ensure_config_dir()
        self.token_path.write_text(token + "\n")
        os.chmod(self.token_path, 0o600)

    def load_or_create_client_id(self):
        try:
            client_id = self.client_id_path.read_text().strip()
        except FileNotFoundError:
            client_id = ""

        if client_id:
            return client_id

        self._ensure_config_dir()
        client_id = str(uuid.uuid4())
        self.client_id_path.write_text(client_id + "\n")
        os.chmod(self.client_id_path, 0o600)
        return client_id

    def _json_request(self, method, url, body=None):
        data = None
        headers = {"Accept": "application/json"}

        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = request.Request(url, data=data, headers=headers, method=method)

        try:
            with request.urlopen(req, timeout=self.http_timeout) as response:
                raw = response.read().decode("utf-8")
                status = response.status
        except error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"SignalK access request HTTP {exc.code}: {raw}"
            ) from exc
        except error.URLError as exc:
            raise RuntimeError(
                f"SignalK access request failed: {exc.reason}"
            ) from exc

        if not raw:
            return status, {}

        try:
            return status, json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"SignalK returned non-JSON response: {raw!r}"
            ) from exc

    def request_access(self):
        client_id = self.load_or_create_client_id()
        status, document = self._json_request(
            "POST",
            f"{self.base_url}/signalk/v1/access/requests",
            {
                "clientId": client_id,
                "description": self.description,
            },
        )

        if status not in (200, 202):
            raise RuntimeError(
                f"Unexpected SignalK access-request status {status}"
            )

        href = document.get("href")
        state = document.get("state")
        if not href:
            raise RuntimeError(
                f"SignalK access response contains no href: {document}"
            )

        return client_id, state, href

    @staticmethod
    def _extract_token(document):
        access_request = document.get("accessRequest")
        if isinstance(access_request, dict):
            permission = access_request.get("permission")
            token = access_request.get("token")

            if permission == "DENIED":
                raise PermissionError("SignalK access request was denied")
            if token:
                return token

        if document.get("permission") == "DENIED":
            raise PermissionError("SignalK access request was denied")

        return document.get("token")

    def wait_for_approval(self, href, on_pending=None):
        if href.startswith("http://") or href.startswith("https://"):
            url = href
        else:
            if not href.startswith("/"):
                href = "/" + href
            url = self.base_url + href

        pending_reported = False

        while True:
            _, document = self._json_request("GET", url)

            token = self._extract_token(document)
            if token:
                self.save_token(token)
                return token

            state = document.get("state")
            if state == "COMPLETED":
                raise RuntimeError(
                    "SignalK access request completed without a token: "
                    f"{document}"
                )

            if on_pending and not pending_reported:
                on_pending()
                pending_reported = True

            time.sleep(self.poll_seconds)

    def provision(self, on_requested=None, on_pending=None, on_approved=None):
        token = self.load_token()
        if token:
            return token, False

        client_id, state, href = self.request_access()
        if on_requested:
            on_requested(client_id, state, href)

        token = self.wait_for_approval(href, on_pending=on_pending)

        if on_approved:
            on_approved()

        return token, True
