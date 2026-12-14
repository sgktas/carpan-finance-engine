import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from engine import money, read, reconcile, report
from language import intent, classify
from engine import FIELDS

BASE = Path(__file__).parent / "examples"


class EngineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.out = self.folder / "report.xlsx"
        self.bank = BASE / "bank.csv"
        self.invoices = BASE / "invoices.csv"

    def write_bank(self, text):
        self.bank = self.folder / "bank.csv"
        self.bank.write_text(text, encoding="utf-8")

    def test_decimal_formats(self):
        for value in ["1.250,01", "1,250.01", 1250.01]:
            self.assertEqual(money(value), 125001)

    def test_ambiguous_amounts(self):
        for v in ("1.234", "1,234", 0, -1, "1e6", "20.0099", "NaN"):
            with self.assertRaises(ValueError):
                money(v)

    def test_examples(self):
        stats = report(self.bank, self.invoices, self.out)
        self.assertEqual((stats["suggested"], stats["review"]), (1, 6))
        wb = load_workbook(self.out)
        self.assertEqual([r[-1] for r in list(wb["Bank"].values)[1:]], [
            "unique_exact_match", "amount_mismatch", "repeated_payment_reference",
            "repeated_payment_reference", "currency_mismatch", "missing_reference",
            "invoice_not_found"])
        self.assertEqual(wb["Unmatched invoices"].max_row, 5)
        wb.close()

    def test_no_overwrite(self):
        self.out.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            report(self.bank, self.invoices, self.out)
        self.assertEqual(self.out.read_bytes(), b"original")

    def test_duplicate_headers(self):
        self.write_bank("bank id;reference;amount;tutar;currency\na;F001;1;1;TRY")
        with self.assertRaisesRegex(ValueError, "amount"):
            read(self.bank, True)

    def test_duplicate_invoice(self):
        b = read(self.bank, True)
        inv = read(self.invoices, False)
        reconcile(b, inv + inv[:1])
        self.assertEqual(b[0]["reason"], "duplicate_invoice")

    def test_duplicate_bank_id(self):
        b = read(self.bank, True)
        b[1]["bank_id"] = b[0]["bank_id"]
        reconcile(b, read(self.invoices, False))
        self.assertEqual(b[0]["reason"], "missing_or_duplicate_id")

    def test_csv_formula_is_text(self):
        self.write_bank("bank id,reference,amount,currency\n=1+1,F001,1250,TRY")
        report(self.bank, self.invoices, self.out)
        wb = load_workbook(self.out)
        self.assertEqual(wb["Bank"]["B2"].data_type, "s")
        wb.close()

    def test_workbook(self):
        path = self.folder / "input.xlsx"
        wb = Workbook()
        wb.active.append(["Amount", "currency", "reference", "bank id"])
        wb.active.append([1250, "try", "F001", "0001"])
        wb.save(path)
        self.assertEqual(report(path, self.invoices, self.out)["suggested"], 1)
        wb.active["A2"] = "=5+1"
        wb.save(path)
        with self.assertRaisesRegex(ValueError, "formulas"):
            read(path, True)

    def test_language(self):
        self.assertEqual(intent("İnceleme bekleyenleri göster"), "review")
        self.assertEqual(intent("show suggested matches"), "suggested")
        self.assertEqual(intent("Banka hareketlerini eşleştir"), "all")
        self.assertEqual(classify("transaction identifier", FIELDS), "bank_id")
        for phrase in ("delete all transactions", "günaydın", ""):
            with self.assertRaises(ValueError):
                intent(phrase)

    def test_filter_keeps_totals(self):
        s = report(self.bank, self.invoices, self.out, "review")
        self.assertEqual((s["bank_rows"], s["displayed_bank_rows"]), (7, 6))

    def test_unusable_data(self):
        self.write_bank("bank id;reference;amount;currency\n1;F001;1.250;TRY\n2;F002;55;JPY")
        b = read(self.bank, True)
        reconcile(b, read(self.invoices, False))
        self.assertEqual([e["reason"] for e in b], ["invalid_amount", "unsupported_currency"])
