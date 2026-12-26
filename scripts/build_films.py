import re
import json
import pandas as pd
from pathlib import Path
from difflib import SequenceMatcher

WIKI_CSV = Path("data/raw/en/tables/table_01.csv")
TMDB_DIR = Path("data/raw/tmdb/movies")
VIJAY_TMDB_ID = 91547

def load_wiki(path):
    """Read the Wikipedia filmography table and return clean rows."""
    VJ_films = pd.read_csv(path)
    VJ_films = VJ_films.drop(columns='Ref.')
    VJ_films = VJ_films.rename(columns={"Year": "year", "Title": "title", "Role(s)": "role", "Notes":"notes"})
    VJ_films['notes'] = VJ_films['notes'].fillna('')
    footnote = r"\[[^\]]*\]"
    for col in ["title", "role", "notes"]:
        VJ_films[col] = VJ_films[col].str.replace(footnote, "", regex=True).str.strip()
    return VJ_films

def load_tmdb(folder):
    """Read every TMDB film file and return one clean record per film."""
    films = []
    for file in sorted(folder.glob("*.json")):
        movie = json.loads(file.read_text(encoding="utf-8"))

        cast = movie["credits"]["cast"]
        vijay = next((c for c in cast if c["id"] == VIJAY_TMDB_ID), None)
        directors = [c["name"] for c in movie["credits"]["crew"] if c["job"] == "Director"]
        alt_titles = [t["title"] for t in movie.get("alternative_titles", {}).get("titles", [])]
        date = movie.get("release_date") or ""

        films.append({
            "tmdb_id": movie["id"],
            "title": movie["title"],
            "original_title": movie["original_title"],
            "year": int(date[:4]) if date else None,
            "alt_titles": alt_titles,
            "directors": directors,
            "character": vijay["character"] if vijay else "",
            "billing_order": vijay["order"] if vijay else None,
            "imdb_id": movie.get("imdb_id"), 
        })
    return films

def normalize(title):
    """Make a title comparable: lowercase, no punctuation, single spaces."""
    title = title.lower()
    title = re.sub(r"[^a-z0-9 ]", "", title)
    title = re.sub(r"\s+", " ", title)
    return title.strip()

def similarity(a,b):
    """Score how alike two titles are, from 0.0 (nothing alike) to 1.0 (identical)."""
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()

def match(wiki_rows, tmdb_films, threshold=0.85):
    """Pair each Wikipedia row with its best TMDB film; return matches and leftovers."""
    matches, only_wiki = [], []
    used = set()

    for row in wiki_rows.to_dict("records"):
        candidates = [
            f for f in tmdb_films
            if f["year"] and abs(f["year"] - row["year"]) <= 1 and f["tmdb_id"] not in used
        ]

        best, best_score = None, 0.0
        for f in candidates:
            titles = [f["title"], f["original_title"]] + f["alt_titles"]
            score = max(similarity(row["title"],t) for t in titles)
            if score > best_score:
                best, best_score = f, score
            
        if best and best_score >= threshold:
            used.add(best["tmdb_id"])
            method = "exact" if best_score == 1.0 else "fuzzy"
            matches.append({"wiki": row, "tmdb": best, "score": round(best_score,2), "method": method})
        else:
            only_wiki.append(row)
        
    only_tmdb = [f for f in tmdb_films if f["tmdb_id"] not in used]
    return matches, only_wiki, only_tmdb
        

if __name__ == "__main__":
    rows = load_wiki(WIKI_CSV)
    print(rows.head(15))

    tmdb = load_tmdb(TMDB_DIR)
    print(len(tmdb), "TMDB films")
    print(tmdb[0])
    print(normalize("  Thuppakki!! "))
    print(normalize("Senthoorapandi"), "vs", normalize("Sendhoorapandi"))
    matches, only_wiki, only_tmdb = match(rows, tmdb)
    exact = sum(1 for m in matches if m["method"] == "exact")
    print(f"\n{len(matches)} matched ({exact} exact, {len(matches) - exact} fuzzy)")
    print(f"{len(only_wiki)} only on Wikipedia, {len(only_tmdb)} only on TMDB")
    for m in matches:
        if m["method"] == "fuzzy":
            print("FUZZY", m["score"], m["wiki"]["title"], "<->", m["tmdb"]["title"])
    for r in only_wiki:
        print("WIKI ONLY", r["year"], r["title"])
    for f in only_tmdb:
        print("TMDB ONLY", f["year"], f["title"])