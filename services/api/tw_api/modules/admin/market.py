"""Admin: Market Data Administration.

Lists every market-data provider with connection, authentication, coverage, freshness, latency, reconnects, errors,
rate-limit state and its commercial-use / public-display permission, and lets an MFA-verified admin enable or disable a
provider for public display. Enabling is refused unless the provider's permission is satisfied (see
``market_gateway/policy.py``); every change and every refusal is written to the audit log with the admin's reason.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.db import utcnow
from ...core.deps import ADMIN, Ctx, get_privileged_session, require, require_admin_mfa
from ..market_gateway.policy import PolicyError
from ..market_gateway.service import get_gateway
from ..market_gateway.stream import get_hub
from ..platform.models import PlatformSetting
from .common import Reason, admin_audit

router = APIRouter()
PREFIX = "md.provider."


class ProviderSwitch(Reason):
    enabled: bool


def _persisted(db: Session) -> dict[str, bool]:
    rows = db.execute(select(PlatformSetting).where(PlatformSetting.key.like(f"{PREFIX}%"))).scalars().all()
    return {r.key[len(PREFIX):]: bool((r.value or {}).get("v")) for r in rows}


def _payload() -> dict[str, Any]:
    gw = get_gateway()
    hub = get_hub(gw)
    feeds = hub.stats()["feeds"]
    rows = []
    for r in gw.provider_rows():
        feed = feeds.get(r["name"])
        if feed:
            r["stream"] = {k: feed[k] for k in ("state", "last_message", "last_heartbeat", "reconnects", "messages", "errors",
                                                "heartbeat_timeouts", "latency_ms_avg", "healthy", "last_error")}
        rows.append(r)
    return {"providers": rows, "cache": gw.cache.backend, "stream": {k: v for k, v in hub.stats().items() if k != "feeds"}}


@router.get("/market/providers")
def providers(ctx: Ctx = Depends(require(ADMIN)), db: Session = Depends(get_privileged_session)) -> dict[str, Any]:
    get_gateway().policy.load(_persisted(db))
    return _payload()


@router.put("/market/providers/{name}")
def switch(name: str, body: ProviderSwitch, ctx: Ctx = Depends(require_admin_mfa),
           db: Session = Depends(get_privileged_session)) -> dict[str, Any]:
    gw = get_gateway()
    if gw.provider(name) is None:
        raise HTTPException(404, f"Unknown provider {name}")
    before = gw.policy.enabled(name)
    try:
        gw.policy.set_enabled(name, body.enabled)
    except PolicyError as exc:
        admin_audit(db, ctx, "admin.market_provider_refused", "market_provider", name, reason=body.reason,
                    requested=body.enabled, refusal=str(exc))
        db.commit()
        raise HTTPException(409, str(exc)) from exc
    row = db.get(PlatformSetting, f"{PREFIX}{name}")
    if row is None:
        row = PlatformSetting(key=f"{PREFIX}{name}", value={"v": body.enabled}, updated_by=ctx.email, updated_at=utcnow())
        db.add(row)
    else:
        row.value, row.updated_by, row.updated_at = {"v": body.enabled}, ctx.email, utcnow()
    admin_audit(db, ctx, "admin.market_provider_changed", "market_provider", name, reason=body.reason,
                before={"enabled": before}, after={"enabled": body.enabled})
    db.commit()
    return _payload()
