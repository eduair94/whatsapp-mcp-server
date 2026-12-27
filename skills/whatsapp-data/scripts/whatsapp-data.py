#!/usr/bin/env python3
"""WhatsApp Data API command line for AI agents and scripts.

Ships inside the whatsapp-data Agent Skill. Standard library only
(Python 3.8+), so it runs in Claude, ChatGPT/Codex, Gemini CLI, Cursor or any
sandbox that can reach https://whatsapp-proxy.checkleaked.cc.

The API key is read from the WHATSAPP_DATA_API_KEY environment variable, or
from ~/.config/whatsapp-data/credentials.json when that is not set.
`status` and `pricing` work without it. Output is JSON on stdout. Password
and hash fields in breach results are masked, and AI ethnicity estimates are
removed, unless --reveal is passed. Exit codes: 0 ok, 1 usage or network
error, 2 the API answered with an error (bad key, quota, invalid number...).
"""
import argparse
import http.client
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "1.2.0"
API_URL = os.environ.get("WHATSAPP_DATA_API_URL", "https://whatsapp-proxy.checkleaked.cc").rstrip("/")
USER_AGENT = "whatsapp-data-skill/" + VERSION
KEY_ENV = "WHATSAPP_DATA_API_KEY"
KEY_PAGE = "https://whatsapp.checkleaked.cc/pricing"
CREDENTIALS = os.environ.get("WHATSAPP_DATA_CREDENTIALS") or os.path.join(
    os.path.expanduser("~"), ".config", "whatsapp-data", "credentials.json")
KEY_HINT = ""
# buy:start
KEY_HINT = " To buy requests for the user, who only pays: buy.py plans."
# buy:end
AUTH_HEADER = "x-rapidapi-key"
FREE_COMMANDS = "status, pricing"

# Values masked by default (breach records can hold passwords and hashes).
SECRET_FIELDS = re.compile(r"^(password|pass|passwd|hash|salt|secret|token|api_?key|apikey)$", re.I)
# Special-category inferences removed by default (AI guesses, never facts).
SENSITIVE_FIELDS = re.compile(r"^(ethnicity|faceEthnicity|race)$", re.I)
# Refusals that a purchase solves: no requests left, or the key ended.
USED_UP = re.compile(r"quota|expired|used all|no requests left|(request|usage) limit (reached|exceeded)", re.I)
# 404 bodies that are real answers, not failures.
ANSWER_404_CODES = {"NUMBER_NOT_FOUND", "NOT_IN_DATABASE"}


class ApiError(Exception):
    def __init__(self, message, status=None, body=None):
        super().__init__(message)
        self.status = status
        self.body = body


def saved_key():
    """The key kept in the credentials file, or "" when there is none."""
    data = None
    for attempt in range(5):
        try:
            with open(CREDENTIALS, encoding="utf-8") as fh:
                data = json.load(fh)
            break
        except PermissionError:  # Windows, for the instant in which the file is replaced
            time.sleep(0.05)
        except (OSError, ValueError):
            break
    key = data.get("apiKey") if isinstance(data, dict) else None
    return key.strip() if isinstance(key, str) else ""


def api_key(required):
    key = (os.environ.get(KEY_ENV) or "").strip() or saved_key()
    if required and not key:
        raise ApiError(
            "This command needs an API key. Set the %s environment variable to your WhatsApp Data API key "
            "(buy one at %s; it arrives by email). Free commands: %s.%s"
            % (KEY_ENV, KEY_PAGE, FREE_COMMANDS, KEY_HINT)
        )
    return key


def _open(method, path, query, body, auth, timeout):
    url = API_URL + path
    if query:
        clean = {k: v for k, v in query.items() if v is not None and v != "" and v is not False}
        if clean:
            url += "?" + urllib.parse.urlencode({k: ("1" if v is True else v) for k, v in clean.items()})
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if auth:
        headers[AUTH_HEADER] = api_key(required=True)
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        res = urllib.request.urlopen(req, timeout=timeout)
        return res.status, res.headers, res.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()
    except urllib.error.URLError as e:
        raise ApiError(
            "Could not reach %s (%s). If you run inside a sandbox, allow outbound HTTPS to that host."
            % (urllib.parse.urlsplit(url).netloc, e.reason)
        )
    except socket.timeout:
        raise ApiError("No answer from %s within %ds." % (urllib.parse.urlsplit(url).netloc, timeout))
    except (http.client.HTTPException, ValueError, OSError) as e:
        raise ApiError("Request to %s failed: %s" % (urllib.parse.urlsplit(url).netloc, e))


def request(method, path, query=None, body=None, auth=True, timeout=120, answer_404=False, _retried=False):
    status, headers, raw_bytes = _open(method, path, query, body, auth, timeout)
    # Rate limited: wait once if the server says how long (up to 30 s). POSTs are not
    # retried, so a bulk call is never paid twice.
    if status == 429 and not _retried and method == "GET":
        try:
            wait = float(headers.get("Retry-After", "0"))
        except (TypeError, ValueError):
            wait = 0
        if 0 < wait <= 30:
            time.sleep(wait)
            return request(method, path, query, body, auth, timeout, answer_404, _retried=True)
    text = raw_bytes.decode("utf-8", "replace").strip()
    try:
        payload = json.loads(text) if text else {}
    except ValueError:
        if status >= 400:
            raise ApiError("HTTP %d: %s" % (status, text[:300]), status)
        payload = {"text": text}
    if status == 404 and answer_404 and isinstance(payload, dict):
        # Not on WhatsApp / not in the database / no search match: a definitive answer.
        if payload.get("code") in ANSWER_404_CODES or "exists" in payload or "data" in payload:
            return payload
    if status == 402:
        raise ApiError(
            "This route is paid. Set %s (keys: %s). Without a key the API only accepts x402 "
            "pay-per-call in USDC, which this script does not sign.%s" % (KEY_ENV, KEY_PAGE, KEY_HINT),
            status, payload)
    if status >= 400:
        msg = error_message(payload) or "HTTP %d" % status
        if status == 401 and auth:
            source = KEY_ENV if (os.environ.get(KEY_ENV) or "").strip() else CREDENTIALS
            msg = "The key in %s was refused. %s" % (source, msg)
        elif status == 429 and not USED_UP.search(msg):
            retry = headers.get("Retry-After") if headers else None
            msg += " (rate limited%s: slow down, do not loop)" % ((", retry after %ss" % retry) if retry else "")
        if auth and status in (401, 403, 429) and USED_UP.search(msg):
            msg += KEY_HINT
        raise ApiError(msg, status, payload)
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, str) and err and payload.get("success") is not True:
            raise ApiError(error_message(payload), status, payload)
    return payload


def error_message(payload):
    if not isinstance(payload, dict):
        return None
    parts = []
    err = payload.get("error")
    if isinstance(err, dict):
        err = err.get("message") or json.dumps(err)
    if isinstance(err, str) and err:
        parts.append(err)
    msg = payload.get("message")
    if isinstance(msg, str) and msg and msg not in parts:
        parts.append(msg)
    code = payload.get("code")
    text = ": ".join(parts) if parts else None
    if text and code:
        text = "%s [%s]" % (text, code)
    return text


def mask(value):
    s = str(value)
    if len(s) <= 2:
        return "*" * len(s)
    return s[0] + "*" * (len(s) - 2) + s[-1] + " [masked]"


def redact(node):
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if SENSITIVE_FIELDS.match(str(k)):
                continue
            if isinstance(v, (str, int)) and v != "" and SECRET_FIELDS.match(str(k)):
                out[k] = mask(v)
            else:
                out[k] = redact(v)
        return out
    if isinstance(node, list):
        return [redact(x) for x in node]
    return node


def truncate_lists(node, max_rows, path, notes):
    if isinstance(node, list):
        if max_rows and len(node) > max_rows:
            notes[path or "$"] = "showing %d of %d" % (max_rows, len(node))
            node = node[:max_rows]
        return [truncate_lists(x, max_rows, path + "[]", notes) for x in node]
    if isinstance(node, dict):
        return {k: truncate_lists(v, max_rows, (path + "." if path else "") + str(k), notes)
                for k, v in node.items()}
    return node


def digits(number):
    d = re.sub(r"\D", "", str(number))
    if not 7 <= len(d) <= 15:
        raise ApiError("Invalid phone number %r: give 7-15 digits including the country code, "
                       "e.g. +1 202 555 0143." % number)
    return d


def read_numbers(a, limit):
    values = list(a.numbers or [])
    if a.file:
        fh = sys.stdin if a.file == "-" else open(a.file, encoding="utf-8")
        try:
            values += [x for line in fh for x in re.split(r"[,;\s]+", line) if x.strip()]
        finally:
            if fh is not sys.stdin:
                fh.close()
    nums = []
    for v in values:
        try:
            d = digits(v)
        except ApiError:
            a.skipped.append(v)
            continue
        if d not in nums:
            nums.append(d)
    if not nums:
        raise ApiError("No valid phone number given (arguments or --file)%s." %
                       ("; invalid: %s" % ", ".join(a.skipped[:10]) if a.skipped else ""))
    if len(nums) > limit:
        raise ApiError("%d numbers given; this route takes at most %d per call. Split the list." % (len(nums), limit))
    return nums


# ---------------------------------------------------------------- commands

def cmd_status(a):
    return request("GET", "/status", auth=False)


def cmd_pricing(a):
    return request("GET", "/x402/pricing", auth=False)


def cmd_usage(a):
    return request("GET", "/usage", {"days": a.days})


def cmd_account(a):
    data = request("GET", "/api-key-stats")
    if isinstance(data, dict):
        data.pop("key", None)  # the route echoes the full key
    return data


LOOKUP_FLAGS = [
    ("telegram", "telegram", "add Telegram registration and profile"),
    ("carrier", "includeCarrier", "add carrier and line type"),
    ("google", "google", "add public web results for the number"),
    ("face", "enableGeminiFaceAnalysis", "add AI face analysis of the profile picture"),
    ("reverse_image", "reverseImageSearch", "add reverse image search of the profile picture"),
    ("leaks", "includeLeakCheckPro", "add known data breaches that contain the number"),
    ("linkedin", "linkedin", "add up to 3 LinkedIn profiles matched by phone"),
    ("ai_report", "fullAiReport", "add an AI report that combines every source (slow)"),
]


def cmd_lookup(a):
    q = {param: getattr(a, dest) for dest, param, _ in LOOKUP_FLAGS}
    path = "/number/no_picture/" if a.no_picture else "/number/"
    return request("GET", path + digits(a.number), query=q, answer_404=True, timeout=180)


def cmd_cached(a):
    return request("GET", "/number_cache/" + digits(a.number), answer_404=True)


def cmd_check(a):
    return request("GET", "/number-simple/" + digits(a.number), answer_404=True)


def cmd_osint(a):
    return request("GET", "/osint/info/" + digits(a.number), answer_404=True)


def cmd_carrier(a):
    return request("GET", "/carrier/" + digits(a.number))


def cmd_telegram(a):
    nums = read_numbers(a, 20)
    return request("GET", "/telegram/check", query={"phones": ",".join(nums)}, timeout=180)


def cmd_google(a):
    return request("GET", "/google/check/" + digits(a.number), timeout=180)


def cmd_leaks(a):
    return request("GET", "/leakcheck/" + digits(a.number), query={"limit": a.limit, "offset": a.offset})


def cmd_face(a):
    return request("GET", "/face-analysis/" + digits(a.number), answer_404=True, timeout=180)


def cmd_picture(a):
    n = digits(a.number)
    status, headers, raw = _open("GET", "/picture/" + n, None, None, True, 120)
    ctype = (headers.get("Content-Type") or "") if headers else ""
    if status == 200 and ctype.startswith("image/"):
        with open(a.save, "wb") as fh:
            fh.write(raw)
        return {"number": n, "saved": os.path.abspath(a.save), "bytes": len(raw), "contentType": ctype}
    try:
        payload = json.loads(raw.decode("utf-8", "replace") or "{}")
    except ValueError:
        payload = {}
    if status == 404:
        return {"number": n, "picture": None, "detail": error_message(payload) or "no stored picture"}
    raise ApiError(error_message(payload) or "HTTP %d" % status, status, payload)


def cmd_bulk_live(a):
    nums = read_numbers(a, 50)
    return request("POST", "/bulk_check", body={"numbers": nums, "includeBusiness": a.business},
                   query={"includeBusiness": a.business, "noBanStatus": a.no_ban_status}, timeout=300)


def cmd_bulk_db(a):
    nums = read_numbers(a, 1000)
    return request("POST", "/phone-numbers/bulk-check",
                   body={"numbers": ["+" + n for n in nums], "fullInfo": a.full}, timeout=300)


def cmd_details(a):
    return request("GET", "/phone-numbers/" + digits(a.number),
                   query={"includeHistory": "true" if a.history else None}, answer_404=True)


SEARCH_OPTS = [
    ("search", "search", "free text (name, about, business description)"),
    ("country", "countryCode", "ISO country code, e.g. BR"),
    ("business", "isBusiness", "true or false"),
    ("username", "username", "WhatsApp username"),
    ("email", "email", "business e-mail"),
    ("domain", "domain", "business website domain"),
    ("address", "address", "business address text"),
    ("categories", "categories", "comma-separated business categories"),
    ("has_pic", "hasProfilePic", "true or false"),
    ("date_from", "dateFrom", "YYYY-MM-DD"),
    ("date_to", "dateTo", "YYYY-MM-DD"),
    ("sort_by", "sortBy", "field to sort by"),
    ("sort_order", "sortOrder", "asc or desc"),
]


def parse_params(pairs):
    out = {}
    for p in pairs or []:
        if "=" not in p:
            raise ApiError("--param takes key=value, got %r" % p)
        k, v = p.split("=", 1)
        out[k.strip()] = v
    return out


def cmd_search(a):
    q = {param: getattr(a, dest) for dest, param, _ in SEARCH_OPTS}
    q.update({"page": a.page, "limit": a.limit})
    q.update(parse_params(a.param))
    return request("GET", "/phone-numbers/search", query=q, answer_404=True)


def cmd_browse(a):
    q = {"page": a.page, "limit": a.limit, "search": a.search, "country": a.country,
         "dateFrom": a.date_from, "dateTo": a.date_to}
    return request("GET", "/phone-numbers", query=q, answer_404=True)


def cmd_stats(a):
    return request("GET", "/phone-numbers/stats")


def cmd_nearby(a):
    q = {"latitude": a.latitude, "longitude": a.longitude, "radiusKm": a.radius, "page": a.page, "limit": a.limit}
    return request("GET", "/phone-numbers/proximity/search", query=q, answer_404=True)


def cmd_addresses(a):
    return request("GET", "/phone-numbers/business-address", query={"page": a.page, "limit": a.limit},
                   answer_404=True)


def cmd_call(a):
    body = None
    if a.json:
        try:
            body = json.loads(a.json)
        except ValueError as e:
            raise ApiError("Invalid JSON body: %s" % e)
    path = a.path if a.path.startswith("/") else "/" + a.path
    query = dict(urllib.parse.parse_qsl(a.query)) if a.query else None
    return request(a.method.upper(), path, query=query, body=body, auth=not a.no_auth,
                   timeout=a.timeout, answer_404=True)


def build_parser():
    p = argparse.ArgumentParser(
        prog="whatsapp-data.py",
        description="WhatsApp Data API (whatsapp.checkleaked.cc) from the command line. "
                    "Key: set %s (%s). Free without a key: %s." % (KEY_ENV, KEY_PAGE, FREE_COMMANDS),
    )
    p.add_argument("--version", action="version", version="%(prog)s " + VERSION)
    p.add_argument("--reveal", action="store_true",
                   help="show breach passwords/hashes and AI ethnicity estimates (hidden by default)")
    p.add_argument("--compact", action="store_true", help="print JSON on one line")
    p.add_argument("--max-rows", type=int, default=50,
                   help="cut every list in the printed output to N items (default 50, 0 = no limit)")
    p.add_argument("--out", metavar="FILE", help="also write the full (untruncated) JSON result to FILE")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--reveal", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--compact", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--max-rows", type=int, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--out", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    sub = p.add_subparsers(dest="command", metavar="<command>")
    sub.required = True

    def add(name, fn, help_text):
        sp = sub.add_parser(name, help=help_text, description=help_text, parents=[common])
        sp.set_defaults(fn=fn)
        return sp

    def number(sp):
        sp.add_argument("number", help="phone number with country code, e.g. +5511987654321")
        return sp

    def number_list(sp):
        sp.add_argument("numbers", nargs="*", help="phone numbers with country code")
        sp.add_argument("--file", help="read more numbers from a file (one per line, or comma-separated); - = stdin")
        return sp

    def paging(sp, limit=20):
        sp.add_argument("--page", type=int, default=1)
        sp.add_argument("--limit", type=int, default=limit)
        return sp

    add("status", cmd_status, "Service health (free, no key)")
    add("pricing", cmd_pricing, "Price list of every paid route (free, no key)")
    sp = add("usage", cmd_usage, "Balance of your key and what it asked per day (free)")
    sp.add_argument("--days", type=int, default=30, help="days of usage, 1 to 90 (default 30)")
    add("account", cmd_account, "Key plan, remaining quota and expiry")

    sp = number(add("lookup", cmd_lookup, "Full live lookup: on WhatsApp?, name, about, picture, business profile"))
    for dest, _, h in LOOKUP_FLAGS:
        sp.add_argument("--" + dest.replace("_", "-"), dest=dest, action="store_true", help=h + " (extra cost)")
    sp.add_argument("--no-picture", action="store_true", help="skip the profile picture (faster)")

    number(add("cached", cmd_cached, "Stored record only, no live WhatsApp query (cheaper)"))
    number(add("check", cmd_check, "Quick check: registered on WhatsApp, basic profile"))
    number(add("osint", cmd_osint, "Registration, ban status and devices through a second detection method"))
    number(add("carrier", cmd_carrier, "Carrier, line type and country"))
    number_list(add("telegram", cmd_telegram, "Telegram registration and profile, up to 20 numbers"))
    number(add("google", cmd_google, "Public web results that mention the number"))
    sp = number(add("leaks", cmd_leaks, "Known data breaches that contain the number"))
    sp.add_argument("--limit", type=int, default=20)
    sp.add_argument("--offset", type=int, default=0)
    number(add("face", cmd_face, "AI estimate (age, gender, visible attributes) from the profile picture"))
    sp = number(add("picture", cmd_picture, "Download the current profile picture to a file"))
    sp.add_argument("--save", required=True, metavar="FILE", help="where to write the JPEG")

    sp = number_list(add("bulk-live", cmd_bulk_live, "Live WhatsApp check of up to 50 numbers per call"))
    sp.add_argument("--business", action="store_true", help="include business profile per number")
    sp.add_argument("--no-ban-status", action="store_true", help="skip the ban check (faster)")
    sp = number_list(add("bulk-db", cmd_bulk_db, "Database check of up to 1,000 numbers (no live query, cheapest)"))
    sp.add_argument("--full", action="store_true", help="return the full stored record per number")

    sp = number(add("details", cmd_details, "Stored database record for one number"))
    sp.add_argument("--history", action="store_true", help="include name/about/picture change history")
    sp = paging(add("search", cmd_search, "Search the database of WhatsApp profiles and businesses"))
    for dest, _, h in SEARCH_OPTS:
        sp.add_argument("--" + dest.replace("_", "-"), dest=dest, help=h)
    sp.add_argument("--param", action="append", metavar="KEY=VALUE",
                    help="any other documented search filter (repeatable)")
    sp = paging(add("browse", cmd_browse, "Browse the database by date or number"))
    sp.add_argument("--search")
    sp.add_argument("--country")
    sp.add_argument("--date-from", dest="date_from")
    sp.add_argument("--date-to", dest="date_to")
    add("stats", cmd_stats, "Database totals and country distribution")
    sp = paging(add("nearby", cmd_nearby, "WhatsApp Business accounts within a radius of a point"))
    sp.add_argument("latitude", type=float)
    sp.add_argument("longitude", type=float)
    sp.add_argument("--radius", type=float, default=5, help="radius in km (default 5)")
    paging(add("addresses", cmd_addresses, "WhatsApp Business accounts that have a registered address"))

    sp = add("call", cmd_call, "Call any API route from the docs")
    sp.add_argument("method", choices=["GET", "POST", "get", "post"])
    sp.add_argument("path", help="route under the API base, e.g. number/5511987654321 (leading slash optional)")
    sp.add_argument("json", nargs="?", help="JSON body")
    sp.add_argument("--query", help="query string, e.g. 'telegram=1&includeCarrier=1'")
    sp.add_argument("--no-auth", action="store_true", help="do not send the API key")
    sp.add_argument("--timeout", type=int, default=120)
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    indent = None if args.compact else 2
    args.skipped = []
    try:
        result = args.fn(args)
        if args.skipped:
            note = {"skippedInvalidNumbers": args.skipped}
            result = dict(result, **note) if isinstance(result, dict) else {"items": result, **note}
    except ApiError as e:
        out = {"error": str(e)}
        if e.status:
            out["status"] = e.status
        print(json.dumps(out, indent=indent, ensure_ascii=False))
        return 2 if e.status else 1
    except OSError as e:
        print(json.dumps({"error": str(e)}, indent=indent, ensure_ascii=False))
        return 1
    except KeyboardInterrupt:
        return 130
    if not args.reveal:
        result = redact(result)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2, ensure_ascii=False)
    notes = {}
    shown = truncate_lists(result, args.max_rows, "", notes)
    if notes:
        hint = ("full result written to %s" % args.out) if args.out else \
            "rerun with --max-rows 0 for everything, or --out FILE to save it"
        if isinstance(shown, dict):
            shown = dict(shown, _truncated=dict(notes, hint=hint))
        else:
            shown = {"items": shown, "_truncated": dict(notes, hint=hint)}
    print(json.dumps(shown, indent=indent, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
