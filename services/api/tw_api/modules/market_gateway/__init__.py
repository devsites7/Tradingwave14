"""Market-data gateway: provider adapters, cache, sessions, snapshot/bars/movers/news/calendar and one fanned-out stream.

Rules enforced here (and tested in ``tests/test_market_gateway.py``):

* The gateway never invents a number. An instrument with no configured provider is returned with
  ``status="awaiting_feed"`` and ``price=None``; a provider failure with nothing cached returns ``status="offline"``.
* Every value carries ``status`` (live / delayed / stale / awaiting_feed / offline), ``source``, ``source_url`` and ``as_of``.
* Visitors never reach upstream providers: one cached upstream call (or one upstream WebSocket) serves everyone.
"""
