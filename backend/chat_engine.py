import json
import os
import re
import sys
from typing import Any

from dotenv import load_dotenv

from backend.f1_data import (
    EVENT_ALIASES,
    get_driver_laps,
    get_driver_race_comparison,
    get_fastest_drivers,
    get_lap_events,
    get_race_incidents_and_penalties,
    get_race_winner_and_strategy,
    get_season_driver_comparison,
    load_session,
)
from backend.knowledge import (
    extract_knowledge_tables_and_charts,
    load_knowledge_base,
    search_knowledge,
)

load_dotenv()

DRIVER_NAME_TO_CODE = {
    "verstappen": "VER", "max": "VER", "ver": "VER",
    "perez": "PER", "checo": "PER", "sergio": "PER", "per": "PER",
    "hamilton": "HAM", "lewis": "HAM", "ham": "HAM",
    "russell": "RUS", "george": "RUS", "rus": "RUS",
    "leclerc": "LEC", "charles": "LEC", "lec": "LEC",
    "sainz": "SAI", "carlos": "SAI", "sai": "SAI",
    "norris": "NOR", "lando": "NOR", "nor": "NOR",
    "piastri": "PIA", "oscar": "PIA", "pia": "PIA",
    "alonso": "ALO", "fernando": "ALO", "alo": "ALO",
    "stroll": "STR", "lance": "STR", "str": "STR",
    "gasly": "GAS", "pierre": "GAS", "gas": "GAS",
    "ocon": "OCO", "esteban": "OCO", "oco": "OCO",
    "albon": "ALB", "alex": "ALB", "alb": "ALB",
    "sargeant": "SAR", "logan": "SAR", "sar": "SAR",
    "tsunoda": "TSU", "yuki": "TSU", "tsu": "TSU",
    "ricciardo": "RIC", "daniel": "RIC", "ric": "RIC",
    "lawson": "LAW", "liam": "LAW", "law": "LAW",
    "bottas": "BOT", "valtteri": "BOT", "bot": "BOT",
    "zhou": "ZHO", "guanyu": "ZHO", "zho": "ZHO",
    "magnussen": "MAG", "kevin": "MAG", "mag": "MAG",
    "hulkenberg": "HUL", "nico": "HUL", "hul": "HUL",
    "colapinto": "COL", "franco": "COL", "col": "COL",
    "bearman": "BEA", "oliver": "BEA", "bea": "BEA",
    "de vries": "DEV", "nyck": "DEV", "dev": "DEV",
}

F1_DOMAIN_TERMS = {
    "f1", "formula", "gp", "grand prix", "drs", "pit", "tyre", "tire", "tires", "tyres",
    "lap", "laps", "qualifying", "quali", "sprint", "race", "pole", "fastest", "safety car",
    "vsc", "red flag", "yellow flag", "blue flag", "track limits", "parc ferme",
    "cost cap", "undercut", "overcut", "stint", "box", "points", "p1", "p2", "p3",
    "p4", "p5", "p6", "p7", "p8", "p9", "p10", "champion", "championship", "circuit",
    "track", "red bull", "mercedes", "ferrari", "mclaren", "aston martin", "alpine",
    "williams", "haas", "sauber", "alphatauri", "rb", "pace", "weather", "strategy",
    "compound", "soft", "medium", "hard", "intermediate", "wet", "pirelli", "grid",
    "penalty", "penalties", "dnf", "retired", "crash", "incident", "overtake",
}


def _is_f1_related(text: str, drivers: list[str], event: str | None) -> bool:
    if drivers or event:
        return True
    q_l = text.lower()
    for term in F1_DOMAIN_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", q_l):
            return True
    return False


def extract_drivers(text: str) -> list[str]:
    """Extract unique 3-letter F1 driver codes mentioned in the text, preserving order."""
    q_lower = text.lower()
    found: list[tuple[int, str]] = []
    for name, code in DRIVER_NAME_TO_CODE.items():
        for match in re.finditer(rf"\b{re.escape(name)}\b", q_lower):
            found.append((match.start(), code))
    found.sort(key=lambda x: x[0])
    ordered: list[str] = []
    for _, code in found:
        if code not in ordered:
            ordered.append(code)
    return ordered


def extract_event(text: str) -> str | None:
    """Extract an F1 Grand Prix or circuit name from the question."""
    q_lower = text.lower()
    for alias in sorted(EVENT_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", q_lower):
            return EVENT_ALIASES[alias]

    kb = load_knowledge_base()
    for trk in kb.get("tracks", []):
        gp = trk["gp"].lower()
        name = trk["name"].lower()
        loc = trk["location"].split(",")[0].lower()
        if gp in q_lower or name in q_lower or re.search(rf"\b{re.escape(loc)}\b", q_lower):
            return trk["gp"]
    return None


def extract_year(text: str, default_year: int = 2023) -> int:
    m = re.search(r"\b(201[89]|202[0-6])\b", text)
    return int(m.group(1)) if m else default_year


def extract_session_type(text: str) -> str:
    q = text.lower()
    if re.search(r"\b(sprint qualifying|sprint shootout|sq|ss)\b", q):
        return "SQ"
    if re.search(r"\bsprint\b", q):
        return "S"
    if re.search(r"\b(qualifying|quali|pole|q1|q2|q3|q)\b", q):
        return "Q"
    if re.search(r"\bfp1\b|practice 1", q):
        return "FP1"
    if re.search(r"\bfp2\b|practice 2", q):
        return "FP2"
    if re.search(r"\bfp3\b|practice 3", q):
        return "FP3"
    return "R"


def extract_limit(text: str, default: int = 5) -> int:
    m = re.search(r"\b(?:top|fastest)\s+(\d{1,2})\b|\b(\d{1,2})\s+fastest\b", text.lower())
    if m:
        val = int(m.group(1) or m.group(2))
        return max(1, min(val, 20))
    return default


def extract_lap_number(text: str) -> int | None:
    m = re.search(r"\blap\s+(\d{1,3})\b", text.lower())
    return int(m.group(1)) if m else None


def classify_question(
    question: str,
    default_year: int = 2023,
    fallback_event: str | None = None,
) -> dict[str, Any]:
    """Step 1: Classify question into STATS, KNOWLEDGE, or COMPARISON (or OFF_TOPIC) and extract parameters."""
    q = question.strip()
    q_lower = q.lower()
    drivers = extract_drivers(q)
    event = extract_event(q)
    year = extract_year(q, default_year=default_year)
    session_type = extract_session_type(q)
    lap_number = extract_lap_number(q)
    limit = extract_limit(q, default=5)

    if event is None and fallback_event is not None and re.search(
        r"\b(the race|that race|in the gp|the qualifying|in qualifying|each driver|every driver)\b",
        q_lower,
    ):
        event = fallback_event

    if not _is_f1_related(q, drivers, event):
        return {"question_type": "OFF_TOPIC", "drivers": [], "event": None, "year": year}

    is_compare = (
        len(drivers) >= 2
        or bool(re.search(r"\b(compare|comparison|vs|versus|against|head to head)\b", q_lower))
    )
    if is_compare and len(drivers) >= 2:
        return {
            "question_type": "COMPARISON",
            "drivers": drivers,
            "event": event,
            "year": year,
            "session_type": session_type if ("qualifying" in q_lower or "quali" in q_lower or re.search(r"\bq\b", q_lower)) else "R",
        }

    stats_triggers = [
        r"\bfastest\b", r"\bpole\b", r"\blap times?\b", r"\blap\s+\d+\b",
        r"\bwho won\b", r"\bwinner\b", r"\bpodium\b", r"\bresults?\b",
        r"\bwhat tires\b", r"\bwhat tyres\b", r"\btires? did\b", r"\btyres? did\b",
        r"\bstrategy\b", r"\bpit stops?\b", r"\bstints?\b", r"\bweather\b",
        r"\bwhat happened\b", r"\bqualifying\b", r"\bquali\b", r"\bq\s+20\d{2}\b",
        r"\bpenalt(?:y|ies)\b", r"\bdnfs?\b", r"\bretired\b", r"\btrack limits\b",
    ]
    has_stats_intent = any(re.search(p, q_lower) for p in stats_triggers)

    knowledge_only_triggers = [
        r"^what is\b", r"^explain\b", r"^how does\b", r"^how many points\b",
        r"\bwhat is drs\b", r"\bwhat is undercut\b", r"\bwhat is overcut\b",
        r"\bpoints does p\d+\b", r"\bsprint format\b", r"\bqualifying format\b",
        r"\bwho is\b", r"\bchampions?\b", r"\blap record\b", r"\bdrs zones?\b",
    ]
    is_explicit_knowledge = (
        any(re.search(p, q_lower) for p in knowledge_only_triggers)
        and lap_number is None
        and not re.search(r"\b(201[89]|202[0-6])\b", q_lower)
    )

    if (has_stats_intent or event is not None or lap_number is not None) and not is_explicit_knowledge:
        sub_intent = "fastest"
        if lap_number is not None:
            sub_intent = "lap_events"
        elif any(k in q_lower for k in ["weather", "rain", "temperature", "wind", "humidity"]):
            sub_intent = "weather"
        elif any(k in q_lower for k in ["penalty", "penalties", "dnf", "dnfs", "retired", "crash", "incident", "safety car", "red flag"]):
            sub_intent = "incidents"
        elif len(drivers) == 1 and any(k in q_lower for k in ["lap times", "laps", "every lap", "stints"]):
            sub_intent = "driver_laps"
        elif any(k in q_lower for k in ["won", "winner", "strategy", "tire", "tyre", "stint", "pit stop", "pit", "podium", "results"]):
            sub_intent = "winner_strategy"
        elif any(k in q_lower for k in ["fastest", "top ", "pole", "qualifying", "quali"]) or re.search(r"\bq\b", q_lower):
            sub_intent = "fastest"
        elif event is not None:
            sub_intent = "winner_strategy"

        return {
            "question_type": "STATS",
            "sub_intent": sub_intent,
            "drivers": drivers,
            "event": event,
            "year": year,
            "session_type": session_type,
            "limit": limit,
            "lap_number": lap_number,
        }

    return {
        "question_type": "KNOWLEDGE",
        "drivers": drivers,
        "event": event,
        "year": year,
    }


def _fetch_weather(year: int, event: str, session_type: str = "R") -> dict[str, Any]:
    sess = load_session(year, event, session_type, weather=True, messages=False)
    event_name = sess.event["EventName"]
    source = f"FastF1 {year} {event_name} Weather"
    w = sess.weather_data
    if w is None or w.empty:
        return {"year": year, "event": event_name, "available": False, "source": source}
    return {
        "year": year,
        "event": event_name,
        "available": True,
        "air_temp_min": round(float(w["AirTemp"].min()), 1),
        "air_temp_max": round(float(w["AirTemp"].max()), 1),
        "track_temp_min": round(float(w["TrackTemp"].min()), 1),
        "track_temp_max": round(float(w["TrackTemp"].max()), 1),
        "humidity_avg": round(float(w["Humidity"].mean()), 1),
        "rainfall": bool(w["Rainfall"].any()),
        "source": source,
    }


def _build_fastest_payload(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None, list[dict[str, str]]]:
    rows = data.get("rows", [])
    if not rows:
        return data, None, None, []
    is_quali = data["session"] in ("Qualifying", "Sprint Qualifying", "Sprint Shootout")
    cols = ["Position", "Driver", "Team", "Lap Time", "Gap"]
    table_rows = []
    for r in rows:
        table_rows.append({
            "Position": r["Position"],
            "Driver": f"{r['Driver']} · {r['FullName']}" if r.get("FullName") and r["FullName"] != r["Driver"] else r["Driver"],
            "Team": r["Team"],
            "Lap Time": r["Lap Time"],
            "Gap": r["Gap"],
        })

    table_data = {
        "title": f"{data['year']} {data['event']} — {data['session']} Top {len(rows)}",
        "columns": cols,
        "rows": table_rows,
    }
    valid_chart = [r for r in rows if r.get("lap_time_seconds") is not None]
    chart_data = {
        "title": f"Lap Time Delta ({data['session']})",
        "type": "bar",
        "value_label": "Lap Time (s)",
        "unit": "s",
        "lower_is_better": True,
        "items": [
            {
                "label": r["Driver"],
                "team": r["Team"],
                "value": r["lap_time_seconds"],
                "display": r["Lap Time"],
            }
            for r in valid_chart
        ],
    } if valid_chart else None

    p1 = rows[0]
    highlights = [
        {"label": "Pole / P1" if is_quali else "Fastest", "value": f"{p1['Driver']} · {p1['Lap Time']}"},
        {"label": "Team", "value": p1["Team"]},
    ]
    if len(rows) >= 2:
        highlights.append({"label": "P2 Margin", "value": f"{rows[1]['Driver']} ({rows[1]['Gap']})"})
    return data, table_data, chart_data, highlights


def _build_winner_strategy_payload(data: dict[str, Any], question: str) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None, list[dict[str, str]]]:
    drivers = data.get("drivers", [])
    if not drivers:
        return data, None, None, []
    q_l = question.lower()
    show_all = any(k in q_l for k in ["each driver", "every driver", "all drivers", "everyone", "field"])
    display_drivers = drivers if show_all else drivers[:10]

    table_data = {
        "title": f"{data['year']} {data['event']} — Race Results & Tire Strategy",
        "columns": ["Pos", "Driver", "Team", "Grid", "Pit Stops", "Strategy", "Fastest Lap"],
        "rows": [
            {
                "Pos": d["Pos"],
                "Driver": d["Driver"],
                "Team": d["Team"],
                "Grid": d["Grid"],
                "Pit Stops": d["Pit Stops"],
                "Strategy": d["Strategy"],
                "Fastest Lap": d["Fastest Lap"],
            }
            for d in display_drivers
        ],
    }
    chart_data = {
        "title": "Pit Stops by Top 10 Finishers",
        "type": "bar",
        "value_label": "Pit Stops",
        "unit": "stops",
        "items": [
            {
                "label": d["Driver"],
                "team": d["Team"],
                "value": d["Pit Stops"],
                "display": f"{d['Pit Stops']} stop{'s' if d['Pit Stops'] != 1 else ''}",
            }
            for d in drivers[:10]
        ],
    }

    highlights = []
    w = data.get("winner") or {}
    if w:
        highlights.append({"label": "Winner", "value": f"{w['Driver']} ({w['Team']})"})
        if data.get("winning_margin_to_p2") and data["winning_margin_to_p2"] != "-":
            highlights.append({"label": "Margin to P2", "value": data["winning_margin_to_p2"]})
        highlights.append({"label": "Winner Stops", "value": f"{w['Pit Stops']} stops"})
    fl = data.get("race_fastest_lap") or {}
    if fl.get("driver"):
        highlights.append({"label": "Fastest Lap", "value": f"{fl['driver']} · {fl['time']}"})
    return data, table_data, chart_data, highlights


def _build_driver_laps_payload(data: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[dict[str, str]]]:
    laps = [l for l in data.get("laps", []) if l.get("LapTimeSeconds") is not None]
    if not laps:
        return None, None, []
    sample_laps = laps[:25]
    table_data = {
        "title": f"{data['year']} {data['event']} — {data['driver']} Lap Times (First {len(sample_laps)} of {len(laps)})",
        "columns": ["Lap", "Pos", "Lap Time", "Compound", "Tyre Life", "Stint"],
        "rows": [
            {
                "Lap": l["Lap"],
                "Pos": l["Position"] if l["Position"] is not None else "-",
                "Lap Time": l["LapTime"],
                "Compound": l["Compound"],
                "Tyre Life": l["TyreLife"] if l["TyreLife"] is not None else "-",
                "Stint": l["Stint"] if l["Stint"] is not None else "-",
            }
            for l in sample_laps
        ],
    }
    stints = data.get("stints", [])
    chart_data = {
        "title": f"{data['driver']} Stint Lengths (Laps)",
        "type": "bar",
        "value_label": "Laps",
        "unit": "laps",
        "items": [
            {
                "label": f"S{s['stint']} {s['compound'].title()}",
                "value": s["laps"],
                "display": f"{s['laps']} laps (L{s['start_lap']}-{s['end_lap']})",
            }
            for s in stints
        ],
    } if stints else None

    highlights = [
        {"label": "Driver", "value": data["driver"]},
        {"label": "Total Laps", "value": str(data.get("total_laps", 0))},
        {"label": "Fastest Lap", "value": data.get("fastest_lap", "-")},
        {"label": "Clean Avg Pace", "value": data.get("clean_avg_pace", "-")},
    ]
    return table_data, chart_data, highlights


def _build_incidents_payload(data: dict[str, Any]) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    rows = []
    for n in data.get("neutralizations", []):
        rows.append({"Type": "Safety Car / Flag", "Lap": n["Lap"] or "-", "Details": n["Message"]})
    for p in data.get("penalties", []):
        rows.append({"Type": "Penalty / Warning", "Lap": p["Lap"] or "-", "Details": p["Message"]})
    for d in data.get("dnfs", []):
        rows.append({"Type": "Retirement / DNF", "Lap": "-", "Details": f"{d['Driver']} ({d['Team']}) — {d['Status']}"})

    table_data = {
        "title": f"{data['year']} {data['event']} — Penalties, Neutralizations & DNFs",
        "columns": ["Type", "Lap", "Details"],
        "rows": rows[:25],
    } if rows else None

    highlights = [
        {"label": "Penalties / Flags", "value": str(len(data.get("penalties", [])))},
        {"label": "SC / VSC / Red", "value": str(len(data.get("neutralizations", [])))},
        {"label": "DNFs", "value": str(len(data.get("dnfs", [])))},
    ]
    return table_data, highlights


def _build_comparison_payload(data: dict[str, Any], is_race: bool) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[dict[str, str]]]:
    drivers = data.get("drivers", [])
    if not drivers:
        return None, None, []

    if is_race:
        table_data = {
            "title": f"{data['year']} {data['event']} — Driver Pace & Strategy Comparison",
            "columns": ["Driver", "Finish", "Grid", "Avg Pace (Clean)", "Fastest Lap", "Pit Stops", "Strategy"],
            "rows": [
                {
                    "Driver": f"{d['Driver']} · {d['FullName']}",
                    "Finish": d["Finish"],
                    "Grid": d["Grid"],
                    "Avg Pace (Clean)": d["Avg Pace (Clean)"],
                    "Fastest Lap": d["Fastest Lap"],
                    "Pit Stops": d["Pit Stops"],
                    "Strategy": d["Strategy"],
                }
                for d in drivers
            ],
        }
        pace_items = [
            {
                "label": d["Driver"],
                "team": d.get("Team", ""),
                "value": d["clean_avg_seconds"],
                "display": d["Avg Pace (Clean)"],
            }
            for d in drivers
            if d.get("clean_avg_seconds") is not None
        ]
        chart_data = {
            "title": "Clean Average Race Pace (Lower = Faster)",
            "type": "bar",
            "value_label": "Seconds",
            "unit": "s",
            "lower_is_better": True,
            "items": pace_items,
        } if pace_items else None

        highlights = []
        if data.get("pace_delta_summary"):
            highlights.append({"label": "Pace Delta", "value": data["pace_delta_summary"]})
        for d in drivers[:2]:
            highlights.append({"label": f"{d['Driver']} Finish", "value": f"P{d['Finish']} (Grid P{d['Grid']})"})
        return table_data, chart_data, highlights

    cols = [k for k in drivers[0].keys() if k not in ("FullName",)]
    table_data = {
        "title": f"{data['year']} Season Head-to-Head Comparison",
        "columns": cols,
        "rows": [{k: d.get(k, "-") for k in cols} for d in drivers],
    }
    chart_data = {
        "title": f"{data['year']} Season Points",
        "type": "bar",
        "value_label": "Points",
        "unit": "pts",
        "items": [
            {
                "label": d["Driver"],
                "team": d.get("Team", ""),
                "value": float(d.get("Points", 0)),
                "display": f"{d.get('Points', 0)} pts",
            }
            for d in drivers
        ],
    }
    highlights = []
    if data.get("head_to_head"):
        highlights.append({"label": "Race H2H", "value": data["head_to_head"]})
    for d in drivers[:2]:
        highlights.append({"label": f"{d['Driver']} {data['year']}", "value": f"{d.get('Points', 0)} pts · {d.get('Wins', 0)} wins"})
    return table_data, chart_data, highlights


def _build_lap_events_payload(data: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[dict[str, str]]]:
    if not data.get("available"):
        return None, None, []
    pit_ins = data.get("pit_ins", [])
    pos_changes = data.get("position_changes", [])

    rows = []
    for p in pit_ins:
        rows.append({
            "Event": p.get("Action", "Pit Stop"),
            "Driver": p["Driver"],
            "Details": f"P{p['Position']} ({p['Old Compound']} -> {p['New Compound']})",
        })
    for c in pos_changes[:10]:
        rows.append({
            "Event": "Position Change",
            "Driver": c["Driver"],
            "Details": f"{c['From']} -> {c['To']} ({c['Change']})",
        })
    for drv in data.get("retirements_since_prev_lap", []):
        rows.append({
            "Event": "Retirement / Stopped",
            "Driver": drv,
            "Details": f"Did not complete Lap {data['lap']}",
        })
    if not rows:
        for r in data.get("running_order_top10", [])[:5]:
            rows.append({
                "Event": "Running Order",
                "Driver": r["Driver"],
                "Details": f"P{r['Pos']} | {r['LapTime']} ({r['Compound']})",
            })

    table_data = {
        "title": f"{data['year']} {data['event']} — Lap {data['lap']} Events",
        "columns": ["Event", "Driver", "Details"],
        "rows": rows,
    }
    chart_data = {
        "title": f"Position Changes on Lap {data['lap']}",
        "type": "bar",
        "value_label": "Positions Moved",
        "unit": "pos",
        "items": [
            {
                "label": c["Driver"],
                "value": c["abs_change"],
                "display": f"{c['From']} -> {c['To']} ({c['Change']})",
            }
            for c in pos_changes[:6]
        ],
    } if pos_changes else None

    highlights = [
        {"label": "Track Status", "value": ", ".join(data.get("track_statuses", ["Green"]))},
        {"label": "Pit Stops", "value": str(len(pit_ins))},
        {"label": "Position Changes", "value": str(len(pos_changes))},
    ]
    if data.get("fastest_on_lap"):
        fl = data["fastest_on_lap"]
        highlights.append({"label": f"Fastest Lap {data['lap']}", "value": f"{fl['Driver']} · {fl['LapTime']}"})
    return table_data, chart_data, highlights


def _call_gemini(system_prompt: str, user_prompt: str) -> str | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
    except Exception as exc:
        print(f"[Gemini Init Error] {exc}", file=sys.stderr)
        return None

    for model_name in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"):
        try:
            model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=system_prompt,
            )
            resp = model.generate_content(
                user_prompt,
                generation_config={"temperature": 0.1, "max_output_tokens": 2500},
                request_options={"timeout": 20},
            )
            text = getattr(resp, "text", None)
            if text and text.strip():
                return text.strip()
        except Exception as exc:
            print(f"[Gemini {model_name} Error] {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
    return None


def _call_openai_fallback(system_prompt: str, user_prompt: str) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, timeout=12.0, max_retries=0)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.1,
            max_tokens=900,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = resp.choices[0].message.content
        return content.strip() if content else None
    except Exception:
        return None


def _deterministic_format(question: str, q_type: str, context: dict[str, Any]) -> str:
    """Strictly grounded deterministic formatter if no external LLM key is configured or reachable."""
    if q_type == "KNOWLEDGE":
        results = context.get("results", [])
        if not results:
            return "I don't have that data in my Formula 1 knowledge base."
        top = results[0]
        lines = [f"**{top['title']}**", "", top["summary"]]
        if top.get("details"):
            lines.append("")
            for d in top["details"][:5]:
                lines.append(f"- {d}")
        return "\n".join(lines)

    if q_type == "STATS":
        sub = context.get("sub_intent")
        data = context.get("data", {})
        if sub == "fastest":
            rows = data.get("rows", [])
            if not rows:
                return "I don't have lap time data for that session."
            p1 = rows[0]
            return f"**{p1['FullName']} ({p1['Driver']})** set the fastest time in **{data['year']} {data['event']} {data['session']}** with `{p1['Lap Time']}`, leading {rows[1]['Driver']} by `{rows[1]['Gap']}`." if len(rows) > 1 else f"**{p1['Driver']}** led with `{p1['Lap Time']}`."
        if sub == "winner_strategy":
            w = data.get("winner") or {}
            if not w:
                return "I don't have race strategy data for that event."
            return (
                f"**{w['FullName']} ({w['Driver']})** won the **{data['year']} {data['event']}** for **{w['Team']}** "
                f"(Grid P{w['Grid']}, {w['Pit Stops']} pit stops: {w['Strategy']})."
            )
        if sub == "lap_events":
            if not data.get("available"):
                return f"I don't have data for Lap {data.get('lap')} of that session."
            return f"On **Lap {data['lap']}** of the **{data['year']} {data['event']}**, track status was {', '.join(data.get('track_statuses', ['Green']))}, with {len(data.get('pit_ins', []))} pit stop(s) and {len(data.get('position_changes', []))} position change(s)."

    if q_type == "COMPARISON":
        data = context.get("data", {})
        drivers = data.get("drivers", [])
        if not drivers:
            return "I don't have comparison data for those drivers."
        return data.get("pace_delta_summary") or data.get("head_to_head") or f"Comparison ready for {', '.join(d['Driver'] for d in drivers)}."

    return "I don't have that data."


def _phrase_with_llm(question: str, q_type: str, context: dict[str, Any], has_table: bool) -> str:
    """Step 2: LLM acts as a Formula 1 Pit Wall Analyst, phrasing crisp, accurate answers strictly from Verified Data."""
    system_prompt = (
        "You are an expert Formula 1 Race Engineer & Pit Wall Analyst. You ONLY answer Formula 1 questions using the "
        "VERIFIED DATA provided to you in JSON.\n\n"
        "STRICT ACCURACY RULES:\n"
        "1. NEVER invent, guess, or pull any lap time, position, pit stop lap, point tally, or stat from memory. Use ONLY numbers and facts present in the Verified Data JSON.\n"
        "2. If a detail requested by the user is absent from Verified Data, explicitly state: \"I don't have that data.\"\n"
        "3. Note timestamps/lap references accurately: e.g. if `race_control_messages_logged_during_lap` mentions a track-limit deletion for an earlier lap (like 'LAP 5'), explicitly clarify that Race Control published the deletion during this lap for an earlier lap's infringement.\n\n"
        "FORMATTING & STYLE RULES (VERY IMPORTANT):\n"
        "1. Start immediately with a direct, crystal-clear 1–2 sentence headline answer containing the exact core facts (names, times, gaps, or points in **bold** / `code`).\n"
        "2. When `has_table` is true, DO NOT robotically repeat every row of the table line-by-line. Instead, provide **2 to 4 sharp, high-signal analytical bullet points** (e.g., winning margin, qualifying Q1→Q3 progression, pit stop lap timing & undercut/fastest-lap strategy, compound pace comparison, grid-to-finish gains, or specific rule exceptions).\n"
        "3. Keep responses concise, scannable, and authoritative — zero filler, zero generic fluff."
    )

    # Trim oversized raw arrays before sending to LLM while keeping all key stats
    compact_context = json.loads(json.dumps(context, default=str))
    if isinstance(compact_context.get("data"), dict) and "laps" in compact_context["data"]:
        compact_context["data"]["laps_sample"] = compact_context["data"]["laps"][:15]
        del compact_context["data"]["laps"]

    user_prompt = (
        f"User Question: {question}\n"
        f"Classification: {q_type}\n"
        f"UI Table Displayed Alongside Answer: {has_table}\n"
        f"Verified Data (JSON):\n{json.dumps(compact_context, indent=2)}\n\n"
        "Write the Pit Wall Analyst response strictly from Verified Data."
    )

    llm_text = _call_gemini(system_prompt, user_prompt)
    if llm_text:
        return llm_text

    llm_text = _call_openai_fallback(system_prompt, user_prompt)
    if llm_text:
        return llm_text

    return _deterministic_format(question, q_type, context)


def answer_question(question: str, year: int = 2023, fallback_event: str | None = None) -> dict[str, Any]:
    """Full 2-step F1 RAG pipeline: classify -> fetch verified data -> phrase answer."""
    classification = classify_question(question, default_year=year, fallback_event=fallback_event)
    q_type = classification["question_type"]

    if q_type == "OFF_TOPIC":
        return {
            "answer_text": "I only answer Formula 1 questions using real FastF1 telemetry and FIA F1 rules. Ask me about qualifying lap times, race tire strategies, lap-by-lap events, DRS rules, or driver comparisons.",
            "table_data": None,
            "chart_data": None,
            "highlights": [],
            "sources": ["F1 Knowledge Chatbot Scope Guard"],
            "question_type": "KNOWLEDGE",
        }

    table_data: dict[str, Any] | None = None
    chart_data: dict[str, Any] | None = None
    highlights: list[dict[str, str]] = []
    sources: list[str] = []
    context: dict[str, Any] = {}

    if q_type == "KNOWLEDGE":
        kb_res = search_knowledge(question, limit=4)
        results = kb_res.get("results", [])
        sources = kb_res.get("sources", ["F1 Rules 2024"])
        table_data, chart_data = extract_knowledge_tables_and_charts(results, question)
        context = {"results": results}

    elif q_type == "STATS":
        sub = classification["sub_intent"]
        ev = classification.get("event")
        yr = classification["year"]
        sess_type = classification["session_type"]

        if not ev:
            kb_res = search_knowledge(question, limit=4)
            results = kb_res.get("results", [])
            if results:
                q_type = "KNOWLEDGE"
                sources = kb_res.get("sources", ["F1 Rules 2024"])
                table_data, chart_data = extract_knowledge_tables_and_charts(results, question)
                context = {"results": results}
            else:
                return {
                    "answer_text": "I don't have that data without a Grand Prix specified. Please name the Grand Prix and year (for example, `2023 Austrian GP`).",
                    "table_data": None,
                    "chart_data": None,
                    "highlights": [],
                    "sources": ["FastF1"],
                    "question_type": "STATS",
                }
        else:
            try:
                if sub == "fastest":
                    data = get_fastest_drivers(yr, ev, sess_type, limit=classification["limit"])
                    data, table_data, chart_data, highlights = _build_fastest_payload(data)
                elif sub == "winner_strategy":
                    data = get_race_winner_and_strategy(yr, ev)
                    data, table_data, chart_data, highlights = _build_winner_strategy_payload(data, question)
                elif sub == "lap_events":
                    data = get_lap_events(yr, ev, classification["lap_number"], session_type=sess_type)
                    table_data, chart_data, highlights = _build_lap_events_payload(data)
                elif sub == "driver_laps":
                    drv = classification["drivers"][0] if classification["drivers"] else "VER"
                    data = get_driver_laps(yr, ev, session_type=sess_type, driver=drv)
                    table_data, chart_data, highlights = _build_driver_laps_payload(data)
                elif sub == "incidents":
                    data = get_race_incidents_and_penalties(yr, ev, session_type=sess_type)
                    table_data, highlights = _build_incidents_payload(data)
                elif sub == "weather":
                    data = _fetch_weather(yr, ev, session_type=sess_type)
                    if data.get("available"):
                        highlights = [
                            {"label": "Air Temp", "value": f"{data['air_temp_min']}–{data['air_temp_max']}°C"},
                            {"label": "Track Temp", "value": f"{data['track_temp_min']}–{data['track_temp_max']}°C"},
                            {"label": "Rainfall", "value": "Yes (Wet)" if data["rainfall"] else "Dry"},
                        ]
                else:
                    data = get_race_winner_and_strategy(yr, ev)
                    data, table_data, chart_data, highlights = _build_winner_strategy_payload(data, question)

                sources = [data.get("source", f"FastF1 {yr} {ev}")]
                if sub == "winner_strategy":
                    sources.append("F1 Tires & Strategy Rules 2024")
                context = {"sub_intent": sub, "data": data}
            except Exception as exc:
                return {
                    "answer_text": f"I don't have that data from FastF1 ({exc}). Please check the Grand Prix name, session, or year.",
                    "table_data": None,
                    "chart_data": None,
                    "highlights": [],
                    "sources": [f"FastF1 {yr}"],
                    "question_type": "STATS",
                }

    elif q_type == "COMPARISON":
        drivers = classification["drivers"]
        ev = classification.get("event")
        yr = classification["year"]
        sess_type = classification.get("session_type", "R")

        kb_profiles = []
        for drv in drivers:
            kb_hit = search_knowledge(drv, limit=1).get("results", [])
            if kb_hit:
                kb_profiles.append(kb_hit[0])

        try:
            if ev:
                data = get_driver_race_comparison(yr, ev, drivers, session_type=sess_type)
                table_data, chart_data, highlights = _build_comparison_payload(data, is_race=True)
            else:
                data = get_season_driver_comparison(yr, drivers)
                table_data, chart_data, highlights = _build_comparison_payload(data, is_race=False)

            sources = [data.get("source", f"FastF1 {yr}"), "F1 Driver Profiles 2023-2024"]
            context = {"data": data, "driver_profiles": kb_profiles}
        except Exception as exc:
            return {
                "answer_text": f"I don't have that comparison data from FastF1 ({exc}).",
                "table_data": None,
                "chart_data": None,
                "highlights": [],
                "sources": [f"FastF1 {yr}"],
                "question_type": "COMPARISON",
            }

    answer_text = _phrase_with_llm(question, q_type, context, has_table=table_data is not None)
    return {
        "answer_text": answer_text,
        "table_data": table_data,
        "chart_data": chart_data,
        "highlights": highlights,
        "sources": sources,
        "question_type": q_type,
    }
