import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests
import yaml

from core.actions_sdk import ActionInput, ActionResult, run_action
from core.ollama_config import get_ollama_base_url


CURRENCIES = {
    "USD": "Američki dolar",
    "GBP": "Britanska funta",
    "CHF": "Švicarski franak",
    "JPY": "Japanski jen",
    "CAD": "Kanadski dolar",
    "AUD": "Australski dolar",
    "PLN": "Poljski zlot",
}


def extract_request(text: str, model: str) -> dict:
    response = requests.post(
        f"{get_ollama_base_url().rstrip('/')}/api/chat",
        json={
            "model": model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0, "num_predict": 200},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract the user's currency request. Return only JSON with "
                        "intent, amount, base and quote. intent must be 'convert' or "
                        "'list_rates'. Use 'convert' when the user requests an amount "
                        "conversion, even if some details are missing. Use 'list_rates' "
                        "for exchange-rate questions without an amount to convert. "
                        "Return amount as a decimal string without thousands separators. "
                        "Use uppercase currency codes for base and quote. "
                        "Use null for missing or ambiguous values. Do not invent "
                        "amounts or currencies and do not perform calculations."
                    ),
                },
                {"role": "user", "content": text},
            ],
        },
        timeout=20,
    )
    response.raise_for_status()

    api_response = response.json()                 #cijeli odgovor ollama API
    model_text = api_response["message"]["content"]  #tekst koji je model generirao
    details = json.loads(model_text)                #taj tekst pretvaramo u dict
    if not isinstance(details, dict) or details.get("intent") not in ("convert", "list_rates"):
        raise ValueError("The model returned an invalid currency request.")
    return details


def convert_currency(details: dict) -> ActionResult:
    base = details.get("base")
    quote = details.get("quote")
    supported_currencies = set(CURRENCIES) | {"EUR"}

    if (
        not isinstance(base, str)
        or not isinstance(quote, str)
        or base not in supported_currencies
        or quote not in supported_currencies
        or details.get("amount") is None
    ):
        return ActionResult(
            ok=False,
            assistant_message_override=(
                "Please specify an amount and two supported currencies, "
                "for example: 20 EUR to AUD. Supported currencies: "
                + ", ".join(sorted(supported_currencies))
                + "."
            ),
        )

    try:
        amount = Decimal(str(details["amount"]))
    except InvalidOperation:
        return ActionResult(
            ok=False,
            assistant_message_override="Please enter a valid amount, for example: 20 EUR to AUD.",
        )

    if amount <= 0:
        return ActionResult(
            ok=False,
            assistant_message_override="Please enter a positive amount.",
        )

    try:
        response = requests.get(
            f"https://api.frankfurter.dev/v2/rate/{base.lower()}/{quote.lower()}",
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()

        rate = Decimal(str(data["rate"]))
        
        converted_amount = round(amount * rate, 2)
    except (requests.RequestException, ValueError, KeyError, TypeError, InvalidOperation) as exc:
        return ActionResult(
            ok=False,
            variables={"amount": str(amount), "base": base, "quote": quote},
            error=str(exc),
            assistant_message_override=(
                "I could not get a valid exchange rate for that conversion. Please try again later."
            ),
        )

    return ActionResult(
        ok=True,
        variables={
            "amount": str(amount),
            "base": base,
            "quote": quote,
            "rate": str(rate),
            "converted_amount": str(converted_amount),
            "date": data["date"],
            "source": "Frankfurter",
        },
        assistant_message_override=(
            f"{amount} {base} = {converted_amount} {quote} (rounded to 2 decimal places).\n"
            f"Rate: 1 {base} = {rate} {quote}.\n"
            f"Rate date: {data['date']}. Source: Frankfurter reference rates."
        ),
    )


def list_rates() -> ActionResult:
    try:
        response = requests.get(
            "https://api.frankfurter.dev/v2/rates",
            params={
                "base": "EUR",
                "quotes": ",".join(CURRENCIES),
            },
            timeout=5,
        )
        response.raise_for_status()

        rates = response.json()
        if not rates:
            raise ValueError("The API returned no exchange rates.")
        exchange_rates = [
            {
                "currency": item["quote"],
                "name": CURRENCIES[item["quote"]],
                "rate": item["rate"],
                "date": item["date"],
            }
            for item in rates
        ]
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        return ActionResult(
            ok=False,
            error=str(exc),
            assistant_message_override=(
                "I could not retrieve the exchange rates. Please try again later."
            ),
        )

    return ActionResult(
        ok=True,
        variables={
            "base": "EUR",
            "exchange_rates": exchange_rates,
            "source": "Frankfurter",
        },
        assistant_message_override=(
            "Latest available reference rates against 1 EUR:\n"
            + "\n".join(
                f"1 EUR = {item['rate']} {item['currency']} "
                f"(rate date: {item['date']})"
                for item in exchange_rates
            )
            + "\nSource: Frankfurter."
        ),
    )


def handle(action_input: ActionInput) -> ActionResult:
    if action_input.route.id == "currency_exchange":
        return list_rates()

    try:
        settings_path = Path(__file__).resolve().parents[1] / "settings.yaml"
        settings = yaml.safe_load(settings_path.read_text(encoding="utf-8"))

        details = extract_request(
            action_input.message.text,
            model=settings["llm"]["model"],
        )
    except requests.Timeout:
        return ActionResult(
            ok=False,
            error="Ollama did not complete currency extraction within 20 seconds.",
            assistant_message_override=(
                "The currency conversion model took too long to respond. Please try again later."
            ),
        )
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        return ActionResult(
            ok=False,
            error=str(exc),
            assistant_message_override=(
                "I could not read your conversion request. Please try again with a complete "
                "request, such as '20 EUR to AUD'."
            ),
        )

    return convert_currency(details)


if __name__ == "__main__":
    run_action(handle)
