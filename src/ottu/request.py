from __future__ import annotations

import logging
import re
from json import JSONDecodeError
from time import monotonic_ns
from urllib.parse import urlparse

import httpx

from . import urls
from .mixins import ResponseMixin

logger = logging.getLogger("ottu-py")

# Both values come from outside the SDK, so only plain identifiers are logged.
_SESSION_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_FIELD_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


def _log(level: int, message: str, *args, extra: dict) -> None:
    # stacklevel=2: the record names the method that logged, not this helper.
    try:
        logger.log(level, message, *args, extra=extra, stacklevel=2)
    except KeyError as err:
        # The app's LogRecord factory already sets one of these names. Logging must
        # never fail a payment call, so keep the line and drop the fields.
        if "Attempt to overwrite" not in str(err):
            raise
        logger.log(level, message, *args, stacklevel=2)


class OttuPYResponse(ResponseMixin):
    pass


class BaseRequestResponseHandler:
    """Base class for shared functionality between sync and async handlers."""

    def __init__(
        self,
        session: httpx.Client | httpx.AsyncClient,
        method: str,
        url: str,
        **kwargs,
    ):
        self.session = session
        self.method = method
        self.url = url
        self.kwargs = kwargs
        # Set when the request raises, and read again by the log line.
        self._error: Exception | None = None
        self._duration_ns = 0

    @property
    def path(self) -> str:
        """
        The path of the request.
        """
        return urlparse(self.url).path

    def _process_response(self, response: httpx.Response) -> dict:
        if response.status_code == 204:
            return {}

        try:
            result = response.json()
        except JSONDecodeError:
            result = {"detail": response.text}
        return result

    def parse_success_response(
        self,
        httpx_response: httpx.Response,
        parsed_response: dict,
    ) -> OttuPYResponse:
        return OttuPYResponse(
            success=True,
            status_code=httpx_response.status_code,
            endpoint=self.path,
            response=parsed_response,
            error={},
        )

    def parse_non_2xx_error_response(
        self,
        httpx_response: httpx.Response,
        parsed_response: dict,
    ) -> OttuPYResponse:
        return OttuPYResponse(
            success=False,
            status_code=httpx_response.status_code,
            endpoint=self.path,
            response={},
            error=parsed_response,
        )

    def process_response(self, response: httpx.Response) -> OttuPYResponse:
        parsed_response = self._process_response(response)
        if 200 <= response.status_code <= 299:
            return self.parse_success_response(
                httpx_response=response,
                parsed_response=parsed_response,
            )
        return self.parse_non_2xx_error_response(
            httpx_response=response,
            parsed_response=parsed_response,
        )

    def process_unknown_error(self, exc: Exception) -> OttuPYResponse:
        return self._parse_error(exc)

    def process_httpx_error(self, exc: httpx.HTTPError) -> OttuPYResponse:
        # 504, not 408: callers treat 4xx as permanent and 5xx as retryable.
        status_code = 504 if isinstance(exc, httpx.TimeoutException) else 500
        return self._parse_error(exc, status_code=status_code)

    def _parse_error(self, exc: Exception, status_code: int = 500) -> OttuPYResponse:
        self._error = exc
        return OttuPYResponse(
            success=False,
            status_code=status_code,
            endpoint=self.path,
            response={},
            error={"detail": str(exc)},
        )

    @property
    def _log_path(self) -> str:
        # Deleting a card puts the saved-card token in the path.
        head, prefix, token = self.path.partition(urls.USER_CARDS)
        return f"{head}{prefix}***/" if token else self.path

    @property
    def _log_method(self) -> str:
        # The SDK passes an HTTPMethod enum; log "POST", not "HTTPMethod.POST".
        return getattr(self.method, "value", self.method)

    @property
    def _log_host(self) -> str:
        return urlparse(self.url).hostname or ""

    @property
    def _log_target(self) -> str:
        # Host and path: it says which server failed. Never the query string.
        return f"{self._log_host}{self._log_path}"

    def _session_id(self, response: OttuPYResponse) -> str | None:
        sources = (
            self.kwargs.get("json"),
            self.kwargs.get("data"),
            response.response,
        )
        for source in sources:
            value = source.get("session_id") if isinstance(source, dict) else None
            if isinstance(value, str) and _SESSION_ID.fullmatch(value):
                return value
        return None

    @staticmethod
    def _error_fields(response: OttuPYResponse) -> list[str]:
        """
        The names of the fields an error reply complains about, never their values.
        """
        if not isinstance(response.error, dict):
            return []
        names = (
            name
            for name in response.error
            # "detail" is the generic message key, not a field.
            if name != "detail" and _FIELD_NAME.fullmatch(str(name))
        )
        return sorted(names)[:10]

    def _failure_reason(self, status: int) -> str:
        if self._error is None:
            return "http_client_error" if status < 500 else "http_server_error"
        if isinstance(self._error, httpx.TimeoutException):
            return "timeout"
        if isinstance(self._error, httpx.TransportError):
            return "connection_error"
        if isinstance(self._error, httpx.HTTPError):
            return "request_error"
        return "unexpected_error"

    def _log_fields(self, action: str, **event) -> dict:
        # "ecs_event", not "event": some log processors keep the message in "event".
        return {
            "ecs_event": {"action": action, **event},
            "http": {"request": {"method": self._log_method}},
            "url": {"domain": self._log_host, "path": self._log_path},
        }

    # Log lines never carry kwargs, bodies or headers: they hold card tokens and
    # customer data.

    def _log_request(self):
        _log(
            logging.INFO,
            "Sending %s request to %s",
            self._log_method,
            self._log_target,
            extra=self._log_fields("net.request_sent"),
        )

    def _log_response(self, response: OttuPYResponse):
        status = response.status_code
        # A 4xx is the server's answer about this request (e.g. PSQ "no payment
        # attempts"); the caller decides whether it is a failure. Auth failures
        # (401/403/407), request timeouts (408), 5xx and transport errors (which
        # arrive as 5xx) mean something is broken.
        if response.success:
            level = logging.INFO
        elif 400 <= status < 500 and status not in (401, 403, 407, 408):
            level = logging.WARNING
        else:
            level = logging.ERROR

        fields = self._log_fields(
            "net.response_received" if response.success else "net.request_failed",
            outcome="success" if response.success else "failure",
            duration=self._duration_ns,
        )
        context = ""
        if session_id := self._session_id(response):
            context = f" session_id={session_id}"
        if not response.success:
            fields["ecs_event"]["reason"] = self._failure_reason(status)
            fields["error"] = {"type": "HTTPStatusError"}
            if error_fields := self._error_fields(response):
                context += f" error_fields={','.join(error_fields)}"
        duration_ms = self._duration_ns // 1_000_000

        if self._error is not None:
            # The type only: an exception message can quote request values. The
            # status is the SDK's own, so do not say a response was received.
            error_type = type(self._error).__name__
            fields["error"] = {"type": error_type}
            _log(
                level,
                "Request %s %s failed with %s after %d ms, returning %s%s",
                self._log_method,
                self._log_target,
                error_type,
                duration_ms,
                status,
                context,
                extra=fields,
            )
            return
        fields["http"]["response"] = {"status_code": status}
        _log(
            level,
            "Received %s response from %s %s in %d ms%s",
            status,
            self._log_method,
            self._log_target,
            duration_ms,
            context,
            extra=fields,
        )


class RequestResponseHandler(BaseRequestResponseHandler):
    """Synchronous request handler."""

    def __init__(self, session: httpx.Client, method: str, url: str, **kwargs):
        super().__init__(session, method, url, **kwargs)
        self.session: httpx.Client = session

    def _process(self) -> OttuPYResponse:
        try:
            self._log_request()
            response = self.session.request(
                method=self.method,
                url=self.url,
                **self.kwargs,
            )
            return self.process_response(response)
        except httpx.HTTPError as exc:
            return self.process_httpx_error(exc)
        except Exception as exc:
            return self.process_unknown_error(exc)

    def process(self) -> OttuPYResponse:
        started = monotonic_ns()
        response = self._process()
        self._duration_ns = monotonic_ns() - started
        self._log_response(response)
        return response
