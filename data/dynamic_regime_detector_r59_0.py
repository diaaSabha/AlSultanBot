from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Iterable, List, Any

VERSION = "0.45.7.60-r60.14-FS3-r59-contract-compat"
BREADTH_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT"]


@dataclass
class RegimeDetectionR590:
    detected_regime: str
    selected_regime: str
    selected_regime_v2: str
    active_regime: str
    resolved_regime: str
    confidence_points: int
    max_points: int
    confidence_ratio: float
    breadth_up_count: int
    breadth_down_count: int
    dynamic_regime_detector_enabled: bool = True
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


class DynamicRegimeDetectorR590:
    def __init__(self, short_lookback: int = 3, *args, **kwargs):
        self.short_lookback = max(1, int(short_lookback or 3))
        self.args = args
        self.kwargs = kwargs

    @staticmethod
    def _safe_series(values: Any) -> List[float]:
        out = []
        if not isinstance(values, Iterable) or isinstance(values, (str, bytes, dict)):
            return out
        for v in values:
            try:
                out.append(float(v))
            except Exception:
                pass
        return out

    def classify(self, price_history: Dict[str, Iterable[float]] | None = None, *args, **kwargs) -> RegimeDetectionR590:
        hist = price_history or {}
        up = 0
        down = 0

        for symbol in BREADTH_SYMBOLS:
            values = self._safe_series(hist.get(symbol, [])) if isinstance(hist, dict) else []
            if len(values) < 2:
                continue
            lookback = min(self.short_lookback, len(values) - 1)
            start = values[-lookback - 1]
            end = values[-1]
            if end > start:
                up += 1
            elif end < start:
                down += 1

        points = up
        # Bonus points for market leaders agreeing with breadth.
        if isinstance(hist, dict):
            for leader in ("BTCUSDT", "ETHUSDT"):
                values = self._safe_series(hist.get(leader, []))
                if len(values) >= 2 and values[-1] > values[0]:
                    points += 1

        max_points = 8
        confidence_ratio = round(points / max_points, 6) if max_points else 0.0

        if up >= 6 and points >= 7:
            regime = "EXTREME_BULL"
        elif up >= 4:
            regime = "BULL"
        elif down >= 5:
            regime = "EXTREME_BEAR"
        elif down >= 4:
            regime = "BEAR"
        else:
            regime = "SIDEWAYS"

        return RegimeDetectionR590(
            detected_regime=regime,
            selected_regime=regime,
            selected_regime_v2=regime,
            active_regime=regime,
            resolved_regime=regime,
            confidence_points=points,
            max_points=max_points,
            confidence_ratio=confidence_ratio,
            breadth_up_count=up,
            breadth_down_count=down,
        )

    def detect(self, *args, **kwargs):
        return self.classify(*args, **kwargs)

    def run(self, *args, **kwargs):
        return self.classify(*args, **kwargs)

    def __call__(self, *args, **kwargs):
        return self.classify(*args, **kwargs)

# === R60_14_FS3_HF2_DETECTION_FEATURES_COMPAT ===
# Hotfix: r59 runners expect detection.features.* fields.
# No r60.14 change / no order path / no live trading.

class RegimeFeatureVectorR590:
    def __init__(self, detection=None):
        self.m_btc_session = 0.0
        self.m_btc_short = 0.0
        self.m_eth_session = 0.0
        self.m_alt_session = 0.0
        self.breadth_up_count = getattr(detection, "breadth_up_count", 0) if detection is not None else 0
        self.breadth_down_count = getattr(detection, "breadth_down_count", 0) if detection is not None else 0
        self.confidence_points = getattr(detection, "confidence_points", 0) if detection is not None else 0
        self.confidence_ratio = getattr(detection, "confidence_ratio", 0.0) if detection is not None else 0.0

    def __getattr__(self, name):
        return 0.0

    def to_dict(self):
        return dict(self.__dict__)


_R60_14_FS3_HF2_BASE_DETECTOR = DynamicRegimeDetectorR590

class DynamicRegimeDetectorR590(_R60_14_FS3_HF2_BASE_DETECTOR):
    def classify(self, *args, **kwargs):
        detection = super().classify(*args, **kwargs)
        detection.features = RegimeFeatureVectorR590(detection)
        return detection

    def detect(self, *args, **kwargs):
        return self.classify(*args, **kwargs)

    def run(self, *args, **kwargs):
        return self.classify(*args, **kwargs)

    def __call__(self, *args, **kwargs):
        return self.classify(*args, **kwargs)

