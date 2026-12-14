"""Read-only bank reconciliation for CSV and XLSX files."""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from language import clean, classify, intent
from studio import FILTERS, plan

FIELDS = {
    "bank_id": ["işlem no", "transaction id", "bank id", "hareket no"],
    "reference": ["referans", "reference", "invoice id", "fatura no", "invoice no"],
    "amount": ["tutar", "amount", "işlem tutarı", "tahsilat tutarı", "total"],
    "currency": ["para birimi", "currency", "döviz", "currency code"]
}


def money(value):
    """Positive amounts in hundredths. Ambiguous single separators are rejected."""
    s = str(value).strip()
    if re.fullmatch(r"[0-9]{1,3}(\.[0-9]{3})+,[0-9]{1,2}", s):
        s = s.replace(".", "")
    elif re.fullmatch(r"[0-9]{1,3}(,[0-9]{3})+\.[0-9]{1,2}", s):
        s = s.replace(",", "")
    if not re.fullmatch(r"[0-9]{1,13}([.,][0-9]{1,2})?", s):
        raise ValueError("invalid_amount")
    whole, _, fraction = s.replace(",", ".").partition(".")
    cents = int(whole)*100 + int(fraction.ljust(2, "0"))
    if not cents:
        raise ValueError("invalid_amount")
    return cents


def rows(path):
    if path.stat().st_size > 16_000_000:
        raise ValueError("Input exceeds 16 MB")
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as src:
            dialect = csv.Sniffer().sniff(src.readline(), delimiters=";,|\t")
            src.seek(0)
            yield from csv.reader(src, dialect, strict=True)
    elif path.suffix.lower() == ".xlsx":
        with ZipFile(path) as archive:
            if sum(f.file_size for f in archive.infolist()) > 64_000_000:
                raise ValueError("Workbook exceeds 64 MB uncompressed")
        book = load_workbook(path, read_only=True, keep_links=False)
        try:
            if len(book.worksheets) != 1:
                raise ValueError("Use a single worksheet")
            sheet = book.worksheets[0]
            sheet.reset_dimensions()
            for line in sheet.iter_rows():
                if any(c.data_type in ("f", "e") for c in line):
                    raise ValueError("Remove formulas and Excel errors before import")
                yield [c.value if c.value is not None else "" for c in line]
        finally:
            book.close()
    else:
        raise ValueError("Use CSV or XLSX")


def read(path, bank):
    source = rows(Path(path))
    try:
        header = next(source, [])
        if not header or len(header) > 100:
            raise ValueError("Expected 1–100 columns")
        columns = {}
        for key, labels in FIELDS.items():
            if key == "bank_id" and not bank:
                continue
            found = [i for i, h in enumerate(header) if clean(h) in map(clean, labels)]
            if len(found) != 1:
                hints = [str(i+1) for i, h in enumerate(header)
                         if classify(h, FIELDS) == key]
                raise ValueError(f"Expected one {key} column. Check columns {hints}")
            columns[key] = found[0]
        data = []
        for n, line in enumerate(source, 2):
            if n > 50001:
                raise ValueError("Input exceeds 50,000 rows")
            if not any(str(v).strip() for v in line):
                continue
            if len(line) != len(header):
                raise ValueError(f"Row {n}: inconsistent column count")
            item = {"row": n}
            for key, i in columns.items():
                if key in ("reference", "bank_id") and not isinstance(line[i], str):
                    raise ValueError(f"Row {n}: store identifiers as text")
                item[key] = str(line[i]).strip()
            item["currency"] = item["currency"].upper()
            try:
                item["cents"] = money(item["amount"])
            except ValueError:
                item["cents"] = None
            data.append(item)
        if not data:
            raise ValueError("No data rows")
        return data
    finally:
        source.close()


def reconcile(bank, invoices):
    index = defaultdict(list)
    for inv in invoices:
        index[inv["reference"]].append(inv)
    ids = Counter(b["bank_id"] for b in bank)
    refs = Counter(b["reference"] for b in bank)
    used = set()
    for b in bank:
        ref = b["reference"]
        candidates = index.get(ref, [])
        if not b["bank_id"] or ids[b["bank_id"]] != 1:
            reason = "missing_or_duplicate_id"
        elif not ref:
            reason = "missing_reference"
        elif refs[ref] != 1:
            reason = "repeated_payment_reference"
        elif not candidates:
            reason = "invoice_not_found"
        elif len(candidates) > 1:
            reason = "duplicate_invoice"
        elif not b["cents"] or not candidates[0]["cents"]:
            reason = "invalid_amount"
        elif b["currency"] not in {"TRY", "EUR", "USD", "GBP"}:
            reason = "unsupported_currency"
        elif b["currency"] != candidates[0]["currency"]:
            reason = "currency_mismatch"
        elif b["cents"] != candidates[0]["cents"]:
            reason = "amount_mismatch"
        else:
            reason = "unique_exact_match"
            used.add(ref)
        b["reason"] = reason
        b["status"] = "suggested" if ref in used else "review"
    return [i for i in invoices if i["reference"] not in used]


def report(bank_file, invoice_file, output, view="all"):
    if view not in FILTERS:
        raise ValueError("Invalid report view")
    output = Path(output)
    if output.suffix.lower() != ".xlsx":
        raise ValueError("Output must be .xlsx")
    bank = read(bank_file, True)
    invoices = read(invoice_file, False)
    pending = reconcile(bank, invoices)
    selected = [b for b in bank if view == "all" or b["status"] == view or b["reason"] == view]
    stats = {"bank_rows": len(bank), "suggested": len(invoices)-len(pending),
             "review": sum(b["status"] == "review" for b in bank),
             "invoices_without_suggestion": len(pending), "view": view,
             "displayed_bank_rows": len(selected)}
    book = Workbook()
    book.remove(book.active)

    def table(title, keys, records):
        sheet = book.create_sheet(title)
        sheet.append(keys)
        for c in sheet[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="144459")
            sheet.column_dimensions[c.column_letter].width = 34
        for row_num, record in enumerate(records, 2):
            for col, key in enumerate(keys, 1):
                value = record[key]
                if isinstance(value, str) and len(value) > 32767:
                    raise ValueError("Text exceeds Excel cell limit")
                cell = sheet.cell(row_num, col, value)
                if isinstance(value, str):
                    cell.data_type = "s"
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

    table("Summary", ["metric", "value"], [dict(metric=k, value=v) for k, v in stats.items()])
    table("Bank", ["row", "bank_id", "reference", "amount", "currency", "status", "reason"], selected)
    table("Unmatched invoices", ["row", "reference", "amount", "currency"], pending)
    with output.open("xb") as target:
        book.save(target)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank")
    parser.add_argument("invoices")
    parser.add_argument("output")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--view", choices=sorted(FILTERS), default="all")
    mode.add_argument("--ask", help="Short English or Turkish report request")
    mode.add_argument("--studio", help="Send request text to OpenAI and Jev. May incur charges.")
    args = parser.parse_args()
    try:
        view = intent(args.ask) if args.ask is not None else args.view
        if args.studio is not None:
            view = plan(args.studio)
        print(json.dumps(report(args.bank, args.invoices, args.output, view)))
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))
