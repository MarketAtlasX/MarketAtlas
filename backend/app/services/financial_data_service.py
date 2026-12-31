"""Financial data service — Alpha Vantage + yfinance.

Provides live stock quotes, fundamentals, and news via Alpha Vantage (US + global),
with yfinance as a free fallback for non-US markets. Caches results in Redis.
"""

import asyncio
import logging
import math
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.cache import cache
from app.config import settings

logger = logging.getLogger(__name__)

ALPHA_VANTAGE_BASE = "https://www.alphavantage.co/query"
ALPHA_VANTAGE_KEY: Optional[str] = None


def _load_key():
    global ALPHA_VANTAGE_KEY
    if ALPHA_VANTAGE_KEY is not None:
        return
    ALPHA_VANTAGE_KEY = settings.alpha_vantage_api_key


def _is_us_ticker(ticker: str) -> bool:
    ticker = ticker.upper()
    return not any(ticker.endswith(s) for s in (".TO", ".L", ".DE", ".PA", ".AS", ".MI", ".MC", ".ST", ".CO", ".HK", ".T", ".KS", ".SS", ".SZ", ".NSE", ".BSE"))


def _cache_key(prefix: str, key: str) -> str:
    return f"finsvc:{int(settings.enable_yfinance)}:{prefix}:{key.upper()}"


def _parse_change_percent(value) -> Optional[float]:
    """Parse a provider change-percent like '4.1234%' or 1.23 into a float (or None)."""
    if value is None:
        return None
    try:
        number = float(str(value).replace("%", "").strip())
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


async def _av_get(params: dict[str, str], ttl: int = 300) -> Optional[dict[str, Any]]:
    _load_key()
    if not ALPHA_VANTAGE_KEY:
        return None
    params["apikey"] = ALPHA_VANTAGE_KEY
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(ALPHA_VANTAGE_BASE, params=params)
            resp.raise_for_status()
            data = resp.json()
            if "Error Message" in data:
                logger.warning("Alpha Vantage error: %s", data["Error Message"])
                return None
            return data
    except Exception as e:
        logger.warning("Alpha Vantage request failed: %s", type(e).__name__)
        return None


def quote_freshness(observed_at: str | None) -> str:
    if not observed_at:
        return "unknown"
    try:
        timestamp = datetime.fromisoformat(observed_at)
    except (TypeError, ValueError):
        return "unknown"
    if timestamp.tzinfo is None:
        return "stale" if timestamp.date() < datetime.now(timezone.utc).date() else "unknown"
    age = (datetime.now(timezone.utc) - timestamp).total_seconds()
    if age < -60:
        return "unknown"
    return "current" if age <= 900 else "stale"


async def get_stock_quote(ticker: str) -> Optional[dict[str, Any]]:
    cached = await cache.get(_cache_key("quote", ticker))
    if cached:
        return cached

    data = await _av_get({"function": "GLOBAL_QUOTE", "symbol": ticker}, ttl=60)
    q = (data or {}).get("Global Quote") or {}
    price = _parse_change_percent(q.get("05. price"))
    if price and price > 0:
        result = {
            "symbol": q.get("01. symbol", ticker),
            "price": price,
            "change": _parse_change_percent(q.get("09. change")),
            "change_percent": _parse_change_percent(q.get("10. change percent")),
            "currency": None,
            "high": float(q.get("03. high", 0)),
            "low": float(q.get("04. low", 0)),
            "volume": int(float(q.get("06. volume", 0))),
            "previous_close": float(q.get("08. previous close", 0)),
            "source": "alphavantage",
            "observed_at": q.get("07. latest trading day"),
        }
        await cache.set(_cache_key("quote", ticker), result, ttl=60)
        return result

    if not settings.enable_yfinance:
        return None
    try:
        import yfinance as yf

        info = await asyncio.wait_for(asyncio.to_thread(lambda: yf.Ticker(ticker).info), 7)
        if info and info.get("regularMarketPrice"):
            result = {
                "symbol": ticker.upper(),
                "price": float(info.get("regularMarketPrice", 0)),
                "change": _parse_change_percent(info.get("regularMarketChange")),
                "change_percent": _parse_change_percent(info.get("regularMarketChangePercent")),
                "currency": info.get("currency"),
                "high": float(info.get("regularMarketDayHigh", 0)),
                "low": float(info.get("regularMarketDayLow", 0)),
                "volume": int(info.get("regularMarketVolume", 0)),
                "previous_close": float(info.get("regularMarketPreviousClose", 0)),
                "source": "yfinance",
                "observed_at": (datetime.fromtimestamp(info["regularMarketTime"], timezone.utc).isoformat()
                                if info.get("regularMarketTime") else None),
            }
            await cache.set(_cache_key("quote", ticker), result, ttl=60)
            return result
    except Exception as e:
        logger.warning("yfinance quote failed for %s: %s", ticker, e)

    return None


async def get_company_profile(ticker: str) -> Optional[dict[str, Any]]:
    cached = await cache.get(_cache_key("profile", ticker))
    if cached:
        return cached

    data = await _av_get({"function": "OVERVIEW", "symbol": ticker}, ttl=86400)
    if data and data.get("Symbol"):
        result = {
            "symbol": data.get("Symbol", ticker),
            "name": data.get("Name", ""),
            "description": data.get("Description", ""),
            "sector": data.get("Sector", ""),
            "industry": data.get("Industry", ""),
            "exchange": data.get("Exchange", ""),
            "country": data.get("Country", ""),
            "market_cap": data.get("MarketCapitalization", ""),
            "pe_ratio": data.get("PERatio", ""),
            "eps": data.get("EPS", ""),
            "dividend_yield": data.get("DividendYield", ""),
            "52_week_high": data.get("52WeekHigh", ""),
            "52_week_low": data.get("52WeekLow", ""),
            "beta": data.get("Beta", ""),
            "source": "alphavantage",
        }
        await cache.set(_cache_key("profile", ticker), result, ttl=86400)
        return result

    if not settings.enable_yfinance:
        return None
    try:
        import yfinance as yf

        info = await asyncio.wait_for(asyncio.to_thread(lambda: yf.Ticker(ticker).info), 7)
        if info:
            result = {
                "symbol": ticker.upper(),
                "name": info.get("longName", info.get("shortName", "")),
                "description": info.get("longBusinessSummary", ""),
                "sector": info.get("sector", ""),
                "industry": info.get("industry", ""),
                "exchange": info.get("exchange", ""),
                "country": info.get("country", ""),
                "market_cap": str(info.get("marketCap", "")),
                "pe_ratio": str(info.get("trailingPE", "")),
                "eps": str(info.get("trailingEps", "")),
                "dividend_yield": str(info.get("dividendYield", "")),
                "52_week_high": str(info.get("fiftyTwoWeekHigh", "")),
                "52_week_low": str(info.get("fiftyTwoWeekLow", "")),
                "beta": str(info.get("beta", "")),
                "source": "yfinance",
            }
            await cache.set(_cache_key("profile", ticker), result, ttl=86400)
            return result
    except Exception as e:
        logger.warning("yfinance profile failed for %s: %s", ticker, e)

    return None


async def get_market_news(ticker: Optional[str] = None, limit: int = 10) -> list[dict[str, Any]]:
    cached = await cache.get(_cache_key("news", ticker or "market"))
    if cached:
        return cached[:limit]

    params: dict[str, str] = {"function": "NEWS_SENTIMENT"}
    if ticker:
        params["tickers"] = ticker
    params["limit"] = str(min(limit, 50))

    data = await _av_get(params, ttl=300)
    if data and "feed" in data:
        articles = []
        for item in data["feed"][:limit]:
            articles.append({
                "title": item.get("title", ""),
                "summary": item.get("summary", ""),
                "article_source": item.get("source", ""),
                "url": item.get("url", ""),
                "published_at": item.get("time_published", ""),
                "sentiment": item.get("overall_sentiment_score", 0),
                "sentiment_label": item.get("overall_sentiment_label", ""),
                "source": "alphavantage",
            })
        await cache.set(_cache_key("news", ticker or "market"), articles, ttl=300)
        return articles[:limit]

    return []


async def get_price_history(ticker: str, interval: str = "daily", outputsize: str = "compact") -> Optional[list[dict[str, Any]]]:
    cached = await cache.get(_cache_key("history", f"{ticker}_{interval}"))
    if cached:
        return cached

    fn = {"daily": "TIME_SERIES_DAILY", "weekly": "TIME_SERIES_WEEKLY", "monthly": "TIME_SERIES_MONTHLY"}
    func = fn.get(interval, "TIME_SERIES_DAILY")

    data = await _av_get({"function": func, "symbol": ticker, "outputsize": outputsize}, ttl=3600)
    ts_key = {"weekly": "Weekly Time Series", "monthly": "Monthly Time Series"}.get(interval, "Time Series (Daily)")
    if data and ts_key in data:
        series = data[ts_key]
        records = []
        for date_str, vals in sorted(series.items(), reverse=True)[:100]:
            records.append({
                "date": date_str,
                "open": float(vals.get("1. open", 0)),
                "high": float(vals.get("2. high", 0)),
                "low": float(vals.get("3. low", 0)),
                "close": float(vals.get("4. close", 0)),
                "volume": int(vals.get("5. volume", 0)),
                "provider": "alphavantage",
            })
        await cache.set(_cache_key("history", f"{ticker}_{interval}"), records, ttl=3600)
        return records

    if not settings.enable_yfinance:
        return None
    try:
        import yfinance as yf

        period = {"daily": "6mo", "weekly": "2y", "monthly": "5y"}.get(interval, "6mo")
        granularity = {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}.get(interval, "1d")
        hist = await asyncio.wait_for(asyncio.to_thread(
            lambda: yf.Ticker(ticker).history(period=period, interval=granularity, timeout=5)
        ), 8)
        if hist is not None and not hist.empty:
            records = []
            for idx, row in hist.dropna().sort_index(ascending=False).head(100).iterrows():
                records.append({
                    "date": idx.strftime("%Y-%m-%d"),
                    "open": round(float(row["Open"]), 2),
                    "high": round(float(row["High"]), 2),
                    "low": round(float(row["Low"]), 2),
                    "close": round(float(row["Close"]), 2),
                    "volume": int(row["Volume"]),
                    "provider": "yfinance",
                })
            await cache.set(_cache_key("history", f"{ticker}_{interval}"), records, ttl=3600)
            return records
    except Exception as e:
        logger.warning("yfinance history failed for %s: %s", ticker, e)

    return None


async def search_ticker(query: str) -> list[dict[str, Any]]:
    cached = await cache.get(_cache_key("search", query))
    if cached:
        return cached

    data = await _av_get({"function": "SYMBOL_SEARCH", "keywords": query}, ttl=86400)
    if data and "bestMatches" in data:
        results = []
        for match in data["bestMatches"][:10]:
            results.append({
                "symbol": match.get("1. symbol", ""),
                "name": match.get("2. name", ""),
                "type": match.get("3. type", ""),
                "region": match.get("4. region", ""),
                "currency": match.get("8. currency", ""),
            })
        await cache.set(_cache_key("search", query), results, ttl=86400)
        return results

    return []


class FinancialDataService:
    """Class wrapper for backward compatibility with class-based callers."""

    async def get_stock_quote(self, ticker: str) -> Optional[dict[str, Any]]:
        return await get_stock_quote(ticker)

    async def get_company_profile(self, ticker: str) -> Optional[dict[str, Any]]:
        return await get_company_profile(ticker)

    async def get_market_news(self, ticker: Optional[str] = None, limit: int = 10) -> list[dict[str, Any]]:
        return await get_market_news(ticker, limit)

    async def get_price_history(self, ticker: str, interval: str = "daily", outputsize: str = "compact") -> Optional[list[dict[str, Any]]]:
        return await get_price_history(ticker, interval, outputsize)

    async def search_ticker(self, query: str) -> list[dict[str, Any]]:
        return await search_ticker(query)
