"""Review one attribution report export at a time. Python 3.10+, standard library."""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal, localcontext

KEY = "stable_opportunity_id"
FACTS = ("source_record_version", "crm_state", "crm_amount", "crm_currency",
         "report_membership", "report_amount", "report_currency")
SCOPE = ("report_surface", "report_reference")
REQUIRED = {KEY, *FACTS, *SCOPE}
MONEY = re.compile(r"[0-9]{1,18}(?:\.[0-9]{1,6})?")
CURRENCY = re.compile(r"[A-Z]{3}")
LIMIT = 100_000


def parse_row(row, number):
    """Reject malformed fields without including any input values in diagnostics."""
    if None in row or None in row.values():
        raise ValueError(f"record {number}: column count differs from header")
    clean = {k: row[k].strip() for k in REQUIRED}
    for k, v in clean.items():
        if not v and k != "report_amount":
            raise ValueError(f"record {number}: missing {k}")
    for k in ("crm_amount", "report_amount"):
        value = clean[k]
        if k == "report_amount" and not value:
            clean[k] = None
        elif MONEY.fullmatch(value):
            clean[k] = Decimal(value)
        else:
            raise ValueError(f"record {number}: invalid {k}")
    for k in ("crm_currency", "report_currency"):
        if not CURRENCY.fullmatch(clean[k]):
            raise ValueError(f"record {number}: invalid {k}")
    if clean["crm_state"] not in ("closed_won", "closed_lost", "open"):
        raise ValueError(f"record {number}: invalid crm_state")
    if clean["report_membership"] not in ("included", "excluded", "unknown"):
        raise ValueError(f"record {number}: invalid report_membership")
    return clean


def classify(facts):
    _, state, crm, currency, member, reported, report_currency = facts
    if member == "unknown":
        return "membership_unknown"
    if currency != report_currency:
        return "currency_mismatch"
    if member == "excluded":
        return "excluded" if reported in (None, 0) else "excluded_with_amount"
    if reported is None:
        return "missing_report_amount"
    if state == "closed_lost":
        return "included_lost"
    if reported != crm:
        return "amount_mismatch"
    return "won" if state == "closed_won" else "open"


def reconcile(stream):
    reader = csv.DictReader(stream, strict=True)
    header = reader.fieldnames or []
    if len(set(header)) != len(header) or any(not k.strip() for k in header):
        raise ValueError("duplicate or blank column name")
    if not REQUIRED.issubset(header):
        raise ValueError("missing columns: " + ", ".join(sorted(REQUIRED.difference(header))))
    groups = defaultdict(list)
    scope = None
    count = 0
    for count, row in enumerate(reader, 1):
        if count > LIMIT:
            raise ValueError("split the input into complete reports under the record limit")
        d = parse_row(row, count)
        current = tuple(d[k] for k in SCOPE)
        if scope is not None and scope != current:
            raise ValueError(f"record {count}: report changed, use one report per file")
        scope = current
        groups[d[KEY]].append((count, tuple(d[k] for k in FACTS)))
    if not groups:
        raise ValueError("no data records")
    totals = defaultdict(lambda: {"won": Decimal(0), "open": Decimal(0)})
    outcomes = Counter()
    review = []
    with localcontext() as context:
        context.prec = 36
        for records in groups.values():
            facts = {f for _, f in records}
            if len(facts) != 1:
                result = "conflicting_records"
            else:
                fact = next(iter(facts))
                result = classify(fact)
                if result in ("won", "open"):
                    totals[fact[3]][result] += fact[2]
            outcomes[result] += 1
            if result not in ("won", "open", "excluded"):
                review.append({"records": [n for n, _ in records], "reason": result})
    return {
        "records": count,
        "opportunities": len(groups),
        "additional_rows": count - len(groups),
        "outcomes": dict(sorted(outcomes.items())),
        "totals": {currency: {k: format(v, "f") for k, v in amounts.items()}
                   for currency, amounts in sorted(totals.items())},
        "review": review,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", help="UTF-8 review CSV, or - for standard input")
    parser.add_argument("--fail-on-review", action="store_true",
                        help="exit 1 after printing results if any ID needs review")
    args = parser.parse_args()
    try:
        if args.csv_path == "-":
            sys.stdin.reconfigure(encoding="utf-8-sig", newline="")
            report = reconcile(sys.stdin)
        else:
            with open(args.csv_path, encoding="utf-8-sig", newline="") as source:
                report = reconcile(source)
    except (csv.Error, UnicodeError, OSError):
        parser.error("cannot read file as UTF-8 CSV")
    except ValueError as err:
        parser.error(str(err))
    print(json.dumps(report, indent=2))
    return int(args.fail_on_review and bool(report["review"]))


if __name__ == "__main__":
    raise SystemExit(main())
