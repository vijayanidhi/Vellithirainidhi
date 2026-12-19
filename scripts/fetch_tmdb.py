"""
fetch_tmdb.py
Vellithirainidhi, step one (second source): download Vijay's film credits
from TMDB and save them raw, untouched, in data/raw/tmdb/.

Needs a .env file in the project root containing:  TMDB_API_KEY=your_key
Run from the project root:  python scripts/fetch_tmdb.py

This product uses the TMDB API but is not endorsed or certified by TMDB.
"""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

API = "https://api.themoviedb.org/3"
OUT = Path("data/raw/tmdb")

# Set this to Vijay's TMDB person ID once you've confirmed it, so the script
# never picks the wrong Vijay. Leave it as None to search by name.
PERSON_ID = 91547  # Vijay (IMDb nm0897201), confirmed
SEARCH_NAME = "Vijay"


def load_api_key():
    """Read TMDB_API_KEY from the .env file, so the key never sits in code."""
    env = Path(".env")
    if not env.exists():
        sys.exit("No .env file found. Create one with: TMDB_API_KEY=your_key")
    for line in env.read_text().splitlines():
        if line.startswith("TMDB_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("TMDB_API_KEY is missing from .env")


def get(path, key, **params):
    """Call one TMDB endpoint and return the JSON reply."""
    resp = requests.get(f"{API}{path}", params={"api_key": key, **params}, timeout=30)
    resp.raise_for_status()
    time.sleep(0.05)  # stay well under TMDB's rate limits
    return resp.json()


def find_person(key):
    """Search for Vijay and pick the actor known mainly for Tamil films."""
    results = get("/search/person", key, query=SEARCH_NAME)["results"]
    print(f"Search results for '{SEARCH_NAME}':")
    for p in results[:8]:
        titles = [k.get("title") or k.get("name") for k in p.get("known_for", [])]
        print(f"  id={p['id']:<8} {p['name']:<22} known for: {titles}")

    for p in results:
        tamil = any(k.get("original_language") == "ta" for k in p.get("known_for", []))
        if p["name"] == SEARCH_NAME and p.get("known_for_department") == "Acting" and tamil:
            return p["id"]
    sys.exit("Couldn't pick Vijay automatically. Set PERSON_ID at the top of the script.")


def main():
    key = load_api_key()
    person_id = PERSON_ID or find_person(key)

    person = get(f"/person/{person_id}", key, append_to_response="movie_credits,external_ids")
    print(f"\nUsing: {person['name']} (TMDB id {person_id}, "
          f"IMDb {person.get('external_ids', {}).get('imdb_id')})")

    (OUT / "movies").mkdir(parents=True, exist_ok=True)
    (OUT / "person.json").write_text(
        json.dumps(person, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Every film he acted in, with full details for each one.
    cast = person["movie_credits"]["cast"]
    for i, credit in enumerate(cast, 1):
        movie = get(
            f"/movie/{credit['id']}", key,
            append_to_response="credits,external_ids,alternative_titles,translations,release_dates",
        )
        (OUT / "movies" / f"{credit['id']}.json").write_text(
            json.dumps(movie, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  [{i}/{len(cast)}] {movie.get('release_date', '????')[:4]}  {movie['title']}")

    meta = {
        "source": "TMDB API v3",
        "person_id": person_id,
        "films_saved": len(cast),
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "attribution": "This product uses the TMDB API but is not endorsed or certified by TMDB.",
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"\nDone: {len(cast)} films saved to {OUT / 'movies'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
