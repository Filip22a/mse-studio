import os
import time
from datetime import datetime, timedelta

import pandas as pd

from update import CSV_PATH, fetch_xls, parse


def main():
    start = datetime.strptime(os.environ["FROM_DATE"].strip(), "%d.%m.%Y")
    end = datetime.strptime(os.environ["TO_DATE"].strip(), "%d.%m.%Y")
    frames = []
    d = start
    while d <= end:
        if d.weekday() < 5:  # само работни денови
            ds = d.strftime("%d.%m.%Y")
            try:
                path = fetch_xls(ds)
                if path is None:
                    print(ds, "нема извештај")
                else:
                    df = parse(path, d.strftime("%Y-%m-%d"))
                    print(ds, "редови:", len(df), "| акции:", int((df["type"] == "stock").sum()))
                    frames.append(df)
            except (Exception, SystemExit) as e:
                print(ds, "ГРЕШКА:", e)
            time.sleep(1.0)
        d += timedelta(days=1)

    if not frames:
        print("Ништо не е додадено.")
        return

    new = pd.concat(frames, ignore_index=True)
    CSV_PATH.parent.mkdir(exist_ok=True)
    if CSV_PATH.exists():
        old = pd.read_csv(CSV_PATH)
        old = old[~old["date"].isin(new["date"].unique())]
        new = pd.concat([old, new], ignore_index=True)
    new = new.sort_values(["date", "segment", "name"]).reset_index(drop=True)
    new.to_csv(CSV_PATH, index=False)
    print("Запишано. Вкупно редови:", len(new), "| денови:", new["date"].nunique())


if __name__ == "__main__":
    main()  
