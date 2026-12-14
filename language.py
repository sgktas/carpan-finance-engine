"""Offline nearest-neighbour text classification. No model or data downloads."""
import re
import unicodedata
from collections import Counter
from math import sqrt


def clean(text):
    folded = unicodedata.normalize("NFKD", str(text).lower().replace("ı", "i"))
    return " ".join(re.findall("[a-z0-9]+", "".join(
        c for c in folded if not unicodedata.combining(c))))


def features(text):
    return Counter(word[i:i+3] for token in clean(text).split()
                   for word in ["^" + token + "$"] for i in range(len(word)-2))


def similarity(a, b):
    norm = sqrt(sum(x*x for x in a.values()) * sum(y*y for y in b.values()))
    return sum(a[k]*b[k] for k in a.keys() & b.keys()) / norm if norm else 0


def classify(text, samples, threshold=.57):
    query = features(text)
    scores = sorted(((max(similarity(query, features(s)) for s in phrases), label)
                     for label, phrases in samples.items()), reverse=True)
    if scores[0][0] < threshold or scores[0][0] - scores[1][0] < .12:
        return None
    return scores[0][1]


INTENTS = {
    "all": ["tüm hareketleri raporla", "banka hareketlerini eşleştir",
            "mutabakat raporu hazırla", "show all transactions", "reconcile payments"],
    "review": ["inceleme bekleyenleri göster", "eşleşmeyenleri listele",
               "sorunlu işlemleri göster", "show exceptions", "list unmatched payments"],
    "suggested": ["eşleşenleri göster", "eşleşme önerilerini listele",
                  "show suggested matches", "show matched transactions"]
}


def intent(text):
    # Commands only select a report view. Never interpret code or change data.
    words = set(clean(text).split())
    if words & {"sil", "silme", "gonder", "kaydet", "delete", "send", "post",
                "not", "except", "haric", "gosterme", "odeme", "aktar"}:
        raise ValueError("Unsupported instruction / Desteklenmeyen komut")
    result = classify(text, INTENTS, .68)
    if not result:
        raise ValueError("Unclear request / Belirsiz talep. Use --view all, review or suggested.")
    return result
