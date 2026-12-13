import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests
import yaml

from bot.actions.currency_exchange_demo import CURRENCIES
from core.actions_sdk import ActionInput, ActionResult, run_action
from core.ollama_config import get_ollama_base_url


def extract_request(text: str, model: str) -> dict:
    response = requests.post(
        f"{get_ollama_base_url().rstrip('/')}/api/chat",
        json={
            "model": model,
            "stream": False,
            "keep_alive": "30m",
            "format": "json",
            "options": {"temperature": 0, "num_predict": 100},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract amount, base and quote from the currency conversion request. "
                        "Return only a JSON object with these three fields. "
                        "Use a decimal string for amount without thousands separators and "
                        "uppercase currency codes for base and quote. "
                        "Use null for missing or ambiguous values. "
                        "Do not invent values or perform calculations."
                    ),
                },
                {"role": "user", "content": text},
            ],
        },
        timeout=20,
    )
    response.raise_for_status()
    details = json.loads(response.json()["message"]["content"])
    if not isinstance(details, dict):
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

    if not amount.is_finite() or amount <= 0:
        return ActionResult(
            ok=False,
            assistant_message_override="Please enter a positive, finite amount.",
        )

    try:
        response = requests.get(
            f"https://api.frankfurter.dev/v2/rate/{base.lower()}/{quote.lower()}",
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()
        rate = Decimal(str(data["rate"]))
        date = data["date"]
        if not rate.is_finite() or rate <= 0 or not isinstance(date, str) or not date:
            raise ValueError("The API returned an invalid exchange rate or date.")
        converted_amount = round(amount * rate, 2)
    except (requests.RequestException, ValueError, KeyError, TypeError, InvalidOperation) as exc:
        return ActionResult(
            ok=False,
            variables={"amount": str(amount), "base": base, "quote": quote},
            error=f"Currency conversion failed ({type(exc).__name__}).",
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
            "date": date,
            "source": "Frankfurter",
        },
        assistant_message_override=(
            f"{amount} {base} = {converted_amount} {quote} (rounded to 2 decimal places).\n"
            f"Rate: 1 {base} = {rate} {quote}.\n"
            f"Rate date: {date}. Source: Frankfurter reference rates."
        ),
    )


def handle(action_input: ActionInput) -> ActionResult:
    try:
        settings_path = Path(__file__).resolve().parents[1] / "settings.yaml"
        settings = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
        details = extract_request(action_input.message.text, model=settings["llm"]["model"])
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
            error=f"Currency extraction failed ({type(exc).__name__}).",
            assistant_message_override=(
                "I could not read your conversion request. Please specify an amount "
                "and two currencies, for example: 20 EUR to AUD."
            ),
        )

    return convert_currency(details)


if __name__ == "__main__":
    run_action(handle)
