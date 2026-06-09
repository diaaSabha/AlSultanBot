"""r56.10 local read-only paper runner bootstrap placeholder.

This file intentionally contains no runtime loop. It only documents the local
bootstrap boundary that r56.10 writes as a contract. The actual runtime dry-run
must be a separate reviewed step after r56.10 passes locally.
"""
from __future__ import annotations

BOOTSTRAP_MODE = "READ_ONLY_CONTRACT_READY_NO_EXECUTION"
PAPER_ONLY = True
LOCAL_INPUT_ALLOWED = True
PUBLIC_INPUT_ALLOWED = True
NETWORK_USED = False
RUNNER_EXECUTION_STARTED = False
PAPER_RUNTIME_STARTED = False
PAPER_RUNTIME_AUTOSTART_ENABLED = False
REAL_CREDENTIALS_LOADED = False
API_KEY_REQUIRED = False
PRIVATE_ENDPOINT_USED = False
SIGNED_REQUEST_USED = False
ORDER_ENDPOINT_USED = False
PAPER_ORDER_REQUEST_CREATED = False
REAL_ORDER_REQUEST_CREATED = False
REAL_ORDER_SUBMITTED = False
LIVE_TRADING = False
