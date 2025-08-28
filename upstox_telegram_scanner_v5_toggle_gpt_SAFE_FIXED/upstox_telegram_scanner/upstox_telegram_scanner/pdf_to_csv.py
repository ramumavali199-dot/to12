"""
Utility to convert your instrument-keys PDF to CSV.
Usage:
    python -m upstox_telegram_scanner.pdf_to_csv /path/to/FNO.pdf /path/to/instruments.csv
Notes:
    - Best-effort using pdfplumber; verify the output columns.
    - Expected headers: underlying,tradingsymbol,expiry,strike,option_type,instrument_key,lot_size
"""
import sys, pdfplumber, re, csv
from datetime import datetime

EXPECTED_HEADERS = ["underlying","tradingsymbol","expiry","strike","option_type","instrument_key","lot_size"]

def normalize_row(cells):
    # Heuristic normalization; edit as per your PDF layout
    row = [c.strip() for c in cells]
    # Attempt to standardize expiry YYYY-MM-DD
    try:
        for i, c in enumerate(row):
            if re.search(r"\d{1,2}[-/][A-Za-z]{3}[-/]\d{2,4}|\d{4}-\d{2}-\d{2}", c):
                dt = None
                for fmt in ("%d-%b-%Y","%d/%b/%Y","%Y-%m-%d","%d-%m-%Y","%d/%m/%Y"):
                    try:
                        dt = datetime.strptime(c.replace('/','-'), fmt)
                        break
                    except: pass
                if dt:
                    row[i] = dt.strftime("%Y-%m-%d")
    except Exception:
        pass
    return row

def run(pdf_path, out_csv):
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for t in tables:
                for r in t:
                    if not r: continue
                    rr = normalize_row([c or "" for c in r])
                    rows.append(rr)

    # Try to detect header row and map columns; if not found, just dump raw
    # You may need to manually map column indices depending on your PDF
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(EXPECTED_HEADERS)
        for r in rows:
            if len(r) < 6: 
                continue
            # naive mapping guess
            underlying = r[0]
            tradingsymbol = r[1]
            expiry = r[2]
            strike = r[3]
            option_type = r[4]
            instrument_key = r[5]
            lot_size = r[6] if len(r) > 6 else ""
            w.writerow([underlying,tradingsymbol,expiry,strike,option_type,instrument_key,lot_size])

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python -m upstox_telegram_scanner.pdf_to_csv <in.pdf> <out.csv>")
        sys.exit(1)
    run(sys.argv[1], sys.argv[2])
