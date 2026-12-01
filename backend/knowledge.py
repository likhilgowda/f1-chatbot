import json
import re
from pathlib import Path
from typing import Any

KNOWLEDGE_PATH = Path(__file__).resolve().parent / "data" / "f1_knowledge.json"

STOP_WORDS = {
    "what", "is", "the", "a", "an", "in", "of", "for", "to", "and", "or",
    "how", "many", "does", "do", "did", "get", "gets", "when", "can", "you",
    "who", "are", "was", "were", "tell", "me", "about", "explain", "simple",
    "words", "with", "on", "at", "by", "from", "f1", "formula", "1", "one",
    "rule", "rules", "mean", "meaning",
}

_KNOWLEDGE_CACHE: dict[str, Any] | None = None


def load_knowledge_base() -> dict[str, Any]:
    """Load and cache f1_knowledge.json."""
    global _KNOWLEDGE_CACHE
    if _KNOWLEDGE_CACHE is None:
        with KNOWLEDGE_PATH.open("r", encoding="utf-8") as f:
            _KNOWLEDGE_CACHE = json.load(f)
    return _KNOWLEDGE_CACHE


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOP_WORDS and len(t) > 1]


def _score_text(query_lower: str, query_tokens: list[str], text_blob: str, keywords: list[str] | None = None) -> float:
    blob_lower = text_blob.lower()
    score = 0.0

    if keywords:
        for kw in keywords:
            kw_l = kw.lower()
            if kw_l == query_lower:
                score += 12.0
            elif re.search(rf"\b{re.escape(kw_l)}\b", query_lower):
                score += 6.0 + len(kw_l.split()) * 1.5
            elif kw_l in query_lower:
                score += 3.5

    for tok in query_tokens:
        if re.search(rf"\b{re.escape(tok)}\b", blob_lower):
            score += 2.0
        elif tok in blob_lower:
            score += 0.8

    return score


def search_knowledge(query: str, limit: int = 5) -> dict[str, Any]:
    """Search the static F1 knowledge base and return ranked matches with structured context."""
    kb = load_knowledge_base()
    query_lower = query.strip().lower()
    query_tokens = _tokenize(query)
    if not query_tokens:
        query_tokens = re.findall(r"[a-z0-9]+", query_lower)

    matches: list[dict[str, Any]] = []

    for rule in kb.get("rules", []):
        blob = f"{rule['topic']} {rule['summary']} {' '.join(rule.get('details', []))}"
        score = _score_text(query_lower, query_tokens, blob, rule.get("keywords", []))
        if score > 0:
            matches.append({
                "category": "F1 Rules",
                "id": rule["id"],
                "title": rule["topic"],
                "summary": rule["summary"],
                "details": rule.get("details", []),
                "score": round(score, 2),
            })

    for fmt in kb.get("formats", []):
        blob = f"{fmt['topic']} {fmt['summary']} {' '.join(fmt.get('details', []))}"
        kws = list(fmt.get("keywords", []))
        if re.search(r"\bp(?:10|[1-9])\b", query_lower) and fmt["id"] == "points_system":
            kws.extend(["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10"])
        score = _score_text(query_lower, query_tokens, blob, kws)
        if score > 0:
            entry: dict[str, Any] = {
                "category": "Race Formats & Points",
                "id": fmt["id"],
                "title": fmt["topic"],
                "summary": fmt["summary"],
                "details": fmt.get("details", []),
                "score": round(score, 2),
            }
            if "points_table" in fmt:
                entry["points_table"] = fmt["points_table"]
            matches.append(entry)

    tires = kb.get("tires", {})
    if tires:
        compound_text = " ".join(
            f"{c['name']} {c['color']} {c['c_range']} {c['characteristics']}"
            for c in tires.get("compounds", [])
        )
        blob = f"{tires.get('topic', '')} {tires.get('summary', '')} {compound_text} {' '.join(tires.get('rules_and_degradation', []))}"
        score = _score_text(query_lower, query_tokens, blob, tires.get("keywords", []))
        if score > 0:
            matches.append({
                "category": "Tires & Compounds",
                "id": "tires",
                "title": tires["topic"],
                "summary": tires["summary"],
                "compounds": tires.get("compounds", []),
                "details": tires.get("rules_and_degradation", []),
                "score": round(score, 2),
            })

    for term in kb.get("strategy_terms", []):
        blob = f"{term['term']} {term['definition']}"
        score = _score_text(query_lower, query_tokens, blob, term.get("keywords", []) + [term["term"]])
        if score > 0:
            matches.append({
                "category": "Strategy Terms",
                "id": term["term"].lower().replace(" ", "_"),
                "title": term["term"],
                "summary": term["definition"],
                "details": [term["definition"]],
                "score": round(score, 2),
            })

    for drv in kb.get("drivers_2023_2024", []):
        blob = f"{drv['code']} {drv['name']} #{drv['number']} {drv['team']} {drv['nationality']} {drv.get('notes', '')}"
        kws = [drv["name"], drv["code"], drv["name"].split()[-1]]
        score = _score_text(query_lower, query_tokens, blob, kws)
        if score >= 2.5:
            matches.append({
                "category": "Drivers (2023-2024)",
                "id": f"driver_{drv['code'].lower()}",
                "title": f"{drv['name']} (#{drv['number']} - {drv['code']})",
                "summary": f"{drv['name']} drives for {drv['team']} ({drv['nationality']}), {drv['championships']} World Championship(s). {drv.get('notes', '')}".strip(),
                "driver": drv,
                "score": round(score, 2),
            })

    for team in kb.get("history", {}).get("top_teams", []):
        blob = f"{team['name']} {team['base']} {team['team_principal']} {team['power_unit']}"
        short_name = team["name"].split("(")[0].strip()
        score = _score_text(query_lower, query_tokens, blob, [short_name, team["team_principal"]])
        if score >= 2.5:
            matches.append({
                "category": "Teams",
                "id": f"team_{short_name.lower().replace(' ', '_')}",
                "title": team["name"],
                "summary": f"Based in {team['base']}, Team Principal: {team['team_principal']}, Power Unit: {team['power_unit']}, Constructors Titles: {team['constructors_titles']}.",
                "team": team,
                "score": round(score, 2),
            })

    champions = kb.get("history", {}).get("champions_2010_2024", [])
    champ_kws = ["champion", "champions", "world champion", "title", "championship", "won the championship"]
    champ_score = _score_text(query_lower, query_tokens, "champions 2010 2024 vettel hamilton rosberg verstappen", champ_kws)
    year_match = re.findall(r"\b(201[0-9]|202[0-4])\b", query_lower)
    if champ_score >= 3.0 or (year_match and any(w in query_lower for w in ["champion", "title", "won"])):
        filtered = [c for c in champions if str(c["year"]) in year_match] if year_match else champions
        matches.append({
            "category": "F1 Champions (2010-2024)",
            "id": "champions_2010_2024",
            "title": "Formula 1 World Drivers' Champions (2010-2024)",
            "summary": "Official FIA Formula One World Drivers' Champions from 2010 to 2024.",
            "champions": filtered,
            "score": round(max(champ_score, 6.0), 2),
        })

    for trk in kb.get("tracks", []):
        blob = f"{trk['name']} {trk['gp']} {trk['location']} {trk['lap_record']}"
        kws = [trk["name"], trk["gp"], trk["location"].split(",")[0]]
        score = _score_text(query_lower, query_tokens, blob, kws)
        if score >= 3.5:
            matches.append({
                "category": "Circuits & Tracks",
                "id": f"track_{trk['round']}",
                "title": f"{trk['name']} ({trk['gp']})",
                "summary": f"Location: {trk['location']} | Length: {trk['length_km']} km | Turns: {trk['turns']} | DRS Zones: {trk['drs_zones']} | Lap Record: {trk['lap_record']}",
                "track": trk,
                "score": round(score, 2),
            })

    if any(w in query_lower for w in ["all tracks", "24 tracks", "calendar", "list of tracks", "circuits"]):
        all_tracks = kb.get("tracks", [])
        matches.append({
            "category": "Circuits & Tracks",
            "id": "all_tracks",
            "title": f"Formula 1 Calendar Circuits ({len(all_tracks)} Tracks)",
            "summary": "Full list of 24 F1 circuits with length, turns, DRS zones, and lap records.",
            "tracks": all_tracks,
            "score": 10.0,
        })

    matches.sort(key=lambda x: x["score"], reverse=True)
    top_matches = matches[:limit]

    sources = list(kb.get("metadata", {}).get("sources", ["F1 Rules 2024"]))
    return {
        "query": query,
        "count": len(top_matches),
        "results": top_matches,
        "sources": sources,
    }


def extract_knowledge_tables_and_charts(results: list[dict[str, Any]], query: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Build optional structured table_data and chart_data when a knowledge result contains numeric tables."""
    if not results:
        return None, None

    top = results[0]
    q_lower = query.lower()

    if top.get("id") == "points_system" and "points_table" in top:
        pts = top["points_table"]
        table_data = {
            "title": "F1 Championship Points System",
            "columns": ["Position", "Grand Prix Points", "Sprint Points"],
            "rows": [
                {
                    "Position": row["position"],
                    "Grand Prix Points": row["gp_points"],
                    "Sprint Points": row["sprint_points"],
                }
                for row in pts
            ],
        }
        chart_data = {
            "title": "Grand Prix Points by Finishing Position",
            "type": "bar",
            "value_label": "Points",
            "unit": "pts",
            "items": [
                {"label": row["position"], "value": row["gp_points"], "display": f"{row['gp_points']} pts"}
                for row in pts
            ],
        }
        return table_data, chart_data

    if top.get("id") == "champions_2010_2024" and "champions" in top:
        champs = top["champions"]
        table_data = {
            "title": "F1 World Champions (2010-2024)",
            "columns": ["Year", "Driver", "Team", "Points"],
            "rows": [
                {
                    "Year": c["year"],
                    "Driver": c["driver"],
                    "Team": c["team"],
                    "Points": c["points"],
                }
                for c in champs
            ],
        }
        chart_data = {
            "title": "Champion Points Tally",
            "type": "bar",
            "value_label": "Points",
            "unit": "pts",
            "items": [
                {"label": f"{c['year']} {c['driver'].split()[-1]}", "value": float(c["points"]), "display": f"{c['points']} pts"}
                for c in champs
            ],
        }
        return table_data, chart_data

    if top.get("id") == "all_tracks" and "tracks" in top:
        tracks = top["tracks"]
        table_data = {
            "title": "F1 Circuits Reference",
            "columns": ["Round", "Grand Prix", "Circuit", "Length (km)", "Turns", "DRS Zones"],
            "rows": [
                {
                    "Round": t["round"],
                    "Grand Prix": t["gp"],
                    "Circuit": t["name"],
                    "Length (km)": t["length_km"],
                    "Turns": t["turns"],
                    "DRS Zones": t["drs_zones"],
                }
                for t in tracks
            ],
        }
        return table_data, None

    if top.get("id") == "tires" and "compounds" in top and ("tire" in q_lower or "tyre" in q_lower or "compound" in q_lower):
        table_data = {
            "title": "Pirelli F1 Tire Compounds",
            "columns": ["Compound", "Color", "C-Range", "Characteristics"],
            "rows": [
                {
                    "Compound": c["name"],
                    "Color": c["color"],
                    "C-Range": c["c_range"],
                    "Characteristics": c["characteristics"],
                }
                for c in top["compounds"]
            ],
        }
        return table_data, None

    return None, None
