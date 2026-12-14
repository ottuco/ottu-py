# Changelog

## 3.2.0 — December 14, 2026

- Task #160122: log lines on the `ottu-py` logger no longer contain request data. No request arguments, bodies, headers, query string or error body, at any level.
  - Lines carry the method, host, URL path, status and duration. A request about a payment session also carries `session_id`.
  - A rejected request lists the names of the fields in the error reply, never their values. The error body is still returned to your code in `error`.
  - A request that fails in transport or inside the SDK names the exception type, never its message.
  - The saved-card token in the card delete path is logged as `***`. The Django webhook view logs only `session_id` and `order_no`.
  - Each record also carries `ecs_event`, `http` and `url` fields, plus `error` on a failure, for structured log handlers. Nothing new to install: this is standard `logging`.
  - Log levels are unchanged. If you search or filter logs by the old message text, update it. Error tools that group by message template now group these lines together.
  - The HTTP library's own `httpx` logger still writes the full URL at `INFO`, including the query string and, for a card delete, the token. Set the `httpx` logger to `WARNING` if that matters to you.

---

## 3.1.0 — December 4, 2026

- Task #162388, Task #161439: the `django` extra now allows Django 4.2 to 6.x (`django>=4.2,<7`), up from `<4.3`. Projects on Django 5.2 LTS, 6.0 and 6.1 can install `ottu-py[django]`. CI tests Django 4.2, 5.2, 6.0 and 6.1. The SDK code is unchanged.
- Task #161438: releases build in a job with no credentials and publish from the `pypi` GitHub environment. Uploads use PyPI Trusted Publishing after a reviewer approves; no PyPI token is stored. Every GitHub Action is pinned to a commit SHA.
- Test dependencies: pytest 9.0.3 and pytest-httpx 0.36.2 (supersedes Dependabot PR 26).

---

## 3.0.0 — November 5, 2026

- Task #160605: Breaking: `OttuEvent` reads the final v3 envelope (#160599). The key `type` is now `event`
  (`OttuEvent.type` is removed), and `initiator` is read into `Actor(kind, id, first_name, last_name, email)`.
  The `OttuEvent(...)` constructor now requires `initiator`, placed before `data`.
  New public dataclasses: `PaymentEvent`, `SubscriptionObject`, `PaymentCard`, `Connector`, `Totals` and `Cancellation`.
  `data` is the object itself, no longer keyed by resource (`data.payment`, `data.operation`).
  `OttuEvent.payment` and `OttuEvent.subscription` give typed access, with `connector`, `totals` and `card`.
  Unknown keys in `data` are kept, and missing keys read as `None`. Signature verification is unchanged.

---

## 2.1.0 — November 3, 2026

- Task #160605: added `OttuEvent.from_dict`, a typed reader for Connect v3 webhook events (`id`, `type`, `created`, `version`, `is_sandbox`, `merchant_id`, `data`). It raises `InvalidOttuEvent` (a `ValueError`) for any body that is not a version 3 envelope. Unknown event types are accepted. Blank `id`, `type` and `merchant_id` values are rejected. Formats 1 and 2 and the existing verifiers are unchanged.

---

## 2.0.0 — October 30, 2026

- Task #154780: Breaking: removed `calculate_subscription_hmac_signature`; `verify_signature` accepts the documented 18-field recipe only. It returns `False` instead of raising for a non-`str` or non-ASCII `signature` and for a lone surrogate in a signed value. It and `verify_ottu_signature_raw` also return `False` for an empty or non-`str` `webhook_key` (an empty key used to verify an attacker-signed payload).
- Task #160605: added `verify_ottu_signature_raw`, which verifies the `Ottu-Signature: t=<unix>,v2=<hex>` header: HMAC-SHA256 over `t.` plus the exact raw request body.
- Fix #160462: httpx timeouts (connect, read, write, pool) now return `status_code=504` instead of `500`. Other httpx errors and unknown errors still return `500`.

---

## 1.10.2 — October 30, 2026

- Fix #160703: ordinary 4xx responses are logged at `WARNING` instead of `ERROR`, so expected answers (for example PSQ "no payment attempts") no longer become Sentry issues. Auth failures (401/403/407), request timeouts (408), 5xx and transport errors stay at `ERROR`.

---

## 1.10.1 — June 12, 2026

- Task #155509: Update README for PSQ + subscription HMAC verification (v1.9.0, v1.10.0)

---

## 1.10.0 — June 12, 2026

- Feature #154718: Add subscription HMAC verification with backward-compatible dual-scheme `verify_signature`
- Fix #154780: Webhook HMAC skip guard, null-signature crash, and test gaps

---

## 1.9.0 — May 6, 2026

- Feature #153453: Add Payment Status Query (PSQ) support — POST /b/pbl/v2/inquiry/

---

## [Dev]

## [1.7.0] - 2025-06-23
- Added async support

## [1.6.0] - 2025-05-20
- Remove `X-Service-ID` from `KeycloakPasswordAuth`.
- Added new auth classes for more generic usage (`BasicAuthorizationHeaderAuth` and `TokenAuth`).

## [1.5.1] - 2025-02-17
- Fixed `PaymentMethod.__init__() got an unexpected keyword argument 'icons'` error.

## [1.5.0] - 2024-08-16
- Added option to set `timeout` on all requests made by the SDK.

## [1.4.0] - 2024-04-02
- Added option to send dynamic parameters to session update (`Session.update(...)`)

## [1.4.0] - 2024-04-02
- Added option to send dynamic parameters to the Checkout API. The affected methods are:
  - `Ottu.checkout(...)`
  - `Ottu.checkout_autoflow(...)` (via `checkout_extra_args` parameter)
  - `Ottu.auto_debit_autoflow(...)` (via `checkout_extra_args` parameter)
- A new parameter `include_sdk_setup_preload` added new parameter to the Checkout API
- Removed positional arguments from following methods:
  - `Ottu.checkout(...)`
  - `Ottu.Session.update(...)`
  - `Ottu.checkout_autoflow(...)`
  - `Ottu.auto_debit_autoflow(...)`

## [1.3.0] - 2024-03-14
- Remove irrelevant `customer_id` check from checkout API
- Loosen `httpx` dependency (now supports `httpx>=0.25.0`)

## [1.2.0] - 2024-03-04
- Set default value of `operation` parameter to `None` in `Ottu.get_payment_methods(...)` method (Earlier it was `"purchase"`).
- Removed following Django settings in favor of [`OTTU_AUTH`](/README.md#authentication-settings)
  - `OTTU_AUTH_USERNAME`
  - `OTTU_AUTH_PASSWORD`
  - `OTTU_AUTH_API_KEY`

## [1.1.1] - 2024-02-28
- Updated `Django` dependency to `<4.3` to fix compatibility issues.

## [1.1.0] - 2024-02-09

### Added
- New authentication classes (`KeycloakPasswordAuth` and `KeycloakClientAuth`).
- New method `Ottu.get_payment_methods(...)` to get available payment methods.

## [1.0.0] - 2023-12-11

### Added
- Initial release of `ottu-py` wth core APIs.
- Django integration with `ottu-py`.
- GitHub Actions workflow for automated testing and PyPI deployment.
- Pre-commit hooks configuration for code formatting and linting.
