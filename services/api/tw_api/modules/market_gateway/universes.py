"""Scanner universes. Constituent lists change; each carries its source and the date it was taken.

NIFTY 50: niftyindices.com ind_nifty50list.csv, downloaded 2026-12-11. Refresh from
https://niftyindices.com/IndexConstituent/ind_nifty50list.csv after each index rebalance, or set
``MOVERS_NSE_UNIVERSE`` / ``MOVERS_BSE_UNIVERSE`` (comma-separated symbols) to override.
"""

from __future__ import annotations

import os

NIFTY50_SOURCE = "NSE Indices Ltd constituent list (niftyindices.com), as of 2026-12-11"
NIFTY50: list[tuple[str, str, str]] = [
    ("ADANIENT", "Adani Enterprises Ltd.", "Metals & Mining"),
    ("ADANIPORTS", "Adani Ports and Special Economic Zone Ltd.", "Services"),
    ("APOLLOHOSP", "Apollo Hospitals Enterprise Ltd.", "Healthcare"),
    ("ASIANPAINT", "Asian Paints Ltd.", "Consumer Durables"),
    ("AXISBANK", "Axis Bank Ltd.", "Financial Services"),
    ("BSE", "BSE Ltd.", "Financial Services"),
    ("BAJAJ-AUTO", "Bajaj Auto Ltd.", "Automobile and Auto Components"),
    ("BAJFINANCE", "Bajaj Finance Ltd.", "Financial Services"),
    ("BAJAJFINSV", "Bajaj Finserv Ltd.", "Financial Services"),
    ("BEL", "Bharat Electronics Ltd.", "Capital Goods"),
    ("BHARTIARTL", "Bharti Airtel Ltd.", "Telecommunication"),
    ("CIPLA", "Cipla Ltd.", "Healthcare"),
    ("COALINDIA", "Coal India Ltd.", "Oil Gas & Consumable Fuels"),
    ("DRREDDY", "Dr. Reddy's Laboratories Ltd.", "Healthcare"),
    ("EICHERMOT", "Eicher Motors Ltd.", "Automobile and Auto Components"),
    ("ETERNAL", "Eternal Ltd.", "Consumer Services"),
    ("GRASIM", "Grasim Industries Ltd.", "Construction Materials"),
    ("HCLTECH", "HCL Technologies Ltd.", "Information Technology"),
    ("HDFCBANK", "HDFC Bank Ltd.", "Financial Services"),
    ("HDFCLIFE", "HDFC Life Insurance Company Ltd.", "Financial Services"),
    ("HINDALCO", "Hindalco Industries Ltd.", "Metals & Mining"),
    ("HINDUNILVR", "Hindustan Unilever Ltd.", "Fast Moving Consumer Goods"),
    ("ICICIBANK", "ICICI Bank Ltd.", "Financial Services"),
    ("ITC", "ITC Ltd.", "Fast Moving Consumer Goods"),
    ("INFY", "Infosys Ltd.", "Information Technology"),
    ("INDIGO", "InterGlobe Aviation Ltd.", "Services"),
    ("JSWSTEEL", "JSW Steel Ltd.", "Metals & Mining"),
    ("JIOFIN", "Jio Financial Services Ltd.", "Financial Services"),
    ("KOTAKBANK", "Kotak Mahindra Bank Ltd.", "Financial Services"),
    ("LT", "Larsen & Toubro Ltd.", "Construction"),
    ("M&M", "Mahindra & Mahindra Ltd.", "Automobile and Auto Components"),
    ("MARUTI", "Maruti Suzuki India Ltd.", "Automobile and Auto Components"),
    ("MAXHEALTH", "Max Healthcare Institute Ltd.", "Healthcare"),
    ("NTPC", "NTPC Ltd.", "Power"),
    ("NESTLEIND", "Nestle India Ltd.", "Fast Moving Consumer Goods"),
    ("ONGC", "Oil & Natural Gas Corporation Ltd.", "Oil Gas & Consumable Fuels"),
    ("POWERGRID", "Power Grid Corporation of India Ltd.", "Power"),
    ("RELIANCE", "Reliance Industries Ltd.", "Oil Gas & Consumable Fuels"),
    ("SBILIFE", "SBI Life Insurance Company Ltd.", "Financial Services"),
    ("SHRIRAMFIN", "Shriram Finance Ltd.", "Financial Services"),
    ("SBIN", "State Bank of India", "Financial Services"),
    ("SUNPHARMA", "Sun Pharmaceutical Industries Ltd.", "Healthcare"),
    ("TCS", "Tata Consultancy Services Ltd.", "Information Technology"),
    ("TATACONSUM", "Tata Consumer Products Ltd.", "Fast Moving Consumer Goods"),
    ("TMPV", "Tata Motors Passenger Vehicles Ltd.", "Automobile and Auto Components"),
    ("TATASTEEL", "Tata Steel Ltd.", "Metals & Mining"),
    ("TECHM", "Tech Mahindra Ltd.", "Information Technology"),
    ("TITAN", "Titan Company Ltd.", "Consumer Durables"),
    ("TRENT", "Trent Ltd.", "Consumer Services"),
    ("ULTRACEMCO", "UltraTech Cement Ltd.", "Construction Materials"),
]
NAMES = {s: n for s, n, _ in NIFTY50}


def universe(exchange: str) -> tuple[list[str], str]:
    env = os.environ.get(f"MOVERS_{exchange.upper()}_UNIVERSE", "").strip()
    if env:
        return [s.strip().upper() for s in env.split(",") if s.strip()], f"custom universe (MOVERS_{exchange.upper()}_UNIVERSE)"
    label = "NIFTY 50 constituents" + (" (BSE listings)" if exchange.upper() == "BSE" else "")
    return [s for s, _, _ in NIFTY50], f"{label} - {NIFTY50_SOURCE}"
