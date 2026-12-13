from decimal import Decimal, InvalidOperation

import requests

from bot.actions.currency_exchange_demo import CURRENCIES
from core.actions_sdk import ActionInput, ActionResult, run_action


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
    parts = action_input.message.text.upper().split()
    if parts and parts[0] == "CONVERT":
        parts = parts[1:]

    if len(parts) != 4 or parts[2] != "TO":
        return ActionResult(
            ok=False,
            assistant_message_override=(
                "Please use the format: 20 EUR to USD or convert 20 EUR to USD."
            ),
        )

    return convert_currency({"amount": parts[0], "base": parts[1], "quote": parts[3]})


if __name__ == "__main__":
    run_action(handle)
