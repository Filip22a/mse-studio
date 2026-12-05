from pathlib import Path
import pandas as pd

CSV_PATH = Path("data/prices.csv")
CORE_CSV_PATH = Path("data/core.csv")
LATEST_CSV_PATH = Path("data/latest.csv")

TRACKED = [
    ("ALK", "Алкалоид"),
    ("KMB", "Комерцијална банка"),
    ("MPT", "Макпетрол"),
]


def fmt_num(val, decimals: int = 2) -> str:
    if val is None or pd.isna(val):
        return ""
    num = float(val)
    if decimals == 0:
        return str(int(round(num)))
    s = f"{num:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_date(date_str: str) -> str:
    dt = pd.to_datetime(str(date_str).strip(), format="%Y-%m-%d", errors="coerce")
    if pd.isna(dt):
        return str(date_str).strip()
    return dt.strftime("%d.%m.%Y")


def match_tracked_symbol(name: str) -> str | None:
    low = str(name or "").lower()
    for sym, needle in TRACKED:
        if needle.lower() in low:
            return sym
    return None


def liquidity_label(pct: float) -> str:
    if pct > 70.0:
        return "Активна"
    if pct >= 20.0:
        return "Повремена"
    return "Ретка"


def main() -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Не постои {CSV_PATH}")

    df = pd.read_csv(CSV_PATH, encoding="utf-8")
    df["date_parsed"] = pd.to_datetime(df["date"].astype(str).str.strip(), format="%Y-%m-%d", errors="coerce")
    df = df.dropna(subset=["date_parsed"]).copy()
    df["date_iso"] = df["date_parsed"].dt.strftime("%Y-%m-%d")

    stocks = df[df["type"].astype(str).str.strip().str.lower() == "stock"].copy()

    # 1. data/core.csv
    core_rows = []
    for _, r in stocks.iterrows():
        sym = match_tracked_symbol(r.get("name", ""))
        if not sym:
            continue
        turnover_k = pd.to_numeric(r.get("turnover_k"), errors="coerce")
        turnover_den = "" if pd.isna(turnover_k) else str(int(round(float(turnover_k) * 1000.0)))
        core_rows.append(
            {
                "_sort_date": r["date_iso"],
                "Симбол": sym,
                "Датум": fmt_date(r["date_iso"]),
                "Последна": fmt_num(r.get("last"), 2),
                "Макс": fmt_num(r.get("high"), 2),
                "Мин": fmt_num(r.get("low"), 2),
                "Просечна": fmt_num(r.get("avg"), 2),
                "Промена_%": fmt_num(r.get("pct"), 2),
                "Количина": fmt_num(r.get("qty"), 0),
                "Блок_количина": fmt_num(r.get("block_qty"), 0),
                "Промет_ден": turnover_den,
            }
        )

    core_df = pd.DataFrame(core_rows)
    if not core_df.empty:
        core_df = core_df.sort_values(["Симбол", "_sort_date"]).drop(columns=["_sort_date"]).reset_index(drop=True)
    else:
        core_df = pd.DataFrame(
            columns=[
                "Симбол",
                "Датум",
                "Последна",
                "Макс",
                "Мин",
                "Просечна",
                "Промена_%",
                "Количина",
                "Блок_количина",
                "Промет_ден",
            ]
        )

    CORE_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    core_df.to_csv(CORE_CSV_PATH, sep=";", index=False, encoding="utf-8")

    # 2. data/latest.csv
    if stocks.empty:
        latest_df = pd.DataFrame(
            columns=[
                "Датум",
                "Име",
                "Сегмент",
                "Последна",
                "Макс",
                "Мин",
                "Просечна",
                "Промена_%",
                "Количина",
                "Блок_количина",
                "Промет_ден",
                "Денови_со_тргување_%",
                "Ликвидност",
            ]
        )
    else:
        max_date_iso = stocks["date_iso"].max()
        last_250_dates = sorted(stocks["date_iso"].unique())[-250:]
        win_df = stocks[stocks["date_iso"].isin(last_250_dates)].copy()
        win_df["qty_num"] = pd.to_numeric(win_df["qty"], errors="coerce").fillna(0.0)

        denom = len(last_250_dates)
        traded_days_by_name = (
            win_df[win_df["qty_num"] > 0]
            .groupby("name")["date_iso"]
            .nunique()
            .to_dict()
        )

        latest_stocks = stocks[stocks["date_iso"] == max_date_iso].copy()
        latest_rows = []
        for _, r in latest_stocks.iterrows():
            name_val = str(r.get("name", "")).strip()
            traded_cnt = traded_days_by_name.get(name_val, 0)
            traded_pct = (traded_cnt / denom * 100.0) if denom > 0 else 0.0
            turnover_k = pd.to_numeric(r.get("turnover_k"), errors="coerce")
            turnover_den = "" if pd.isna(turnover_k) else str(int(round(float(turnover_k) * 1000.0)))

            latest_rows.append(
                {
                    "Датум": fmt_date(max_date_iso),
                    "Име": name_val,
                    "Сегмент": str(r.get("segment", "")).strip(),
                    "Последна": fmt_num(r.get("last"), 2),
                    "Макс": fmt_num(r.get("high"), 2),
                    "Мин": fmt_num(r.get("low"), 2),
                    "Просечна": fmt_num(r.get("avg"), 2),
                    "Промена_%": fmt_num(r.get("pct"), 2),
                    "Количина": fmt_num(r.get("qty"), 0),
                    "Блок_количина": fmt_num(r.get("block_qty"), 0),
                    "Промет_ден": turnover_den,
                    "Денови_со_тргување_%": fmt_num(traded_pct, 2),
                    "Ликвидност": liquidity_label(traded_pct),
                }
            )

        latest_df = pd.DataFrame(latest_rows).sort_values(["Сегмент", "Име"]).reset_index(drop=True)

    latest_df.to_csv(LATEST_CSV_PATH, sep=";", index=False, encoding="utf-8")


if __name__ == "__main__":
    main()
