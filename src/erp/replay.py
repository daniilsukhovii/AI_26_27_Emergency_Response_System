"""Incident sources: the ``IncidentSource`` protocol and CSV replay (SPEC_A2 §2.4, OQ-47).

This module never imports ``incident_generator``; ``simulate`` may import it. The generator source
lives in ``release.py`` (the only module that imports the hidden package, A-30).
"""
from __future__ import annotations

import bisect
import math
from typing import Protocol, Sequence

from erp.model import Incident, natural_key


class IncidentSource(Protocol):
    """Releases incidents to the simulator; the only way incidents reach ``simulate_day``."""

    def release_until(self, t: float) -> list[Incident]:
        """Incidents with timestamp <= t that were not returned before.

        Contract
            t: decision time in s; finite, >= 0 and >= every earlier t (ValueError otherwise).
            Returns the new incidents in (timestamp, natural id) order.
        Invariants
            Every incident is returned once, on the first call with t >= its timestamp
            (exact comparison, no EPS). The same rule holds for the generator and CSV replay.
        References: SPEC_A2 §2.4; [P-README]; A-24, A-30
        """
        ...


def check_release_time(t: float, last: float | None) -> None:
    """Validate a release time: finite, nonnegative and nondecreasing.

    Contract
        t: the requested release time in s; last: the previous release time or None.
        Returns None; raises ValueError if t is NaN, infinite, negative or smaller than last.
    Invariants
        check_release_time(0, None) passes; (-1, None), (nan, None), (inf, None) and
        (5, 10) raise. Equal times are allowed (release_until(120) twice).
    References: SPEC_A2 §2.4; [P-README] "Supply finite, nonnegative, nondecreasing times"
    """
    if not isinstance(t, (int, float)) or math.isnan(t) or math.isinf(t) or t < 0:
        raise ValueError(f"release time must be finite and >= 0, got {t!r}")
    if last is not None and t < last:
        raise ValueError(f"release times must be nondecreasing: {t!r} < {last!r}")


class CsvReplaySource:
    """Replays a fixed list of incidents (an incidents.csv day) with the generator's release rule."""

    def __init__(self, incidents: Sequence[Incident]) -> None:
        self._rows = tuple(sorted(incidents, key=lambda i: (i.timestamp, natural_key(i.id))))
        self._stamps = [i.timestamp for i in self._rows]
        self._next = 0
        self._last: float | None = None

    def release_until(self, t: float) -> list[Incident]:
        """Incidents with timestamp <= t not returned before, as the generator releases them.

        Contract
            t: finite, >= 0, nondecreasing (ValueError otherwise). Returns the new incidents in
            (timestamp, natural id) order.
        Invariants
            T-REL1: timestamps [0, 107, 107, 300]; calls at 0, 105, 120, 120, 300 return 1, 0,
            2, 0, 1 rows. Exact comparison: an incident with timestamp 10.0000000005 is not
            released at t = 10.
        References: SPEC_A2 §2.4, §10.6; [P-README]; A-24
        """
        check_release_time(t, self._last)
        self._last = float(t)
        end = bisect.bisect_right(self._stamps, t, lo=self._next)
        out = list(self._rows[self._next:end])
        self._next = end
        return out

    def next_timestamp_after(self, t: float) -> float | None:
        """Smallest unreleased timestamp > t, or None (clock oracle of --event-timing incident).

        Contract
            t: a time in s. Returns a float or None. Does not release anything.
        Invariants
            Used ONLY to choose the next decision time with --event-timing incident (A-24
            option 2, OQ-39) and in the A1 profile (OQ-36 a); the value never reaches the
            planner. Timestamps [0, 107, 107, 300] after release_until(0): next_timestamp_after(0)
            == 107.
        References: SPEC_A2 §2.4, §2.5, §4; OQ-36, OQ-39
        """
        k = bisect.bisect_right(self._stamps, t, lo=self._next)
        return self._stamps[k] if k < len(self._stamps) else None
