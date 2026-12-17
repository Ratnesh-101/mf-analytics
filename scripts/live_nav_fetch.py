from pathlib import Path
import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
API_URL = "https://api.mfapi.in/mf/{code}"

SCHEMES = {
    "119018": "HDFC Large Cap",
    "119598": "SBI Large Cap",
    "120586": "ICICI Prudential Large Cap",
    "118632": "Nippon India Large Cap",
    "120465": "Axis Large Cap",
    "120152": "Kotak Large Cap",
}


def fetch_scheme(code: str) -> pd.DataFrame:
    resp = requests.get(API_URL.format(code=code), timeout=15)
    resp.raise_for_status()
    payload = resp.json()

    meta = payload["meta"]
    records = payload["data"]
    if not records:
        raise ValueError(f"Empty data returned for scheme {code}")

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
    df["nav"] = df["nav"].astype(float)
    df["scheme_code"] = meta["scheme_code"]
    df["scheme_name"] = meta["scheme_name"]
    df["fund_house"] = meta["fund_house"]

    df = df[["date", "nav", "scheme_code", "scheme_name", "fund_house"]]
    return df.sort_values("date", ascending=True).reset_index(drop=True)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    all_dfs = []
    failed_codes = []

    for code, expected_name in SCHEMES.items():
        try:
            df = fetch_scheme(code)
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"[{code}] FAILED: {exc}")
            failed_codes.append(code)
            continue

        out_path = RAW_DIR / f"nav_{code}.csv"
        df.to_csv(out_path, index=False)
        all_dfs.append(df)

        actual_name = str(df["scheme_name"].iloc[0])
        min_date = df["date"].iloc[0].strftime("%Y-%m-%d")
        max_date = df["date"].iloc[-1].strftime("%Y-%m-%d")
        latest_nav = df["nav"].iloc[-1]

        print(f"[{code}] Rows: {len(df)} | Range: {min_date} to {max_date} | Latest NAV: {latest_nav}")
        print(f"[{code}] Expected: {expected_name} | API: {actual_name}")
        expected_words = expected_name.lower().split()
        if not all(word in actual_name.lower() for word in expected_words):
            print(f"[{code}] MISMATCH: expected '{expected_name}', got '{actual_name}'")

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        combined.to_csv(RAW_DIR / "live_nav_all.csv", index=False)

    print(f"\nFailed codes: {failed_codes}")
    return failed_codes


if __name__ == "__main__":
    main()
