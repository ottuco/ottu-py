from __future__ import annotations

import logging
from json import JSONDecodeError
from urllib.parse import urlparse

import httpx

from . import urls
from .mixins import ResponseMixin

logger = logging.getLogger("ottu-py")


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
        self._error_type: str | None = None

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
        # The type only: an exception message can quote request values.
        self._error_type = type(exc).__name__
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

    # Log lines never carry kwargs, bodies or headers: they hold card tokens and
    # customer data.

    def _log_request(self):
        logger.info("Sending %s request to %s", self._log_method, self._log_path)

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
        if self._error_type:
            # The status is the SDK's own, so do not say a response was received.
            logger.log(
                level,
                "Request %s %s failed with %s, returning %s",
                self._log_method,
                self._log_path,
                self._error_type,
                status,
            )
            return
        logger.log(
            level,
            "Received %s response from %s %s",
            status,
            self._log_method,
            self._log_path,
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
        response = self._process()
        self._log_response(response)
        return response
