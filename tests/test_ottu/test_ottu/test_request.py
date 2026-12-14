import logging

import httpx
import pytest

from ottu import Ottu


class TestRequest:
    def test_process_response_json(self, httpx_mock, auth_basic):
        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=200,
            json={"message": "success"},
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_basic)
        response = ottu.send_request(path="/any/path", method="GET")
        expected_response = {
            "endpoint": "/any/path",
            "error": {},
            "response": {"message": "success"},
            "status_code": 200,
            "success": True,
        }
        assert response.as_dict() == expected_response

    def test_process_response_text(self, httpx_mock, auth_basic):
        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=200,
            text="this is text",
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_basic)
        response = ottu.send_request(path="/any/path", method="GET")
        expected_response = {
            "endpoint": "/any/path",
            "error": {},
            "response": {"detail": "this is text"},
            "status_code": 200,
            "success": True,
        }
        assert response.as_dict() == expected_response

    def test_process_httpx_error(self, mocker, auth_api_key):
        mocker.patch(
            "httpx._client.Client.request",
            side_effect=httpx.HTTPError("error"),
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
        response = ottu.send_request(path="/any/path", method="GET")
        expected_response = {
            "endpoint": "/any/path",
            "error": {"detail": "error"},
            "response": {},
            "status_code": 500,
            "success": False,
        }
        assert response.as_dict() == expected_response

    @pytest.mark.parametrize(
        "exc, status_code",
        [
            (httpx.ConnectTimeout("timed out"), 504),
            (httpx.ReadTimeout("timed out"), 504),
            (httpx.WriteTimeout("timed out"), 504),
            (httpx.PoolTimeout("timed out"), 504),
            (httpx.ConnectError("refused"), 500),
        ],
    )
    def test_process_httpx_error_codes(self, mocker, auth_api_key, exc, status_code):
        mocker.patch("httpx._client.Client.request", side_effect=exc)
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
        response = ottu.send_request(path="/any/path", method="GET")
        expected_response = {
            "endpoint": "/any/path",
            "error": {"detail": str(exc)},
            "response": {},
            "status_code": status_code,
            "success": False,
        }
        assert response.as_dict() == expected_response

    def test_process_any_error(self, mocker, auth_api_key):
        mocker.patch("httpx._client.Client.request", side_effect=Exception("error"))
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
        response = ottu.send_request(path="/any/path", method="GET")
        expected_response = {
            "endpoint": "/any/path",
            "error": {"detail": "error"},
            "response": {},
            "status_code": 500,
            "success": False,
        }
        assert response.as_dict() == expected_response

    @pytest.mark.parametrize(
        ("status_code", "level"),
        [
            (400, logging.WARNING),
            (404, logging.WARNING),
            (422, logging.WARNING),
            (429, logging.WARNING),
            (401, logging.ERROR),
            (403, logging.ERROR),
            (407, logging.ERROR),
            (408, logging.ERROR),
            (500, logging.ERROR),
            (502, logging.ERROR),
        ],
    )
    def test_non_2xx_log_level(
        self, httpx_mock, auth_basic, caplog, status_code, level
    ):
        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=status_code,
            json={"detail": "error"},
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_basic)
        with caplog.at_level(logging.INFO, logger="ottu-py"):
            ottu.send_request(path="/any/path", method="GET")
        levels = [r.levelno for r in caplog.records if r.levelno >= logging.WARNING]
        assert levels == [level]

    def test_transport_error_logs_error(self, mocker, auth_api_key, caplog):
        mocker.patch(
            "httpx._client.Client.request", side_effect=httpx.HTTPError("error")
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
        with caplog.at_level(logging.INFO, logger="ottu-py"):
            ottu.send_request(path="/any/path", method="GET")
        levels = [r.levelno for r in caplog.records if r.levelno >= logging.WARNING]
        assert levels == [logging.ERROR]

    def test_default_timeout(self, httpx_mock, auth_api_key):
        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=200,
            json={"message": "success"},
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
        ottu.send_request(path="/any/path", method="GET")
        request = httpx_mock.get_request()
        timeout = request.extensions.get("timeout", {})
        assert timeout == {"connect": 30, "pool": 30, "read": 30, "write": 30}

    def test_dynamic_timeout_via_constructor(self, httpx_mock, auth_api_key):
        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=200,
            json={"message": "success"},
        )
        ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key, timeout=23)
        ottu.send_request(path="/any/path", method="GET")
        request = httpx_mock.get_request()
        timeout = request.extensions.get("timeout", {})
        assert timeout == {"connect": 23, "pool": 23, "read": 23, "write": 23}

    def test_dynamic_timeout_via_cls_var(self, httpx_mock, auth_api_key):
        class CustomOttu(Ottu):
            default_timeout = 12

        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=200,
            json={"message": "success"},
        )
        ottu = CustomOttu(merchant_id="test.ottu.dev", auth=auth_api_key)
        ottu.send_request(path="/any/path", method="GET")
        request = httpx_mock.get_request()
        timeout = request.extensions.get("timeout", {})
        assert timeout == {"connect": 12, "pool": 12, "read": 12, "write": 12}

    def test_timeout_all_in_one(self, httpx_mock, auth_api_key):
        class CustomOttu(Ottu):
            default_timeout = 12

        httpx_mock.add_response(
            url="https://test.ottu.dev/any/path",
            method="GET",
            status_code=200,
            json={"message": "success"},
        )
        ottu = CustomOttu(merchant_id="test.ottu.dev", auth=auth_api_key, timeout=22)
        ottu.send_request(path="/any/path", method="GET")
        request = httpx_mock.get_request()
        timeout = request.extensions.get("timeout", {})
        assert timeout == {"connect": 22, "pool": 22, "read": 22, "write": 22}


SENSITIVE = {
    "token": "test-token-not-sensitive",
    "customer_email": "jane.roe@example.com",
    "customer_phone": "+96550000000",
    "customer_first_name": "Janelle",
}


@pytest.fixture
def frozen_clock(mocker):
    mocker.patch("ottu.request.monotonic_ns", return_value=0)


def ottu_log_lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "ottu-py"]


@pytest.mark.parametrize("status_code", [200, 422, 500])
def test_log_lines_carry_no_request_data(
    httpx_mock, auth_api_key, caplog, frozen_clock, status_code
):
    # The reply echoes the request, as an API validation error can.
    httpx_mock.add_response(status_code=status_code, json=SENSITIVE)
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.DEBUG, logger="ottu-py"):
        ottu.send_request(
            path="/any/path",
            method="POST",
            json=SENSITIVE,
            params=SENSITIVE,
            headers={"X-Customer": SENSITIVE["customer_email"]},
        )
    # An error reply names the fields it rejects; the values stay out.
    names = (
        ""
        if status_code == 200
        else " error_fields=customer_email,customer_first_name,customer_phone,token"
    )
    assert ottu_log_lines(caplog) == [
        "Sending POST request to test.ottu.dev/any/path",
        f"Received {status_code} response "
        f"from POST test.ottu.dev/any/path in 0 ms{names}",
    ]
    # The extra fields are as clean as the message.
    attached = repr([r.__dict__ for r in caplog.records if r.name == "ottu-py"])
    for value in SENSITIVE.values():
        assert value not in attached


@pytest.mark.parametrize(
    ("error", "status_code", "reason"),
    [
        (httpx.ConnectError, 500, "connection_error"),
        (httpx.ReadTimeout, 504, "timeout"),
        (httpx.TooManyRedirects, 500, "request_error"),
        (ValueError, 500, "unexpected_error"),
    ],
)
def test_failed_request_log_names_the_error_type(
    mocker, auth_api_key, caplog, frozen_clock, error, status_code, reason
):
    mocker.patch("httpx._client.Client.request", side_effect=error(str(SENSITIVE)))
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.DEBUG, logger="ottu-py"):
        ottu.send_request(path="/any/path", method="POST", json=SENSITIVE)
    assert ottu_log_lines(caplog) == [
        "Sending POST request to test.ottu.dev/any/path",
        f"Request POST test.ottu.dev/any/path failed with {error.__name__} "
        f"after 0 ms, returning {status_code}",
    ]
    assert caplog.records[-1].ecs_event["reason"] == reason


def test_card_delete_log_lines_mask_the_token(
    httpx_mock, auth_api_key, caplog, frozen_clock
):
    httpx_mock.add_response(status_code=204)
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.DEBUG, logger="ottu-py"):
        ottu.cards.delete(token=SENSITIVE["token"], customer_id="cust-1")
    assert ottu_log_lines(caplog) == [
        "Sending DELETE request to test.ottu.dev/b/pbl/v2/card/***/",
        "Received 204 response from DELETE test.ottu.dev/b/pbl/v2/card/***/ in 0 ms",
    ]
    # Only the log line is masked; the request still names the card.
    assert SENSITIVE["token"] in httpx_mock.get_request().url.path


def test_duration_is_logged_in_the_line_and_in_the_fields(
    mocker, httpx_mock, auth_api_key, caplog
):
    mocker.patch("ottu.request.monotonic_ns", side_effect=[0, 12_000_000])
    httpx_mock.add_response(status_code=200, json={})
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.INFO, logger="ottu-py"):
        ottu.send_request(path="/any/path", method="GET")
    record = caplog.records[-1]
    assert (
        record.getMessage()
        == "Received 200 response from GET test.ottu.dev/any/path in 12 ms"
    )
    assert record.ecs_event == {
        "action": "net.response_received",
        "outcome": "success",
        "duration": 12_000_000,
    }
    assert record.http == {
        "request": {"method": "GET"},
        "response": {"status_code": 200},
    }
    assert record.url == {"domain": "test.ottu.dev", "path": "/any/path"}
    assert record.funcName == "_log_response"


@pytest.mark.parametrize(
    ("sent", "reply", "session_id"),
    [
        ({"session_id": "abc123"}, {}, "abc123"),
        ({}, {"session_id": "def456"}, "def456"),
        # Anything that is not a plain identifier is left out.
        ({"session_id": "abc 123\nforged"}, {}, None),
    ],
)
def test_log_line_names_the_session(
    httpx_mock, auth_api_key, caplog, frozen_clock, sent, reply, session_id
):
    httpx_mock.add_response(status_code=200, json=reply)
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.INFO, logger="ottu-py"):
        ottu.send_request(path="/any/path", method="POST", json=sent)
    suffix = f" session_id={session_id}" if session_id else ""
    assert ottu_log_lines(caplog)[-1] == (
        f"Received 200 response from POST test.ottu.dev/any/path in 0 ms{suffix}"
    )


def test_error_reply_logs_field_names_that_are_plain_identifiers(
    httpx_mock, auth_api_key, caplog, frozen_clock
):
    httpx_mock.add_response(
        status_code=400,
        json={"amount": ["x"], "detail": "x", "jane.roe@example.com": ["x"]},
    )
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.INFO, logger="ottu-py"):
        ottu.send_request(path="/any/path", method="POST", json={})
    record = caplog.records[-1]
    assert record.getMessage().endswith(" in 0 ms error_fields=amount")
    # No labels: a library must not replace the app's own.
    assert not hasattr(record, "labels")
    assert record.ecs_event["action"] == "net.request_failed"
    assert record.ecs_event["reason"] == "http_client_error"
    assert record.error == {"type": "HTTPStatusError"}


def test_a_field_name_the_app_already_uses_does_not_fail_the_request(
    httpx_mock, auth_api_key, caplog, frozen_clock
):
    original = logging.getLogRecordFactory()

    def factory(*args, **kwargs):
        record = original(*args, **kwargs)
        record.url = "set by the app"
        return record

    httpx_mock.add_response(status_code=200, json={})
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    logging.setLogRecordFactory(factory)
    try:
        with caplog.at_level(logging.INFO, logger="ottu-py"):
            response = ottu.send_request(path="/any/path", method="GET")
    finally:
        logging.setLogRecordFactory(original)
    assert response.success
    assert ottu_log_lines(caplog) == [
        "Sending GET request to test.ottu.dev/any/path",
        "Received 200 response from GET test.ottu.dev/any/path in 0 ms",
    ]
