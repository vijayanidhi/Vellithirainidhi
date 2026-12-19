"""
fetch_filmography.py
Vellithirainidhi, step one: download Vijay's filmography from English and
Tamil Wikipedia and save it raw, untouched, in data/raw/.

Run from the project root:  python scripts/fetch_filmography.py
"""

import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

# The English page to start from. Redirects are followed automatically.
EN_TITLE = "Vijay filmography"

API = "https://{lang}.wikipedia.org/w/api.php"
# Wikipedia asks every script to identify itself with a User-Agent.
HEADERS = {
    "User-Agent": "Vellithirainidhi/0.1 (student project; vijayanidhipillai@gmail.com)"
}
OUT = Path("data/raw")


def api_get(lang, params):
    """Call the Wikipedia API for one language and return the JSON reply."""
    params = {**params, "format": "json", "formatversion": 2}
    resp = requests.get(API.format(lang=lang), params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"{lang} Wikipedia error: {data['error'].get('info')}")
    return data


def find_tamil_title(en_title):
    """Find the matching Tamil page through the English page's language links."""
    data = api_get("en", {
        "action": "query", "titles": en_title,
        "prop": "langlinks", "lllang": "ta", "redirects": 1,
    })
    page = data["query"]["pages"][0]
    links = page.get("langlinks", [])
    return links[0]["title"] if links else None


def fetch_page(lang, title):
    """Download a page's rendered HTML and the exact revision it came from."""
    parsed = api_get(lang, {
        "action": "parse", "page": title,
        "prop": "text|revid", "redirects": 1,
    })["parse"]
    return parsed["title"], parsed["revid"], parsed["text"]


def save_raw(lang, title, revid, html):
    """Save the page HTML, every table on it as CSV, and a record of the source."""
    folder = OUT / lang
    tables_dir = folder / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)

    (folder / "page.html").write_text(html, encoding="utf-8")

    try:
        tables = pd.read_html(io.StringIO(html))
    except ValueError:  # pandas raises this when a page has no tables
        tables = []

    summary = []
    for i, df in enumerate(tables):
        df.to_csv(tables_dir / f"table_{i:02d}.csv", index=False, encoding="utf-8-sig")
        summary.append({
            "file": f"table_{i:02d}.csv",
            "rows": len(df),
            "columns": [str(c) for c in df.columns][:8],
        })

    meta = {
        "language": lang,
        "title": title,
        "revision_id": revid,
        # A permanent link to the exact version downloaded, for citations.
        "permalink": f"https://{lang}.wikipedia.org/w/index.php?oldid={revid}",
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "license": "CC BY-SA 4.0 (attribute Wikipedia contributors)",
        "tables": summary,
    }
    (folder / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def report(lang, title, summary):
    print(f"\n[{lang}] {title}: {len(summary)} tables saved to {OUT / lang}")
    for t in summary:
        print(f"  {t['file']}: {t['rows']} rows | columns: {t['columns']}")


def main():
    en_title, en_rev, en_html = fetch_page("en", EN_TITLE)
    report("en", en_title, save_raw("en", en_title, en_rev, en_html))

    ta_title = find_tamil_title(en_title)
    if ta_title is None:
        print("\n[ta] No Tamil page is linked from the English page. "
              "Find it by hand and set its title here.")
        return 1
    ta_title, ta_rev, ta_html = fetch_page("ta", ta_title)
    report("ta", ta_title, save_raw("ta", ta_title, ta_rev, ta_html))

    print("\nDone. The raw files are untouched originals: never edit them by hand.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
