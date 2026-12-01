#!/usr/bin/env python3
"""Fetch real numbers from source systems into an append-only evidence log.

Python 3.8+, standard library only. Each collector reads its credentials from
environment variables, makes read-only requests, and appends one JSON record
per number to the log (default .aplus/evidence/metrics.jsonl). Each record keeps
the source, the request, the fetch time, the measured window, a SHA-256 of the
raw response, and an id that hashes the record itself. Paste the printed
``auto:`` token into a tracker evidence cell; ``battery.py --evidence-log`` then
checks that the value matches the log and is fresh, and ``--require-fetched``
flags rows whose evidence was typed by hand.

Collectors: stripe, clarity, appstore, imap, posthog (HogQL query, one record
per named column), github-downloads (release asset downloads; no key needed for
a public repository), json (any JSON API), relay (a number an agent copied from
a tool with no API; labeled as relayed, never as fetched). Nothing is sent anywhere except the read requests to the source.
"""

import argparse
import csv
from datetime import datetime, timedelta, timezone
from email.utils import getaddresses, parsedate_to_datetime
import gzip
import hashlib
import imaplib
import io
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import base64
import urllib.error
import urllib.parse
import urllib.request


COLLECTOR_VERSION = "1"
DEFAULT_LOG = Path(".aplus/evidence/metrics.jsonl")
METRIC = re.compile(r"^[A-Za-z0-9_.\-]+$")
ZERO_DECIMAL = {"bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf",
                "ugx", "vnd", "vuv", "xaf", "xof", "xpf"}
# Apple product type identifiers for first-time app downloads (free or paid),
# not updates (7, 7F, 7T, F7), re-downloads (3, 3F), or in-app purchases.
APP_DOWNLOAD_TYPES = {"1", "1F", "1T", "F1", "1E", "1EP", "1EU", "1-B", "F1-B"}


class CollectError(Exception):
    pass


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical(record):
    body = {key: value for key, value in record.items() if key != "id"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def record_id(record):
    return hashlib.sha256(canonical(record).encode("utf-8")).hexdigest()


def format_value(value):
    """One spelling per value, shared by the token and the checker."""
    if isinstance(value, bool):
        raise CollectError("metric values must be numbers")
    if isinstance(value, int):
        return str(value)
    return "{:.2f}".format(value)


def make_record(metric, value, unit, source, window, request, response_sha256, kind="api",
                details=None, fetched_at=None):
    if not METRIC.match(metric):
        raise CollectError("metric names use letters, digits, '.', '_' and '-': {!r}".format(metric))
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise CollectError("metric {} has a non-numeric value".format(metric))
    record = {"metric": metric, "value": value, "unit": unit, "source": source, "kind": kind,
              "fetched_at": iso(fetched_at or utc_now()),
              "window": {"start": iso(window[0]), "end": iso(window[1])},
              "request": request, "response_sha256": response_sha256,
              "collector_version": COLLECTOR_VERSION, "details": details or {}}
    record["id"] = record_id(record)
    return record


def token(record):
    return "auto:{}={}@{}".format(record["metric"], format_value(record["value"]), record["id"][:12])


def append_records(log, records):
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def require_env(*names):
    values = []
    for name in names:
        value = os.environ.get(name, "").strip()
        if not value:
            raise CollectError("set the {} environment variable (never commit it)".format(name))
        values.append(value)
    return values


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects: urllib would resend the Authorization header to the new
    location, including another host or plain HTTP."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CollectError("{} redirected (HTTP {}) to {}; redirects are not followed so credentials are never "
                           "sent elsewhere. Use the final URL.".format(req.full_url.split("?")[0], code,
                                                                       newurl.split("?")[0]))


OPENER = urllib.request.build_opener(NoRedirect)


def http_get(url, headers, timeout=30):
    request = urllib.request.Request(url, headers=dict(headers, **{"User-Agent": "aplus-loop-collect"}))
    try:
        with OPENER.open(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        detail = error.read()[:300].decode("utf-8", errors="replace")
        raise HttpStatus(error.code, "{} returned HTTP {}: {}".format(url.split("?")[0], error.code, detail))
    except urllib.error.URLError as error:
        raise CollectError("{} could not be reached: {}".format(url.split("?")[0], error.reason))


class HttpStatus(CollectError):
    def __init__(self, code, message):
        CollectError.__init__(self, message)
        self.code = code


def parse_json(raw, where):
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise CollectError("{} did not return JSON".format(where))


def day_window(days, end=None):
    end = end or utc_now()
    return end - timedelta(days=days), end


# --- Stripe: net revenue from succeeded charges -----------------------------------------------

def collect_stripe(days, currency="usd", end=None):
    (key,) = require_env("STRIPE_API_KEY")
    base = os.environ.get("APLUS_STRIPE_API_BASE", "https://api.stripe.com").rstrip("/")
    start, end = day_window(days, end)
    digest = hashlib.sha256()
    totals, counts, after, pages = {currency.lower(): 0}, {currency.lower(): 0}, None, 0
    while True:
        params = [("created[gte]", str(int(start.timestamp()))), ("created[lt]", str(int(end.timestamp()))),
                  ("limit", "100")]
        if after:
            params.append(("starting_after", after))
        raw = http_get(base + "/v1/charges?" + urllib.parse.urlencode(params), {"Authorization": "Bearer " + key})
        digest.update(raw)
        pages += 1
        body = parse_json(raw, "Stripe")
        charges = body.get("data", [])
        for charge in charges:
            # paid is also true for an authorization awaiting capture; count only captured money.
            if charge.get("status") != "succeeded" or not charge.get("paid") or charge.get("captured") is False:
                continue
            code = str(charge.get("currency", "")).lower()
            captured = charge.get("amount_captured", charge.get("amount", 0))
            totals[code] = totals.get(code, 0) + int(captured) - int(charge.get("amount_refunded", 0))
            counts[code] = counts.get(code, 0) + 1
        if not body.get("has_more") or not charges:
            break
        after = charges[-1]["id"]
    request = "GET /v1/charges created in window, succeeded and captured, net of refunds ({} page(s))".format(pages)
    records = []
    for code in sorted(totals):
        amount = totals[code] if code in ZERO_DECIMAL else round(totals[code] / 100.0, 2)
        records.append(make_record("stripe.net_revenue_" + code, amount, code.upper(), "stripe",
                                   (start, end), request, digest.hexdigest(), details={"charges": counts[code]}))
    records.append(make_record("stripe.paid_charges", sum(counts.values()), "charges", "stripe",
                               (start, end), request, digest.hexdigest()))
    records.extend(stripe_checkout_funnel(base, key, start, end))
    return records


def stripe_checkout_funnel(base, key, start, end):
    """Checkout Sessions in the window: started, buyer entered an email, paid.

    A gap between "started" and "with email" is where buyers leave before paying.
    A restricted key without Checkout Sessions read access gets no funnel records
    rather than a failed run; the revenue records above still stand."""
    digest = hashlib.sha256()
    started = with_email = paid = 0
    after, pages = None, 0
    while True:
        params = [("created[gte]", str(int(start.timestamp()))), ("created[lt]", str(int(end.timestamp()))),
                  ("limit", "100")]
        if after:
            params.append(("starting_after", after))
        try:
            raw = http_get(base + "/v1/checkout/sessions?" + urllib.parse.urlencode(params),
                           {"Authorization": "Bearer " + key})
        except HttpStatus as error:
            if error.code in (401, 403) and pages == 0:
                return []
            raise
        digest.update(raw)
        pages += 1
        sessions = parse_json(raw, "Stripe").get("data", [])
        for session in sessions:
            started += 1
            if (session.get("customer_details") or {}).get("email"):
                with_email += 1
            if session.get("payment_status") == "paid":
                paid += 1
        if not parse_json(raw, "Stripe").get("has_more") or not sessions:
            break
        after = sessions[-1]["id"]
    request = "GET /v1/checkout/sessions created in window ({} page(s))".format(pages)
    return [make_record(metric, value, "sessions", "stripe", (start, end), request, digest.hexdigest())
            for metric, value in (("stripe.checkout_sessions", started),
                                  ("stripe.checkout_sessions_with_email", with_email),
                                  ("stripe.checkout_sessions_paid", paid))]


# --- Microsoft Clarity: site traffic (Data Export API, last 1-3 days, 10 calls/day) -------------

def _count(value):
    try:
        return int(float(str(value)))
    except ValueError:
        return 0


def collect_clarity(days, end=None):
    if days not in (1, 2, 3):
        raise CollectError("Clarity's export API covers only the last 1, 2, or 3 days")
    (api_token,) = require_env("CLARITY_API_TOKEN")
    base = os.environ.get("APLUS_CLARITY_API_BASE", "https://www.clarity.ms").rstrip("/")
    raw = http_get(base + "/export-data/api/v1/project-live-insights?numOfDays={}".format(days),
                   {"Authorization": "Bearer " + api_token, "Content-Type": "application/json"})
    body = parse_json(raw, "Clarity")
    traffic = [item for item in body if isinstance(item, dict) and item.get("metricName") == "Traffic"]
    if not traffic:
        raise CollectError("Clarity response has no Traffic metric")
    sessions = bots = users = 0
    for entry in traffic[0].get("information", []):
        sessions += _count(entry.get("totalSessionCount", 0))
        bots += _count(entry.get("totalBotSessionCount", 0))
        # The API spells it distantUserCount; accept the corrected spelling too.
        users += _count(entry.get("distantUserCount", entry.get("distinctUserCount", 0)))
    window = day_window(days, end)
    request = "GET /export-data/api/v1/project-live-insights?numOfDays={}".format(days)
    sha = hashlib.sha256(raw).hexdigest()
    return [make_record("clarity.sessions", sessions, "sessions", "clarity", window, request, sha,
                        details={"bot_sessions": bots}),
            make_record("clarity.human_sessions", max(sessions - bots, 0), "sessions", "clarity", window, request, sha),
            make_record("clarity.users", users, "users", "clarity", window, request, sha)]


# --- App Store Connect: first-time downloads and proceeds from daily sales reports --------------

def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def der_to_raw(der, size=32):
    """Convert an ECDSA DER signature (SEQUENCE of two INTEGERs) into JOSE r||s."""
    def read_length(data, index):
        length = data[index]
        index += 1
        if length & 0x80:
            count = length & 0x7F
            length = int.from_bytes(data[index:index + count], "big")
            index += count
        return length, index

    if not der or der[0] != 0x30:
        raise CollectError("unexpected signature format from openssl")
    _, index = read_length(der, 1)
    parts = []
    for _ in range(2):
        if der[index] != 0x02:
            raise CollectError("unexpected signature format from openssl")
        length, index = read_length(der, index + 1)
        value = der[index:index + length].lstrip(b"\x00")
        index += length
        if len(value) > size:
            raise CollectError("unexpected signature size from openssl")
        parts.append(value.rjust(size, b"\x00"))
    return parts[0] + parts[1]


def appstore_jwt(key_id, issuer, key_path, issued=None):
    if not shutil.which("openssl"):
        raise CollectError("App Store Connect needs the openssl command to sign its token")
    issued = int((issued or utc_now()).timestamp())
    header = b64url(json.dumps({"alg": "ES256", "kid": key_id, "typ": "JWT"}, separators=(",", ":")).encode())
    payload = b64url(json.dumps({"iss": issuer, "iat": issued, "exp": issued + 1200, "aud": "appstoreconnect-v1"},
                                separators=(",", ":")).encode())
    signing_input = "{}.{}".format(header, payload).encode("ascii")
    result = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(key_path)], input=signing_input,
                            capture_output=True, check=False)
    if result.returncode != 0:
        raise CollectError("openssl could not sign with the App Store Connect key: "
                           + result.stderr.decode("utf-8", errors="replace").strip()[:200])
    return "{}.{}".format(signing_input.decode("ascii"), b64url(der_to_raw(result.stdout)))


def sales_rows(text):
    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    return [{str(key).strip(): (value or "").strip() for key, value in row.items() if key is not None}
            for row in reader]


def app_skus(texts, apple_ids):
    """SKUs of the selected apps; in-app purchase rows name their app by SKU in Parent Identifier."""
    return {row.get("SKU") for text in texts for row in sales_rows(text)
            if row.get("Apple Identifier") in apple_ids and not row.get("Parent Identifier") and row.get("SKU")}


def parse_sales_report(text, apple_ids=None, skus=None):
    """Count first-time downloads and proceeds. With apple_ids or skus, keep only those apps
    and the in-app purchases whose Parent Identifier is one of their SKUs."""
    downloads, proceeds = 0, {}
    selected = bool(apple_ids or skus)
    apple_ids, skus = set(apple_ids or ()), set(skus or ())
    for row in sales_rows(text):
        if selected and not (row.get("Apple Identifier") in apple_ids or row.get("SKU") in skus
                             or row.get("Parent Identifier") in skus):
            continue
        units = _count(row.get("Units", "0"))
        if row.get("Product Type Identifier") in APP_DOWNLOAD_TYPES:
            downloads += units
        per_unit = next((value for key, value in row.items() if key.startswith("Developer Proceeds")), "0")
        currency = row.get("Currency of Proceeds", "").lower() or "unknown"
        try:
            proceeds[currency] = proceeds.get(currency, 0.0) + units * float(per_unit or 0)
        except ValueError:
            raise CollectError("sales report has a non-numeric proceeds value: {!r}".format(per_unit))
    return downloads, proceeds


def collect_appstore(days, apple_ids=None, end_date=None, skus=None):
    key_id, issuer, key_path, vendor = require_env("ASC_KEY_ID", "ASC_ISSUER_ID", "ASC_PRIVATE_KEY_PATH",
                                                   "ASC_VENDOR_NUMBER")
    base = os.environ.get("APLUS_ASC_API_BASE", "https://api.appstoreconnect.apple.com").rstrip("/")
    jwt = appstore_jwt(key_id, issuer, Path(key_path).expanduser())
    # Daily reports appear about a day late; default to the last full day.
    last = end_date or (utc_now().date() - timedelta(days=1))
    digest = hashlib.sha256()
    downloads, proceeds, empty_days, texts = 0, {}, [], []
    for offset in range(days):
        day = last - timedelta(days=offset)
        params = urllib.parse.urlencode([("filter[frequency]", "DAILY"), ("filter[reportType]", "SALES"),
                                         ("filter[reportSubType]", "SUMMARY"), ("filter[vendorNumber]", vendor),
                                         ("filter[reportDate]", day.isoformat())])
        try:
            raw = http_get(base + "/v1/salesReports?" + params,
                           {"Authorization": "Bearer " + jwt, "Accept": "application/a-gzip"})
        except HttpStatus as error:
            if error.code == 404:  # Apple answers 404 for a day with no sales activity.
                empty_days.append(day.isoformat())
                digest.update(b"404:" + day.isoformat().encode())
                continue
            raise
        digest.update(raw)
        texts.append(gzip.decompress(raw).decode("utf-8") if raw[:2] == b"\x1f\x8b" else raw.decode("utf-8"))
    skus = set(skus or ()) | (app_skus(texts, apple_ids) if apple_ids else set())
    for text in texts:
        day_downloads, day_proceeds = parse_sales_report(text, apple_ids, skus)
        downloads += day_downloads
        for currency, amount in day_proceeds.items():
            proceeds[currency] = proceeds.get(currency, 0.0) + amount
    start = datetime.combine(last - timedelta(days=days - 1), datetime.min.time(), timezone.utc)
    window = (start, datetime.combine(last + timedelta(days=1), datetime.min.time(), timezone.utc))
    request = "GET /v1/salesReports DAILY SALES SUMMARY x{} day(s)".format(days)
    details = {"days_without_activity": empty_days}
    if apple_ids:
        details["apple_ids"] = sorted(apple_ids)
    if skus:
        details["skus"] = sorted(skus)
    records = [make_record("appstore.downloads", downloads, "first-time downloads", "app-store-connect",
                           window, request, digest.hexdigest(), details=details)]
    for currency in sorted(proceeds):
        records.append(make_record("appstore.proceeds_" + currency, round(proceeds[currency], 2), currency.upper(),
                                   "app-store-connect", window, request, digest.hexdigest()))
    return records


# --- Inbox reply speed over IMAP (iCloud, Gmail, Fastmail with an app password) ----------------

def _message_ids(value):
    return set(re.findall(r"<[^<>\s]+>", value or ""))


def reply_stats(inbound, sent, own_addresses, now=None, ignore=None):
    """inbound/sent: dicts with message_id, from, date, in_reply_to, references."""
    now = now or utc_now()
    own = {address.lower() for address in own_addresses}
    replies = {}
    for message in sent:
        for parent in _message_ids(message.get("in_reply_to")) | _message_ids(message.get("references")):
            if message["date"] and (parent not in replies or message["date"] < replies[parent]):
                replies[parent] = message["date"]
    hours, unanswered, oldest_waiting = [], 0, 0.0
    counted = 0
    for message in inbound:
        senders = [address.lower() for _, address in getaddresses([message.get("from") or ""])]
        if not senders or senders[0] in own or (ignore and ignore.search(senders[0])) or not message["date"]:
            continue
        counted += 1
        reply = replies.get(message.get("message_id"))
        if reply and reply >= message["date"]:
            hours.append((reply - message["date"]).total_seconds() / 3600.0)
        else:
            unanswered += 1
            oldest_waiting = max(oldest_waiting, (now - message["date"]).total_seconds() / 3600.0)
    return {"inbound": counted, "replied": len(hours), "unanswered": unanswered,
            "median_reply_hours": round(statistics.median(hours), 2) if hours else None,
            "oldest_unanswered_hours": round(oldest_waiting, 2)}


def _parse_headers(raw):
    from email.parser import BytesHeaderParser
    headers = BytesHeaderParser().parsebytes(raw)
    try:
        moment = parsedate_to_datetime(headers.get("Date", ""))
        moment = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError, IndexError):
        moment = None
    return {"message_id": (headers.get("Message-ID") or "").strip(), "from": headers.get("From", ""),
            "date": moment, "in_reply_to": headers.get("In-Reply-To", ""), "references": headers.get("References", "")}


def fetch_folder(connection, folder, since, digest):
    status, _ = connection.select('"{}"'.format(folder), readonly=True)
    if status != "OK":
        raise CollectError("IMAP folder not found: {}".format(folder))
    status, data = connection.search(None, "SINCE", since.strftime("%d-%b-%Y"))
    if status != "OK":
        raise CollectError("IMAP search failed in {}".format(folder))
    messages = []
    numbers = data[0].split() if data and data[0] else []
    for start in range(0, len(numbers), 200):
        chunk = b",".join(numbers[start:start + 200]).decode()
        status, parts = connection.fetch(
            chunk, "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID FROM DATE IN-REPLY-TO REFERENCES)])")
        if status != "OK":
            raise CollectError("IMAP fetch failed in {}".format(folder))
        for part in parts:
            if isinstance(part, tuple):
                digest.update(part[1])
                messages.append(_parse_headers(part[1]))
    return messages


def collect_imap(days, inbox="INBOX", sent_folder="Sent Messages", ignore=None, end=None):
    host, user, password = require_env("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD")
    start, end = day_window(days, end)
    digest = hashlib.sha256()
    try:
        connection = imaplib.IMAP4_SSL(host, int(os.environ.get("IMAP_PORT", "993")))
    except OSError as error:
        raise CollectError("could not connect to {}: {}".format(host, error))
    try:
        connection.login(user, password)
        inbound = [m for m in fetch_folder(connection, inbox, start, digest) if m["date"] and m["date"] >= start]
        sent = fetch_folder(connection, sent_folder, start, digest)
    except imaplib.IMAP4.error as error:
        raise CollectError("IMAP error: {}".format(error))
    finally:
        try:
            connection.logout()
        except (OSError, imaplib.IMAP4.error):
            pass
    stats = reply_stats(inbound, sent, [user] + os.environ.get("IMAP_ALIASES", "").split(","),
                        now=end, ignore=re.compile(ignore, re.I) if ignore else None)
    request = "IMAP {} + {} headers since {}".format(inbox, sent_folder, start.date().isoformat())
    sha, window = digest.hexdigest(), (start, end)
    records = [make_record("inbox.inbound", stats["inbound"], "messages", "imap", window, request, sha),
               make_record("inbox.unanswered", stats["unanswered"], "messages", "imap", window, request, sha,
                           details={"oldest_unanswered_hours": stats["oldest_unanswered_hours"]})]
    if stats["median_reply_hours"] is not None:
        records.append(make_record("inbox.median_reply_hours", float(stats["median_reply_hours"]), "hours", "imap",
                                   window, request, sha, details={"replied": stats["replied"]}))
    return records


# --- Any JSON API (Orion, PostHog, Plausible, a status page...) ---------------------------------

def json_pointer(document, pointer):
    if pointer in ("", "/"):
        return document
    current = document
    for part in pointer.lstrip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            if not part.isdigit() or int(part) >= len(current):
                raise CollectError("JSON pointer {} does not match the response".format(pointer))
            current = current[int(part)]
        elif isinstance(current, dict) and part in current:
            current = current[part]
        else:
            raise CollectError("JSON pointer {} does not match the response".format(pointer))
    return current


def collect_json(url, pointer, metric, unit, source, token_env=None, header_envs=(), days=1, mapping=()):
    """One number (--pointer/--metric), or several from the same response (--map METRIC=POINTER).

    With --map, a pointer that is null or absent is reported and skipped (the source said it
    does not know), so one missing number never loses the others; at least one must be a number."""
    headers = {"Accept": "application/json"}
    if token_env:
        headers["Authorization"] = "Bearer " + require_env(token_env)[0]
    for item in header_envs:
        name, _, env = item.partition("=")
        if not name or not env:
            raise CollectError("--header-env takes NAME=ENV_VAR, for example X-Api-Key=PLAUSIBLE_KEY")
        headers[name] = require_env(env)[0]
    pairs = []
    for item in mapping:
        name, _, where = item.partition("=")
        if not name or not where.startswith("/"):
            raise CollectError("--map takes METRIC=/json/pointer, got {!r}".format(item))
        pairs.append((name, where))
    if not pairs:
        if not pointer or not metric:
            raise CollectError("give --pointer and --metric, or one or more --map METRIC=POINTER")
        pairs = [(metric, pointer)]
    raw = http_get(url, headers)
    document = parse_json(raw, url.split("?")[0])
    window, sha = day_window(days), hashlib.sha256(raw).hexdigest()
    records, skipped = [], []
    for name, where in pairs:
        try:
            value = json_pointer(document, where)
        except CollectError:
            if len(pairs) == 1:
                raise
            value = None
        if value is None and len(pairs) > 1:
            skipped.append(name)
            print("skipped {}: the source has no number at {}".format(name, where), file=sys.stderr)
            continue
        if isinstance(value, str):
            try:
                value = float(value) if "." in value else int(value)
            except ValueError:
                raise CollectError("value at {} is not a number: {!r}".format(where, value))
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise CollectError("value at {} is not a number".format(where))
        request = "GET {} pointer {}".format(url.split("?")[0], where)
        records.append(make_record(name, value, unit, source, window, request, sha))
    if not records:
        raise CollectError("every mapped value was null: {}".format(", ".join(skipped)))
    return records


def collect_relay(metric, value, unit, source, raw_file, days):
    """For a source with no API the collector can call (for example an MCP tool)."""
    raw = Path(raw_file).read_bytes()
    try:
        number = float(value) if "." in value else int(value)
    except ValueError:
        raise CollectError("--value must be a number")
    return [make_record(metric, number, unit, source, day_window(days), "relayed from {}".format(Path(raw_file).name),
                        hashlib.sha256(raw).hexdigest(), kind="relayed")]


# --- PostHog: one HogQL query, one record per named column -------------------------------------

def http_post_json(url, headers, payload, timeout=60):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST", headers=dict(
        headers, **{"User-Agent": "aplus-loop-collect", "Content-Type": "application/json"}))
    try:
        with OPENER.open(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        detail = error.read()[:300].decode("utf-8", errors="replace")
        raise HttpStatus(error.code, "{} returned HTTP {}: {}".format(url.split("?")[0], error.code, detail))
    except urllib.error.URLError as error:
        raise CollectError("{} could not be reached: {}".format(url.split("?")[0], error.reason))


def collect_posthog(query_file, days, unit="people"):
    """Run a read-only HogQL query. Every result column becomes metric posthog.<column>.

    Env: POSTHOG_PERSONAL_API_KEY (query:read), POSTHOG_PROJECT_ID, optional POSTHOG_HOST
    (default https://us.posthog.com). The query should return exactly one row of numbers
    and cover the same --days window it is labeled with."""
    key, project = require_env("POSTHOG_PERSONAL_API_KEY", "POSTHOG_PROJECT_ID")
    if not re.match(r"^\d{1,12}$", project):
        raise CollectError("POSTHOG_PROJECT_ID must be the numeric project id")
    host = os.environ.get("POSTHOG_HOST", "https://us.posthog.com").rstrip("/")
    query = Path(query_file).read_text(encoding="utf-8").strip()
    if not query:
        raise CollectError("{} is empty".format(query_file))
    raw = http_post_json("{}/api/projects/{}/query/".format(host, project), {"Authorization": "Bearer " + key},
                         {"query": {"kind": "HogQLQuery", "query": query}, "name": "aplus-loop collect"})
    body = parse_json(raw, "PostHog")
    columns, rows = body.get("columns") or [], body.get("results") or []
    if len(rows) != 1 or not columns or len(rows[0]) != len(columns):
        raise CollectError("PostHog query must return exactly one row with named columns (got {} rows)".format(len(rows)))
    window = day_window(days)
    request = "POST /api/projects/{}/query HogQL from {} (sha256 {})".format(
        project, Path(query_file).name, hashlib.sha256(query.encode("utf-8")).hexdigest()[:12])
    sha = hashlib.sha256(raw).hexdigest()
    records = []
    for name, value in zip(columns, rows[0]):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise CollectError("PostHog column {} is not a number: {!r}".format(name, value))
        records.append(make_record("posthog." + str(name), value, unit, "posthog", window, request, sha))
    return records


# --- GitHub release downloads (public repositories need no token) ------------------------------

def collect_github_downloads(repo, asset_pattern=r"\.dmg$", days=1):
    """Total download_count of release assets matching a pattern, across all releases.

    The count is cumulative (all time); the window records when it was read. Compare two
    readings to get downloads in between. GITHUB_TOKEN is optional (rate limit only)."""
    if not re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", repo):
        raise CollectError("--repo takes OWNER/NAME")
    try:
        pattern = re.compile(asset_pattern)
    except re.error as error:
        raise CollectError("--asset-pattern is not a valid regex: {}".format(error))
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN", "").strip():
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"].strip()
    digest, total, assets, releases, page = hashlib.sha256(), 0, 0, 0, 1
    while True:
        if page > 1000:
            raise CollectError("more than 100,000 releases; refusing to save a partial total")
        base = os.environ.get("APLUS_GITHUB_API_BASE", "https://api.github.com").rstrip("/")
        raw = http_get("{}/repos/{}/releases?per_page=100&page={}".format(base, repo, page), headers)
        digest.update(raw)
        body = parse_json(raw, "GitHub")
        if not isinstance(body, list):
            raise CollectError("GitHub did not return a release list")
        for release in body:
            releases += 1
            for asset in release.get("assets", []):
                if pattern.search(str(asset.get("name", ""))):
                    assets += 1
                    total += int(asset.get("download_count", 0))
        if len(body) < 100:
            break
        page += 1
    request = "GET /repos/{}/releases (all pages), assets matching {}".format(repo, asset_pattern)
    return [make_record("github.release_downloads_total", total, "downloads", "github", day_window(days), request,
                        digest.hexdigest(), details={"repo": repo, "releases": releases, "assets": assets,
                                                     "cumulative": True})]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Exit codes: 0 collected, 1 collector error, 2 usage error.")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="append-only JSONL evidence log (default: %(default)s)")
    parser.add_argument("--prefix", default="", help="prefix metric names, for example dayglass")
    parser.add_argument("--dry-run", action="store_true", help="fetch and print, but do not append to the log")
    parser.add_argument("--json", action="store_true", help="print the records as JSON")
    sub = parser.add_subparsers(dest="collector", required=True)

    stripe = sub.add_parser("stripe", help="net revenue from succeeded charges (env STRIPE_API_KEY, a restricted read-only key)")
    stripe.add_argument("--days", type=int, default=7)
    stripe.add_argument("--currency", default="usd", help="always report this currency, even at zero")

    clarity = sub.add_parser("clarity", help="sessions and users (env CLARITY_API_TOKEN; 10 calls per project per day)")
    clarity.add_argument("--days", type=int, default=1, choices=(1, 2, 3))

    appstore = sub.add_parser("appstore", help="first-time downloads and proceeds (env ASC_KEY_ID, ASC_ISSUER_ID, ASC_PRIVATE_KEY_PATH, ASC_VENDOR_NUMBER)")
    appstore.add_argument("--days", type=int, default=7)
    appstore.add_argument("--apple-id", action="append", default=[], help="count only this app and its in-app purchases (repeatable)")
    appstore.add_argument("--sku", action="append", default=[], help="count only the app with this SKU and its in-app purchases (repeatable); "
                          "use it when the app had no sales rows in the window")

    imap = sub.add_parser("imap", help="reply speed (env IMAP_HOST, IMAP_USER, IMAP_PASSWORD app password; optional IMAP_ALIASES)")
    imap.add_argument("--days", type=int, default=7)
    imap.add_argument("--inbox", default="INBOX")
    imap.add_argument("--sent", default="Sent Messages", help="sent folder (iCloud: 'Sent Messages', Gmail: '[Gmail]/Sent Mail')")
    imap.add_argument("--ignore-from", default=r"no-?reply|notifications?@|mailer-daemon",
                      help="regex of senders that never need a reply")

    posthog = sub.add_parser("posthog", help="numbers from one HogQL query (env POSTHOG_PERSONAL_API_KEY, POSTHOG_PROJECT_ID)")
    posthog.add_argument("--query-file", required=True, help="file with a one-row HogQL query; each column becomes a metric")
    posthog.add_argument("--days", type=int, default=7, help="window the query covers")
    posthog.add_argument("--unit", default="people")

    ghd = sub.add_parser("github-downloads", help="cumulative release asset downloads (no key for public repos)")
    ghd.add_argument("--repo", required=True, help="OWNER/NAME")
    ghd.add_argument("--asset-pattern", default=r"\.dmg$", help="regex of asset names to count (default: %(default)s)")

    generic = sub.add_parser("json", help="one number from any JSON API")
    generic.add_argument("--url", required=True)
    generic.add_argument("--pointer", help="JSON pointer to the number, for example /data/0/visitors")
    generic.add_argument("--metric")
    generic.add_argument("--map", action="append", default=[], metavar="METRIC=POINTER",
                         help="several numbers from one response (repeatable); nulls are skipped and reported")
    generic.add_argument("--unit", default="")
    generic.add_argument("--source", required=True, help="short source name, for example orion")
    generic.add_argument("--token-env", help="env var holding a bearer token")
    generic.add_argument("--header-env", action="append", default=[], help="NAME=ENV_VAR header (repeatable)")
    generic.add_argument("--days", type=int, default=1, help="window the number covers")

    relay = sub.add_parser("relay", help="record a number copied from a tool without an API; marked relayed, not fetched")
    relay.add_argument("--metric", required=True)
    relay.add_argument("--value", required=True)
    relay.add_argument("--unit", default="")
    relay.add_argument("--source", required=True)
    relay.add_argument("--raw", required=True, help="file with the tool's raw output; its hash is recorded")
    relay.add_argument("--days", type=int, default=1)

    args = parser.parse_args(argv)
    if getattr(args, "days", 1) < 1:
        parser.error("--days must be at least 1")
    try:
        if args.collector == "stripe":
            records = collect_stripe(args.days, args.currency)
        elif args.collector == "clarity":
            records = collect_clarity(args.days)
        elif args.collector == "appstore":
            records = collect_appstore(args.days, set(args.apple_id) or None, skus=set(args.sku) or None)
        elif args.collector == "imap":
            records = collect_imap(args.days, args.inbox, args.sent, args.ignore_from or None)
        elif args.collector == "posthog":
            records = collect_posthog(args.query_file, args.days, args.unit)
        elif args.collector == "github-downloads":
            records = collect_github_downloads(args.repo, args.asset_pattern)
        elif args.collector == "json":
            records = collect_json(args.url, args.pointer, args.metric, args.unit, args.source,
                                   args.token_env, args.header_env, args.days, args.map)
        else:
            records = collect_relay(args.metric, args.value, args.unit, args.source, args.raw, args.days)
        if args.prefix:
            records = [make_record(args.prefix.rstrip(".") + "." + r["metric"], r["value"], r["unit"], r["source"],
                                   (parse_iso(r["window"]["start"]), parse_iso(r["window"]["end"])), r["request"],
                                   r["response_sha256"], r["kind"], r["details"], parse_iso(r["fetched_at"]))
                       for r in records]
        if not args.dry_run:
            append_records(args.log, records)
    except (CollectError, OSError) as error:
        print("error: {}".format(error), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
        return 0
    for record in records:
        print("{:<40} {:>12} {:<10} {}".format(record["metric"], format_value(record["value"]), record["unit"], token(record)))
    print("{} {} record(s) to {}".format("fetched (dry run, not saved)" if args.dry_run else "appended",
                                         len(records), args.log))
    print("Paste a token into a tracker evidence cell; battery.py --evidence-log checks it.")
    return 0


def parse_iso(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


if __name__ == "__main__":
    sys.exit(main())
