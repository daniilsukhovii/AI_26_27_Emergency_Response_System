"""After-job destination policies and the end-of-shift drive (SPEC_A2 §3.3, §3.4; A-02, D-01,
A-31, A-36).

A policy only names the destination of a responder that finishes a job while on duty; the
simulator routes it there (A*). M2 plugs the forecast in through ``StationPolicy`` without editing
this module. A responder that is off duty at the end of a job drives to its start_location in
every mode (A-36, ``end_of_shift_destination``).
"""
from __future__ import annotations

from typing import Callable, Protocol

from erp.model import NodeId, Responder


class AfterJobPolicy(Protocol):
    """Destination of an on-duty responder at the service end F of a job."""

    name: str

    def destination(self, responder: Responder, location: NodeId, t: float) -> NodeId:
        """Node the responder moves to after finishing a job at ``location`` at time t.

        Contract
            responder: the static responder; location: the incident node; t: the service end F
            in s. Returns a node id (``location`` = stay on site).
        Invariants
            Called only when the responder is on duty at t (otherwise A-36 applies).
        References: SPEC_A2 §3.4; A-02, D-01, A-31
        """
        ...


class OnSitePolicy:
    """``--after-job on-site`` (default, A-02): stay at the incident location."""

    name = "on-site"

    def destination(self, responder: Responder, location: NodeId, t: float) -> NodeId:
        """Stay where the job was done.

        Contract
            Returns ``location``; never raises.
        Invariants
            Planning model τ = F, pos = loc (SPEC_A2 §3.4).
        References: SPEC_A2 §3.4; A-02
        """
        return location


class ReturnPolicy:
    """``--after-job return`` (D-01): drive back to the own start_location."""

    name = "return"

    def destination(self, responder: Responder, location: NodeId, t: float) -> NodeId:
        """Return to the responder's start_location.

        Contract
            Returns ``responder.start_location``; never raises.
        Invariants
            Planning model τ = F + T(loc, start), pos = start; without a route back the
            responder stays at the incident (OQ-07).
        References: SPEC_A2 §3.4; D-01, OQ-07
        """
        return responder.start_location


class StationPolicy:
    """A destination chosen by a function of (responder id, time); the hook for M2 (A-31)."""

    name = "station"

    def __init__(self, target_fn: Callable[[str, float], NodeId]) -> None:
        self._target_fn = target_fn

    def destination(self, responder: Responder, location: NodeId, t: float) -> NodeId:
        """The node returned by the target function for this responder at time t.

        Contract
            Returns target_fn(responder.id, t); exceptions of target_fn propagate.
        Invariants
            The move follows the rules of --after-job return (A-31, D-01): A* route, busy until
            arrival, stays on site if there is no route.
        References: SPEC_A2 §3.4, §6.7; A-31, D-01
        """
        return self._target_fn(responder.id, t)


def policy_for(after_job: str) -> AfterJobPolicy:
    """The policy of an ``--after-job`` mode of M1.

    Contract
        after_job: "on-site" or "return". Returns OnSitePolicy() or ReturnPolicy(). Raises
        ValueError for any other value (the forecast mode is built by M2 with StationPolicy).
    Invariants
        policy_for("on-site").name == "on-site"; policy_for("return").name == "return".
    References: SPEC_A2 §3.4, §4; A-02, D-01
    """
    if after_job == "on-site":
        return OnSitePolicy()
    if after_job == "return":
        return ReturnPolicy()
    raise ValueError(f"no M1 after-job policy for {after_job!r}")


def end_of_shift_destination(responder: Responder) -> NodeId:
    """Destination of the end-of-shift drive (A-36): the responder's start_location.

    Contract
        Returns ``responder.start_location``; never raises.
    Invariants
        Used in every after-job mode when a job, a move or a shift ends while the responder
        is off duty (SPEC_A2 §3.3). A2 profile only (OQ-36 c).
    References: SPEC_A2 §3.3, §3.5; A-36, OQ-36
    """
    return responder.start_location
