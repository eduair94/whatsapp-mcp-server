#!/usr/bin/env python3
"""Buy WhatsApp Data API requests for the user, who only pays.

    plans                    packs and prices
    order REQUESTS --email   open an order and print its payment page
    wait                     wait for the payment; the key is then saved here

Nothing is charged until the user pays on the payment page. The key and the
orders are kept in a private file of this computer (see CREDENTIALS), where
whatsapp-data.py finds the key; neither the key nor an order's token is ever
printed. Standard library only (Python 3.8+). Exit codes: 0 ok, 1 usage or
network error, 2 the checkout refused, 3 not paid yet.
"""
import argparse
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request

VERSION = "1.2.0"
CHECKOUT_URL = os.environ.get("WHATSAPP_DATA_CHECKOUT_URL", "https://whatsapp-sub.checkleaked.com").rstrip("/")
KEY_ENV = "WHATSAPP_DATA_API_KEY"
# The same file whatsapp-data.py reads.
CREDENTIALS = os.environ.get("WHATSAPP_DATA_CREDENTIALS") or os.path.join(
    os.path.expanduser("~"), ".config", "whatsapp-data", "credentials.json")
POLL_SECONDS = 10
KEEP_ORDERS = 10


class BuyError(Exception):
    def __init__(self, message, code=1, extra=None):
        super().__init__(message)
        self.code = code
        self.extra = extra or {}


def load():
    try:
        with open(CREDENTIALS, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    except ValueError:
        raise BuyError("%s is not valid JSON. Move it away and try again." % CREDENTIALS)
    return data if isinstance(data, dict) else {}


def save(data):
    """Replace the file in one step, readable by this user only (mkstemp is 0600)."""
    folder = os.path.dirname(CREDENTIALS) or "."
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".credentials-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        os.replace(tmp, CREDENTIALS)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def checkout(path, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(CHECKOUT_URL + path, data=data, headers={
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "whatsapp-data-skill/" + VERSION,
    })
    try:
        with urllib.request.urlopen(req, timeout=40) as res:
            raw = res.read()
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            answer = json.loads(raw)
        except ValueError:
            answer = {}
        message = answer.get("error") if isinstance(answer, dict) else None
        extra = {k: answer[k] for k in ("code", "nearestAmount") if isinstance(answer, dict) and k in answer}
        raise BuyError(message or "The checkout answered HTTP %d." % e.code, 2, dict(extra, status=e.code))
    except OSError as e:  # URLError and timeouts included
        raise BuyError(
            "Could not reach %s (%s). If you run inside a sandbox, allow outbound HTTPS to that host."
            % (CHECKOUT_URL.split("//")[-1], getattr(e, "reason", e)))
    try:
        return json.loads(raw)["data"]
    except (ValueError, KeyError, TypeError):
        raise BuyError("The checkout gave an answer this script does not understand.")


def current_key(stored):
    return (os.environ.get(KEY_ENV) or "").strip() or stored.get("apiKey") or ""


def cmd_plans(a):
    guide = checkout("/api/agent")
    out = {k: guide.get(k) for k in ("product", "currency", "payment", "packs", "otherAmounts", "topUpPrices", "links")}
    out["next"] = ("Tell the user which pack the task needs and its price. When they agree, ask for their email and run: "
                   "buy.py order REQUESTS --email THEIR_EMAIL")
    return out


def cmd_order(a):
    stored = load()
    body = {"requests": a.requests, "payWith": a.pay_with, "client": "whatsapp-data-skill"}
    if a.top_up:
        key = current_key(stored)
        if not key:
            raise BuyError("--top-up adds requests to a key you already have, and there is none here. Order without it.")
        body["apiKey"] = key
    elif not a.email:
        raise BuyError("A new key needs --email: ask the user for theirs. The key is sent there too.")
    if a.email:
        body["email"] = a.email
    save(stored)  # fail here, before opening an order, if this computer cannot keep it
    order = checkout("/api/agent/orders", body)
    # Kept before it is shown: a payment must always find its order.
    orders = [o for o in stored.get("orders", []) if isinstance(o, dict)]
    orders.append({"orderId": order["orderId"], "token": order["token"], "requests": order["requests"],
                   "createdAt": int(time.time())})
    stored["orders"] = orders[-KEEP_ORDERS:]
    save(stored)
    out = {k: order.get(k) for k in
           ("orderId", "payUrl", "amount", "currency", "requests", "validDays", "payWith", "topUp")}
    if order.get("priceNote"):
        out["priceNote"] = order["priceNote"]
    out["next"] = ("If amount is not the price the user agreed to, ask them again first. Then show them the amount and "
                   "payUrl; they pay there. Never ask for card, PayPal or wallet details. Then run: buy.py wait")
    return out


def cmd_wait(a):
    stored = load()
    orders = stored.get("orders") or []
    if a.order:
        orders = [o for o in orders if o.get("orderId") == a.order]
    if not orders:
        raise BuyError("No such order on this computer. Open one with: buy.py order REQUESTS --email EMAIL")
    order = orders[-1]
    deadline = time.time() + a.seconds
    while True:
        try:
            answer = checkout("/api/agent/orders/status", {"orderId": order["orderId"], "token": order["token"]})
        except BuyError as e:
            # The checkout or the network failing is not an answer about the payment.
            passing = e.extra.get("status", 503) >= 500 or e.extra.get("status") == 429
            if not passing or time.time() + POLL_SECONDS > deadline:
                raise
            answer = {"status": "awaiting_payment"}
        if answer.get("status") != "awaiting_payment" or time.time() + POLL_SECONDS > deadline:
            break
        time.sleep(POLL_SECONDS)

    if answer.get("status") != "paid":
        out = {k: answer[k] for k in ("status", "note", "payUrl") if answer.get(k)}
        raise BuyError("Not paid: %s" % answer.get("status"), 3, dict(out, orderId=order["orderId"]))

    stored = load()  # another run may have written meanwhile
    stored["apiKey"] = answer["apiKey"]
    save(stored)
    out = {
        "status": "paid",
        "orderId": order["orderId"],
        "keyRequestLimit": answer.get("requests"),
        "keyExpiresAt": answer.get("expiresAt"),
        "keySavedIn": CREDENTIALS,
        "next": "Go on with the task: whatsapp-data.py uses the saved key by itself. It was also emailed to the user.",
    }
    in_env = (os.environ.get(KEY_ENV) or "").strip()
    if in_env and in_env != answer["apiKey"]:
        out["next"] = ("%s holds another key, and it goes before the saved one. Unset it to use the key just bought."
                       % KEY_ENV)
    return out


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="buy.py", description="Buy WhatsApp Data API requests for the user, who only pays.")
    p.add_argument("--version", action="version", version="%(prog)s " + VERSION)
    sub = p.add_subparsers(dest="command", metavar="<command>")
    sub.required = True
    sp = sub.add_parser("plans", help="packs and prices (free)")
    sp.set_defaults(fn=cmd_plans)
    sp = sub.add_parser("order", help="open an order, only after the user agreed to the amount and price")
    sp.add_argument("requests", type=int, help="amount to buy, one of the packs of `plans`")
    sp.add_argument("--email", help="the user's own email (required for a new key)")
    sp.add_argument("--pay-with", choices=["paypal", "crypto"], default="paypal")
    sp.add_argument("--top-up", action="store_true", help="add the requests to the key in use instead of buying a new one")
    sp.set_defaults(fn=cmd_order)
    sp = sub.add_parser("wait", help="wait for the payment and save the key (exit 3 = not paid yet, run it again)")
    sp.add_argument("--order", help="order id (default: the last one opened here)")
    sp.add_argument("--seconds", type=int, default=90, help="how long to wait (default 90)")
    sp.set_defaults(fn=cmd_wait)
    a = p.parse_args(argv)
    try:
        out, code = a.fn(a), 0
    except BuyError as e:
        out, code = dict({"error": str(e)}, **e.extra), e.code
    except OSError as e:
        out, code = {"error": str(e)}, 1
    except KeyboardInterrupt:
        return 130
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
