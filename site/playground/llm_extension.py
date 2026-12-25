# Optional cloud lesson. The original shop and simulate functions are above.
# Each approved request goes directly to OpenAI and may cost money.
import getpass
import json
import sys
import urllib.error
import urllib.request
import warnings

PRICES = {"Pocket": 90, "Zoom": 170}
MODEL = "gpt-6-luna"


def settings(request):
    return {
        "model": MODEL,
        "store": False,
        "instructions": (
            "Classify the camera request. Pocket is lightweight for travel. "
            "Zoom is for distant subjects. Return Unsure for unclear or unrelated requests."
        ),
        "input": request,
        "reasoning": {"effort": "none"},
        "max_output_tokens": 128,
        "text": {"format": {
            "type": "json_schema", "name": "recommendation", "strict": True,
            "schema": {
                "type": "object", "additionalProperties": False,
                "properties": {"camera": {"type": "string", "enum": [*PRICES, "Unsure"]}},
                "required": ["camera"],
            },
        }},
    }


def recommendation(response):
    if response.get("status") != "completed":
        return None
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "output_text":
                choice = json.loads(part["text"]).get("camera")
                return choice if choice in PRICES else None
    return None


def ask(request, secret):
    call = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(settings(request)).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + secret},
    )
    with urllib.request.urlopen(call, timeout=60) as result:
        return recommendation(json.load(result))


def main():
    print(f"{NAME} can spend up to ${BUDGET} in a fictional shop.")
    request = input("What do you need a camera for? Use a fictional example: ").strip()
    if not request or len(request) > 240 or "sk-" in request:
        return print("Use a short request without secrets. Nothing sent.")
    print("Send this request to OpenAI using", MODEL, "? API charges may apply.")
    if input("Type YES to continue: ").strip() != "YES":
        return print("Cancelled. Nothing sent.")
    if not sys.stdin.isatty():
        return print("Open a terminal to enter the key privately.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        secret = getpass.getpass("Paste your OpenAI API key (hidden), then press Enter: ").strip()
    if not secret:
        return print("No key provided. Nothing sent.")
    choice = ask(request, secret)
    if not choice:
        return print("No clear match. Try a more specific request. No order placed.")
    print(f"Suggestion: {choice} for ${PRICES[choice]}.")
    if input("Type YES to try a simulated checkout: ").strip() != "YES":
        return print("No order placed.")
    for delivery in ("normal", "lost", "unknown"):
        answer, orders = simulate(PRICES[choice], delivery)
        print(f"{delivery}: {answer}, purchases: {orders}")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as error:
        help_text = {
            401: "Check the key and project.",
            403: "Check your project permissions.",
            404: "Check that this model is available to your project.",
            429: "Check API billing and usage limits or wait before retrying.",
        }
        print("API error", error.code, help_text.get(error.code, "Check your API settings."))
    except (KeyboardInterrupt, EOFError, getpass.GetPassWarning):
        print("Stopped. Use a private terminal with hidden input.")
    except (OSError, ValueError, TypeError, AttributeError):
        print("Could not get a valid reply. Check your connection and model access. No order placed.")
