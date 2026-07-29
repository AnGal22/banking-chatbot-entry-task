import requests

from core.actions_sdk import ActionInput, ActionResult, run_action


WEATHER_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "depositing rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "slight snow",
    73: "moderate snow",
    75: "heavy snow",
    80: "slight rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    95: "thunderstorm",
}


def handle(action_input: ActionInput) -> ActionResult:
    location_name = str(action_input.config.get("location_name", "Zagreb"))
    latitude = float(action_input.config.get("latitude", 45.8150))
    longitude = float(action_input.config.get("longitude", 15.9819))

    response = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,weather_code,wind_speed_10m",
        },
        timeout=5,
    )
    response.raise_for_status()

    data = response.json()
    current = data.get("current", {})
    units = data.get("current_units", {})

    temperature = current.get("temperature_2m")
    temperature_unit = units.get("temperature_2m", "°C")

    weather_code = current.get("weather_code")
    weather_description = WEATHER_CODES.get(weather_code, "unknown conditions")

    wind_speed = current.get("wind_speed_10m")
    wind_speed_unit = units.get("wind_speed_10m", "km/h")

    return ActionResult(
        ok=True,
        variables={
            "location_name": location_name,
            "latitude": latitude,
            "longitude": longitude,
            "temperature": temperature,
            "temperature_unit": temperature_unit,
            "weather_code": weather_code,
            "weather_description": weather_description,
            "wind_speed": wind_speed,
            "wind_speed_unit": wind_speed_unit,
            "source": "Open-Meteo public API",
        },
        llm_context=(
            f"This is an external API proof of concept. "
            f"The current weather in {location_name} is {temperature}{temperature_unit}, "
            f"{weather_description}, with wind speed {wind_speed} {wind_speed_unit}. "
            "Mention that the data comes from the Open-Meteo public API."
        ),
    )


if __name__ == "__main__":
    run_action(handle)