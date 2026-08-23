import json
from urllib.parse import urlencode

import websocket


class SignalKWebSocket:
    """Small send-only SignalK WebSocket client with handshake validation."""

    def __init__(
        self,
        host,
        port=3000,
        token=None,
        secure=False,
        connect_timeout=5.0,
    ):
        self.host = host
        self.port = port
        self.token = token
        self.secure = secure
        self.connect_timeout = connect_timeout
        self._ws = None
        self.hello = None

    @property
    def connected(self):
        return self._ws is not None and self._ws.connected

    @property
    def url(self):
        scheme = "wss" if self.secure else "ws"
        query = urlencode({"subscribe": "none"})
        return (
            f"{scheme}://{self.host}:{self.port}"
            f"/signalk/v1/stream?{query}"
        )

    def connect(self):
        self.close()

        headers = []
        if self.token:
            headers.append(f"Authorization: Bearer {self.token}")

        self._ws = websocket.create_connection(
            self.url,
            timeout=self.connect_timeout,
            header=headers,
        )

        try:
            raw = self._ws.recv()
            hello = json.loads(raw)
        except Exception:
            self.close()
            raise

        if not isinstance(hello, dict):
            self.close()
            raise RuntimeError(
                f"Expected SignalK hello object, received {hello!r}"
            )

        if "version" not in hello or "roles" not in hello:
            self.close()
            raise RuntimeError(
                f"Expected SignalK hello, received: {hello}"
            )

        self.hello = hello
        return hello

    def close(self):
        if self._ws is not None:
            try:
                self._ws.close()
            finally:
                self._ws = None
                self.hello = None

    def send(self, document):
        if not self.connected:
            raise RuntimeError("SignalK WebSocket is not connected")

        self._ws.send(
            json.dumps(document, separators=(",", ":"))
        )

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
