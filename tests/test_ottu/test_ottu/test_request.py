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


def ottu_log_lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "ottu-py"]


@pytest.mark.parametrize("status_code", [200, 422, 500])
def test_log_lines_carry_no_request_data(httpx_mock, auth_api_key, caplog, status_code):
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
    assert ottu_log_lines(caplog) == [
        "Sending POST request to /any/path",
        f"Received {status_code} response from POST /any/path",
    ]


@pytest.mark.parametrize(
    ("error", "status_code"),
    [(httpx.ConnectError, 500), (httpx.ReadTimeout, 504), (ValueError, 500)],
)
def test_failed_request_log_names_the_error_type(
    mocker, auth_api_key, caplog, error, status_code
):
    mocker.patch("httpx._client.Client.request", side_effect=error(str(SENSITIVE)))
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.DEBUG, logger="ottu-py"):
        ottu.send_request(path="/any/path", method="POST", json=SENSITIVE)
    assert ottu_log_lines(caplog) == [
        "Sending POST request to /any/path",
        f"Request POST /any/path failed with {error.__name__}, returning {status_code}",
    ]


def test_card_delete_log_lines_mask_the_token(httpx_mock, auth_api_key, caplog):
    httpx_mock.add_response(status_code=204)
    ottu = Ottu(merchant_id="test.ottu.dev", auth=auth_api_key)
    with caplog.at_level(logging.DEBUG, logger="ottu-py"):
        ottu.cards.delete(token=SENSITIVE["token"], customer_id="cust-1")
    assert ottu_log_lines(caplog) == [
        "Sending DELETE request to /b/pbl/v2/card/***/",
        "Received 204 response from DELETE /b/pbl/v2/card/***/",
    ]
    # Only the log line is masked; the request still names the card.
    assert SENSITIVE["token"] in httpx_mock.get_request().url.path
