"""Duty roster functions (SPEC_A2 §3.2, §3.5; A-23, A-25, A-36).

A duty roster D(r) is a tuple of half-open intervals ``[s_j, e_j)`` in s, sorted and disjoint
(io_load checks I014–I019). ``None`` means "always on duty" (A1 tests build problems without a
roster). Every comparison with an interval bound is exact (no EPS), SPEC_A2 §0.3; only the strict
rule compares the end of the work with the shift end using EPS (SPEC_A2 §3.2).
"""
from __future__ import annotations

import math
from typing import Callable, Mapping, Sequence

from erp.model import EPS, Interval

Duty = tuple[Interval, ...] | None


def is_on_duty(duty: Duty, t: float) -> bool:
    """True iff some interval of the roster contains t: s_j <= t < e_j (exact).

    Contract
        duty: sorted, disjoint intervals, or None (always on duty); t: time in s.
        Returns a bool; never raises.
    Invariants
        D = ((3600, 7200), (10800, 14400)): t = 3599 -> False, 3600 -> True, 7199.999 -> True,
        7200 -> False (the end is excluded). duty None -> True for every t. duty () -> False.
    References: SPEC_A2 §0.3, §3.2; [A2 §2.2]; A-23
    """
    if duty is None:
        return True
    return any(s <= t < e for s, e in duty)


def duty_interval(duty: Duty, t: float) -> int | None:
    """Index j of the interval with s_j <= t < e_j, or None if t is off duty.

    Contract
        duty: sorted, disjoint intervals, or None; t in s. Returns an index into ``duty`` or
        None. For duty None (always on duty) the result is None as well, because there is no
        interval to index; callers treat None-duty responders as never reaching a shift end.
    Invariants
        D = ((3600, 7200), (10800, 14400)): t = 5000 -> 0, 12000 -> 1, 7200 -> None,
        100 -> None.
    References: SPEC_A2 §3.2 (position rule, strict rule); A-23
    """
    if duty is None:
        return None
    for j, (s, e) in enumerate(duty):
        if s <= t < e:
            return j
    return None


def next_shift_start(duty: Duty, x: float, day_end: float) -> float | None:
    """Smallest shift start s_j > x that is before the day end, or None.

    Contract
        duty: sorted intervals or None; x, day_end in s. Returns s_j or None (also for duty
        None, which has no shift start).
    Invariants
        D = ((3600, 7200), (10800, 14400)), H = 43200: x = 100 -> 3600; x = 3600 -> 10800;
        x = 10800 -> None. A start s_j >= H is never returned (A-25).
    References: SPEC_A2 §3.2; A-23, A-25
    """
    if duty is None:
        return None
    for s, _ in duty:
        if s > x:
            return s if s < day_end else None
    return None


def earliest_departure(duty: Duty, x: float, day_end: float) -> float | None:
    """Earliest time >= x at which a responder can depart: x if on duty, else the next start.

    Contract
        duty: sorted intervals or None (always on duty); x: earliest wanted departure in s;
        day_end: H in s. Returns x if is_on_duty(duty, x) and x < H; else the smallest
        s_j > x with s_j < H; else None (no duty left today).
    Invariants
        D = ((3600, 7200), (10800, 14400)), H = 43200: from 100 -> 3600, from 5000 -> 5000,
        from 7200 -> 10800, from 14400 -> None. duty None: x if x < H else None.
        The result is nondecreasing in x.
    References: SPEC_A2 §3.2, §10.2; A-23 b, A-25
    """
    if is_on_duty(duty, x) and x < day_end:
        return x
    return next_shift_start(duty, x, day_end)


def earliest_common_departure(duties: Sequence[Duty], x: float, day_end: float,
                              work_end: Callable[[float], Sequence[float]] | None = None
                              ) -> float | None:
    """Earliest time >= x at which every member of a team is on duty (OQ-37 (c)).

    Contract
        duties: the roster of each member (1 or 2 entries); x: earliest wanted departure in s;
        day_end: H in s. work_end: None (overtime rule, A-23 option 1), or for the strict rule
        (A-23 option 2) a function d -> end of the work of each member for a departure at d
        (service finish plus the drive back, OQ-40 b), in the order of ``duties``. Returns the
        common departure in s, or None if some member has no duty left before H.
    Invariants
        Repeats t' = max_m earliest_departure(m, t) until t' == t, so the result is >= x, every
        member is on duty at it, and it is nondecreasing in x.
        ((3600, 7200),) with ((0, 3700), (5000, 9000)), H = 43200: from 100 -> 3600,
        from 3700 -> 5000. Strict rule with D = ((3600, 7200), (10800, 14400)) and a work end
        of 8000 for a departure at 7000: 8000 > 7200 + EPS, so the departure moves to the
        next start of that member, 10800.
    Hints
        Terminates: t takes values in {x} and the shift starts, and only increases.
    References: SPEC_A2 §3.2, §5.2, §10.2; A-23, A-25, OQ-37, OQ-40
    """
    t = x
    while True:
        while True:
            nxt = t
            for d in duties:
                e = earliest_departure(d, t, day_end)
                if e is None:
                    return None
                nxt = max(nxt, e)
            if nxt == t:
                break
            t = nxt
        if work_end is None:
            return t
        ends = work_end(t)
        moved = False
        for d, w in zip(duties, ends):
            j = duty_interval(d, t)
            if j is None:          # duty None: no shift end to respect
                continue
            if w > d[j][1] + EPS:  # type: ignore[index]
                s_next = next_shift_start(d, t, day_end)
                if s_next is None:
                    return None
                t = s_next
                moved = True
                break
        if not moved:
            return t


def shift_boundaries(shifts: Mapping[str, tuple[Interval, ...]] | None, day_end: float
                     ) -> tuple[float, ...]:
    """Sorted distinct shift starts and ends that are <= the day end (decision times (ii)).

    Contract
        shifts: responder id -> roster, or None (A1 profile); day_end: H in s. Returns a
        sorted tuple of distinct floats in [0, H]. None -> () (no shift-boundary events in the
        A1 profile, OQ-36 c).
    Invariants
        {"R1": ((0, 3600), (7200, 9000)), "R2": ((3600, 43200),)}, H = 43200 ->
        (0, 3600, 7200, 9000, 43200).
    References: SPEC_A2 §4 (decision times (ii)); A-24, OQ-36
    """
    if shifts is None:
        return ()
    out = {b for ivs in shifts.values() for iv in ivs for b in iv if b <= day_end}
    return tuple(sorted(out))


def overtime(shift_end: float, t_back: float) -> float:
    """Overtime of one shift: max(0, t_back - e_j) in s (A-36).

    Contract
        shift_end: e_j in s; t_back: the time the responder is back at its start_location
        after e_j (SPEC_A2 §3.5), in s. Returns a float >= 0.
    Invariants
        T-23: e_j = 7200, finish 7990, drive back 250 s -> t_back 8240 -> 1040.0.
        t_back <= e_j -> 0.0.
    References: SPEC_A2 §3.5; A-36, T-23
    """
    if math.isnan(t_back):
        raise ValueError("t_back is NaN")
    return max(0.0, t_back - shift_end)
