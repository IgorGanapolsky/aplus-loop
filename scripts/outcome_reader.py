#!/usr/bin/env python3
"""Read an outcome number from its source of record and save a local receipt.

Python 3.8+, standard library only. Two sources:

  stripe  Checkout sessions and charges in a time window, read with the
          Stripe API key in STRIPE_API_KEY (use a restricted, read-only key).
  json    One HTTPS GET of a JSON endpoint you name (an analytics export, your
          own stats route). Pick numbers out with --field name=dotted.path.

The receipt records the source, request URLs (never the key), the window,
the fetch time, and the numbers. It is written once; an existing file is
refused. This reads and records only: it assigns no grade, changes nothing
in the source, and sends the receipt nowhere.
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.parse
import urllib.request


SCHEMA_VERSION = 1
STRIPE_API = "https://api.stripe.com/v1/"
MAX_PAGES = 50  # 5,000 objects per list; a window larger than this is reported as truncated.
SCOPE = ("Read-only reading of the named source at fetch time. It shows what the source "
         "returned, not why the number moved or whether a payment later cleared or was disputed.")


class ReadError(Exception):
    pass


def now():
    return datetime.now(timezone.utc)


def iso(moment):
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect: urllib would otherwise resend the Authorization
    header to the new location, including another host or plain HTTP."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ReadError("{} redirected (HTTP {}) to {}; redirects are not followed, so the token "
                        "is never sent elsewhere. Use the final URL.".format(redact(req.full_url), code, redact(newurl)))


OPENER = urllib.request.build_opener(NoRedirect)


def http_get_json(url, headers, timeout):
    """GET a URL and decode JSON. Tests replace this function."""
    request = urllib.request.Request(url, headers=dict(headers, Accept="application/json"))
    try:
        with OPENER.open(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise ReadError("{} returned HTTP {}".format(redact(url), error.code))
    except (urllib.error.URLError, OSError) as error:
        raise ReadError("could not reach {}: {}".format(redact(url), getattr(error, "reason", error)))
    except ValueError:
        raise ReadError("{} did not return JSON".format(redact(url)))


def redact(url):
    """Drop query values whose names suggest a secret before a URL is stored or shown."""
    parts = urllib.parse.urlsplit(url)
    query = []
    for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True):
        secret = any(word in key.lower() for word in ("key", "token", "secret", "password", "auth", "sig"))
        query.append((key, "REDACTED" if secret else value))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), ""))


def parse_day(value):
    try:
        moment = datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD (UTC)")
    return moment.replace(tzinfo=timezone.utc)


def window_from(args):
    if args.since is not None:
        end = args.until if args.until is not None else now()
        start = args.since
    else:
        if args.until is not None:
            raise ReadError("--until needs --since")
        end = now()
        start = end - timedelta(days=args.days)
    if start >= end:
        raise ReadError("window start must be before its end")
    return start, end


def stripe_list(path, params, key, timeout, requests):
    items, after, truncated = [], None, False
    for _ in range(MAX_PAGES):
        query = dict(params, limit="100")
        if after:
            query["starting_after"] = after
        url = STRIPE_API + path + "?" + urllib.parse.urlencode(query)
        requests.append(url)
        page = http_get_json(url, {"Authorization": "Bearer " + key}, timeout)
        if not isinstance(page, dict) or not isinstance(page.get("data"), list):
            raise ReadError("Stripe {} returned an unexpected shape".format(path))
        items.extend(page["data"])
        if not page.get("has_more") or not page["data"]:
            break
        after = page["data"][-1].get("id")
    else:
        truncated = True
    return items, truncated


def read_stripe(start, end, timeout):
    key = os.environ.get("STRIPE_API_KEY", "")
    if not key:
        raise ReadError("STRIPE_API_KEY is not set; use a restricted key with read access to Checkout Sessions and Charges")
    window = {"created[gte]": str(int(start.timestamp())), "created[lt]": str(int(end.timestamp()))}
    requests = []
    sessions, sessions_truncated = stripe_list("checkout/sessions", window, key, timeout, requests)
    charges, charges_truncated = stripe_list("charges", window, key, timeout, requests)

    completed = [s for s in sessions if s.get("status") == "complete"]
    paid_sessions = [s for s in sessions if s.get("payment_status") == "paid"]
    with_email = [s for s in sessions if (s.get("customer_details") or {}).get("email")]
    kept = [c for c in charges if c.get("status") == "succeeded" and c.get("paid")
            and not c.get("refunded") and int(c.get("amount_refunded") or 0) < int(c.get("amount") or 0)]
    net = {}
    for charge in kept:
        currency = (charge.get("currency") or "unknown").lower()
        net[currency] = net.get(currency, 0) + int(charge.get("amount") or 0) - int(charge.get("amount_refunded") or 0)

    metrics = {
        "checkout_sessions_started": len(sessions),
        "checkout_sessions_with_email": len(with_email),
        "checkout_sessions_completed": len(completed),
        "checkout_sessions_paid": len(paid_sessions),
        "charges_succeeded_not_fully_refunded": len(kept),
        "net_amount_minor_units_by_currency": net,
    }
    # A succeeded, not fully refunded charge in the window supports first-dollar
    # for this window only. Recurring or target stages need more than one reading.
    stage = "first-dollar" if kept else "zero"
    truncated = sessions_truncated or charges_truncated
    notes = ["Amounts are in the currency's minor unit (cents for USD).",
             "A succeeded charge can still be disputed or refunded after the fetch time.",
             "stage_supported covers this window only; it cannot establish recurring or target revenue."]
    if truncated:
        notes.append("A list hit the {}-page limit; counts are lower bounds.".format(MAX_PAGES))
    return {"source": "stripe", "requests": requests, "metrics": metrics,
            "stage_supported": stage, "truncated": truncated, "notes": notes}


def dig(document, path):
    current = document
    for part in path.split("."):
        if isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                raise ReadError("path {!r}: no list item {!r}".format(path, part))
        elif isinstance(current, dict):
            if part not in current:
                raise ReadError("path {!r}: no key {!r}".format(path, part))
            current = current[part]
        else:
            raise ReadError("path {!r}: stops at a {} before {!r}".format(path, type(current).__name__, part))
    if isinstance(current, bool) or not isinstance(current, (int, float, str)):
        raise ReadError("path {!r} is not a number".format(path))
    try:
        number = float(current)
    except ValueError:
        raise ReadError("path {!r} is not a number: {!r}".format(path, current))
    return int(number) if number.is_integer() else number


def read_json(url, fields, auth_env, timeout):
    if urllib.parse.urlsplit(url).scheme != "https":
        raise ReadError("--url must use https")
    if not fields:
        raise ReadError("name at least one --field name=dotted.path")
    headers = {}
    if auth_env:
        token = os.environ.get(auth_env, "")
        if not token:
            raise ReadError("{} is not set".format(auth_env))
        headers["Authorization"] = "Bearer " + token
    document = http_get_json(url, headers, timeout)
    metrics = {name: dig(document, path) for name, path in fields}
    return {"source": "json", "requests": [url], "metrics": metrics,
            "fields": {name: path for name, path in fields}, "truncated": False,
            "notes": ["The endpoint's own definition of each number applies; check it before comparing sources."]}


def field(value):
    name, sep, path = value.partition("=")
    if not sep or not name.strip() or not path.strip():
        raise argparse.ArgumentTypeError("use name=dotted.path, for example sessions=0.information.0.totalSessionCount")
    return name.strip(), path.strip()


def evidence_line(receipt, output):
    metrics = ", ".join("{} {}".format(k, json.dumps(v, sort_keys=True)) for k, v in receipt["metrics"].items())
    window = receipt.get("window")
    span = "{} to {}".format(window["start"][:10], window["end"][:10]) if window else "window set by the URL"
    return "{} {}: {} (receipt {}, fetched {})".format(receipt["source"], span, metrics, output, receipt["fetched_at"])


def write_once(path, receipt):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(receipt, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Exit codes: 0 saved, 1 source read failed, 2 usage or receipt error.")
    parser.add_argument("source", choices=("stripe", "json"))
    parser.add_argument("--output", required=True, type=Path, help="new receipt file; existing files are refused")
    parser.add_argument("--days", type=int, default=7, help="stripe window ending now, in days (default: 7)")
    parser.add_argument("--since", type=parse_day, help="window start, YYYY-MM-DD UTC (overrides --days)")
    parser.add_argument("--until", type=parse_day, help="window end, YYYY-MM-DD UTC, exclusive (default: now)")
    parser.add_argument("--url", help="json source: HTTPS endpoint to read")
    parser.add_argument("--field", type=field, action="append", default=[], help="json source: name=dotted.path; repeatable")
    parser.add_argument("--auth-env", help="json source: environment variable holding a bearer token")
    parser.add_argument("--timeout", type=float, default=20, help="per-request timeout in seconds (default: 20)")
    args = parser.parse_args(argv)
    if args.days < 1:
        parser.error("--days must be at least 1")
    if args.source == "json" and not args.url:
        parser.error("json source needs --url")
    if args.output.exists():
        print("error: {} exists; receipts are never overwritten".format(args.output), file=sys.stderr)
        return 2
    try:
        start, end = window_from(args)
        if args.source == "stripe":
            reading = read_stripe(start, end, args.timeout)
        else:
            reading = read_json(args.url, args.field, args.auth_env, args.timeout)
    except ReadError as error:
        print("error: nothing recorded: {}".format(error), file=sys.stderr)
        return 1
    # Stripe is queried for the window; a JSON endpoint's own query string sets its window.
    window = {"start": iso(start), "end": iso(end)} if args.source == "stripe" else None
    receipt = {"schema_version": SCHEMA_VERSION, "kind": "outcome-reading", "state": "completed",
               "fetched_at": iso(now()), "window": window, "scope": SCOPE}
    reading["requests"] = [redact(url) for url in reading["requests"]]
    receipt.update(reading)
    try:
        write_once(args.output, receipt)
    except OSError as error:
        print("error: could not save receipt: {}".format(error), file=sys.stderr)
        return 2
    print("Saved " + str(args.output))
    print("Evidence: " + evidence_line(receipt, args.output))
    if receipt.get("stage_supported"):
        print("Revenue stage this reading supports: {} (pass --revenue-receipt {} to battery.py)".format(
            receipt["stage_supported"], args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
