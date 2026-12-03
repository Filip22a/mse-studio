import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

CSV_PATH = Path("data/prices.csv")
COLUMNS = ["date", "segment", "type", "name", "avg", "pct", "bid", "ask",
           "high", "low", "last", "qty", "turnover_k", "block_qty", "note"]


def num(v):
    if v is None or pd.isna(v):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fetch_xls(report_date):
    """Симнува дневен Excel. Враќа патека или None ако нема извештај (празник/викенд)."""
    local = os.environ.get("LOCAL_XLS")
    if local:
        return Path(local)
    year = report_date.split(".")[2]
    url = f"https://www.mse.mk/Repository/Reports/{year}/{report_date}mk.xls"
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    print("URL:", url, "| статус:", resp.status_code)
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        sys.exit(f"Грешка: серверот врати {resp.status_code}")
    if resp.content[:4] != b"\xd0\xcf\x11\xe0":
        print("Одговорот не е Excel фајл (веројатно нема извештај за тој ден).")
        return None
    path = Path("tmp.xls")
    path.write_bytes(resp.content)
    return path


def parse(path, iso_date):
    df = pd.read_excel(path, header=None)
    records = []
    blocks = {}
    segment = ""
    in_blocks = False

    for _, r in df.iterrows():
        name = r[0]
        if name is None or pd.isna(name):
            continue
        name = str(name).strip()
        avg, pct, qty = num(r[1]), num(r[2]), num(r[8])

        if name.startswith("Вкупен промет") or name.startswith("1 EUR"):
            in_blocks = False
            segment = ""
            continue
        if name == "БЛОКОВИ":
            in_blocks = True
            continue
        if avg is None and pct is None and qty is None:
            segment = name          # наслов на сегмент
            continue
        if in_blocks and avg is None:
            if qty:
                blocks[name] = blocks.get(name, 0) + qty
            continue
        if avg is None:
            continue

        low = name.lower()
        if "обврзниц" in low or "денационализација" in low:
            typ = "bond"
        elif name in ("МБИ10", "ОМБ"):
            typ = "index"
        else:
            typ = "stock"

        records.append({
            "date": iso_date, "segment": segment, "type": typ, "name": name,
            "avg": avg, "pct": pct, "bid": num(r[3]), "ask": num(r[4]),
            "high": num(r[5]), "low": num(r[6]), "last": num(r[7]),
            "qty": qty, "turnover_k": num(r[9]),
            "block_qty": None,
            "note": "" if pd.isna(r[10]) else str(r[10]).strip(),
        })

    for rec in records:
        if rec["name"] in blocks and rec["type"] == "stock":
            rec["block_qty"] = blocks[rec["name"]]
    return pd.DataFrame(records, columns=COLUMNS)


def main():
    report_date = os.environ.get("REPORT_DATE", "").strip()
    if not report_date:
        report_date = datetime.now(ZoneInfo("Europe/Skopje")).strftime("%d.%m.%Y")
    iso_date = datetime.strptime(report_date, "%d.%m.%Y").strftime("%Y-%m-%d")
    print("Датум:", report_date)

    path = fetch_xls(report_date)
    if path is None:
        print("Нема извештај за тој ден. Ништо не се менува.")
        return

    new = parse(path, iso_date)
    print("Прочитани хартии:", len(new), "| акции:", int((new["type"] == "stock").sum()))
    for key in ("Алкалоид", "Комерцијална банка", "Макпетрол"):
        row = new[new["name"].str.contains(key)]
        row = row[row["type"] == "stock"].head(1)
        if not row.empty:
            r = row.iloc[0]
            print(f"  {r['name']}: просечна={r['avg']} количина={r['qty']}")

    CSV_PATH.parent.mkdir(exist_ok=True)
    if CSV_PATH.exists():
        old = pd.read_csv(CSV_PATH)
        old = old[old["date"] != iso_date]
        new = pd.concat([old, new], ignore_index=True)
    new = new.sort_values(["date", "segment", "name"]).reset_index(drop=True)
    new.to_csv(CSV_PATH, index=False)
    print("Запишано во", CSV_PATH, "| вкупно редови:", len(new))


if __name__ == "__main__":
    main()
