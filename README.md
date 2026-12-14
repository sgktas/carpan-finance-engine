# Çarpan Finance Engine

[Turkish guide](README.tr.md) · [Synthetic bank file](examples/bank.csv) · [Invoice file](examples/invoices.csv) · [Tests](test_engine.py)

Reconcile bank receipts against invoice references locally. Get an Excel review queue with a reason for every bank row, including the ones that look like a match.

**Example.** Two receipts each claim invoice F003 for 49.90 TRY. Even though both amounts match, the engine holds both for review. It never posts entries or marks invoices paid.

## Run the sample

Use Python 3.11+ in a virtual environment. Tested locally with Python 3.13.

```sh
python -m pip install -r requirements.txt
python engine.py examples/bank.csv examples/invoices.csv report.xlsx
python engine.py examples/bank.csv examples/invoices.csv review.xlsx --ask "show exceptions"
python -m unittest -v
```

On Windows, substitute `py -3` for `python` if needed. Use a new output filename each time. No API key, server or account is required.

| Sample result | Count |
| --- | ---: |
| Bank rows | 7 |
| Suggested matches | 1 |
| Bank rows needing review | 6 |
| Invoices without a suggestion | 4 |

The Summary sheet counts the full input. Only the Bank sheet is filtered by `--view all`, `review` or `suggested`. Unmatched invoices lists the outstanding review work across the file. An unmatched invoice may still be paid.

## Input contract

Use one trusted, single-sheet XLSX or UTF-8 CSV per input. CSV delimiters can be comma, semicolon, tab or pipe. Row 1 must contain unique required headers. Keep IDs as text, including leading zeros. The bank reference must contain the invoice ID alone.

| Bank | Invoices | Example |
| --- | --- | --- |
| Bank ID | — | B01 |
| Reference | Invoice ID | F001 |
| Amount | Amount | 1250.00 |
| Currency | Currency | TRY |

- One entity per run. Only positive receipts in TRY, EUR, GBP or USD. Use plain numbers or explicit formats like 1,250.00 or 1.250,00. Ambiguous 1.250 is held for review.
- A suggestion requires unique bank ID, unique case-sensitive reference on each side, currency equality and exact integer hundredths. No FX, split payments, reversals, date matching or name inference.
- Limit each input to 50,000 records, 100 columns and 16 MB (64 MB unpacked XLSX). Remove workbook formulas, extra sheets and error cells first. Avoid untrusted files.
- Inputs stay local. The report contains financial identifiers. Treat it as sensitive and verify against original records.

## Where machine learning fits

[language.py](language.py) uses a small nearest-neighbour classifier over character trigrams and labeled Turkish and English phrases. It selects a report view or suggests columns when a required header is unclear. It can misclassify requests. Use explicit views for repeatable runs. Fuzzy guesses never choose a financial column or approve a match. This local mode makes no network requests.

## Optional Studio mode · OpenAI + TypeSafe Jev

Use a short, non-sensitive request. Set `OPENAI_API_KEY`, `OPENAI_MODEL` (a Responses model supporting strict structured output) and `TYPESAFE_API_KEY` through your environment or secret manager. Optional `TYPESAFE_MODEL` defaults to `jev-latest`. Do not commit keys.

```sh
python engine.py examples/bank.csv examples/invoices.csv studio.xlsx --studio "Show only currency mismatches"
```

1. The [OpenAI Responses API](https://developers.openai.com/api/docs/guides/structured-outputs) proposes one of 12 predefined filters or declines. The request sets `store: false`.
2. [TypeSafe Jev](https://docs.typesafe.ai/primitives/choice) checks intent and read-only scope. Both must return accept with confidence and acceptance probability at least 0.85. These scores do not guarantee correctness.
3. The local engine applies the filter to Bank only. Check the selected view in Summary. Try `--view currency_mismatch` offline for the same example (one row, B05).

**Privacy and costs.** Only `--studio` contacts providers. Both receive your full request and fixed task context. Jev also receives the proposed filter. Do not type customer data or secrets. Shell history may retain your text. Files, paths and rows are not read by the planner. API charges may apply even when later validation fails. No generated code is executed. Review failures stop the run without fallback.

[Offline integration tests](test_studio.py) simulate both providers. Live service compatibility has not been verified.

## Scope and license

An independent experimental implementation inspired by [Çarpan Finance](https://carpan.finance/). The commercial web application and its deployment are separate. This repository makes no claim of production use.

[AGPL-3.0-only](LICENSE) · [Contributing](CONTRIBUTING.md) · [Data safety](SECURITY.md)
