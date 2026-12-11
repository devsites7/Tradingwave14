"""Live smoke test against the real public exchanges (not part of CI: it needs the internet).

    python scripts/market_smoke.py [seconds]

Checks: Coinbase + Kraken WebSocket streams deliver live ticks and 1-minute candles, the canonical BTCUSD fails over to
Kraken when the Coinbase stream is stopped, and historical candles load for every chart timeframe from both exchanges.
"""

from __future__ import annotations

import asyncio
import sys
import time

from tw_api.modules.market_gateway.service import Gateway
from tw_api.modules.market_gateway.stream import Client, StreamHub, default_connector


async def main(seconds: float) -> int:
    gw = Gateway()
    hub = StreamHub(gw, upstream_ws=False, connector=default_connector, flush_seconds=0.5)
    c = Client("smoke")
    c.ids |= {"BTCUSD", "ETHUSD", "BTCUSD@COINBASE", "BTCUSD@KRAKEN"}
    hub.clients.add(c)
    tasks = {f.provider: asyncio.create_task(hub.run_feed(f)) for f in hub.feeds}
    seen: dict[str, dict] = {}
    bars: dict[str, dict] = {}
    end = time.time() + seconds
    while time.time() < end:
        await asyncio.sleep(0.5)
        hub.flush()
        while not c.queue.empty():
            m = c.queue.get_nowait()
            for it in m["items"]:
                (seen if m["type"] == "quotes" else bars)[it["id"]] = it
    ok = True
    for i in sorted(c.ids):
        q = seen.get(i)
        b = bars.get(i)
        print(f"{i:18} {('%.2f' % q['price']) if q else '-':>12} {q['status'] if q else 'NO QUOTE':8} {q['exchange_name'] if q else '':18} "
              f"1m bar: {b and (b['o'], b['h'], b['l'], b['c'], round(b['v'], 6))}")
        ok &= bool(q and q["status"] == "live")
    for f in hub.feeds:
        s = f.stats
        print(f"feed {f.provider:8} state={s.state} msgs={s.messages} heartbeat={'yes' if s.last_heartbeat else 'no'} "
              f"latency_ms={s.latency_ms_avg} reconnects={s.reconnects} errors={s.errors}")
    # failover: stop Coinbase, Kraken must take over BTCUSD with its own label
    tasks["coinbase"].cancel()
    hub.feed("coinbase").stats.state = "reconnecting"
    t_end = time.time() + 20
    switched = None
    while time.time() < t_end and not switched:
        await asyncio.sleep(0.5)
        hub.flush()
        while not c.queue.empty():
            for it in c.queue.get_nowait()["items"]:
                if it["id"] == "BTCUSD" and it.get("provider") == "kraken" and "price" in it:
                    switched = it
    print("failover BTCUSD ->", switched and (switched["exchange_name"], switched["price"], switched["status"]))
    ok &= bool(switched)
    for t in tasks.values():
        t.cancel()
    for tf in ("1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d"):
        for i in ("BTCUSD@COINBASE", "BTCUSD@KRAKEN"):
            r = await gw.bars(i, tf, 100)
            last = r["bars"][-1] if r["bars"] else None
            print(f"bars {i:16} {tf:4} {r['status']:8} n={len(r['bars']):4} last={last and (last['t'], last['c'])}")
            ok &= r["status"] == "live" and len(r["bars"]) > 0
    print("SMOKE", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 20)))
