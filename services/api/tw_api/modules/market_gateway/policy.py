"""Public-display policy: which providers may feed prices to public TradingWave visitors.

A provider serves the public site only when ALL of these hold:

1. it is configured (keys present, where it needs any);
2. its commercial-use and public-display permission is satisfied:
   * ``not_required``: the source publishes open market data for attributed redistribution (Coinbase Exchange and
     Kraken public market data, ECB reference rates via Frankfurter);
   * ``documented``: a licensed vendor whose written permission has been recorded by the operator in
     ``MARKET_PROVIDER_PERMISSIONS`` (deployment configuration, not the admin UI), e.g.
     ``{"eodhd": {"commercial_use": true, "public_display": true, "reference": "EODHD contract 2027-01, clause 4"}}``;
   * ``private_only`` providers (a personal broker feed such as Angel One SmartAPI) can NEVER serve public visitors;
3. an administrator has not disabled it.

An administrator can disable any provider, and can re-enable one only when point 2 holds. Permission therefore
cannot be granted from the admin console: it has to be documented in deployment configuration first.

Enable/disable state is persisted in ``platform_settings`` (key ``md.provider.<name>``) and mirrored into the shared
cache so every API worker sees the same switch.
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass
from typing import Any

log = logging.getLogger("tw_api.market")

NOT_REQUIRED = "not_required"
DOCUMENTED = "documented"
NOT_DOCUMENTED = "not_documented"
PRIVATE_ONLY = "private_only"

# Built-in assessment of each provider. Paid / keyed vendors default to "permission required" until documented.
DEFAULTS: dict[str, dict[str, Any]] = {
    "coinbase": {"basis": NOT_REQUIRED, "requires_key": False, "plan": "Free public market data",
                 "terms": "Coinbase Exchange public market data (REST + WebSocket feed), shown with attribution.",
                 "coverage": ["Coinbase Exchange (crypto spot)"]},
    "kraken": {"basis": NOT_REQUIRED, "requires_key": False, "plan": "Free public market data",
               "terms": "Kraken public REST and WebSocket v2 market data, shown with attribution.",
               "coverage": ["Kraken (crypto spot)"]},
    "frankfurter": {"basis": NOT_REQUIRED, "requires_key": False, "plan": "Free",
                    "terms": "ECB euro foreign-exchange reference rates (source: ECB) via Frankfurter; daily reference, not live.",
                    "coverage": ["ECB reference rates (FX)"]},
    "eodhd": {"basis": NOT_DOCUMENTED, "requires_key": True, "plan": "Paid (not activated)",
              "terms": "Display/redistribution depends on the EODHD plan and exchange licences.",
              "coverage": ["Global indices", "US/EU/Asian equities", "FX", "Commodities"]},
    "twelvedata": {"basis": NOT_DOCUMENTED, "requires_key": True, "plan": "Paid (not activated)",
                   "terms": "Free Basic plan is for personal/internal use; public display needs a commercial plan.",
                   "coverage": ["Global indices", "Equities", "FX", "Commodities"]},
    "finnhub": {"basis": NOT_DOCUMENTED, "requires_key": True, "plan": "Paid (not activated)",
                "terms": "Free plan is for personal use; public display needs a commercial licence.",
                "coverage": ["US equities", "Global indices", "News", "Economic calendar"]},
    "truedata": {"basis": NOT_DOCUMENTED, "requires_key": True, "plan": "Not integrated",
                 "terms": "TrueData free Workspace is for manual delayed-data demos only and does not include API access. "
                          "Written API and public-display permission is required before integration.",
                 "coverage": ["NSE", "NFO", "BSE", "MCX"]},
    "angelone": {"basis": PRIVATE_ONLY, "requires_key": True, "plan": "Personal broker account",
                 "terms": "Angel One SmartAPI is a private broker/customer integration. A personal broker feed is never "
                          "redistributed to TradingWave visitors.",
                 "coverage": ["NSE", "NFO", "BSE", "MCX (account holder only)"]},
}


@dataclass
class Permission:
    basis: str
    commercial_use: bool
    public_display: bool
    reference: str | None = None

    @property
    def satisfied(self) -> bool:
        return self.basis in (NOT_REQUIRED, DOCUMENTED)

    def to_dict(self) -> dict[str, Any]:
        return {"basis": self.basis, "commercial_use": self.commercial_use, "public_display": self.public_display,
                "reference": self.reference, "satisfied": self.satisfied}


def _documented() -> dict[str, dict[str, Any]]:
    raw = os.environ.get("MARKET_PROVIDER_PERMISSIONS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        log.warning("MARKET_PROVIDER_PERMISSIONS is not valid JSON; ignoring it")
        return {}
    return {str(k).lower(): v for k, v in data.items() if isinstance(v, dict)}


def permission(name: str) -> Permission:
    d = DEFAULTS.get(name, {"basis": NOT_DOCUMENTED})
    basis = d["basis"]
    if basis == NOT_REQUIRED:
        return Permission(NOT_REQUIRED, True, True, d.get("terms"))
    if basis == PRIVATE_ONLY:
        return Permission(PRIVATE_ONLY, False, False, d.get("terms"))
    doc = _documented().get(name)
    if doc and doc.get("commercial_use") is True and doc.get("public_display") is True and str(doc.get("reference") or "").strip():
        return Permission(DOCUMENTED, True, True, str(doc["reference"]).strip())
    return Permission(NOT_DOCUMENTED, bool(doc and doc.get("commercial_use")), bool(doc and doc.get("public_display")),
                      str(doc.get("reference")) if doc and doc.get("reference") else None)


class PolicyError(Exception):
    pass


class Policy:
    """Enable/disable switches (admin) on top of the permission rules. Shared through the gateway cache."""

    CACHE_TTL = 365 * 86400

    def __init__(self, cache: Any) -> None:
        self.cache = cache
        self._memo: dict[str, tuple[float, bool | None]] = {}

    def _switch(self, name: str) -> bool | None:
        hit = self._memo.get(name)
        if hit and time.time() - hit[0] < 2.0:
            return hit[1]
        v = self.cache.get(f"pol:enabled:{name}")
        val = None if v is None else bool(v)
        self._memo[name] = (time.time(), val)
        return val

    def enabled(self, name: str) -> bool:
        sw = self._switch(name)
        return True if sw is None else sw

    def public_ok(self, name: str) -> bool:
        return permission(name).satisfied and self.enabled(name)

    def set_enabled(self, name: str, enabled: bool) -> None:
        if enabled and not permission(name).satisfied:
            p = permission(name)
            if p.basis == PRIVATE_ONLY:
                raise PolicyError(f"{name} is a private broker/customer integration and can never feed public visitors.")
            raise PolicyError(f"{name} has no documented commercial-use and public-display permission. Record it in "
                              "MARKET_PROVIDER_PERMISSIONS (deployment config) before enabling it.")
        self.cache.set(f"pol:enabled:{name}", enabled, self.CACHE_TTL)
        self._memo.pop(name, None)

    def load(self, switches: dict[str, bool]) -> None:
        """Mirror persisted switches (platform_settings) into the shared cache, e.g. at startup."""
        for name, val in switches.items():
            if val and not permission(name).satisfied:
                val = False
            self.cache.set(f"pol:enabled:{name}", bool(val), self.CACHE_TTL)
            self._memo.pop(name, None)
