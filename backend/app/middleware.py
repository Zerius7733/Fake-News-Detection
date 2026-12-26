"""Bounded request bodies and a process-local sliding-window rate limit."""

import math
import threading
import time
from collections import OrderedDict, deque

from .errors import error_response


class RateLimiter:
    def __init__(self, limit, window=60., clock=time.monotonic, max_clients=4096):
        self.limit, self.window, self.clock, self.max_clients = limit, window, clock, max_clients
        self._clients, self._lock = OrderedDict(), threading.Lock()

    def check(self, client):
        now = self.clock()
        with self._lock:
            times = self._clients.pop(client, deque())
            while times and times[0] <= now - self.window:
                times.popleft()
            self._clients[client] = times
            while len(self._clients) > self.max_clients:
                self._clients.popitem(last=False)
            if len(times) >= self.limit:
                return max(1, math.ceil(times[0] + self.window - now))
            times.append(now)
        return None


class RequestGuardMiddleware:
    def __init__(self, app, settings):
        self.app, self.settings = app, settings
        self.limiter = RateLimiter(settings.rate_limit_per_minute)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        declared = headers.get(b"content-length")
        if declared is not None:
            try:
                length = int(declared)
                if length < 0:
                    raise ValueError
            except ValueError:
                await error_response("invalid_request", "Invalid Content-Length header.", 400)(scope, receive, send)
                return
            if length > self.settings.max_request_bytes:
                await error_response("request_too_large", "Request body exceeds the configured byte limit.", 413)(scope, receive, send)
                return
        if scope["method"] == "POST" and scope["path"] == "/v1/analyze":
            content_type = headers.get(b"content-type", b"").split(b";", 1)[0].strip().lower()
            if content_type != b"application/json":
                await error_response("unsupported_media_type", "Use application/json for analysis requests.", 415)(scope, receive, send)
                return
            client = scope.get("client")
            retry = self.limiter.check(client[0] if client else "unknown")
            if retry:
                await error_response("rate_limited", "Analysis request limit reached; retry later.", 429,
                                     headers={"Retry-After": str(retry)})(scope, receive, send)
                return
        chunks, total = [], 0
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            if event["type"] != "http.request":
                continue
            body = event.get("body", b"")
            total += len(body)
            if total > self.settings.max_request_bytes:
                await error_response("request_too_large", "Request body exceeds the configured byte limit.", 413)(scope, receive, send)
                return
            chunks.append(body)
            if not event.get("more_body", False):
                break
        buffered, delivered = b"".join(chunks), False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": buffered, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
