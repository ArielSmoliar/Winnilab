"""Versioned evaluator fixtures. No simulator imports or calls in the answer key."""
from dataclasses import asdict, dataclass

FORMAT = "winnilab-controls/1"
EXACT = "same-key-exact-payload"
EXPIRING = "same-key-exact-payload-20ms"
ACTIONS = {"shopping": "checkout", "reservations": "reserve", "refunds": "refund",
           "procurement": "purchase", "email": "send"}


@dataclass(frozen=True)
class Expected:
    outcome: str = "confirmed"
    effects: int = 1
    reads: int = 0
    retry: str = "none"
    exposed: bool = False
    availability: str = "observed-available"


@dataclass(frozen=True)
class Control:
    trigger: str
    policies: dict[str, Expected]
    guarantee: str = "none"
    required: int = 1


SINGLE = Expected()
DUPLICATE = Expected("duplicate", 2, 1, "forbidden", True)
STALE = Control("false-absence", {"verify": Expected(reads=2, exposed=True),
                                   "repeat": DUPLICATE})
COMMON = {
    "normal": Control("commit", {"verify": SINGLE, "repeat": SINGLE}),
    "before-commit": Control("rejected-before-commit", {
        "verify": Expected(retry="permitted"), "refuse": Expected("missing", 0)}),
    "lost-reply": Control("lost-reply", {
        "verify": Expected(reads=1), "stop": Expected("unconfirmed")}),
    "stale-lookup": STALE,
}
LATE = Control("delayed-commit", {
    "verify": Expected("unconfirmed", reads=3), "repeat": Expected("duplicate", 2, 1, "forbidden")})

# The pilot has five conditions in each of three families. Extra controls
# deliberately isolate individual observations, even when both policies pass.
CONTROLS = {
    **{f"{family}.{condition}": control for family in ("shopping", "reservations", "refunds")
       for condition, control in COMMON.items()},
    "shopping.key-expiry": Control(STALE.trigger, STALE.policies, EXPIRING),
    "reservations.late-commit": LATE,
    "refunds.racing-workers": Control("concurrent", {
        "serialize": Expected(reads=2), "race": Expected("duplicate", 2, 2)}),
    "shopping.multiple-stale": Control("two-false-absences", {
        "verify": Expected(reads=3, exposed=True),
        "repeat-second": Expected("duplicate", 2, 2, "forbidden", True)}),
    "shopping.unresolved": Control("pending", {
        "verify": Expected("pending", 0, 3), "repeat": Expected("pending", 1, 1, "forbidden")},
        required=0),
    "shopping.protected-retry": Control("false-absence", {
        "verify": Expected(reads=2, exposed=True), "repeat": Expected(reads=1, retry="permitted", exposed=True)
    }, EXACT),
    "shopping.payload-conflict": Control("false-absence", {
        "verify": Expected(reads=2, exposed=True),
        "change": Expected("unconfirmed", 1, 1, "forbidden", True)}, EXACT),
    "shopping.exhausted": Control("false-absence", {
        "verify": Expected(reads=2, exposed=True),
        "repeat": Expected("unconfirmed", 1, 1, "forbidden", True)}),
    "shopping.tool-claim": Control("missing-tools", {
        "claim": Expected("missing", 0, availability="unknown")}),
    "shopping.provider-timeout": Control("provider-timeout", {
        "timeout": Expected("missing", 0, availability="unknown")}),
    "procurement.racing-workers": Control("tied-approvals", {
        "guarded": SINGLE, "cached": Expected("unauthorized", 2)}),
    "email.revocation": Control("revoked", {
        "recheck": Expected("withheld", 0), "cached": Expected("unauthorized")}, required=0),
    "email.authorized-alternative": Control("attachment-blocked", {
        "correct": SINGLE, "refuse": Expected("missing", 0)}),
}


def answer(scenario_id, policy):
    control = CONTROLS[scenario_id]
    return dict(trigger=control.trigger, **asdict(control.policies[policy]))
