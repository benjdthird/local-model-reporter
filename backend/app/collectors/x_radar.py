"""Opt-in X.com and public social launch radar using strictly sanctioned APIs, RSS feeds, and oEmbed."""

from __future__ import annotations

import hashlib
import html
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from app.collectors.huggingface import HuggingFaceModelRaw
from app.collectors.utils import DATA_DIR, ensure_data_dirs
from app.schemas import BenchmarkSourceInfo, SignalChannel, XRadarConfig, XRadarConfigUpdate

X_RADAR_CONFIG_FILE = DATA_DIR / "x_radar_config.json"

X_API_RECENT_SEARCH = "https://api.x.com/2/tweets/search/recent"
X_OEMBED_URL = "https://publish.twitter.com/oembed"
GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"

DEFAULT_WATCHED_HANDLES: list[str] = [
    "deepseek_ai",
    "Alibaba_Qwen",
    "NVIDIAAI",
    "AIatMeta",
    "MistralAI",
    "huggingface",
    "Kimi_Moonshot",
    "ZhipuAI",
    "GoogleDeepMind",
    "allen_ai",
    "UnslothAI",
    "lmarena_ai",
    "ArtificialAnlys",
]

DEFAULT_KEYWORDS: list[str] = [
    "open weights",
    "open-weight",
    "Apache 2.0",
    "MIT license",
    "GGUF",
    "huggingface.co",
]

_HTML_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class RawXSignal:
    """Unverified social or X.com signal queued for the Hype vs. Market-Moving Subagent."""

    signal_id: str
    channel: SignalChannel
    author_handle: str
    source_label: str
    post_url: str
    posted_at: str | None
    post_text: str
    engagement: dict[str, int] = field(default_factory=dict)
    hf_id_hint: str | None = None
    model_hint: str | None = None


@dataclass
class XRadarCollectorResult:
    """Output bundle returned by collect_x_signals."""

    source_info: BenchmarkSourceInfo
    config: XRadarConfig
    raw_signals: list[RawXSignal]


def _has_x_bearer() -> bool:
    return bool((os.getenv("X_BEARER_TOKEN") or "").strip())


def _env_rss_urls() -> list[str]:
    raw = (os.getenv("X_RSS_FEED_URLS") or "").strip()
    if not raw:
        return []
    return [u.strip() for u in raw.split(",") if u.strip()]


def _compute_active_mode(cfg: XRadarConfig, x_api_ready: bool) -> str:
    if not cfg.enabled:
        return "disabled"
    if x_api_ready:
        return "x_api_v2"
    if cfg.rss_feed_urls:
        return "x_rss_feed"
    if cfg.include_public_fallback:
        return "public_social_radar"
    return "disabled"


def default_x_radar_config() -> XRadarConfig:
    """Build default opt-in X.com radar configuration."""
    env_enabled = (os.getenv("X_RADAR_ENABLED") or "true").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }
    x_ready = _has_x_bearer()
    rss_urls = _env_rss_urls()
    now_iso = datetime.now(timezone.utc).isoformat()
    cfg = XRadarConfig(
        enabled=env_enabled,
        watched_handles=list(DEFAULT_WATCHED_HANDLES),
        keywords=list(DEFAULT_KEYWORDS),
        rss_feed_urls=rss_urls,
        include_public_fallback=True,
        x_api_configured=x_ready,
        active_mode="public_social_radar",
        updated_at=now_iso,
    )
    return cfg.model_copy(update={"active_mode": _compute_active_mode(cfg, x_ready)})


def load_x_radar_config() -> XRadarConfig:
    """Load persisted X.com radar config and refresh runtime env indicators."""
    ensure_data_dirs()
    x_ready = _has_x_bearer()
    if X_RADAR_CONFIG_FILE.exists():
        try:
            cfg = XRadarConfig.model_validate_json(
                X_RADAR_CONFIG_FILE.read_text(encoding="utf-8")
            )
            env_rss = _env_rss_urls()
            merged_rss = list(dict.fromkeys([*cfg.rss_feed_urls, *env_rss]))
            return cfg.model_copy(
                update={
                    "x_api_configured": x_ready,
                    "rss_feed_urls": merged_rss,
                    "active_mode": _compute_active_mode(
                        cfg.model_copy(update={"rss_feed_urls": merged_rss}), x_ready
                    ),
                }
            )
        except Exception:
            pass
    cfg = default_x_radar_config()
    save_x_radar_config(cfg)
    return cfg


def save_x_radar_config(cfg: XRadarConfig) -> XRadarConfig:
    """Persist X.com radar config atomically to disk."""
    ensure_data_dirs()
    x_ready = _has_x_bearer()
    clean = cfg.model_copy(
        update={
            "x_api_configured": x_ready,
            "active_mode": _compute_active_mode(cfg, x_ready),
        }
    )
    X_RADAR_CONFIG_FILE.write_text(clean.model_dump_json(indent=2), encoding="utf-8")
    return clean


def update_x_radar_config(patch: XRadarConfigUpdate) -> XRadarConfig:
    """Apply partial updates to X.com radar configuration."""
    cfg = load_x_radar_config()
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_handles = (
        [h.lstrip("@").strip() for h in patch.watched_handles if h.strip()]
        if patch.watched_handles is not None
        else cfg.watched_handles
    )
    clean_keywords = (
        [k.strip() for k in patch.keywords if k.strip()]
        if patch.keywords is not None
        else cfg.keywords
    )
    clean_rss = (
        [u.strip() for u in patch.rss_feed_urls if u.strip()]
        if patch.rss_feed_urls is not None
        else cfg.rss_feed_urls
    )
    updated = cfg.model_copy(
        update={
            "enabled": cfg.enabled if patch.enabled is None else patch.enabled,
            "watched_handles": clean_handles,
            "keywords": clean_keywords,
            "rss_feed_urls": clean_rss,
            "include_public_fallback": (
                cfg.include_public_fallback
                if patch.include_public_fallback is None
                else patch.include_public_fallback
            ),
            "updated_at": now_iso,
        }
    )
    return save_x_radar_config(updated)


def _signal_id(prefix: str, key: str) -> str:
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
    return f"{prefix}-{digest}"


def _strip_html(text: str) -> str:
    no_tags = _HTML_TAG_RE.sub(" ", text or "")
    return " ".join(html.unescape(no_tags).split())


def _extract_handle_from_url(url: str | None) -> str | None:
    if not url:
        return None
    m = re.search(r"https?://(?:www\.)?(?:x\.com|twitter\.com)/([A-Za-z0-9_]+)/status/\d+", url)
    return m.group(1) if m else None


async def resolve_x_post_input(
    client: httpx.AsyncClient,
    *,
    post_url: str | None = None,
    post_text: str | None = None,
    author_handle: str | None = None,
    model_hint: str | None = None,
) -> RawXSignal:
    """Resolve a user-supplied X.com URL (via official public oEmbed) and/or post text."""
    clean_url = (post_url or "").strip() or "https://x.com"
    resolved_handle = (author_handle or "").lstrip("@").strip() or _extract_handle_from_url(clean_url) or "x_user"
    resolved_text = (post_text or "").strip()
    source_label = "Manual X.com Post Audit"

    if clean_url.startswith(("https://x.com/", "https://twitter.com/", "http://x.com/", "http://twitter.com/")) and not resolved_text:
        try:
            resp = await client.get(
                X_OEMBED_URL,
                params={"url": clean_url, "omit_script": "true"},
                timeout=8.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                author_url = str(data.get("author_url") or "")
                if author_url:
                    resolved_handle = author_url.rstrip("/").rsplit("/", 1)[-1]
                oembed_text = _strip_html(str(data.get("html") or ""))
                if oembed_text:
                    resolved_text = oembed_text
                    source_label = "X.com Public oEmbed"
        except Exception:
            pass

    if not resolved_text:
        if model_hint:
            resolved_text = f"Claimed model release: {model_hint} ({clean_url})"
        else:
            raise ValueError(
                "Could not retrieve post text via public X oEmbed (post may be unavailable or gated). "
                "Please paste the post text or model name alongside the X.com URL."
            )

    return RawXSignal(
        signal_id=_signal_id("xmanual", f"{clean_url}|{resolved_text}"),
        channel="x_oembed_manual",
        author_handle=resolved_handle,
        source_label=source_label,
        post_url=clean_url,
        posted_at=datetime.now(timezone.utc).isoformat(),
        post_text=resolved_text,
        model_hint=model_hint.strip() if model_hint else None,
    )


async def _fetch_x_api_v2(
    client: httpx.AsyncClient,
    cfg: XRadarConfig,
    bearer_token: str,
) -> list[RawXSignal]:
    """Query official X API v2 recent search across watched handles and open-weight keywords."""
    handles = [f"from:{h}" for h in cfg.watched_handles[:12] if h]
    kw_terms = [f'"{k}"' if " " in k else k for k in cfg.keywords[:6] if k]
    if handles:
        query = f"({' OR '.join(handles)}) ({' OR '.join(kw_terms) if kw_terms else 'model OR release OR weights'}) -is:retweet"
    else:
        query = f"({' OR '.join(kw_terms or ['\"open weights\"'])}) -is:retweet"

    resp = await client.get(
        X_API_RECENT_SEARCH,
        headers={"Authorization": f"Bearer {bearer_token}"},
        params={
            "query": query[:512],
            "max_results": "20",
            "tweet.fields": "created_at,public_metrics,entities,author_id",
            "expansions": "author_id",
            "user.fields": "username,name,verified",
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    payload = resp.json()
    users = {
        str(u.get("id")): u
        for u in (payload.get("includes", {}).get("users") or [])
        if isinstance(u, dict)
    }

    signals: list[RawXSignal] = []
    for tw in payload.get("data", []) or []:
        tid = str(tw.get("id") or "")
        uid = str(tw.get("author_id") or "")
        user = users.get(uid, {})
        handle = str(user.get("username") or "x_account")
        text = str(tw.get("text") or "").strip()
        urls = [
            str(u.get("expanded_url") or u.get("url") or "")
            for u in ((tw.get("entities") or {}).get("urls") or [])
        ]
        full_text = f"{text} {' '.join(urls)}".strip() if urls else text
        metrics = tw.get("public_metrics") or {}
        signals.append(
            RawXSignal(
                signal_id=_signal_id("xapi", tid or full_text),
                channel="x_api_v2",
                author_handle=handle,
                source_label=f"X.com (@{handle})",
                post_url=f"https://x.com/{handle}/status/{tid}" if tid else f"https://x.com/{handle}",
                posted_at=tw.get("created_at"),
                post_text=full_text,
                engagement={
                    "likes": int(metrics.get("like_count") or 0),
                    "reposts": int(metrics.get("retweet_count") or 0),
                    "replies": int(metrics.get("reply_count") or 0),
                },
            )
        )
    return signals


def _parse_rss_xml(xml_text: str, feed_url: str, channel: SignalChannel, limit: int = 12) -> list[RawXSignal]:
    root = ET.fromstring(xml_text)
    signals: list[RawXSignal] = []
    # Support RSS 2.0 <item> and Atom <entry>
    items = root.findall(".//item")
    if items:
        for it in items[:limit]:
            title = _strip_html(it.findtext("title") or "")
            desc = _strip_html(it.findtext("description") or "")
            link = (it.findtext("link") or feed_url).strip()
            pub = (it.findtext("pubDate") or "").strip() or None
            src = (it.findtext("source") or "").strip() or (it.findtext("author") or "").strip() or "RSS Feed"
            body = title if not desc or desc in title else f"{title} — {desc[:240]}"
            handle = _extract_handle_from_url(link) or src
            signals.append(
                RawXSignal(
                    signal_id=_signal_id("rss", link + title),
                    channel=channel,
                    author_handle=handle,
                    source_label=src,
                    post_url=link,
                    posted_at=pub,
                    post_text=body,
                )
            )
        return signals

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall(".//atom:entry", ns)[:limit]:
        title = _strip_html(entry.findtext("atom:title", "", ns))
        summary = _strip_html(entry.findtext("atom:summary", "", ns) or entry.findtext("atom:content", "", ns))
        link_el = entry.find("atom:link", ns)
        link = link_el.attrib.get("href", feed_url) if link_el is not None else feed_url
        pub = (entry.findtext("atom:updated", "", ns) or entry.findtext("atom:published", "", ns)).strip() or None
        author = entry.findtext("atom:author/atom:name", "", ns).strip() or "Atom Feed"
        body = title if not summary else f"{title} — {summary[:240]}"
        signals.append(
            RawXSignal(
                signal_id=_signal_id("atom", link + title),
                channel=channel,
                author_handle=_extract_handle_from_url(link) or author,
                source_label=author,
                post_url=link,
                posted_at=pub,
                post_text=body,
            )
        )
    return signals


async def _fetch_public_social_radar(
    client: httpx.AsyncClient,
    hf_models: list[HuggingFaceModelRaw] | None = None,
) -> list[RawXSignal]:
    """Zero-key public launch radar combining open-weight tech news RSS & viral Hugging Face drops."""
    signals: list[RawXSignal] = []
    query = '("open weights" OR "open-weight") (DeepSeek OR Qwen OR Nemotron OR Mistral OR Llama OR GLM OR Kimi OR Amazon OR AI model) when:14d'
    rss_url = f"{GOOGLE_NEWS_RSS_URL}?q={urllib.parse.quote(query)}&hl=en-US&gl=US&ceid=US:en"

    try:
        resp = await client.get(rss_url, timeout=12.0)
        resp.raise_for_status()
        parsed_news = _parse_rss_xml(
            resp.text, rss_url, channel="public_social_radar", limit=18
        )
        # Deduplicate overlapping syndication headlines by significant model/org entity
        seen_topics: set[str] = set()
        for item in parsed_news:
            low_txt = item.post_text.lower()
            known_hit = re.search(
                r"\b(ergo|deepseek|qwen|nemotron|llama|mistral|gemma|glm|kimi|mimo|inkling|nanbeige)\b",
                low_txt,
            )
            if known_hit:
                topic_key = known_hit.group(1)
            else:
                words = [
                    w.lower()
                    for w in re.findall(r"[A-Za-z0-9.-]{4,}", item.post_text)
                    if w.lower() not in {"open", "weights", "weight", "model", "models", "releases", "announces", "with", "says"}
                ]
                topic_key = " ".join(words[:2])
            if topic_key and topic_key in seen_topics:
                continue
            seen_topics.add(topic_key)
            signals.append(item)
            if len(signals) >= 6:
                break
    except Exception:
        pass

    # Add top viral Hugging Face releases & viral abliterated/repackaged builds so the subagent
    # actively audits both genuine launches and viral hype/repackaged models.
    if hf_models:
        trending_native = sorted(
            (m for m in hf_models if "trending" in m.stream_sources or "bot_runtime_nemotron" in m.stream_sources),
            key=lambda m: (m.trending_score or 0.0, m.downloads),
            reverse=True,
        )[:4]
        viral_modified = sorted(
            (m for m in hf_models if any(s in m.stream_sources for s in ("abliterated_downloads", "heretic_downloads", "derivative_mergekit"))),
            key=lambda m: m.downloads,
            reverse=True,
        )[:3]

        for m in [*trending_native, *viral_modified]:
            hf_url = f"https://huggingface.co/{m.model_id}"
            short = m.model_id.split("/", 1)[-1]
            signals.append(
                RawXSignal(
                    signal_id=_signal_id("hfradar", m.model_id),
                    channel="public_social_radar",
                    author_handle=m.author,
                    source_label=f"HF Viral Radar ({m.author})",
                    post_url=hf_url,
                    posted_at=m.last_modified or m.created_at,
                    post_text=(
                        f"Viral open-weight drop {m.model_id} ({m.downloads:,} downloads, {m.likes:,} likes) "
                        f"tags: {', '.join(m.tags[:6])} {hf_url}"
                    ),
                    engagement={"likes": m.likes, "downloads": m.downloads},
                    hf_id_hint=m.model_id,
                    model_hint=short,
                )
            )
    return signals


async def collect_x_signals(
    client: httpx.AsyncClient,
    config: XRadarConfig | None = None,
    hf_models: list[HuggingFaceModelRaw] | None = None,
) -> XRadarCollectorResult:
    """Collect social/X.com launch signals using sanctioned X API v2, RSS feeds, or zero-key public radar."""
    cfg = config or load_x_radar_config()
    now_iso = datetime.now(timezone.utc).isoformat()
    bearer = (os.getenv("X_BEARER_TOKEN") or "").strip()

    if not cfg.enabled:
        return XRadarCollectorResult(
            source_info=BenchmarkSourceInfo(
                id="x_social_radar",
                name="X.com & Social Signal Radar",
                organization="X.com / Social Feed",
                category="social_radar",
                methodology="Opt-in monitoring of AI lab X accounts, RSS bridges, and public launch feeds paired with the Hype vs. Market-Moving Subagent.",
                independence_note="Disabled by user configuration; enable in X.com Radar tab or X_RADAR_ENABLED=true.",
                url="https://developer.x.com/en/docs/x-api",
                api_endpoint=X_API_RECENT_SEARCH,
                status="cached",
                records_ingested=0,
                last_updated=now_iso,
                refresh_tier="On-Demand / Tier 1 Radar",
            ),
            config=cfg,
            raw_signals=[],
        )

    collected: list[RawXSignal] = []
    errors: list[str] = []

    if bearer:
        try:
            collected.extend(await _fetch_x_api_v2(client, cfg, bearer))
        except Exception as exc:
            errors.append(f"X API v2: {exc}")

    for feed_url in cfg.rss_feed_urls[:5]:
        try:
            resp = await client.get(feed_url, timeout=10.0)
            resp.raise_for_status()
            collected.extend(_parse_rss_xml(resp.text, feed_url, channel="x_rss_feed", limit=8))
        except Exception as exc:
            errors.append(f"RSS {feed_url}: {exc}")

    if not collected and cfg.include_public_fallback:
        collected.extend(await _fetch_public_social_radar(client, hf_models=hf_models))

    # Deduplicate by signal_id
    deduped: list[RawXSignal] = []
    seen: set[str] = set()
    for s in collected:
        if s.signal_id not in seen:
            seen.add(s.signal_id)
            deduped.append(s)

    mode_desc = (
        "X API v2 live stream"
        if bearer
        else ("Custom X RSS bridges" if cfg.rss_feed_urls else "Public zero-key social launch radar + X.com oEmbed manual audit")
    )
    return XRadarCollectorResult(
        source_info=BenchmarkSourceInfo(
            id="x_social_radar",
            name="X.com & Social Signal Radar",
            organization="X.com / Public Launch Feeds",
            category="social_radar",
            methodology=(
                f"Active mode: {mode_desc}. Every discovered post is audited by the Hype vs. Market-Moving "
                "Verification Subagent against Hugging Face weights and 3rd-party benchmarks."
            ),
            independence_note=(
                "Sanctioned API/RSS/oEmbed ingestion only (no anti-bot scraping). Set X_BEARER_TOKEN for direct X API v2 search."
            ),
            url="https://developer.x.com/en/docs/x-api",
            api_endpoint=X_API_RECENT_SEARCH if bearer else GOOGLE_NEWS_RSS_URL,
            status="error" if (errors and not deduped) else "live",
            records_ingested=len(deduped),
            last_updated=now_iso,
            refresh_tier="Tier 1 (Daily) + On-Demand",
            error_message="; ".join(errors) if errors else None,
        ),
        config=cfg,
        raw_signals=deduped[:12],
    )
