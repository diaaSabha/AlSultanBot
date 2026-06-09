"""r56.11 local read-only paper runner dry-run boundary constants.

This module intentionally contains no continuous runtime loop. The reviewed
step is a one-shot local dry-run probe and status artifact writer only.
"""
from __future__ import annotations

DRY_RUN_MODE = "LOCAL_READ_ONLY_ONE_SHOT_REVIEW"
PAPER_ONLY = True
LOCAL_INPUT_ALLOWED = True
PUBLIC_INPUT_ALLOWED_LATER = True
PUBLIC_NETWORK_REQUESTS_EXECUTED = False
NETWORK_USED = False
PAPER_RUNTIME_STARTED = False
PAPER_RUNTIME_AUTOSTART_ENABLED = False
RUNNER_EXECUTION_STARTED = False
REAL_CREDENTIALS_LOADED = False
API_KEY_REQUIRED = False
PRIVATE_ENDPOINT_USED = False
SIGNED_REQUEST_USED = False
ORDER_ENDPOINT_USED = False
PAPER_ORDER_REQUEST_CREATED = False
REAL_ORDER_REQUEST_CREATED = False
REAL_ORDER_SUBMITTED = False
LIVE_TRADING = False
