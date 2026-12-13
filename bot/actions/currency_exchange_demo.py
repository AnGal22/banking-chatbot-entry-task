import requests

from core.actions_sdk import ActionInput, ActionResult, run_action


CURRENCIES = {
    "USD": "Američki dolar",
    "GBP": "Britanska funta",
    "CHF": "Švicarski franak",
    "JPY": "Japanski jen",
    "CAD": "Kanadski dolar",
    "AUD": "Australski dolar",
    "PLN": "Poljski zlot",
}


def handle(action_input: ActionInput) -> ActionResult:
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
    except requests.RequestException as exc:
        return ActionResult(
            ok=False,
            error=f"Exchange rate request failed ({type(exc).__name__}).",
            assistant_message_override=(
                "Exchange rates are currently unavailable. Please try again later."
            ),
        )

    exchange_rates = [
        {
            "currency": item["quote"],
            "name": CURRENCIES[item["quote"]],
            "rate": item["rate"],
            "date": item["date"],
        }
        for item in rates
    ]

    return ActionResult(
        ok=True,
        variables={
            "base": "EUR",
            "exchange_rates": exchange_rates,
            "source": "Frankfurter",
        },
        llm_context=(
            "Latest available reference exchange rates from Frankfurter. "
            "Each rate shows how much of the currency equals 1 EUR. "
            "Include the rate dates in the answer.\n"
            + "\n".join(
                f"1 EUR = {item['rate']} {item['currency']} "
                f"({item['name']}); date: {item['date']}"
                for item in exchange_rates
            )
        ),
    )


if __name__ == "__main__":
    run_action(handle)
