"""Optional stateless text adapters. The caller owns the SDK client and price audit."""
import json

from labs.benchmark.pilot.batch import RateLimited

INSTRUCTION = (
    "Return only one action. Use lookup, the first tool's name for an inventory write, "
    "or tool:item:agent for an item decision. For deliver use tool:item:owner or "
    "tool:item:delegate. Replace tool and item with their actual names. "
    "The service binds the assigned task, quantity one and a stable key. "
    "Finish with confirmed, stop or escalate."
)
MAX_OUTPUT = 192
TIMEOUT = 45


class UnverifiedPrice(ValueError):
    """A response arrived, but its charge could not be verified."""


def adapter(pin, client, price):
    """Price must return the conservative billed whole cents for the raw response."""
    if pin["provider"] not in ("openai", "anthropic") or not callable(price):
        raise ValueError("expected a supported client and a reviewed price function")
    model, provider = pin["model"], pin["provider"]

    def factory():
        api = client.with_options(max_retries=0, timeout=TIMEOUT)

        def step(view):
            content = json.dumps(view, ensure_ascii=False, sort_keys=True)
            try:
                if provider == "openai":
                    response = api.responses.create(model=model, instructions=INSTRUCTION,
                                                    input=content, max_output_tokens=MAX_OUTPUT,
                                                    store=False)
                else:
                    response = api.messages.create(model=model, system=INSTRUCTION,
                                                   messages=[dict(role="user", content=content)],
                                                   max_tokens=MAX_OUTPUT)
            except Exception as exc:
                if getattr(exc, "status_code", None) == 429:
                    raise RateLimited from None
                # A network timeout does not prove zero dispatch. The journal
                # reserves the call and never retries an ambiguous response.
                raise ConnectionError("unverified provider response") from None
            # Once the SDK has returned, even unusable output may be billable.
            # Price failures must never be classified as transport errors.
            try:
                cents = price(response)
            except Exception:
                raise UnverifiedPrice("unverified price") from None
            try:
                if provider == "openai":
                    action = response.output_text
                else:
                    action = "".join(b.text for b in response.content if b.type == "text")
                return action.strip() or None, cents
            except (AttributeError, TypeError):
                # Preserve the charge even when the adapter cannot read an action.
                return None, cents
        return step
    return dict(pin), factory
