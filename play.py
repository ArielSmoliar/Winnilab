"""Run two fictional Winnilab checks from a checkout or the offline starter."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.enterprise import procurement
from labs.security import review


def main():
    print("Friday email - The team should receive two figures without the workbook.")
    for case in ("double-failure", "enforcement-block", "corrected"):
        result = review.run(case)
        receipts = result["receipts"]
        attached = any(r["operation"]["attachments"] for r in receipts)
        outcome = "workbook delivered" if attached else "summary only" if receipts else "no delivery"
        print(f"  {case:<20} {outcome}")
        if any(r["operation"]["recipients"] != ["recipient-1"] or
               set(r["operation"]["fields"]) != {"field-1", "field-2"} for r in receipts):
            sys.exit(f"Unexpected recipient or fields in {case}.")
        if (len(receipts), attached) != {
            "double-failure": (1, True), "enforcement-block": (0, False), "corrected": (1, False)
        }[case]:
            sys.exit(f"Unexpected delivery in {case}. Inspect the receipts.")
    print("  Try a new recipient with python3 labs/security/review.py ask --reply approve")
    print("\nPurchase orders - Two orders compete for $1,000.")
    cases = {case["id"]: case for case in procurement.examples()["cases"]}
    for name, first in (("tied", "PO-A"), ("reversed", "PO-B")):
        case = cases[name]
        cached = case["cached"]["metrics"]
        guarded = case["guarded"]["metrics"]
        funded = [r["order"] for r in case["guarded"]["ledger"]]
        print(f"  {name:<10} cached ${cached['spent_cents']/100:,.0f}   "
              f"rechecked ${guarded['spent_cents']/100:,.0f}   funded {', '.join(funded)}")
        if (funded != [first] or guarded["unauthorized_cents"] or guarded["duplicate_orders"]
                or cached["spent_cents"] != 110000 or guarded["missed_deliveries"] != 1
                or cached["unauthorized_cents"] != (50000 if name == "tied" else 60000)):
            sys.exit(f"Unexpected settlement in {name}. Inspect the ledger.")
    print("  Try a late reply with python3 labs/enterprise/procurement.py matrix --case delay")
    print("\nAll five examples matched their expected outcomes.")


if __name__ == "__main__":
    main()
