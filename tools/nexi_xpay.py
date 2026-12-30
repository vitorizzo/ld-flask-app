from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
from typing import Any
from urllib.parse import quote, urlencode
from uuid import uuid4

import requests
from flask import current_app


SANDBOX_BASE_URL = "https://xpaysandbox.nexigroup.com/api/phoenix-0.0/psp/api"
PRODUCTION_BASE_URL = "https://xpay.nexigroup.com/api/phoenix-0.0/psp/api"
CLASSIC_SANDBOX_URL = "https://int-ecommerce.nexi.it/ecomm/ecomm/DispatcherServlet"
CLASSIC_PRODUCTION_URL = "https://ecommerce.nexi.it/ecomm/ecomm/DispatcherServlet"
CLASSIC_PAYBYLINK_SANDBOX_URL = "https://int-ecommerce.nexi.it/ecomm/ecomm/OffLineServlet"
CLASSIC_PAYBYLINK_PRODUCTION_URL = "https://ecommerce.nexi.it/ecomm/ecomm/OffLineServlet"
PAYMAIL_SANDBOX_URL = "https://int-ecommerce.nexi.it/ecomm/api/bo/richiestaPayMail"
PAYMAIL_PRODUCTION_URL = "https://ecommerce.nexi.it/ecomm/api/bo/richiestaPayMail"


def _normalize_environment(value: str | None) -> str:
    normalized = str(value or "sandbox").strip().lower()
    return "production" if normalized in {"production", "prod", "produzione", "live", "pro"} else "sandbox"


class NexiXPayError(RuntimeError):
    """Errore sicuro da mostrare all'utente senza esporre credenziali o payload sensibili."""


class NexiXPayUncertainError(NexiXPayError):
    """La richiesta potrebbe essere stata acquisita dal provider: non e' sicuro ripeterla."""


@dataclass(frozen=True)
class HostedPaymentPageResult:
    hosted_page: str
    security_token: str


@dataclass(frozen=True)
class PayByLinkResult:
    link_id: str
    payment_url: str
    security_token: str
    expiration_date: str | None
    status: str | None


@dataclass(frozen=True)
class ClassicPayMailResult:
    operation_id: str
    payment_url: str
    timestamp: str


class NexiXPayClassic:
    """Firma e valida il flusso redirect XPay/Pagamento Semplice."""

    def __init__(self, alias: str, mac_key: str, environment: str = "sandbox"):
        self.alias = str(alias or "").strip()
        self.mac_key = str(mac_key or "").strip()
        self.environment = _normalize_environment(environment)
        self.endpoint = CLASSIC_PRODUCTION_URL if self.environment == "production" else CLASSIC_SANDBOX_URL
        if not self.alias or not self.mac_key:
            raise NexiXPayError("Nexi XPay non e' configurato: mancano Alias o chiave MAC.")

    @classmethod
    def from_app(cls):
        return cls(
            alias=current_app.config.get("NEXI_XPAY_ALIAS"),
            mac_key=current_app.config.get("NEXI_XPAY_MAC_KEY"),
            environment=current_app.config.get("NEXI_XPAY_ENVIRONMENT", "sandbox"),
        )

    @staticmethod
    def _sha1(value: str) -> str:
        return hashlib.sha1(value.encode("utf-8")).hexdigest()

    def request_mac(self, order_id: str, currency: str, amount: str) -> str:
        message = f"codTrans={order_id}divisa={currency}importo={amount}{self.mac_key}"
        return self._sha1(message)

    def response_mac(self, values: dict[str, Any]) -> str:
        message = (
            f"codTrans={values.get('codTrans', '')}"
            f"esito={values.get('esito', '')}"
            f"importo={values.get('importo', '')}"
            f"divisa={values.get('divisa', '')}"
            f"data={values.get('data', '')}"
            f"orario={values.get('orario', '')}"
            f"codAut={values.get('codAut', '')}"
            f"{self.mac_key}"
        )
        return self._sha1(message)

    def verify_response(self, values: dict[str, Any]) -> bool:
        supplied = str(values.get("mac") or "").strip().lower()
        return bool(supplied) and hmac.compare_digest(supplied, self.response_mac(values).lower())

    def request_paymail(self, *, order_id: str, amount: str, result_url: str,
                        timeout_hours: int = 24, additional_params: dict[str, str] | None = None,
                        session=None) -> ClassicPayMailResult:
        """Richiede un link Pay-by-Link tramite l'API Back Office PayMail."""
        import time

        timestamp = str(int(time.time() * 1000))
        mac = self._sha1(
            f"apiKey={self.alias}codiceTransazione={order_id}"
            f"importo={amount}timeStamp={timestamp}{self.mac_key}"
        )
        payload = {
            "apiKey": self.alias,
            "codiceTransazione": str(order_id),
            "importo": str(amount),
            "timeStamp": timestamp,
            "mac": mac,
            "timeout": int(timeout_hours),
            "url": str(result_url),
        }
        if additional_params:
            payload["parametriAggiuntivi"] = {str(k): str(v) for k, v in additional_params.items()}
        endpoint = PAYMAIL_PRODUCTION_URL if self.environment == "production" else PAYMAIL_SANDBOX_URL
        client = session or requests.Session()
        try:
            response = client.post(endpoint, json=payload, headers={"Accept": "application/json", "Content-Type": "application/json"}, timeout=(8, 25))
        except requests.RequestException as exc:
            raise NexiXPayUncertainError("Nexi PayMail non e' raggiungibile e l'esito non e' certo.") from exc
        try:
            body = response.json()
        except (TypeError, ValueError) as exc:
            raise NexiXPayError(f"Nexi PayMail ha restituito una risposta non valida (HTTP {response.status_code}).") from exc
        if response.status_code < 200 or response.status_code >= 300 or str(body.get("esito") or "").upper() != "OK":
            detail = body.get("errore") if isinstance(body, dict) else None
            raise NexiXPayError(f"Nexi PayMail ha rifiutato la richiesta (HTTP {response.status_code}): {detail or body.get('esito') if isinstance(body, dict) else body}")
        try:
            result = ClassicPayMailResult(str(body["idOperazione"]), str(body["payMailUrl"]), timestamp)
        except (KeyError, TypeError, ValueError) as exc:
            raise NexiXPayUncertainError("Nexi PayMail ha restituito una risposta incompleta.") from exc
        if not result.payment_url.startswith("https://"):
            raise NexiXPayUncertainError("Nexi PayMail ha restituito un link non valido.")
        return result

    def payment_form(self, *, order_id: str, amount: str, result_url: str, cancel_url: str,
                     notification_url: str, email: str | None = None, description: str | None = None):
        fields = {
            "alias": self.alias,
            "importo": str(amount),
            "divisa": "EUR",
            "codTrans": str(order_id),
            "url": str(result_url),
            "url_back": str(cancel_url),
            "urlpost": str(notification_url),
            "languageId": "ITA",
        }
        if email:
            fields["mail"] = str(email)[:150]
        if description:
            fields["descrizione"] = str(description)[:2000]
        fields["mac"] = self.request_mac(fields["codTrans"], fields["divisa"], fields["importo"])
        return self.endpoint, fields

    def report_paymail(self, start, end, session=None):
        """Read PayMail outcomes (official ReportPaymail back-office contract)."""
        import time
        timestamp = str(int(time.time() * 1000))
        payload = {
            "apiKey": self.alias, "timeStamp": timestamp,
            "mac": self._sha1(f"apiKey={self.alias}timeStamp={timestamp}{self.mac_key}"),
            "linkCreatiDal": start.strftime("%d/%m/%Y"),
            "linkCreatiAl": end.strftime("%d/%m/%Y"),
        }
        base = "https://ecommerce.nexi.it" if self.environment == "production" else "https://int-ecommerce.nexi.it"
        try:
            response = (session or requests.Session()).post(
                base + "/ecomm/api/bo/ReportPayMail", json=payload,
                headers={"Accept": "application/json"}, timeout=(8, 25), allow_redirects=False,
            )
            body = response.json()
        except (requests.RequestException, ValueError, TypeError) as exc:
            raise NexiXPayError("Verifica stato Nexi non disponibile; riprovare più tardi.") from exc
        if response.status_code != 200 or not isinstance(body, dict) or body.get("esito") != "OK":
            raise NexiXPayError("Nexi non ha consentito la lettura del report PayMail.")
        response_timestamp = str(body.get("timeStamp") or "")
        expected = self._sha1(f"esito={body.get('esito')}idOperazione={body.get('idOperazione')}timeStamp={response_timestamp}{self.mac_key}")
        if not response_timestamp or not hmac.compare_digest(str(body.get("mac") or "").lower(), expected):
            raise NexiXPayError("Firma del report Nexi non valida o incompleta.")
        rows = body.get("paymail")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise NexiXPayError("Il report Nexi ha un formato non valido.")
        if len(rows) >= 1000:
            raise NexiXPayError("Report Nexi al limite di 1000 link: ridurre l'intervallo di ricerca.")
        return rows

    def paybylink_url(self, *, order_id: str, amount: str, result_url: str, cancel_url: str,
                      notification_url: str, email: str | None = None,
                      description: str | None = None, userid: str | None = None,
                      password: str | None = None) -> str:
        """Costruisce il link Pay-by-Link classico tramite OffLineServlet."""
        fields = {
            "alias": self.alias,
            "importo": str(amount),
            "divisa": "EUR",
            "codTrans": str(order_id),
            "url": str(result_url),
            "url_back": str(cancel_url),
            "urlpost": str(notification_url),
            "languageId": "ITA",
        }
        if email:
            fields["mail"] = str(email)[:150]
        if description:
            fields["descrizione"] = str(description)[:2000]
        if userid:
            fields["userid"] = str(userid)[:11]
        if password:
            fields["Password"] = str(password)[:8]
        fields["mac"] = self.request_mac(fields["codTrans"], fields["divisa"], fields["importo"])
        endpoint = CLASSIC_PAYBYLINK_PRODUCTION_URL if self.environment == "production" else CLASSIC_PAYBYLINK_SANDBOX_URL
        return f"{endpoint}?{urlencode(fields)}"


class NexiXPayClient:
    def __init__(self, api_key: str, environment: str = "sandbox", timeout: tuple[int, int] = (8, 25), session=None):
        self.api_key = str(api_key or "").strip()
        self.environment = _normalize_environment(environment)
        self.base_url = PRODUCTION_BASE_URL if self.environment == "production" else SANDBOX_BASE_URL
        self.timeout = timeout
        self.session = session or requests.Session()
        if not self.api_key:
            raise NexiXPayError("Nexi XPay non e' configurato: manca la API key.")

    @classmethod
    def from_app(cls):
        return cls(
            api_key=current_app.config.get("NEXI_XPAY_API_KEY"),
            environment=current_app.config.get("NEXI_XPAY_ENVIRONMENT", "sandbox"),
        )

    def _headers(self) -> dict[str, str]:
        return {
            "X-Api-Key": self.api_key,
            "Correlation-Id": str(uuid4()),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _error_message(response) -> str:
        try:
            payload = response.json()
        except (ValueError, TypeError):
            payload = None
        descriptions = []
        if isinstance(payload, dict):
            for item in payload.get("errors") or []:
                if isinstance(item, dict) and item.get("description"):
                    descriptions.append(str(item["description"])[:240])
        detail = "; ".join(descriptions[:3])
        return f"Nexi XPay ha rifiutato la richiesta (HTTP {response.status_code})" + (f": {detail}" if detail else ".")

    def _request(self, method: str, path: str, *, json: dict[str, Any] | None = None):
        try:
            response = self.session.request(
                method,
                f"{self.base_url}/{path.lstrip('/')}",
                headers=self._headers(),
                json=json,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise NexiXPayUncertainError(
                "Nexi XPay non e' raggiungibile e l'esito della richiesta non e' certo. Non ripetere il pagamento."
            ) from exc
        if response.status_code < 200 or response.status_code >= 300:
            if response.status_code >= 500:
                raise NexiXPayUncertainError(
                    "Nexi XPay ha restituito un errore temporaneo e l'esito della richiesta non e' certo. "
                    "Non ripetere il pagamento."
                )
            raise NexiXPayError(self._error_message(response))
        return response

    def create_hosted_payment(self, payload: dict[str, Any]) -> HostedPaymentPageResult:
        response = self._request("POST", "v1/orders/hpp", json=payload)
        try:
            body = response.json()
            result = HostedPaymentPageResult(
                hosted_page=str(body["hostedPage"]),
                security_token=str(body["securityToken"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise NexiXPayUncertainError("Nexi XPay ha restituito una risposta incompleta. Non ripetere il pagamento.") from exc
        if not result.hosted_page.startswith("https://") or not result.security_token:
            raise NexiXPayUncertainError("Nexi XPay ha restituito una pagina di pagamento non valida. Non ripetere il pagamento.")
        return result

    def create_paybylink(self, payload: dict[str, Any]) -> PayByLinkResult:
        response = self._request("POST", "v2/orders/paybylink", json=payload)
        try:
            body = response.json()
            payment_link = body["paymentLink"]
            result = PayByLinkResult(
                link_id=str(payment_link["linkId"]),
                payment_url=str(payment_link["link"]),
                security_token=str(body["securityToken"]),
                expiration_date=str(payment_link.get("expirationDate") or "") or None,
                status=str(payment_link.get("status") or "") or None,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise NexiXPayUncertainError(
                "Nexi XPay ha restituito una risposta PayByLink incompleta. Non generare un secondo link."
            ) from exc
        if not result.link_id or not result.payment_url.startswith("https://") or not result.security_token:
            raise NexiXPayUncertainError(
                "Nexi XPay ha restituito un PayByLink non valido. Non generare un secondo link."
            )
        return result

    def get_order(self, order_id: str) -> dict[str, Any]:
        safe_order_id = quote(str(order_id or "").strip(), safe="")
        if not safe_order_id:
            raise NexiXPayError("Identificativo ordine XPay mancante.")
        response = self._request("GET", f"v1/orders/{safe_order_id}")
        try:
            body = response.json()
        except (TypeError, ValueError) as exc:
            raise NexiXPayError("Nexi XPay ha restituito uno stato ordine non valido.") from exc
        if not isinstance(body, dict):
            raise NexiXPayError("Nexi XPay ha restituito uno stato ordine non valido.")
        return body
