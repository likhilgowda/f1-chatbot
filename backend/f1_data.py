import os
import tempfile
from pathlib import Path
from typing import Any

import fastf1
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _resolve_cache_dir() -> Path:
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV"):
        tmp_dir = Path(tempfile.gettempdir()) / "f1_cache"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        return tmp_dir
    local_dir = PROJECT_ROOT / "data" / "cache"
    try:
        local_dir.mkdir(parents=True, exist_ok=True)
        return local_dir
    except OSError:
        tmp_dir = Path(tempfile.gettempdir()) / "f1_cache"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        return tmp_dir


CACHE_DIR = _resolve_cache_dir()
fastf1.Cache.configure(cache_dir=str(CACHE_DIR))

_SESSION_CACHE: dict[tuple[int, str, str], Any] = {}
_SCHEDULE_CACHE: dict[int, pd.DataFrame] = {}

EVENT_ALIASES = {
    "austria": "Austrian Grand Prix",
    "austrian": "Austrian Grand Prix",
    "red bull ring": "Austrian Grand Prix",
    "spielberg": "Austrian Grand Prix",
    "bahrain": "Bahrain Grand Prix",
    "sakhir": "Bahrain Grand Prix",
    "saudi": "Saudi Arabian Grand Prix",
    "jeddah": "Saudi Arabian Grand Prix",
    "australia": "Australian Grand Prix",
    "melbourne": "Australian Grand Prix",
    "azerbaijan": "Azerbaijan Grand Prix",
    "baku": "Azerbaijan Grand Prix",
    "miami": "Miami Grand Prix",
    "imola": "Emilia Romagna Grand Prix",
    "emilia romagna": "Emilia Romagna Grand Prix",
    "monaco": "Monaco Grand Prix",
    "spain": "Spanish Grand Prix",
    "spanish": "Spanish Grand Prix",
    "barcelona": "Spanish Grand Prix",
    "canada": "Canadian Grand Prix",
    "canadian": "Canadian Grand Prix",
    "montreal": "Canadian Grand Prix",
    "britain": "British Grand Prix",
    "british": "British Grand Prix",
    "silverstone": "British Grand Prix",
    "hungary": "Hungarian Grand Prix",
    "hungarian": "Hungarian Grand Prix",
    "budapest": "Hungarian Grand Prix",
    "belgium": "Belgian Grand Prix",
    "belgian": "Belgian Grand Prix",
    "spa": "Belgian Grand Prix",
    "dutch": "Dutch Grand Prix",
    "netherlands": "Dutch Grand Prix",
    "zandvoort": "Dutch Grand Prix",
    "italy": "Italian Grand Prix",
    "italian": "Italian Grand Prix",
    "monza": "Italian Grand Prix",
    "singapore": "Singapore Grand Prix",
    "marina bay": "Singapore Grand Prix",
    "japan": "Japanese Grand Prix",
    "japanese": "Japanese Grand Prix",
    "suzuka": "Japanese Grand Prix",
    "qatar": "Qatar Grand Prix",
    "lusail": "Qatar Grand Prix",
    "usa": "United States Grand Prix",
    "united states": "United States Grand Prix",
    "austin": "United States Grand Prix",
    "cota": "United States Grand Prix",
    "mexico": "Mexico City Grand Prix",
    "brazil": "São Paulo Grand Prix",
    "sao paulo": "São Paulo Grand Prix",
    "interlagos": "São Paulo Grand Prix",
    "las vegas": "Las Vegas Grand Prix",
    "vegas": "Las Vegas Grand Prix",
    "abu dhabi": "Abu Dhabi Grand Prix",
    "yas marina": "Abu Dhabi Grand Prix",
    "china": "Chinese Grand Prix",
    "chinese": "Chinese Grand Prix",
    "shanghai": "Chinese Grand Prix",
}

SESSION_NAMES = {
    "Q": "Qualifying",
    "R": "Race",
    "S": "Sprint",
    "SQ": "Sprint Qualifying",
    "SS": "Sprint Shootout",
    "FP1": "Practice 1",
    "FP2": "Practice 2",
    "FP3": "Practice 3",
}


def format_lap_time(td: Any) -> str:
    """Format a pandas Timedelta or float seconds into M:SS.mmm."""
    if td is None or pd.isna(td):
        return "-"
    total_seconds = float(td) if isinstance(td, (int, float)) else td.total_seconds()
    if total_seconds <= 0:
        return "-"
    minutes = int(total_seconds // 60)
    seconds = total_seconds - (minutes * 60)
    if minutes > 0:
        return f"{minutes}:{seconds:06.3f}"
    return f"{seconds:.3f}"


def format_gap(td: Any) -> str:
    """Format a gap Timedelta into +S.mmm s."""
    if td is None or pd.isna(td):
        return "-"
    secs = td.total_seconds() if not isinstance(td, (int, float)) else float(td)
    if secs <= 0.0005:
        return "0.000s"
    return f"+{secs:.3f}s"


def get_schedule(year: int) -> pd.DataFrame:
    if year not in _SCHEDULE_CACHE:
        _SCHEDULE_CACHE[year] = fastf1.get_event_schedule(year, include_testing=False)
    return _SCHEDULE_CACHE[year]


def resolve_event_name(event_query: str, year: int) -> str:
    """Resolve a user-supplied GP or track name to an official FastF1 EventName."""
    q = event_query.strip().lower()
    for alias, official in EVENT_ALIASES.items():
        if alias in q:
            return official

    try:
        sched = get_schedule(year)
        for _, row in sched.iterrows():
            ev_name = str(row.get("EventName", ""))
            country = str(row.get("Country", ""))
            location = str(row.get("Location", ""))
            if ev_name.lower() in q or country.lower() in q or location.lower() in q:
                return ev_name
            if q in ev_name.lower() or q in country.lower() or q in location.lower():
                return ev_name
    except Exception:
        pass

    return event_query.strip()


def load_session(year: int, event: str, session_type: str = "R", weather: bool = False, messages: bool = False) -> Any:
    """Load and cache a FastF1 session (without heavy car telemetry)."""
    resolved = resolve_event_name(event, year)
    st = session_type.upper()
    key = (year, resolved, st)

    if key in _SESSION_CACHE:
        sess = _SESSION_CACHE[key]
        needs_reload = False
        if messages and getattr(sess, "_messages_loaded", False) is False:
            needs_reload = True
        if weather and getattr(sess, "_weather_loaded", False) is False:
            needs_reload = True
        if not needs_reload:
            return sess

    sess = fastf1.get_session(year, resolved, st)
    sess.load(telemetry=False, weather=weather, messages=messages)
    sess._weather_loaded = weather
    sess._messages_loaded = messages
    _SESSION_CACHE[key] = sess
    return sess


def get_fastest_drivers(year: int, event: str, session_type: str = "Q", limit: int = 5) -> dict[str, Any]:
    """Get top N fastest drivers and their lap times (including Q1/Q2/Q3) for a given GP session."""
    sess = load_session(year, event, session_type)
    event_name = sess.event["EventName"]
    sess_label = SESSION_NAMES.get(session_type.upper(), session_type)
    source = f"FastF1 {year} {event_name} {sess_label}"

    rows: list[dict[str, Any]] = []
    st = session_type.upper()

    if st in {"Q", "SQ", "SS"} and sess.results is not None and not sess.results.empty:
        res = sess.results.copy().sort_values(by="Position", na_position="last")
        best_times: list[tuple[int, Any, pd.Timedelta | None]] = []

        for _, r in res.iterrows():
            lap_td = None
            for col in ("Q3", "Q2", "Q1"):
                if col in r and pd.notna(r[col]):
                    lap_td = r[col]
                    break
            if lap_td is None and sess.laps is not None and not sess.laps.empty:
                drv_laps = sess.laps.pick_drivers(r["Abbreviation"])
                if not drv_laps.empty:
                    fastest = drv_laps.pick_fastest()
                    if fastest is not None and pd.notna(fastest.get("LapTime")):
                        lap_td = fastest["LapTime"]
            pos = int(r["Position"]) if pd.notna(r["Position"]) else 99
            best_times.append((pos, r, lap_td))

        valid_tds = [x[2] for x in best_times if x[2] is not None and pd.notna(x[2])]
        pole_td = min(valid_tds) if valid_tds else None

        for pos, r, lap_td in best_times[:limit]:
            gap_str = "-"
            if pole_td is not None and lap_td is not None:
                gap_str = "Pole" if lap_td == pole_td else format_gap(lap_td - pole_td)
            rows.append({
                "Position": pos if pos < 99 else "-",
                "Driver": str(r.get("Abbreviation", "")),
                "FullName": str(r.get("FullName", r.get("Abbreviation", ""))),
                "Team": str(r.get("TeamName", "")),
                "Lap Time": format_lap_time(lap_td),
                "Gap": gap_str,
                "Q1": format_lap_time(r.get("Q1")),
                "Q2": format_lap_time(r.get("Q2")),
                "Q3": format_lap_time(r.get("Q3")),
                "lap_time_seconds": round(lap_td.total_seconds(), 3) if lap_td is not None else None,
            })
    else:
        laps = sess.laps
        if laps is None or laps.empty:
            return {"event": event_name, "session": sess_label, "year": year, "rows": [], "source": source}

        valid_laps = laps[laps["LapTime"].notna()].copy()
        idx = valid_laps.groupby("Driver")["LapTime"].idxmin()
        fastest_per_drv = valid_laps.loc[idx].sort_values("LapTime")
        best_td = fastest_per_drv["LapTime"].iloc[0] if not fastest_per_drv.empty else None

        res_lookup = {}
        if sess.results is not None and not sess.results.empty:
            for _, rr in sess.results.iterrows():
                res_lookup[str(rr.get("Abbreviation", ""))] = rr

        for rank, (_, lap) in enumerate(fastest_per_drv.head(limit).iterrows(), start=1):
            drv = str(lap["Driver"])
            td = lap["LapTime"]
            rr = res_lookup.get(drv, {})
            full_name = str(rr.get("FullName", drv)) if hasattr(rr, "get") else drv
            team = str(lap.get("Team", rr.get("TeamName", "") if hasattr(rr, "get") else ""))
            gap_str = "Fastest" if best_td is not None and td == best_td else (format_gap(td - best_td) if best_td is not None else "-")
            rows.append({
                "Position": rank,
                "Driver": drv,
                "FullName": full_name,
                "Team": team,
                "Lap Time": format_lap_time(td),
                "Gap": gap_str,
                "lap_number": int(lap["LapNumber"]) if pd.notna(lap.get("LapNumber")) else None,
                "compound": str(lap.get("Compound", "")).title() if pd.notna(lap.get("Compound")) else "-",
                "lap_time_seconds": round(td.total_seconds(), 3),
            })

    return {
        "year": year,
        "event": event_name,
        "session": sess_label,
        "rows": rows,
        "source": source,
    }


def get_driver_laps(year: int, event: str, session_type: str = "R", driver: str = "VER") -> dict[str, Any]:
    """Get lap-by-lap data plus pace and stint summary for a specific driver."""
    sess = load_session(year, event, session_type)
    event_name = sess.event["EventName"]
    sess_label = SESSION_NAMES.get(session_type.upper(), session_type)
    drv_code = driver.upper().strip()
    source = f"FastF1 {year} {event_name} {sess_label}"

    drv_laps = sess.laps.pick_drivers(drv_code)
    if drv_laps.empty:
        return {"year": year, "event": event_name, "session": sess_label, "driver": drv_code, "laps": [], "source": source}

    lap_list: list[dict[str, Any]] = []
    for _, lap in drv_laps.sort_values("LapNumber").iterrows():
        lt = lap.get("LapTime")
        lap_list.append({
            "Lap": int(lap["LapNumber"]) if pd.notna(lap["LapNumber"]) else None,
            "Position": int(lap["Position"]) if pd.notna(lap.get("Position")) else None,
            "LapTime": format_lap_time(lt),
            "LapTimeSeconds": round(lt.total_seconds(), 3) if pd.notna(lt) else None,
            "Compound": str(lap.get("Compound", "")).title() if pd.notna(lap.get("Compound")) else "-",
            "TyreLife": int(lap["TyreLife"]) if pd.notna(lap.get("TyreLife")) else None,
            "Stint": int(lap["Stint"]) if pd.notna(lap.get("Stint")) else None,
            "PitIn": bool(pd.notna(lap.get("PitInTime"))),
            "PitOut": bool(pd.notna(lap.get("PitOutTime"))),
        })

    stints = _build_driver_stints(drv_laps)
    valid_laps = drv_laps[drv_laps["LapTime"].notna()]
    fastest_td = valid_laps["LapTime"].min() if not valid_laps.empty else None
    quick = drv_laps.pick_quicklaps()
    clean_avg_td = quick["LapTime"].mean() if not quick.empty and quick["LapTime"].notna().any() else None

    return {
        "year": year,
        "event": event_name,
        "session": sess_label,
        "driver": drv_code,
        "total_laps": len(lap_list),
        "fastest_lap": format_lap_time(fastest_td),
        "clean_avg_pace": format_lap_time(clean_avg_td),
        "strategy": format_stints_text(stints),
        "stints": stints,
        "laps": lap_list,
        "source": source,
    }


def _build_driver_stints(laps_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Build ordered tire stint summary from a driver's laps DataFrame, merging SC pit-lane pass-throughs."""
    if laps_df is None or laps_df.empty:
        return []
    ordered = laps_df.sort_values("LapNumber")
    raw_stints: list[dict[str, Any]] = []
    if "Stint" in ordered.columns and ordered["Stint"].notna().any():
        for stint_num, grp in ordered.groupby("Stint"):
            compounds = grp["Compound"].dropna().astype(str).tolist()
            compound = compounds[0] if compounds else "UNKNOWN"
            start_lap = int(grp["LapNumber"].min())
            end_lap = int(grp["LapNumber"].max())
            tyre_life_vals = grp["TyreLife"].dropna().tolist() if "TyreLife" in grp.columns else []
            first_tl = float(tyre_life_vals[0]) if tyre_life_vals else None
            last_tl = float(tyre_life_vals[-1]) if tyre_life_vals else None
            raw_stints.append({
                "stint": int(stint_num),
                "compound": compound,
                "start_lap": start_lap,
                "end_lap": end_lap,
                "laps": end_lap - start_lap + 1,
                "_first_tl": first_tl,
                "_last_tl": last_tl,
            })

    merged: list[dict[str, Any]] = []
    for st in raw_stints:
        if (
            merged
            and merged[-1]["compound"] == st["compound"]
            and merged[-1]["_last_tl"] is not None
            and st["_first_tl"] is not None
            and abs(st["_first_tl"] - (merged[-1]["_last_tl"] + 1.0)) < 0.1
        ):
            merged[-1]["end_lap"] = st["end_lap"]
            merged[-1]["laps"] = merged[-1]["end_lap"] - merged[-1]["start_lap"] + 1
            merged[-1]["_last_tl"] = st["_last_tl"]
        else:
            merged.append(st)

    for idx, st in enumerate(merged, start=1):
        st["stint"] = idx
        st.pop("_first_tl", None)
        st.pop("_last_tl", None)

    return merged


def format_stints_text(stints: list[dict[str, Any]]) -> str:
    if not stints:
        return "-"
    return " -> ".join(f"{s['compound'].title()} (L{s['start_lap']}-{s['end_lap']})" for s in stints)


def _pit_stop_summary(stints: list[dict[str, Any]]) -> list[str]:
    """Return exact pit stop transition laps, e.g. 'Lap 24 (Medium -> Hard)'."""
    stops = []
    for i in range(len(stints) - 1):
        cur = stints[i]
        nxt = stints[i + 1]
        stops.append(f"Lap {cur['end_lap']} ({cur['compound'].title()} -> {nxt['compound'].title()})")
    return stops


def _compound_pace_breakdown(laps_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Compute clean average pace per tire compound for a driver."""
    if laps_df is None or laps_df.empty:
        return {}
    quick = laps_df.pick_quicklaps()
    if quick.empty:
        return {}
    out: dict[str, dict[str, Any]] = {}
    for comp, grp in quick.groupby("Compound"):
        valid = grp[grp["LapTime"].notna()]
        if not valid.empty:
            avg_td = valid["LapTime"].mean()
            out[str(comp).title()] = {
                "clean_laps": len(valid),
                "avg_pace": format_lap_time(avg_td),
                "avg_seconds": round(avg_td.total_seconds(), 3),
            }
    return out


def get_race_winner_and_strategy(year: int, event: str, top_n_drivers: int = 20) -> dict[str, Any]:
    """Get race winner, winning margin, fastest lap holder, and detailed tire strategies."""
    sess = load_session(year, event, "R")
    event_name = sess.event["EventName"]
    source = f"FastF1 {year} {event_name} Race"

    res = sess.results.sort_values("Position", na_position="last")
    laps = sess.laps

    winner_info: dict[str, Any] = {}
    drivers_summary: list[dict[str, Any]] = []

    p2_margin = "-"
    if len(res) >= 2 and "Time" in res.columns and pd.notna(res.iloc[1].get("Time")):
        p2_margin = format_gap(res.iloc[1]["Time"])

    # Overall race fastest lap
    race_fastest_driver = None
    race_fastest_time = "-"
    race_fastest_lap_num = None
    if laps is not None and not laps.empty and laps["LapTime"].notna().any():
        overall_f = laps.loc[laps["LapTime"].idxmin()]
        race_fastest_driver = str(overall_f["Driver"])
        race_fastest_time = format_lap_time(overall_f["LapTime"])
        race_fastest_lap_num = int(overall_f["LapNumber"]) if pd.notna(overall_f.get("LapNumber")) else None

    for _, r in res.head(top_n_drivers).iterrows():
        drv = str(r.get("Abbreviation", ""))
        full_name = str(r.get("FullName", drv))
        team = str(r.get("TeamName", ""))
        pos = int(r["Position"]) if pd.notna(r.get("Position")) else None
        grid = int(r["GridPosition"]) if pd.notna(r.get("GridPosition")) else None
        points = float(r["Points"]) if pd.notna(r.get("Points")) else 0.0
        status = str(r.get("Status", ""))
        gap_to_winner = "-"
        if pos == 1:
            gap_to_winner = "Winner"
        elif "Time" in r and pd.notna(r.get("Time")):
            gap_to_winner = format_gap(r["Time"])
        elif status:
            gap_to_winner = status

        drv_laps = laps.pick_drivers(drv) if laps is not None and not laps.empty else pd.DataFrame()
        stints = _build_driver_stints(drv_laps)
        total_laps = int(drv_laps["LapNumber"].max()) if not drv_laps.empty else 0
        pit_stops = max(0, len(stints) - 1) if stints else 0
        compounds_used = ", ".join(s["compound"].title() for s in stints) if stints else "-"
        strategy_str = format_stints_text(stints)
        pit_stop_laps = _pit_stop_summary(stints)

        fastest_td = None
        if not drv_laps.empty and drv_laps["LapTime"].notna().any():
            fastest_td = drv_laps["LapTime"].min()

        pos_gain = (grid - pos) if (grid is not None and pos is not None and grid > 0) else None

        entry = {
            "Pos": pos if pos is not None else "-",
            "Driver": drv,
            "FullName": full_name,
            "Team": team,
            "Grid": grid if grid is not None else "-",
            "PositionsGained": pos_gain,
            "GapToWinner": gap_to_winner,
            "Laps": total_laps,
            "Pit Stops": pit_stops,
            "PitStopLaps": pit_stop_laps,
            "Compounds": compounds_used,
            "Strategy": strategy_str,
            "Fastest Lap": format_lap_time(fastest_td),
            "Status": status,
            "Points": int(points) if points.is_integer() else points,
            "stints": stints,
        }
        drivers_summary.append(entry)

        if pos == 1:
            winner_info = entry

    return {
        "year": year,
        "event": event_name,
        "winning_margin_to_p2": p2_margin,
        "race_fastest_lap": {
            "driver": race_fastest_driver,
            "time": race_fastest_time,
            "lap": race_fastest_lap_num,
        },
        "winner": winner_info,
        "drivers": drivers_summary,
        "source": source,
    }


def get_driver_race_comparison(year: int, event: str, drivers: list[str], session_type: str = "R") -> dict[str, Any]:
    """Compare two or more drivers in a specific GP session with compound pace, pit timing, and deltas."""
    sess = load_session(year, event, session_type)
    event_name = sess.event["EventName"]
    sess_label = SESSION_NAMES.get(session_type.upper(), session_type)
    source = f"FastF1 {year} {event_name} {sess_label}"

    res = sess.results
    laps = sess.laps
    comparisons: list[dict[str, Any]] = []

    for drv in drivers:
        drv_code = drv.upper().strip()
        drv_laps = laps.pick_drivers(drv_code) if laps is not None and not laps.empty else pd.DataFrame()
        rr = res[res["Abbreviation"] == drv_code] if res is not None and not res.empty else pd.DataFrame()
        r_row = rr.iloc[0] if not rr.empty else None

        pos = int(r_row["Position"]) if r_row is not None and pd.notna(r_row.get("Position")) else "-"
        grid = int(r_row["GridPosition"]) if r_row is not None and pd.notna(r_row.get("GridPosition")) else "-"
        team = str(r_row.get("TeamName", "")) if r_row is not None else ""
        full_name = str(r_row.get("FullName", drv_code)) if r_row is not None else drv_code
        points = float(r_row["Points"]) if r_row is not None and pd.notna(r_row.get("Points")) else 0.0

        fastest_td = None
        fastest_lap_num = None
        clean_avg_td = None
        clean_median_td = None
        all_avg_td = None
        stints: list[dict[str, Any]] = []
        total_laps = 0
        compound_pace: dict[str, Any] = {}

        if not drv_laps.empty:
            total_laps = int(drv_laps["LapNumber"].max())
            stints = _build_driver_stints(drv_laps)
            compound_pace = _compound_pace_breakdown(drv_laps)
            valid_laps = drv_laps[drv_laps["LapTime"].notna()]
            if not valid_laps.empty:
                all_avg_td = valid_laps["LapTime"].mean()
                f_idx = valid_laps["LapTime"].idxmin()
                fastest_td = valid_laps.loc[f_idx, "LapTime"]
                fastest_lap_num = int(valid_laps.loc[f_idx, "LapNumber"])

            quick = drv_laps.pick_quicklaps()
            if not quick.empty and quick["LapTime"].notna().any():
                clean_avg_td = quick["LapTime"].mean()
                clean_median_td = quick["LapTime"].median()
            elif not valid_laps.empty:
                non_pit = valid_laps[valid_laps["PitInTime"].isna() & valid_laps["PitOutTime"].isna() & (valid_laps["LapNumber"] > 1)]
                if not non_pit.empty:
                    clean_avg_td = non_pit["LapTime"].mean()
                    clean_median_td = non_pit["LapTime"].median()

        comparisons.append({
            "Driver": drv_code,
            "FullName": full_name,
            "Team": team,
            "Finish": pos,
            "Grid": grid,
            "Total Laps": total_laps,
            "Pit Stops": max(0, len(stints) - 1) if stints else 0,
            "PitStopLaps": _pit_stop_summary(stints),
            "Fastest Lap": format_lap_time(fastest_td),
            "Fastest Lap #": fastest_lap_num,
            "Avg Pace (Clean)": format_lap_time(clean_avg_td),
            "Median Pace (Clean)": format_lap_time(clean_median_td),
            "Avg Pace (All)": format_lap_time(all_avg_td),
            "CompoundPace": compound_pace,
            "clean_avg_seconds": round(clean_avg_td.total_seconds(), 3) if clean_avg_td is not None else None,
            "fastest_seconds": round(fastest_td.total_seconds(), 3) if fastest_td is not None else None,
            "Strategy": format_stints_text(stints),
            "Points": int(points) if points.is_integer() else points,
        })

    pace_delta_summary = None
    if len(comparisons) == 2 and comparisons[0]["clean_avg_seconds"] and comparisons[1]["clean_avg_seconds"]:
        d0, d1 = comparisons[0], comparisons[1]
        diff = abs(d0["clean_avg_seconds"] - d1["clean_avg_seconds"])
        faster = d0["Driver"] if d0["clean_avg_seconds"] < d1["clean_avg_seconds"] else d1["Driver"]
        pace_delta_summary = f"{faster} was {diff:.3f}s/lap faster on clean average race pace"

    return {
        "year": year,
        "event": event_name,
        "session": sess_label,
        "pace_delta_summary": pace_delta_summary,
        "drivers": comparisons,
        "source": source,
    }


def get_season_driver_comparison(year: int, drivers: list[str]) -> dict[str, Any]:
    """Compare drivers across an entire season using FastF1 Ergast standings + race results."""
    from fastf1.ergast import Ergast

    driver_codes = [d.upper().strip() for d in drivers]
    stats_by_drv: dict[str, dict[str, Any]] = {}
    race_pos_by_drv: dict[str, dict[int, int]] = {}

    try:
        ergast = Ergast(result_type="pandas")
        standings_resp = ergast.get_driver_standings(season=year)
        if standings_resp.content:
            df = standings_resp.content[0]
            for code in driver_codes:
                row_df = df[df["driverCode"] == code]
                if not row_df.empty:
                    r = row_df.iloc[0]
                    drv_id = str(r.get("driverId", ""))
                    team_val = ", ".join(r["constructorNames"]) if isinstance(r.get("constructorNames"), list) else str(r.get("constructorNames", ""))
                    pts_raw = float(r["points"])
                    entry: dict[str, Any] = {
                        "Driver": code,
                        "FullName": f"{r.get('givenName', '')} {r.get('familyName', '')}".strip(),
                        "Team": team_val,
                        "Championship Pos": int(r["position"]),
                        "Points": int(pts_raw) if pts_raw.is_integer() else pts_raw,
                        "Wins": int(r["wins"]),
                    }

                    # Fetch per-race results for rich season breakdown
                    if drv_id:
                        try:
                            races_resp = ergast.get_race_results(season=year, driver=drv_id, limit=30)
                            race_dfs = races_resp.content or []
                            podiums = 0
                            poles = 0
                            fastest_laps = 0
                            dnfs = 0
                            finishes: list[int] = []
                            pos_map: dict[int, int] = {}

                            for idx_r, rdf in enumerate(race_dfs):
                                if rdf.empty:
                                    continue
                                rr = rdf.iloc[0]
                                pos = int(rr["position"]) if pd.notna(rr.get("position")) else None
                                grid = int(rr["grid"]) if pd.notna(rr.get("grid")) else None
                                fl_rank = int(rr["fastestLapRank"]) if pd.notna(rr.get("fastestLapRank")) else None
                                status = str(rr.get("status", ""))
                                if pos is not None:
                                    finishes.append(pos)
                                    pos_map[idx_r] = pos
                                    if pos <= 3:
                                        podiums += 1
                                if grid == 1:
                                    poles += 1
                                if fl_rank == 1:
                                    fastest_laps += 1
                                if status and status != "Finished" and not status.startswith("+"):
                                    dnfs += 1

                            if finishes:
                                entry["Races"] = len(race_dfs)
                                entry["Podiums"] = podiums
                                entry["Grid P1s"] = poles
                                entry["Fastest Laps"] = fastest_laps
                                entry["Avg Finish"] = round(sum(finishes) / len(finishes), 2)
                                entry["DNFs"] = dnfs
                                race_pos_by_drv[code] = pos_map
                        except Exception:
                            pass

                    stats_by_drv[code] = entry
    except Exception:
        pass

    # Fallback directly to FastF1 Race results if Ergast failed
    if len(stats_by_drv) < len(driver_codes):
        sched = get_schedule(year)
        agg: dict[str, dict[str, Any]] = {
            c: {
                "Driver": c, "FullName": c, "Team": "", "Points": 0.0,
                "Wins": 0, "Podiums": 0, "Poles": 0, "Races": 0,
                "FinishSum": 0, "FinishCount": 0, "DNFs": 0,
            }
            for c in driver_codes
        }

        for _, ev in sched.iterrows():
            rnd = int(ev["RoundNumber"])
            ev_name = str(ev["EventName"])
            if rnd <= 0:
                continue
            try:
                r_sess = fastf1.get_session(year, ev_name, "R")
                r_sess.load(laps=False, telemetry=False, weather=False, messages=False)
                if r_sess.results is not None and not r_sess.results.empty:
                    for c in driver_codes:
                        match = r_sess.results[r_sess.results["Abbreviation"] == c]
                        if not match.empty:
                            row = match.iloc[0]
                            agg[c]["FullName"] = str(row.get("FullName", c))
                            agg[c]["Team"] = str(row.get("TeamName", ""))
                            agg[c]["Races"] += 1
                            agg[c]["Points"] += float(row["Points"]) if pd.notna(row.get("Points")) else 0.0
                            pos = int(row["Position"]) if pd.notna(row.get("Position")) else None
                            grid = int(row["GridPosition"]) if pd.notna(row.get("GridPosition")) else None
                            status = str(row.get("Status", ""))
                            if pos == 1:
                                agg[c]["Wins"] += 1
                            if pos is not None and pos <= 3:
                                agg[c]["Podiums"] += 1
                            if pos is not None:
                                agg[c]["FinishSum"] += pos
                                agg[c]["FinishCount"] += 1
                            if grid == 1:
                                agg[c]["Poles"] += 1
                            if status and status != "Finished" and not status.startswith("+"):
                                agg[c]["DNFs"] += 1
            except Exception:
                continue

        for c, d in agg.items():
            if d["Races"] > 0 and c not in stats_by_drv:
                avg_fin = round(d["FinishSum"] / d["FinishCount"], 2) if d["FinishCount"] > 0 else "-"
                pts_val = int(d["Points"]) if float(d["Points"]).is_integer() else round(d["Points"], 1)
                stats_by_drv[c] = {
                    "Driver": c, "FullName": d["FullName"], "Team": d["Team"],
                    "Races": d["Races"], "Points": pts_val, "Wins": d["Wins"],
                    "Podiums": d["Podiums"], "Grid P1s": d["Poles"],
                    "Avg Finish": avg_fin, "DNFs": d["DNFs"],
                }

    head_to_head = None
    if len(driver_codes) == 2 and all(c in race_pos_by_drv for c in driver_codes):
        c0, c1 = driver_codes[0], driver_codes[1]
        common_rounds = set(race_pos_by_drv[c0].keys()) & set(race_pos_by_drv[c1].keys())
        if common_rounds:
            c0_ahead = sum(1 for r in common_rounds if race_pos_by_drv[c0][r] < race_pos_by_drv[c1][r])
            c1_ahead = len(common_rounds) - c0_ahead
            head_to_head = f"{c0} finished ahead of {c1} in {c0_ahead} of {len(common_rounds)} races ({c0} {c0_ahead}-{c1_ahead} {c1})"

    rows = [stats_by_drv[c] for c in driver_codes if c in stats_by_drv]
    return {
        "year": year,
        "head_to_head": head_to_head,
        "drivers": rows,
        "source": f"FastF1 / Ergast {year} Season Official Standings & Results",
    }


def get_lap_events(year: int, event: str, lap_number: int, session_type: str = "R") -> dict[str, Any]:
    """Inspect pit stops, position changes, fastest lap, and race control messages for a specific lap."""
    sess = load_session(year, event, session_type, weather=False, messages=True)
    event_name = sess.event["EventName"]
    sess_label = SESSION_NAMES.get(session_type.upper(), session_type)
    source = f"FastF1 {year} {event_name} {sess_label} (Lap {lap_number})"

    laps = sess.laps
    if laps is None or laps.empty:
        return {"year": year, "event": event_name, "lap": lap_number, "available": False, "source": source}

    lap_df = laps[laps["LapNumber"] == lap_number].copy()
    if lap_df.empty:
        return {"year": year, "event": event_name, "lap": lap_number, "available": False, "source": source}

    prev_df = laps[laps["LapNumber"] == (lap_number - 1)].copy() if lap_number > 1 else pd.DataFrame()
    next_df = laps[laps["LapNumber"] == (lap_number + 1)].copy()

    # Pit stops occurring on lap N (exclude pit lane pass-throughs without compound/tyre reset if TyreLife kept climbing)
    pit_ins = []
    pit_in_rows = lap_df[lap_df["PitInTime"].notna()]
    for _, row in pit_in_rows.iterrows():
        drv = str(row["Driver"])
        old_comp = str(row.get("Compound", "")) if pd.notna(row.get("Compound")) else "-"
        old_tl = float(row["TyreLife"]) if pd.notna(row.get("TyreLife")) else None
        new_comp = "-"
        is_tire_change = True
        if not next_df.empty:
            nxt = next_df[next_df["Driver"] == drv]
            if not nxt.empty:
                if pd.notna(nxt.iloc[0].get("Compound")):
                    new_comp = str(nxt.iloc[0]["Compound"])
                nxt_tl = float(nxt.iloc[0]["TyreLife"]) if pd.notna(nxt.iloc[0].get("TyreLife")) else None
                if old_comp == new_comp and old_tl is not None and nxt_tl is not None and abs(nxt_tl - (old_tl + 1.0)) < 0.1:
                    is_tire_change = False
        pit_ins.append({
            "Driver": drv,
            "Position": int(row["Position"]) if pd.notna(row.get("Position")) else "-",
            "Old Compound": old_comp.title(),
            "New Compound": new_comp.title(),
            "Action": "Pit Stop (Tire Change)" if is_tire_change else "Pit Lane Drive-Through",
        })

    # Position changes from lap N-1 to lap N
    pos_changes = []
    if not prev_df.empty:
        prev_pos = {
            str(r["Driver"]): int(r["Position"])
            for _, r in prev_df.iterrows()
            if pd.notna(r.get("Position"))
        }
        for _, r in lap_df.iterrows():
            drv = str(r["Driver"])
            if pd.notna(r.get("Position")) and drv in prev_pos:
                cur_p = int(r["Position"])
                old_p = prev_pos[drv]
                delta = old_p - cur_p
                if delta != 0:
                    pos_changes.append({
                        "Driver": drv,
                        "From": f"P{old_p}",
                        "To": f"P{cur_p}",
                        "Change": f"+{delta}" if delta > 0 else str(delta),
                        "abs_change": abs(delta),
                    })
        pos_changes.sort(key=lambda x: x["abs_change"], reverse=True)

    retirements = []
    if not prev_df.empty:
        prev_drivers = set(prev_df["Driver"].astype(str))
        cur_drivers = set(lap_df["Driver"].astype(str))
        retirements = sorted(prev_drivers - cur_drivers)

    valid_lap_times = lap_df[lap_df["LapTime"].notna()]
    fastest_on_lap = None
    if not valid_lap_times.empty:
        f_row = valid_lap_times.loc[valid_lap_times["LapTime"].idxmin()]
        fastest_on_lap = {
            "Driver": str(f_row["Driver"]),
            "LapTime": format_lap_time(f_row["LapTime"]),
            "Compound": str(f_row.get("Compound", "")).title(),
        }

    track_statuses = sorted(set(str(s) for s in lap_df["TrackStatus"].dropna().tolist()))
    status_map = {
        "1": "All Clear (Green Flag)",
        "2": "Yellow Flag",
        "4": "Safety Car",
        "5": "Red Flag",
        "6": "Virtual Safety Car (VSC)",
        "7": "VSC Ending",
    }
    readable_statuses = []
    for code_str in track_statuses:
        for ch in code_str:
            if ch in status_map and status_map[ch] not in readable_statuses:
                readable_statuses.append(status_map[ch])

    # Race control messages logged during lap N (clarify if track-limit message references an earlier lap)
    rc_messages = []
    if hasattr(sess, "race_control_messages") and sess.race_control_messages is not None and not sess.race_control_messages.empty:
        rcm = sess.race_control_messages
        if "Lap" in rcm.columns:
            lap_rcm = rcm[rcm["Lap"] == lap_number]
            for _, m in lap_rcm.iterrows():
                msg = str(m.get("Message", "")).strip()
                cat = str(m.get("Category", "")).strip()
                if msg:
                    rc_messages.append({"Category": cat, "Message": msg})

    running_order = []
    for _, r in lap_df.sort_values("Position", na_position="last").head(10).iterrows():
        running_order.append({
            "Pos": int(r["Position"]) if pd.notna(r.get("Position")) else "-",
            "Driver": str(r["Driver"]),
            "Team": str(r.get("Team", "")),
            "LapTime": format_lap_time(r.get("LapTime")),
            "Compound": str(r.get("Compound", "")).title() if pd.notna(r.get("Compound")) else "-",
        })

    return {
        "year": year,
        "event": event_name,
        "session": sess_label,
        "lap": lap_number,
        "available": True,
        "pit_ins": pit_ins,
        "position_changes": pos_changes,
        "retirements_since_prev_lap": retirements,
        "fastest_on_lap": fastest_on_lap,
        "track_statuses": readable_statuses,
        "race_control_messages_logged_during_lap": rc_messages,
        "running_order_top10": running_order,
        "source": source,
    }


def get_race_incidents_and_penalties(year: int, event: str, session_type: str = "R") -> dict[str, Any]:
    """Fetch penalties, Safety Car / VSC / Red Flag periods, and retirements from FastF1."""
    sess = load_session(year, event, session_type, weather=False, messages=True)
    event_name = sess.event["EventName"]
    sess_label = SESSION_NAMES.get(session_type.upper(), session_type)
    source = f"FastF1 {year} {event_name} {sess_label} Race Control"

    penalties = []
    neutralizations = []
    other_incidents = []

    if hasattr(sess, "race_control_messages") and sess.race_control_messages is not None and not sess.race_control_messages.empty:
        for _, m in sess.race_control_messages.iterrows():
            msg = str(m.get("Message", "")).strip()
            lap = int(m["Lap"]) if pd.notna(m.get("Lap")) else None
            upper = msg.upper()
            if "PENALTY" in upper or "BLACK AND WHITE" in upper:
                penalties.append({"Lap": lap, "Message": msg})
            elif any(k in upper for k in ["SAFETY CAR", "VIRTUAL SAFETY CAR", "RED FLAG", "VSC"]):
                neutralizations.append({"Lap": lap, "Message": msg})
            elif any(k in upper for k in ["INCIDENT", "COLLISION", "NOTED", "INVESTIGATION", "STOPPED"]):
                other_incidents.append({"Lap": lap, "Message": msg})

    dnfs = []
    if sess.results is not None and not sess.results.empty:
        for _, r in sess.results.iterrows():
            status = str(r.get("Status", ""))
            if status and status != "Finished" and not status.startswith("+"):
                dnfs.append({
                    "Driver": str(r.get("Abbreviation", "")),
                    "Team": str(r.get("TeamName", "")),
                    "Status": status,
                })

    return {
        "year": year,
        "event": event_name,
        "session": sess_label,
        "penalties": penalties,
        "neutralizations": neutralizations,
        "incidents": other_incidents[:15],
        "dnfs": dnfs,
        "source": source,
    }
