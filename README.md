# Maestro Opportunity Check

A CSV audit for revenue attribution reports. Count a deal once even when several activity rows describe it. Keep separate opportunities at the same company. Flag disagreements before presenting a total.

Requires Python 3.10 or newer. No packages, account, or network connection needed to run the audit.

## Try the seven-row example

Download the fictional October CSV from the [LinkedIn revenue attribution worksheet](https://maestrogtm.com/linkedin-revenue-attribution-report/). The optional download command below gets the same public file.

```sh
curl --fail --location https://maestrogtm.com/linkedin-revenue-attribution-report/fictional-opportunity-reconciliation.csv -o october.csv
python3 reconcile.py october.csv
python3 -m unittest -v
```

Seven rows describe five deals. Three rows refer to the same $24,000 win. Its company has a second win for $16,000. The reviewed totals are $40,000 won and $30,000 open. The excluded deal contributes nothing. Record 7 still needs a membership decision. See the [worked example](https://timkeeeeeen.github.io/maestro-opportunity-check/) for the arithmetic.

## Prepare your own review

Use one CSV for one report snapshot. Map your CRM and report evidence to the headers below. This utility reads a prepared reconciliation file. It cannot infer which deals a platform included from the headline total alone.

| Columns | Allowed values |
| --- | --- |
| `report_surface`, `report_reference` | The same two nonblank values on every record |
| `stable_opportunity_id` | A stable deal ID, unique within the snapshot |
| `source_record_version` | A nonblank version string |
| `crm_state` | `closed_won`, `open`, or `closed_lost` |
| `crm_amount`, `report_amount` | Nonnegative decimals, up to 18 integer digits and six fractional digits. A missing report amount is allowed and flagged on included deals. |
| `crm_currency`, `report_currency` | Three uppercase letters each. No conversion or currency lookup. |
| `report_membership` | `included`, `excluded`, or `unknown` |

Use UTF-8 with a header and comma separators. A byte order mark is fine. Column order is flexible. Extra columns are ignored. Values lose surrounding whitespace. IDs are case sensitive. Keep each file under 100,001 data records. Python's CSV field size limit also applies.

## Read the JSON

Within one stable ID, the version, stage, amounts, currencies, and membership must agree across all rows. A conflict holds the entire deal out of totals. Resolve version conflicts using the source system. The program never guesses which version is current.

Only included wins and open deals with matching amounts and currencies enter totals. Currencies stay separate. Excluded deals with a positive report amount and included losses require review. Unknown membership is always unresolved. If your report gives partial credit, the amount difference needs human interpretation. This conservative check cannot establish whether an ad caused a sale.

The review list uses one-based CSV record numbers after the header. Quoted line breaks stay inside a single record. Amounts are decimal strings. The output omits names, record IDs, and contact details. Totals and row numbers can still be sensitive. Keep the file and results local.

```sh
python3 reconcile.py --fail-on-review - < review.csv
```

Exit 0 indicates a completed check. With `--fail-on-review`, exit 1 means the JSON has at least one unresolved ID. Exit 2 indicates invalid input.

[Ask a question in Discussions](https://github.com/timkeeeeeen/maestro-opportunity-check/discussions) using invented values only. Never post a CRM export.

MIT license.
