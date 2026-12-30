from collections.abc import Callable, Mapping

from starlette._utils import get_route_path
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from .activity import OpenTelemetryObserver
from .events import ContactEvent
from .operation import Operation
from .response import ObservedResponse
from .route_trace import RouteTrace

type RouteStart = Callable[[Request, RouteTrace], None]


class RequestOperationMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        telemetry: OpenTelemetryObserver,
        operation_name: str,
        operations: Mapping[tuple[str, str], tuple[str, RouteStart | None]],
    ) -> None:
        self._app = app
        self._telemetry = telemetry
        self._operation_name = operation_name
        self._operations = operations

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self._app(scope, receive, send)
        path = get_route_path(scope)
        operation = self._operations.get((scope["method"], path))
        with self._telemetry.start_operation(self._operation_name) as request:
            request.set_attribute("http.request.method", scope["method"])
            if operation is None:
                return await self._dispatch(scope, receive, send, request)
            name, on_start = operation
            request.set_attribute("url.path", path)
            with self._telemetry.start_child_operation(request, name) as route:
                route.set_attribute("http.request.method", scope["method"])
                trace = RouteTrace(self._telemetry, request, route)
                with trace.activate():
                    if on_start:
                        on_start(Request(scope), trace)
                    await self._dispatch(scope, receive, send, request, route)

    async def _dispatch(
        self, scope: Scope, receive: Receive, send: Send, *operations: Operation
    ) -> None:
        ContactEvent.record("api.received")
        response = ObservedResponse(send)
        try:
            await self._app(scope, receive, response.send)
        finally:
            response.finish(*operations, disconnected=scope.get("contact.disconnected", False))
