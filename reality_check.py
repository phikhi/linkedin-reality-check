#!/usr/bin/env python3
"""LinkedIn Reality Check — calcule ce que le dashboard LinkedIn te cache.

Le dashboard te met les IMPRESSIONS sous le nez. Or « vu » ne veut rien dire : un
scroll sans arrêt compte quand même. Ce script calcule le vrai signal de tes posts —
taux d'engagement réel + clics sur ton profil pour 1000 vues — à partir des exports
« SinglePostAnalytics » de LinkedIn, et les regroupe par thème.

Usage :
    python3 reality_check.py                     # lit ./exports/*.xlsx
    python3 reality_check.py --dir mes_exports   # autre dossier
    python3 reality_check.py --themes themes.csv # regroupe par thème (voir themes.csv.example)

Dépendance : openpyxl   (pip install -r requirements.txt)
Aucune connexion réseau. Tes données restent en local (voir .gitignore).
"""
import argparse
import csv
import glob
import os
import re
import sqlite3
import sys
import unicodedata

# Libellés LinkedIn (FR + EN) -> colonne. Matching tolérant (accents/casse/sous-chaîne),
# du plus spécifique au plus générique.
LABELS = [
    ("reach",          ["membres touches", "members reached"]),
    ("profile_views",  ["vues du profil", "profile views"]),
    ("followers",      ["abonnes gagnes", "followers gained"]),
    ("engagement",     ["engagement sur les reseaux", "social engagement"]),
    ("link_clicks",    ["engagement avec le lien", "clics sur le lien", "link clicks"]),
    ("impressions",    ["impressions"]),
    ("reactions",      ["reactions", "reactions"]),
    ("comments",       ["commentaires", "comments"]),
    ("reposts",        ["republications", "reposts"]),
    ("saves",          ["enregistrements", "saves"]),
]
COLS = ["impressions", "reach", "engagement", "reactions", "comments",
        "reposts", "saves", "link_clicks", "profile_views", "followers"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s) if s is not None else "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def to_int(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v)
    v = re.sub(r"[^\d-]", "", str(v))
    return int(v) if v not in ("", "-") else None


def read_export(path):
    """Parse un fichier SinglePostAnalytics_*.xlsx -> dict (url, date, métriques)."""
    try:
        import openpyxl
    except ImportError:
        sys.exit("openpyxl manquant. Installe : pip install -r requirements.txt")
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.worksheets[0]
    out = {"url": None, "date": None}
    for row in ws.iter_rows(values_only=True):
        if not row or row[0] is None:
            continue
        label = norm(row[0])
        val = row[1] if len(row) > 1 else None
        if label == "categorie":          # début de la section démographie -> stop
            break
        if "url du post" in label or label == "post url":
            out["url"] = str(val).strip() if val else None
        elif "date de publication" in label or "post publish date" in label:
            out["date"] = str(val).strip() if val else None
        else:
            for col, aliases in LABELS:
                if any(a in label for a in aliases):
                    iv = to_int(val)
                    if iv is not None:
                        out[col] = iv
                    break
    wb.close()
    return out


def load_themes(path):
    """themes.csv : colonnes match,theme -> liste (fragment_url, theme)."""
    if not path or not os.path.exists(path):
        return []
    rules = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            m = (r.get("match") or "").strip()
            t = (r.get("theme") or "").strip()
            if m and t:
                rules.append((m.lower(), t))
    return rules


def theme_of(url, rules):
    u = (url or "").lower()
    for frag, theme in rules:
        if frag in u:
            return theme
    return "(non classé)"


def build_db(exports, rules):
    conn = sqlite3.connect("reality.db")
    conn.execute("DROP TABLE IF EXISTS posts")
    conn.execute("CREATE TABLE posts (url TEXT PRIMARY KEY, date TEXT, theme TEXT, %s)"
                 % ", ".join("%s INTEGER" % c for c in COLS))
    for e in exports:
        if not e.get("url"):
            continue
        e["theme"] = theme_of(e["url"], rules)
        cols = ["url", "date", "theme"] + COLS
        conn.execute(
            "INSERT OR REPLACE INTO posts (%s) VALUES (%s)"
            % (", ".join(cols), ", ".join("?" * len(cols))),
            [e.get(c) for c in cols])
    conn.commit()
    return conn


def pct(num, den):
    return (100.0 * num / den) if (num is not None and den) else None


def fmt(v, suffix=""):
    return "—" if v is None else ("%.2f%s" % (v, suffix) if isinstance(v, float) else "%s%s" % (v, suffix))


def report(conn, has_themes):
    rows = conn.execute(
        "SELECT theme, date, impressions, reach, engagement, profile_views, followers, url "
        "FROM posts ORDER BY impressions DESC").fetchall()
    if not rows:
        sys.exit("Aucun post lu. Dépose des SinglePostAnalytics_*.xlsx dans le dossier d'exports.")

    print("\n=== PAR POST (trié par impressions) ===")
    print("%-9s %-16s %8s %8s %7s %7s %5s  %s"
          % ("date", "thème", "impr", "reach", "engag%", "clics/1k", "abo", "post"))
    for (theme, date, impr, reach, eng, pv, fol, url) in rows:
        slug = re.search(r"phikhi_|posts/[^_]*_([^/]+)", url or "")
        label = (url or "")[-24:]
        m = re.search(r"_([a-z0-9-]+?)-(?:share|ugcPost)", url or "")
        if m:
            label = m.group(1)[:24]
        print("%-9s %-16s %8s %8s %7s %7s %5s  %s"
              % (date or "—", (theme or "")[:16], fmt(impr), fmt(reach),
                 fmt(pct(eng, impr)), fmt(pct(pv, impr) * 10 if pct(pv, impr) is not None else None),
                 fmt(fol), label))

    if has_themes:
        print("\n=== PAR THÈME (le vrai signal) ===")
        agg = conn.execute("""
            SELECT theme, COUNT(*) n,
                   ROUND(AVG(impressions)) impr_moy,
                   ROUND(AVG(100.0*engagement/impressions), 2) engagement,
                   ROUND(AVG(1000.0*profile_views/impressions), 2) clics_profil_1k
            FROM posts WHERE impressions > 0
            GROUP BY theme ORDER BY engagement DESC""").fetchall()
        print("%-16s %4s %9s %9s %12s" % ("thème", "n", "impr.moy", "engag%", "clics/1k"))
        for (theme, n, impr, eng, cp) in agg:
            print("%-16s %4d %9s %9s %12s"
                  % ((theme or "")[:16], n, fmt(impr), fmt(eng), fmt(cp)))
        print("\n→ Compare la colonne 'reach/impressions' à 'engag%' et 'clics/1k'.")
        print("  Le plus vu est rarement le plus engageant. C'est tout le sujet.")
    else:
        print("\n(Astuce : crée un themes.csv — voir themes.csv.example — puis relance")
        print(" avec --themes themes.csv pour voir la perf PAR THÈME. C'est là que ça parle.)")
    print("\nBase SQLite écrite dans reality.db — requête-la toi-même si tu veux creuser.\n")


def main():
    ap = argparse.ArgumentParser(description="Ce que le dashboard LinkedIn te cache.")
    ap.add_argument("--dir", default="exports", help="dossier des exports .xlsx (défaut : exports/)")
    ap.add_argument("--themes", help="fichier themes.csv pour regrouper par thème")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.dir, "*.xlsx")))
    if not files:
        sys.exit("Aucun .xlsx dans '%s/'. Exporte tes stats LinkedIn (voir README) et dépose-les là."
                 % args.dir)
    exports = [read_export(f) for f in files]
    rules = load_themes(args.themes)
    conn = build_db(exports, rules)
    print("Posts lus : %d" % len(exports))
    report(conn, has_themes=bool(rules))


if __name__ == "__main__":
    main()
