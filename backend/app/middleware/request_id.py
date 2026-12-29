from uuid import UUID, uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.deps import proxy_authenticated
from app.config import Settings
from app.logging_config import request_id


def _correlation_id(headers: Headers, settings: Settings) -> str:
    supplied = headers.getlist("X-Request-ID")
    if len(supplied) == 1 and len(supplied[0]) == 36 and proxy_authenticated(headers, settings):
        try:
            parsed = UUID(supplied[0])
        except ValueError:
            pass
        else:
            if parsed.version == 4 and str(parsed) == supplied[0]:
                return supplied[0]
    return str(uuid4())


class RequestIDMiddleware:
    def __init__(self, app: ASGIApp, *, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation = _correlation_id(Headers(scope=scope), self.settings)
        scope.setdefault("state", {})["request_id"] = correlation
        previous = request_id.set(correlation)

        async def correlate_response(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = correlation
                if message["status"] >= 400:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, correlate_response)
        finally:
            request_id.reset(previous)
