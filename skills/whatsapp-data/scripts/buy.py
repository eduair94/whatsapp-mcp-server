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
import contextlib
import http.client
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
# An order's token works for 3 days; after that the key is only in the email.
TOKEN_SECONDS = 3 * 24 * 3600
# Longer than any command holds the lock (two calls to the checkout).
LOCK_SECONDS = 120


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
        data = None
    if not isinstance(data, dict):
        raise BuyError("%s is not a credentials file of this skill. Move it away and try again." % CREDENTIALS)
    return data


def save(data):
    """Replace the file in one step, readable by this user only (mkstemp is 0600)."""
    folder = os.path.dirname(CREDENTIALS) or "."
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".credentials-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        for attempt in range(20):
            try:
                os.replace(tmp, CREDENTIALS)
                break
            except PermissionError:  # Windows, while another process reads it
                if attempt == 19:
                    raise
                time.sleep(0.1)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


@contextlib.contextmanager
def locked():
    """One writer at a time: every load + save happens in here."""
    os.makedirs(os.path.dirname(CREDENTIALS) or ".", mode=0o700, exist_ok=True)
    path = CREDENTIALS + ".lock"
    deadline = time.time() + LOCK_SECONDS + 10
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            break
        except (FileExistsError, PermissionError) as e:  # Windows: PermissionError while it is being deleted
            try:
                if time.time() - os.path.getmtime(path) > LOCK_SECONDS:  # its owner died
                    os.unlink(path)
                    continue
            except OSError:
                pass
            if time.time() > deadline:
                raise BuyError("Another buy.py is using %s (%s)." % (CREDENTIALS, e))
            time.sleep(0.2)
    try:
        yield
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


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
    except (OSError, http.client.HTTPException) as e:  # URLError, timeouts and cut answers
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


def order_status(order):
    return checkout("/api/agent/orders/status", {"orderId": order["orderId"], "token": order["token"]})


def open_orders(stored):
    """Orders whose end is not known yet, oldest first."""
    since = time.time() - TOKEN_SECONDS
    return [o for o in stored.get("orders", []) if o.get("state") == "open" and o.get("createdAt", 0) > since]


def set_state(stored, order_id, state):
    for o in stored.get("orders", []):
        if o["orderId"] == order_id:
            o["state"] = state


def show_order(order, reused):
    out = {k: order[k] for k in ("orderId", "payUrl", "amount", "currency", "requests", "validDays", "payWith", "topUp")}
    if order.get("priceNote"):
        out["priceNote"] = order["priceNote"]
    if reused:
        out["reused"] = "This order was already open, so no other was made. --new opens another one."
    out["next"] = ("If amount is not the price the user agreed to, ask them again first. Then show them the amount and "
                   "payUrl; they pay there. Never ask for card, PayPal or wallet details. Then run: buy.py wait")
    return out


def cmd_order(a):
    if not a.top_up and not a.email:
        raise BuyError("A new key needs --email: ask the user for theirs. The key is sent there too.")
    wanted = {"requests": a.requests, "payWith": a.pay_with, "topUp": a.top_up, "email": (a.email or "").strip().lower()}
    with locked():
        stored = load()
        body = {"requests": a.requests, "payWith": a.pay_with, "client": "whatsapp-data-skill"}
        if a.email:
            body["email"] = a.email
        if a.top_up:
            body["apiKey"] = current_key(stored)
            if not body["apiKey"]:
                raise BuyError("--top-up adds requests to a key you already have, and there is none here. Order without it.")

        # Asking twice must not make the user pay twice.
        for known in ([] if a.new else reversed(open_orders(stored))):
            if any(known.get(k) != v for k, v in wanted.items()):
                continue
            answer = order_status(known)
            if answer.get("status") == "closed":
                set_state(stored, known["orderId"], "closed")
                continue
            if answer.get("status") in ("paid", "under_review"):
                raise BuyError("The user already paid this order. Run: buy.py wait", 2,
                               {"orderId": known["orderId"], "status": answer["status"]})
            return show_order(dict(known, payUrl=answer.get("payUrl") or known["payUrl"]), reused=True)

        save(stored)  # fail here, before opening an order, if this computer cannot keep it
        answer = checkout("/api/agent/orders", body)
        order = {k: answer.get(k) for k in ("orderId", "token", "payUrl", "amount", "currency", "validDays", "priceNote")}
        order.update(wanted, state="open", createdAt=int(time.time()))
        # Kept before it is shown: a payment must always find its order.
        orders = stored.get("orders", []) + [order]
        settled = [o for o in orders if o.get("state") != "open"]
        for old in settled[:max(0, len(orders) - KEEP_ORDERS)]:
            orders.remove(old)
        stored["orders"] = orders
        save(stored)
    return show_order(order, reused=False)


def keep_key(order, key):
    """Save a delivered key. No key is ever dropped: one that is not in use goes to otherKeys."""
    with locked():
        stored = load()
        set_state(stored, order["orderId"], "delivered")
        note = None
        in_use = stored.get("apiKey")
        if order.get("topUp") or in_use == key:
            # The requests are on the key that was topped up, wherever the user keeps it.
            pass
        elif in_use and stored.get("apiKeyOrderedAt", 0) > order["createdAt"]:
            stored.setdefault("otherKeys", []).append(key)
            note = "A key bought later is in use; this one is kept under otherKeys in that file."
        else:
            if in_use:
                stored.setdefault("otherKeys", []).append(in_use)
                note = "It replaces the key saved before, which is kept under otherKeys in that file."
            stored["apiKey"] = key
            stored["apiKeyOrderedAt"] = order["createdAt"]
        save(stored)
    return note


def delivered(order, answer):
    note = keep_key(order, answer["apiKey"])
    out = {
        "status": "paid",
        "orderId": order["orderId"],
        "keyRequestLimit": answer.get("requests"),
        "keyExpiresAt": answer.get("expiresAt"),
    }
    in_env = (os.environ.get(KEY_ENV) or "").strip()
    if order.get("topUp"):
        out["next"] = "The requests were added to the key in use. Go on with the task."
        return out
    out["keySavedIn"] = CREDENTIALS
    if note:
        out["note"] = note
    if in_env and in_env != answer["apiKey"]:
        out["next"] = ("%s holds another key, and it goes before the saved one. Unset it to use the key just bought."
                       % KEY_ENV)
    else:
        out["next"] = "Go on with the task: whatsapp-data.py uses the saved key by itself. It was also emailed to the user."
    return out


def cmd_wait(a):
    stored = load()
    if a.order:
        watched = [o for o in stored.get("orders", []) if o.get("orderId") == a.order]
    else:
        # Every open one: the user may have paid any of the pages they were given. With none
        # open, the last one again, so that asking twice answers the same.
        watched = open_orders(stored) or stored.get("orders", [])[-1:]
    if not watched:
        raise BuyError("No such order on this computer. Open one with: buy.py order REQUESTS --email EMAIL")
    deadline = time.time() + a.seconds
    seen = {}
    while True:
        for order in list(watched):
            try:
                answer = order_status(order)
            except BuyError as e:
                status = e.extra.get("status", 503)
                if status == 404:  # its token expired
                    seen[order["orderId"]] = {"status": "unknown", "note": str(e)}
                    watched.remove(order)
                    continue
                # The checkout or the network failing is not an answer about the payment.
                if status < 500 and status != 429:
                    raise
                seen[order["orderId"]] = {"status": "awaiting_payment", "note": str(e)}
                continue
            if answer.get("status") == "paid":
                return delivered(order, answer)
            seen[order["orderId"]] = {k: answer[k] for k in ("status", "note", "payUrl") if answer.get(k)}
            if answer.get("status") == "closed":
                watched.remove(order)
                with locked():
                    stored = load()
                    set_state(stored, order["orderId"], "closed")
                    save(stored)
        waiting = any(s["status"] == "awaiting_payment" for s in seen.values())
        if not waiting or time.time() + POLL_SECONDS > deadline:
            break
        time.sleep(POLL_SECONDS)
    if len(seen) == 1:
        order_id, last = next(iter(seen.items()))
        raise BuyError("Not paid: %s" % last["status"], 3, dict(last, orderId=order_id))
    raise BuyError("None of the open orders is paid yet.", 3, {"orders": [dict(s, orderId=i) for i, s in seen.items()]})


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
    sp.add_argument("--new", action="store_true", help="open another order even if the same one is still open")
    sp.set_defaults(fn=cmd_order)
    sp = sub.add_parser("wait", help="wait for the payment and save the key (exit 3 = not paid yet, run it again)")
    sp.add_argument("--order", help="only this order id (default: every open one)")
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
