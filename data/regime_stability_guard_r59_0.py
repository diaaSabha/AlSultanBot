from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class RegimeStabilityDecisionR590:
    cycle_id: int
    previous_regime: str
    detected_regime: str
    active_regime: str
    transition_accepted: bool
    rejection_reason: str
    cooldown_remaining: int
    confirmation_cycles_remaining: int
    active_run_length: int
    confidence_points: int
    max_points: int
    confidence_ratio: float
    regime_stability_guard_enabled: bool = True
    public_data_only: bool = True
    private_endpoint_used: bool = False
    signed_request_used: bool = False
    order_endpoint_used: bool = False
    real_order_submitted: bool = False
    live_trading: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    def get(self, key: str, default=None):
        return self.to_dict().get(key, default)

    def __getitem__(self, key: str):
        return self.to_dict()[key]


class RegimeStabilityGuardR590:
    def __init__(
        self,
        confirmation_cycles: int = 2,
        minimum_run_length: int = 3,
        transition_cooldown: int = 0,
        flip_flop_guard: bool = True,
        *args,
        **kwargs,
    ):
        self.confirmation_cycles = max(1, int(confirmation_cycles or 1))
        self.minimum_run_length = max(0, int(minimum_run_length or 0))
        self.transition_cooldown = max(0, int(transition_cooldown or 0))
        self.flip_flop_guard = bool(flip_flop_guard)
        self.active_regime = None
        self.previous_regime = "UNKNOWN"
        self.active_run_length = 0
        self.last_transition_cycle = None
        self.pending_regime = None
        self.pending_count = 0

    def update(self, cycle_id: int, detected_regime: str, confidence_points: int = 0, max_points: int = 8, confidence_ratio: float = 0.0):
        cycle_id = int(cycle_id)
        detected = str(detected_regime or "SIDEWAYS").upper()

        if self.active_regime is None:
            self.previous_regime = "UNKNOWN"
            self.active_regime = detected
            self.active_run_length = 1
            self.last_transition_cycle = cycle_id
            self.pending_regime = None
            self.pending_count = 0
            return RegimeStabilityDecisionR590(
                cycle_id=cycle_id,
                previous_regime="UNKNOWN",
                detected_regime=detected,
                active_regime=self.active_regime,
                transition_accepted=True,
                rejection_reason="INITIAL",
                cooldown_remaining=0,
                confirmation_cycles_remaining=0,
                active_run_length=self.active_run_length,
                confidence_points=int(confidence_points),
                max_points=int(max_points),
                confidence_ratio=float(confidence_ratio),
            )

        previous = self.active_regime

        if detected == self.active_regime:
            self.active_run_length += 1
            self.pending_regime = None
            self.pending_count = 0
            return RegimeStabilityDecisionR590(
                cycle_id=cycle_id,
                previous_regime=previous,
                detected_regime=detected,
                active_regime=self.active_regime,
                transition_accepted=True,
                rejection_reason="CONFIRMED",
                cooldown_remaining=0,
                confirmation_cycles_remaining=0,
                active_run_length=self.active_run_length,
                confidence_points=int(confidence_points),
                max_points=int(max_points),
                confidence_ratio=float(confidence_ratio),
            )

        if self.active_run_length < self.minimum_run_length:
            return RegimeStabilityDecisionR590(
                cycle_id=cycle_id,
                previous_regime=previous,
                detected_regime=detected,
                active_regime=self.active_regime,
                transition_accepted=False,
                rejection_reason="MINIMUM_RUN_LENGTH_NOT_MET",
                cooldown_remaining=max(0, self.transition_cooldown - (cycle_id - (self.last_transition_cycle or cycle_id))),
                confirmation_cycles_remaining=self.confirmation_cycles,
                active_run_length=self.active_run_length,
                confidence_points=int(confidence_points),
                max_points=int(max_points),
                confidence_ratio=float(confidence_ratio),
            )

        if self.transition_cooldown and self.last_transition_cycle is not None:
            elapsed = cycle_id - self.last_transition_cycle
            if elapsed < self.transition_cooldown:
                return RegimeStabilityDecisionR590(
                    cycle_id=cycle_id,
                    previous_regime=previous,
                    detected_regime=detected,
                    active_regime=self.active_regime,
                    transition_accepted=False,
                    rejection_reason="TRANSITION_COOLDOWN_ACTIVE",
                    cooldown_remaining=self.transition_cooldown - elapsed,
                    confirmation_cycles_remaining=self.confirmation_cycles,
                    active_run_length=self.active_run_length,
                    confidence_points=int(confidence_points),
                    max_points=int(max_points),
                    confidence_ratio=float(confidence_ratio),
                )

        if self.pending_regime != detected:
            self.pending_regime = detected
            self.pending_count = 1
        else:
            self.pending_count += 1

        remaining = max(0, self.confirmation_cycles - self.pending_count)
        if remaining > 0:
            return RegimeStabilityDecisionR590(
                cycle_id=cycle_id,
                previous_regime=previous,
                detected_regime=detected,
                active_regime=self.active_regime,
                transition_accepted=False,
                rejection_reason="CONFIRMATION_PENDING",
                cooldown_remaining=0,
                confirmation_cycles_remaining=remaining,
                active_run_length=self.active_run_length,
                confidence_points=int(confidence_points),
                max_points=int(max_points),
                confidence_ratio=float(confidence_ratio),
            )

        self.previous_regime = self.active_regime
        self.active_regime = detected
        self.active_run_length = 1
        self.last_transition_cycle = cycle_id
        self.pending_regime = None
        self.pending_count = 0
        return RegimeStabilityDecisionR590(
            cycle_id=cycle_id,
            previous_regime=previous,
            detected_regime=detected,
            active_regime=self.active_regime,
            transition_accepted=True,
            rejection_reason="CONFIRMED_TRANSITION",
            cooldown_remaining=0,
            confirmation_cycles_remaining=0,
            active_run_length=self.active_run_length,
            confidence_points=int(confidence_points),
            max_points=int(max_points),
            confidence_ratio=float(confidence_ratio),
        )
