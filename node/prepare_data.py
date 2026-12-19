"""Eğitim ve doğrulama verisini hazırlar.

data/train.txt  herkes kullanır (repoya girebilir; hash'i zincirde)
data/val.txt    sadece doğrulayıcıda kalır (repoya girmez)

  python node/prepare_data.py shakespeare
  python node/prepare_data.py wiki Kayseri "Erciyes Dağı" "Mimar Sinan" "Sultanhanı Kervansarayı"
  python node/prepare_data.py file metnim.txt
"""
import argparse
import re
import sys
import time

import requests

from common import DATA, sha256_hex

SHAKESPEARE = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
WIKI_API = "https://tr.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "ImeceHackathonPrototype/0.1 (egitim amacli)"}


def wiki_text(title):
    params = {"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
              "format": "json", "titles": title}
    for attempt in range(4):  # Vikipedi hızlı isteklerde 429 döner: bekle, tekrar dene
        time.sleep(2 * 2 ** attempt)
        r = requests.get(WIKI_API, params=params, headers=HEADERS, timeout=30)
        if r.status_code != 429:
            break
    if r.status_code != 200:
        print(f"uyarı: '{title}' alınamadı (HTTP {r.status_code}), atlanıyor", file=sys.stderr)
        return ""
    page = next(iter(r.json()["query"]["pages"].values()))
    text = page.get("extract", "")
    if not text:
        print(f"uyarı: '{title}' bulunamadı", file=sys.stderr)
    return re.sub(r"(?m)^=+.*=+\s*$", "", text)  # bölüm başlıklarını at


def main():
    ap = argparse.ArgumentParser(description="data/train.txt ve data/val.txt hazırlar")
    ap.add_argument("source", choices=["shakespeare", "wiki", "file"])
    ap.add_argument("items", nargs="*", help="wiki: makale başlıkları · file: dosya yolu")
    ap.add_argument("--val-ratio", type=float, default=0.1)
    a = ap.parse_args()

    if a.source == "shakespeare":
        text, credit = requests.get(SHAKESPEARE, headers=HEADERS, timeout=60).text, f"Tiny Shakespeare: {SHAKESPEARE}"
    elif a.source == "wiki":
        if not a.items:
            sys.exit("En az bir makale başlığı verin")
        parts = {t: wiki_text(t) for t in a.items}
        got = [t for t, x in parts.items() if x]
        if not got:
            sys.exit("Hiç makale alınamadı; `shakespeare` kaynağını deneyin")
        text = "\n\n".join(parts[t] for t in got)
        credit = "Türkçe Vikipedi (CC BY-SA 4.0): " + ", ".join(got)
    else:
        if not a.items:
            sys.exit("Dosya yolu verin")
        text, credit = open(a.items[0], encoding="utf-8").read(), a.items[0]

    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    cut = int(len(text) * (1 - a.val_ratio))
    nl = text.rfind("\n", 0, cut)
    cut = nl if nl > 0 else cut
    train, val = text[:cut], text[cut:]
    DATA.mkdir(exist_ok=True)
    (DATA / "train.txt").write_text(train, encoding="utf-8")
    (DATA / "val.txt").write_text(val, encoding="utf-8")
    (DATA / "SOURCE.txt").write_text(credit + "\n", encoding="utf-8")
    print(f"train.txt {len(train):,} karakter · val.txt {len(val):,} karakter · {len(set(train))} farklı karakter")
    print(f"train sha256 {sha256_hex(train.encode('utf-8'))}")
    if len(train) < 50_000:
        print("not: metin küçük; model çabuk ezberler. Daha fazla makale eklemeyi düşünün.")


if __name__ == "__main__":
    main()
