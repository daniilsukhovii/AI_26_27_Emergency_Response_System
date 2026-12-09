"""Scenario loading and input checks (SPEC §1, §5.2; SPEC_A2 §2.1–§2.3).

Errors raise ``InputError(code, msg)``; warnings are collected in
``Scenario.warnings`` as strings ``"<code>: <message>"``.

A2 (SPEC_A2 §0.2): an optional ``shifts.csv`` selects the A2 profile (``Scenario.shifts``);
without it ``Scenario.shifts`` is None (A1 profile). Checks I014–I023 are made here; I024 is the
release guard of ``release.py``; I025 / I026 belong to the experiment scripts (``splits.csv`` is
never read in ``src/erp/``, A-30 b).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any, Container, Mapping, Sequence

from erp.config import Config
from erp.model import (
    LEVELS, PRIORITIES, SOURCES, STATUSES, WEATHERS,
    HMMParams, Incident, Interval, Node, NodeId, Responder, Road, RoadCPTs, RoadKey,
    RoadReport, Scenario, natural_key, road_sort_key,
)

FILES = (
    "city_graph.json", "responders.csv", "incidents.csv", "road_reports.csv",
    "road_probabilities.json", "observed_traffic.csv", "traffic_probabilities.json",
)
SHIFTS_FILE = "shifts.csv"            # optional; present = A2 profile (SPEC_A2 §0.2)
INCIDENT_KEYS = ("incident_id", "location", "priority", "deadline", "required_capability",
                 "timestamp", "time_required")

SOURCE_TO_CPT = {"Citizen": "citizen_report", "Police": "police_report", "Sensor": "sensor_report"}

PROB_TOL = 1e-6


class InputError(Exception):
    """Invalid scenario input; ``code`` is one of the I0xx codes of SPEC §1.3."""

    def __init__(self, code: str, msg: str) -> None:
        super().__init__(f"{code}: {msg}")
        self.code = code
        self.msg = msg


# ---------------------------------------------------------------- primitives

def read_csv_rows(path: Path, required: Sequence[str]) -> list[dict[str, str]]:
    """Read a CSV with header; strip whitespace; skip blank lines [T 7].

    Raises InputError I001 if a required column is missing or a row is short.
    """
    if not path.is_file():
        raise InputError("I001", f"missing file {path.name}")
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    # drop blank / whitespace-only lines
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise InputError("I001", f"{path.name}: empty file (no header)")
    header = [h.strip() for h in rows[0]]
    missing = [c for c in required if c not in header]
    if missing:
        raise InputError("I001", f"{path.name}: missing column(s) {missing}")
    out: list[dict[str, str]] = []
    for lineno, r in enumerate(rows[1:], start=2):
        cells = [c.strip() for c in r]
        if len(cells) < len(header):
            raise InputError("I001", f"{path.name}: row {lineno} has {len(cells)} fields, "
                                     f"expected {len(header)}")
        out.append(dict(zip(header, cells)))
    return out


def _load_json(path: Path) -> Any:
    if not path.is_file():
        raise InputError("I001", f"missing file {path.name}")
    with path.open(encoding="utf-8") as fh:
        try:
            return json.load(fh)
        except json.JSONDecodeError as exc:
            raise InputError("I001", f"{path.name}: invalid JSON ({exc})") from exc


def _float(value: Any, what: str) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError):
        raise InputError("I006", f"{what}: not a number ({value!r})") from None
    if not math.isfinite(x):
        raise InputError("I006", f"{what}: not finite ({value!r})")
    return x


def _label(value: str, allowed: Sequence[str], what: str) -> str:
    if value not in allowed:
        raise InputError("I004", f"{what}: unknown label {value!r} (expected one of {list(allowed)})")
    return value


def _get(d: Any, key: str, what: str) -> Any:
    if not isinstance(d, dict) or key not in d:
        raise InputError("I001", f"{what}: missing key {key!r}")
    return d[key]


def _dist(d: Any, labels: Sequence[str], what: str) -> dict[str, float]:
    """Validate a probability row over ``labels`` (I004 unknown label, I005 bad row)."""
    if not isinstance(d, dict):
        raise InputError("I001", f"{what}: expected an object")
    for k in d:
        _label(k, labels, what)
    missing = [lb for lb in labels if lb not in d]
    if missing:
        raise InputError("I005", f"{what}: missing probabilities for {missing}")
    row = {lb: _float(d[lb], f"{what}[{lb}]") for lb in labels}
    if any(p < 0 for p in row.values()):
        raise InputError("I005", f"{what}: negative probability {row}")
    total = sum(row.values())
    if abs(total - 1.0) > PROB_TOL:
        raise InputError("I005", f"{what}: probabilities sum to {total}, not 1")
    return row


def _table(d: Any, outer: Sequence[str], inner: Sequence[str], what: str) -> dict[str, dict[str, float]]:
    if not isinstance(d, dict):
        raise InputError("I001", f"{what}: expected an object")
    for k in d:
        _label(k, outer, what)
    return {o: _dist(_get(d, o, what), inner, f"{what}[{o}]") for o in outer}


# ---------------------------------------------------------------- per file

def _load_graph(path: Path) -> tuple[dict[NodeId, Node], dict[RoadKey, Road]]:
    data = _load_json(path)
    nodes_raw = _get(data, "nodes", path.name)
    roads_raw = _get(data, "roads", path.name)
    nodes: dict[NodeId, Node] = {}
    for k, n in enumerate(nodes_raw):
        what = f"{path.name} nodes[{k}]"
        nid = str(_get(n, "id", what))
        if nid in nodes:
            raise InputError("I002", f"duplicate node id {nid}")
        nodes[nid] = Node(id=nid, name=str(n.get("name", nid)),
                          x=_float(_get(n, "x", what), f"{what}.x"),
                          y=_float(_get(n, "y", what), f"{what}.y"),
                          type=str(n.get("type", "")))
    roads: dict[RoadKey, Road] = {}
    for k, r in enumerate(roads_raw):
        what = f"{path.name} roads[{k}]"
        src, dst = str(_get(r, "from", what)), str(_get(r, "to", what))
        for v in (src, dst):
            if v not in nodes:
                raise InputError("I003", f"{what}: unknown node {v}")
        if (src, dst) in roads:
            raise InputError("I002", f"duplicate directed road {src}->{dst}")
        dist = _float(_get(r, "distance", what), f"{what}.distance")
        speed = _float(_get(r, "speed", what), f"{what}.speed")
        if dist <= 0 or speed <= 0:
            raise InputError("I006", f"{what}: distance and speed must be > 0 ({dist}, {speed})")
        roads[(src, dst)] = Road(src=src, dst=dst, distance=dist, speed=speed,
                                 road_type=str(r.get("road_type", "")))
    nodes = {k: nodes[k] for k in sorted(nodes, key=natural_key)}
    roads = {k: roads[k] for k in sorted(roads, key=road_sort_key)}
    return nodes, roads


def _load_responders(path: Path, nodes: Mapping[NodeId, Node]) -> dict[str, Responder]:
    rows = read_csv_rows(path, ["responder_id", "type", "start_location", "capabilities",
                                "availability", "time_until_available"])
    out: dict[str, Responder] = {}
    for row in rows:
        rid = row["responder_id"]
        if rid in out:
            raise InputError("I002", f"duplicate responder id {rid}")
        if row["start_location"] not in nodes:
            raise InputError("I003", f"responder {rid}: unknown start_location {row['start_location']}")
        avail = _label(row["availability"], ("Available", "Busy"), f"responder {rid} availability")
        tua = _float(row["time_until_available"], f"responder {rid} time_until_available")
        if tua < 0:
            raise InputError("I006", f"responder {rid}: negative time_until_available {tua}")
        caps = frozenset(c.strip() for c in row["capabilities"].split(";") if c.strip())
        out[rid] = Responder(id=rid, type=row["type"], start_location=row["start_location"],
                             capabilities=caps, available=(avail == "Available"),
                             time_until_available=tua)
    return {k: out[k] for k in sorted(out, key=natural_key)}


def _incident_from_row(iid: str, row: Mapping[str, Any], nodes: Mapping[NodeId, Node]) -> Incident:
    """Field rules of SPEC §1.2 for one incident row (I003, I004, I006)."""
    location = str(row["location"])
    if location not in nodes:
        raise InputError("I003", f"incident {iid}: unknown location {location}")
    prio = _label(str(row["priority"]), PRIORITIES, f"incident {iid} priority")
    inc = Incident(id=iid, location=location, priority=prio,  # type: ignore[arg-type]
                   deadline=_float(row["deadline"], f"incident {iid} deadline"),
                   required_capability=str(row["required_capability"]),
                   timestamp=_float(row["timestamp"], f"incident {iid} timestamp"),
                   time_required=_float(row["time_required"], f"incident {iid} time_required"))
    if inc.timestamp < 0 or inc.time_required < 0:
        raise InputError("I006", f"incident {iid}: negative timestamp or time_required")
    return inc


def _load_incidents(path: Path, nodes: Mapping[NodeId, Node]) -> tuple[Incident, ...]:
    rows = read_csv_rows(path, list(INCIDENT_KEYS))
    seen: set[str] = set()
    out: list[Incident] = []
    for row in rows:
        iid = row["incident_id"]
        if iid in seen:
            raise InputError("I002", f"duplicate incident id {iid}")
        seen.add(iid)
        out.append(_incident_from_row(iid, row, nodes))
    out.sort(key=lambda i: (i.timestamp, natural_key(i.id)))
    return tuple(out)


def check_incident_a2(inc: Incident, day_end: float) -> list[str]:
    """Skill and day-end checks of one incident (I020 error; I021, I022, I023 warnings).

    Contract
        inc: a parsed incident; day_end: H in s. Returns the warning strings
        "<code>: <message>" in the order I021, I022, I023. Raises InputError("I020") if
        ``required_capability`` is empty after splitting on ";" (e.g. "" or ";").
    Invariants
        "Traffic control;Evacuation" -> no warning. "A;A" -> I021 (the skill set is {"A"}).
        "A;B;C" -> I022 (a team of <= 2 may not cover it, A-21). timestamp >= day_end -> I023
        (it will be "unhandled (end of day)", A-25). A one-skill A1 value gives no warning.
    References: SPEC_A2 §2.2, §2.3; A-21, A-25
    """
    raw = [x.strip() for x in inc.required_capability.split(";") if x.strip()]
    if not raw:
        raise InputError("I020", f"incident {inc.id}: required_capability "
                                 f"{inc.required_capability!r} is empty after splitting on ';'")
    warnings: list[str] = []
    if len(set(raw)) < len(raw):
        warnings.append(f"I021: incident {inc.id} lists a skill twice ({inc.required_capability!r}); "
                        f"deduplicated")
    if len(set(raw)) > 2:
        warnings.append(f"I022: incident {inc.id} requires {len(set(raw))} skills; a team of <= 2 "
                        f"responders may be unable to cover it")
    if inc.timestamp >= day_end:
        warnings.append(f"I023: incident {inc.id} timestamp {inc.timestamp:g} >= day end "
                        f"{day_end:g}; it can never be dispatched (unhandled, end of day)")
    return warnings


def parse_released_row(row: Mapping[str, Any], nodes: Mapping[NodeId, Node], seen: Container[str],
                       day_end: float) -> tuple[Incident, list[str]]:
    """Convert one dict returned by ``release_until`` into an Incident (same rules as a CSV row).

    Contract
        row: dict with the 7 incident keys of incidents.csv; values may be int, float or str
        (the generator returns int, R1). nodes: the city nodes; seen: ids released before;
        day_end: H in s. Returns (incident, warnings). Raises InputError: I001 missing key,
        I002 id in ``seen``, I003 unknown location, I004 unknown priority, I006 bad number,
        I020 empty skill list. Warnings I021–I023 as ``check_incident_a2``.
    Invariants
        A row read from incidents.csv and the same row as a dict of ints give equal Incident
        objects (int -> float). ``seen`` is not modified; the caller records the id.
    References: SPEC_A2 §2.2, §2.4; SPEC §1.2, §1.3; A-30, R1
    """
    missing = [k for k in INCIDENT_KEYS if k not in row]
    if missing:
        raise InputError("I001", f"released row lacks key(s) {missing}")
    iid = str(row["incident_id"])
    if iid in seen:
        raise InputError("I002", f"duplicate incident id {iid} across releases")
    inc = _incident_from_row(iid, row, nodes)
    return inc, check_incident_a2(inc, day_end)


def _load_shifts(path: Path, responders: Mapping[str, Responder], day_end: float,
                 warnings: list[str]) -> dict[str, tuple[Interval, ...]]:
    """shifts.csv -> D(r) per responder (natural id order), checks I014–I019."""
    rows = read_csv_rows(path, ["responder_id", "shift_start", "shift_end"])
    grouped: dict[str, list[Interval]] = {}
    for k, row in enumerate(rows, start=1):
        rid = row["responder_id"]
        if rid not in responders:
            raise InputError("I014", f"{path.name} row {k}: unknown responder_id {rid!r}")
        try:
            start, end = float(row["shift_start"]), float(row["shift_end"])
        except ValueError:
            raise InputError("I006", f"{path.name} row {k}: shift_start / shift_end is not a number "
                                     f"({row['shift_start']!r}, {row['shift_end']!r})") from None
        if not (math.isfinite(start) and math.isfinite(end)) or start < 0 or end < 0 or start >= end:
            raise InputError("I015", f"{path.name} row {k}: invalid interval [{row['shift_start']}, "
                                     f"{row['shift_end']}) of {rid} (not finite, negative or "
                                     f"start >= end)")
        grouped.setdefault(rid, []).append((start, end))
    out: dict[str, tuple[Interval, ...]] = {}
    for rid in responders:                                   # natural id order
        ivs = sorted(grouped.get(rid, []))
        if not ivs:
            warnings.append(f"I018: responder {rid} has no row in {path.name}; it is never on duty")
            out[rid] = ()
            continue
        merged: list[Interval] = [ivs[0]]
        for s_, e_ in ivs[1:]:
            ps, pe = merged[-1]
            if s_ < pe:
                raise InputError("I016", f"responder {rid}: intervals [{ps:g}, {pe:g}) and "
                                         f"[{s_:g}, {e_:g}) overlap")
            if s_ == pe:
                warnings.append(f"I017: responder {rid}: intervals [{ps:g}, {pe:g}) and [{s_:g}, "
                                f"{e_:g}) touch; merged into one interval")
                merged[-1] = (ps, e_)
            else:
                merged.append((s_, e_))
        kept: list[Interval] = []
        for s_, e_ in merged:
            if s_ >= day_end:
                warnings.append(f"I019: responder {rid}: interval [{s_:g}, {e_:g}) starts at or after "
                                f"the day end {day_end:g}; ignored")
                continue
            if e_ > day_end:
                warnings.append(f"I019: responder {rid}: interval [{s_:g}, {e_:g}) ends after the day "
                                f"end {day_end:g}; duty after {day_end:g} is ignored")
                e_ = day_end
            kept.append((s_, e_))
        out[rid] = tuple(kept)
    return out


def _load_reports(path: Path, nodes: Mapping[NodeId, Node], roads: Mapping[RoadKey, Road],
                  warnings: list[str]) -> dict[RoadKey, tuple[RoadReport, ...]]:
    rows = read_csv_rows(path, ["from", "to", "weather", "source", "reported_status"])
    grouped: dict[RoadKey, list[RoadReport]] = {}
    for k, row in enumerate(rows, start=1):
        what = f"{path.name} report {k}"
        for v in (row["from"], row["to"]):
            if v not in nodes:
                raise InputError("I003", f"{what}: unknown node {v}")
        key = (row["from"], row["to"])
        rep = RoadReport(road=key,
                         weather=_label(row["weather"], WEATHERS, f"{what} weather"),  # type: ignore[arg-type]
                         source=_label(row["source"], SOURCES, f"{what} source"),  # type: ignore[arg-type]
                         reported_status=_label(row["reported_status"], STATUSES, f"{what} status"))  # type: ignore[arg-type]
        if key not in roads:
            warnings.append(f"I012: {what} refers to road {key[0]}->{key[1]} not in the graph (ignored)")
            continue
        grouped.setdefault(key, []).append(rep)
    for key, reps in grouped.items():
        weathers = {r.weather for r in reps}
        if len(weathers) > 1:
            raise InputError("I007", f"reports for road {key[0]}->{key[1]} carry different weather "
                                     f"values {sorted(weathers)}")
    return {k: tuple(grouped[k]) for k in sorted(grouped, key=road_sort_key)}


def _load_observations(path: Path, nodes: Mapping[NodeId, Node], roads: Mapping[RoadKey, Road],
                       warnings: list[str]) -> dict[RoadKey, tuple[str, ...]]:
    rows = read_csv_rows(path, ["observation_nr", "from", "to", "traffic_observation"])
    grouped: dict[RoadKey, list[tuple[int, int, str]]] = {}
    ignored: set[RoadKey] = set()
    for k, row in enumerate(rows, start=1):
        what = f"{path.name} observation {k}"
        for v in (row["from"], row["to"]):
            if v not in nodes:
                raise InputError("I003", f"{what}: unknown node {v}")
        try:
            nr = int(row["observation_nr"])
        except ValueError:
            raise InputError("I006", f"{what}: observation_nr is not an integer "
                                     f"({row['observation_nr']!r})") from None
        level = _label(row["traffic_observation"], LEVELS, f"{what} level")
        key = (row["from"], row["to"])
        if key not in roads:
            if key not in ignored:
                warnings.append(f"I012: observations refer to road {key[0]}->{key[1]} "
                                f"not in the graph (ignored)")
                ignored.add(key)
            continue
        grouped.setdefault(key, []).append((nr, k, level))
    out: dict[RoadKey, tuple[str, ...]] = {}
    for key in sorted(grouped, key=road_sort_key):
        seq = sorted(grouped[key])            # by observation_nr, then file order
        nrs = [nr for nr, _, _ in seq]
        if nrs != list(range(1, len(nrs) + 1)):
            warnings.append(f"I008: observation_nr of road {key[0]}->{key[1]} is not 1..{len(nrs)} "
                            f"without gaps ({nrs}); ordered by observation_nr")
        out[key] = tuple(level for _, _, level in seq)
    return out


def _load_cpts(path: Path) -> RoadCPTs:
    data = _load_json(path)
    prior = _dist(_get(data, "weather_prior", path.name), WEATHERS, "weather_prior")
    sgw = _table(_get(data, "road_status_given_weather", path.name), WEATHERS, STATUSES,
                 "road_status_given_weather")
    report = {src: _table(_get(data, key, path.name), STATUSES, STATUSES, key)
              for src, key in SOURCE_TO_CPT.items()}
    return RoadCPTs(weather_prior=prior, status_given_weather=sgw, report=report)  # type: ignore[arg-type]


def _load_hmm(path: Path) -> HMMParams:
    data = _load_json(path)
    return HMMParams(
        initial=_dist(_get(data, "initial", path.name), LEVELS, "initial"),  # type: ignore[arg-type]
        transition=_table(_get(data, "transition", path.name), LEVELS, LEVELS, "transition"),  # type: ignore[arg-type]
        emission=_table(_get(data, "emission", path.name), LEVELS, LEVELS, "emission"),  # type: ignore[arg-type]
    )


# ---------------------------------------------------------------- public API

def check_scenario(s: Scenario) -> list[str]:
    """Structural warnings of SPEC §1.3 that can be derived from a loaded Scenario
    (I009, I010, I011). I008 and I012 need raw file data and are produced while parsing."""
    warnings: list[str] = []
    for inc in sorted(s.incidents, key=lambda i: natural_key(i.id)):
        if inc.deadline < inc.timestamp:
            warnings.append(f"I009: incident {inc.id} deadline {inc.deadline:g} < timestamp "
                            f"{inc.timestamp:g} (can never be met; still planned)")
    for key, road in s.roads.items():
        a, b = s.nodes[road.src], s.nodes[road.dst]
        euclid = math.hypot(a.x - b.x, a.y - b.y)
        if euclid > road.distance + 1e-9:
            warnings.append(f"I010: road {key[0]}->{key[1]} Euclidean distance {euclid:.3f} m > "
                            f"distance {road.distance:g} m (A* heuristic may be inadmissible)")
    for r in s.responders.values():
        if r.available and r.time_until_available > 0:
            warnings.append(f"I011: responder {r.id} is Available but time_until_available = "
                            f"{r.time_until_available:g} (treated as free at 0)")
        if not r.available and r.time_until_available == 0:
            warnings.append(f"I011: responder {r.id} is Busy but time_until_available = 0")
    return warnings


def _load(directory: Path, with_incidents: bool, day_end: float | None) -> Scenario:
    """Shared body of load_scenario / load_static_inputs."""
    directory = Path(directory)
    h = Config().day_end if day_end is None else day_end
    if not directory.is_dir():
        raise InputError("I001", f"scenario directory {directory} does not exist")
    for f in FILES:
        if f == "incidents.csv" and not with_incidents:
            continue
        if not (directory / f).is_file():
            raise InputError("I001", f"missing file {f} in {directory}")
    warnings: list[str] = []
    nodes, roads = _load_graph(directory / "city_graph.json")
    responders = _load_responders(directory / "responders.csv", nodes)
    incidents = _load_incidents(directory / "incidents.csv", nodes) if with_incidents else ()
    reports = _load_reports(directory / "road_reports.csv", nodes, roads, warnings)
    cpts = _load_cpts(directory / "road_probabilities.json")
    obs = _load_observations(directory / "observed_traffic.csv", nodes, roads, warnings)
    hmm = _load_hmm(directory / "traffic_probabilities.json")
    shifts_warnings: list[str] = []
    shifts = (_load_shifts(directory / SHIFTS_FILE, responders, h, shifts_warnings)
              if (directory / SHIFTS_FILE).is_file() else None)
    a2_warnings: list[str] = []
    for inc in sorted(incidents, key=lambda i: natural_key(i.id)):
        a2_warnings += check_incident_a2(inc, h)
    s = Scenario(name=directory.resolve().name, nodes=nodes, roads=roads, responders=responders,
                 incidents=incidents, reports=reports, traffic_obs=obs,  # type: ignore[arg-type]
                 cpts=cpts, hmm=hmm, warnings=(), shifts=shifts)
    all_warnings = tuple(warnings + check_scenario(s) + shifts_warnings + a2_warnings)
    return Scenario(name=s.name, nodes=nodes, roads=roads, responders=responders,
                    incidents=incidents, reports=reports, traffic_obs=obs,  # type: ignore[arg-type]
                    cpts=cpts, hmm=hmm, warnings=all_warnings, shifts=shifts)


def load_scenario(directory: Path, day_end: float | None = None) -> Scenario:
    """Load and check one scenario directory (7 files, SPEC §1)."""
    return _load(directory, True, day_end)


def load_static_inputs(directory: Path, day_end: float | None = None) -> Scenario:
    """Load the fixed city of the generator source: every input file except incidents.csv.

    Contract
        directory: a folder with city_graph.json, responders.csv, road_reports.csv,
        road_probabilities.json, observed_traffic.csv, traffic_probabilities.json and
        (A2 profile) shifts.csv; incidents.csv is not read even if present. day_end: H in s
        (None = Config().day_end). Returns a Scenario with ``incidents == ()``. Raises
        InputError with the codes of SPEC §1.3 and SPEC_A2 §2.3 (I014–I019 for shifts.csv).
    Invariants
        For a day folder D generated from city/, load_static_inputs(D) and
        load_static_inputs(city/) differ only in ``name``. Incidents reach the simulator only
        through an IncidentSource (SPEC_A2 §2.4), never through this Scenario.
    References: SPEC_A2 §1.1, §2.1, §2.4; A-30, A-32
    """
    return _load(directory, False, day_end)
