"""Generator source (SPEC_A2 §2.4, §2.6; A-24, A-30, D-22).

The ONLY module that imports ``incident_generator``, and only the name ``IncidentGenerator``,
lazily inside ``GeneratorSource.__init__``. The seed, split, day index and demand scale exist only
as constructor arguments here; the simulator receives the source object and calls only
``release_until``.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Mapping

from erp.io_load import InputError, load_static_inputs, parse_released_row
from erp.model import Incident, Node, NodeId, natural_key
from erp.replay import check_release_time

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GENERATOR_DIR = REPO_ROOT / "data" / "a2_package"


class GeneratorSource:
    """One simulated day of the hidden generator, behind the release guard (I024)."""

    def __init__(self, seed: int, split: str, day: int, demand_scale: float = 1.0,
                 generator_dir: Path | None = None, day_end: float = 43_200.0,
                 nodes: Mapping[NodeId, Node] | None = None) -> None:
        gdir = Path(generator_dir) if generator_dir is not None else DEFAULT_GENERATOR_DIR
        if str(gdir) not in sys.path:
            sys.path.insert(0, str(gdir))
        from incident_generator import IncidentGenerator     # lazy: importing release.py does not import it
        self._gen = IncidentGenerator(seed=seed, split=split, day=day, demand_scale=demand_scale)
        self._nodes = nodes if nodes is not None else load_static_inputs(gdir / "city", day_end).nodes
        self._day_end = day_end
        self._seen: set[str] = set()
        self._last: float | None = None
        self.warnings: list[str] = []

    def release_until(self, t: float) -> list[Incident]:
        """Release the generator's rows up to t, converted to Incidents, behind the release guard.

        Contract
            t: finite, >= 0, nondecreasing (ValueError otherwise). Calls the generator's
            release_until(t) and converts every row with io_load.parse_released_row. Returns
            the new incidents in (timestamp, natural id) order. Raises InputError("I024") if a
            row has timestamp > t or an id returned before; parse errors as parse_released_row.
            Warnings I021–I023 are appended to ``self.warnings``.
        Invariants
            T-REL2: seed 42, training day 0, ticks of 60 s up to 43 200 -> 420 rows in total,
            every timestamp <= its call time, no id twice. For the same day the sequence of
            returned incidents equals CsvReplaySource on the generated incidents.csv (T-REL-EQ).
        References: SPEC_A2 §2.4, §2.6, §10.6; A-24, A-30, D-22
        """
        check_release_time(t, self._last)
        self._last = float(t)
        out: list[Incident] = []
        for row in self._gen.release_until(t):
            iid = str(row.get("incident_id"))
            if iid in self._seen:
                raise InputError("I024", f"release guard: incident {iid} returned a second time")
            inc, warnings = parse_released_row(row, self._nodes, self._seen, self._day_end)
            if not inc.timestamp <= t:
                raise InputError("I024", f"release guard: incident {iid} has timestamp "
                                         f"{inc.timestamp:g} > release time {t:g}")
            self._seen.add(iid)
            self.warnings.extend(warnings)
            out.append(inc)
        out.sort(key=lambda i: (i.timestamp, natural_key(i.id)))
        return out
