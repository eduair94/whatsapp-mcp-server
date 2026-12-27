"""buy.py and the saved key, against a local stand-in of the checkout and the API."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "..", "skills", "whatsapp-data", "scripts")
KEY = "wa_test_key"
TOKEN = "reveal-token"


class Server(BaseHTTPRequestHandler):
    seen = []
    statuses = []  # answers in order; or, once empty, by order id:
    by_order = {}
    slow_order = 0
    opened = 0

    def log_message(self, *args):
        pass

    def answer(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        Server.seen.append((self.path, self.headers.get("x-rapidapi-key")))
        if self.headers.get("x-rapidapi-key") == "refused":
            return self.answer(401, {"error": "Invalid key"})
        self.answer(200, {"exists": True})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Server.seen.append((self.path, body))
        if self.path.endswith("/status"):
            answer = Server.statuses.pop(0) if Server.statuses else Server.by_order.get(body["orderId"])
            return self.answer(*(answer or status("awaiting_payment")))
        if body["requests"] == 7:
            return self.answer(400, {"success": False, "error": "Not sold", "code": "BAD_AMOUNT"})
        Server.opened += 1
        name = "ORDER%d" % Server.opened
        time.sleep(Server.slow_order)
        self.answer(200, {"success": True, "data": {
            "orderId": name, "token": TOKEN, "status": "awaiting_payment",
            "payUrl": "https://pay.example/1", "amount": 29, "currency": "USD", "requests": body["requests"],
            "validDays": 60, "payWith": body["payWith"], "topUp": "apiKey" in body}})


def paid(key=KEY):
    return (200, {"success": True, "data": {"status": "paid", "apiKey": key, "requests": 10000, "expiresAt": "2027-02-25"}})


PAID = paid()


def status(name):
    return (200, {"success": True, "data": {"status": name}})


class Buying(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.dir.name, "private", "credentials.json")
        Server.seen, Server.statuses, Server.by_order, Server.slow_order, Server.opened = [], [], {}, 0, 0
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("WHATSAPP_DATA_")}
        url = "http://127.0.0.1:%d" % self.server.server_port
        self.env.update(WHATSAPP_DATA_CHECKOUT_URL=url, WHATSAPP_DATA_API_URL=url, WHATSAPP_DATA_CREDENTIALS=self.file)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.dir.cleanup()

    def run_script(self, script, *args, **env):
        res = subprocess.run([sys.executable, "-I", os.path.join(SCRIPTS, script)] + list(args),
                             env=dict(self.env, **env), capture_output=True, text=True, timeout=60)
        self.assertNotIn(KEY, res.stdout + res.stderr)
        self.assertNotIn(TOKEN, res.stdout + res.stderr)
        return res.returncode, json.loads(res.stdout)

    def saved(self):
        with open(self.file, encoding="utf-8") as fh:
            return json.load(fh)

    def order(self, *args, requests="10000"):
        return self.run_script("buy.py", "order", requests, "--email", "a@example.com", *args)

    def wait(self, *args, **env):
        return self.run_script("buy.py", "wait", "--seconds", "0", *args, **env)

    def test_pay_then_go_on_with_the_task(self):
        code, out = self.order()
        self.assertEqual((code, out["payUrl"], out["amount"]), (0, "https://pay.example/1", 29))
        if os.name == "posix":
            self.assertEqual(os.stat(self.file).st_mode & 0o777, 0o600)
        Server.statuses = [status("awaiting_payment"), PAID]
        code, out = self.run_script("buy.py", "wait", "--seconds", "0")
        self.assertEqual((code, out["status"]), (3, "awaiting_payment"))
        code, out = self.run_script("buy.py", "wait", "--seconds", "0")
        self.assertEqual((code, out["status"], out["keySavedIn"]), (0, "paid", self.file))
        self.assertEqual(Server.seen[-1][1], {"orderId": "ORDER1", "token": TOKEN})
        self.assertEqual(self.run_script("whatsapp-data.py", "lookup", "12025550143")[0], 0)
        self.assertEqual(Server.seen[-1][1], KEY)

    def test_the_environment_key_goes_first_and_the_user_is_told(self):
        self.order()
        Server.statuses = [PAID]
        out = self.run_script("buy.py", "wait", "--seconds", "0", WHATSAPP_DATA_API_KEY="other")[1]
        self.assertIn("WHATSAPP_DATA_API_KEY holds another key", out["next"])
        self.run_script("whatsapp-data.py", "lookup", "12025550143", WHATSAPP_DATA_API_KEY="other")
        self.assertEqual(Server.seen[-1][1], "other")

    def test_top_up_sends_the_key_in_use(self):
        code, out = self.run_script("buy.py", "order", "50000", "--top-up")
        self.assertEqual((code, Server.seen), (1, []))
        code, out = self.run_script("buy.py", "order", "50000", "--top-up", WHATSAPP_DATA_API_KEY="mine")
        self.assertEqual((code, out["topUp"], Server.seen[-1][1]["apiKey"]), (0, True, "mine"))

    def test_refusals_open_nothing(self):
        self.assertEqual(self.run_script("buy.py", "order", "10000")[0], 1)
        self.assertEqual(Server.seen, [])
        code, out = self.run_script("buy.py", "order", "7", "--email", "a@example.com")
        self.assertEqual((code, out["error"], out["code"]), (2, "Not sold", "BAD_AMOUNT"))
        self.assertEqual(self.run_script("buy.py", "wait")[0], 1)

    def test_a_closed_order_keeps_the_key_already_saved(self):
        self.order()
        Server.by_order = {"ORDER1": PAID, "ORDER2": status("closed")}
        self.wait()
        self.order()
        self.assertEqual(self.wait()[0], 3)
        self.assertEqual(self.saved()["apiKey"], KEY)
        self.assertEqual(len(self.saved()["orders"]), 2)

    def test_ordering_twice_gives_back_the_open_order(self):
        first = self.order()[1]
        second = self.order()[1]
        self.assertEqual((second["orderId"], second["payUrl"], Server.opened), (first["orderId"], first["payUrl"], 1))
        Server.by_order = {"ORDER1": PAID}
        code, out = self.order()
        self.assertEqual((code, out["status"], Server.opened), (2, "paid", 1))
        self.assertEqual(self.order("--new")[1]["orderId"], "ORDER2")
        Server.by_order = {"ORDER1": status("closed"), "ORDER2": status("closed")}
        self.assertEqual(self.order()[1]["orderId"], "ORDER3")

    def test_wait_finds_the_payment_on_any_open_order(self):
        self.order()
        self.order(requests="20000")
        Server.by_order = {"ORDER1": PAID}
        code, out = self.wait()
        self.assertEqual((code, out["orderId"]), (0, "ORDER1"))
        self.assertEqual(self.wait("--order", "ORDER1")[0], 0)

    def test_waiting_again_after_delivery_answers_the_same(self):
        self.order()
        Server.by_order = {"ORDER1": PAID}
        self.assertEqual(self.wait(), self.wait())
        self.assertNotIn("otherKeys", self.saved())

    def test_no_key_is_dropped(self):
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump({"apiKey": "older"}, fh)
        self.order()
        time.sleep(1.1)  # orders are dated to the second
        self.order(requests="20000")
        Server.by_order = {"ORDER2": paid("second")}
        self.assertIn("replaces", self.wait()[1]["note"])
        Server.by_order = {"ORDER1": paid("first")}
        self.assertIn("bought later is in use", self.wait()[1]["note"])
        self.assertEqual((self.saved()["apiKey"], self.saved()["otherKeys"]), ("second", ["older", "first"]))

    def test_a_top_up_of_the_environment_key_leaves_the_saved_one(self):
        self.order()
        Server.by_order = {"ORDER1": PAID, "ORDER2": paid("mine")}
        self.wait()
        self.run_script("buy.py", "order", "50000", "--top-up", WHATSAPP_DATA_API_KEY="mine")
        self.assertEqual(self.wait(WHATSAPP_DATA_API_KEY="mine")[1]["status"], "paid")
        self.assertEqual(self.saved()["apiKey"], KEY)
        with open(self.file, encoding="utf-8") as fh:
            self.assertNotIn("mine", fh.read())

    def test_runs_at_the_same_time_lose_nothing(self):
        self.order()
        Server.by_order = {"ORDER1": PAID}
        Server.slow_order = 2
        out = []
        runs = [threading.Thread(target=lambda n=n: out.append(self.order(requests=n))) for n in ("20000", "50000")]
        for run in runs:
            run.start()
        time.sleep(1)
        self.wait("--order", "ORDER1")
        for run in runs:
            run.join()
        self.assertEqual([code for code, _ in out], [0, 0])
        self.assertEqual(self.saved()["apiKey"], KEY)
        self.assertEqual({o["orderId"] for o in self.saved()["orders"]}, {"ORDER1", "ORDER2", "ORDER3"})

    def test_a_killed_run_blocks_nobody(self):
        Server.slow_order = 5
        args = [sys.executable, "-I", os.path.join(SCRIPTS, "buy.py"), "order", "10000", "--email", "a@example.com"]
        run = subprocess.Popen(args, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while not any(path == "/api/agent/orders" for path, _ in Server.seen):
            time.sleep(0.1)
        run.kill()
        run.wait()
        Server.slow_order = 0
        started = time.time()
        self.assertEqual(self.order()[0], 0)
        self.assertLess(time.time() - started, 15)

    def test_a_top_up_of_another_key_is_another_order(self):
        def top_up(key):
            return self.run_script("buy.py", "order", "50000", "--top-up", WHATSAPP_DATA_API_KEY=key)[1]["orderId"]
        self.assertEqual([top_up("one"), top_up("two"), top_up("one")], ["ORDER1", "ORDER2", "ORDER1"])

    def test_a_check_that_failed_is_not_an_unpaid_order(self):
        self.order()
        Server.by_order = {"ORDER1": (503, {"success": False, "error": "Temporarily unavailable."})}
        code, out = self.wait()
        self.assertEqual(code, 1)
        self.assertIn("does not mean they did not", out["error"])
        gone = (404, {"success": False, "error": "No order matches."})
        Server.by_order = {"ORDER1": PAID}
        self.wait()
        Server.by_order = {"ORDER1": gone}
        self.assertEqual((self.wait()[0], self.wait()[1]["status"]), (0, "paid"))
        self.order()
        Server.by_order = {"ORDER2": gone}
        self.assertEqual(self.order()[1]["orderId"], "ORDER3")

    def test_the_other_open_orders_are_named(self):
        self.order()
        self.order(requests="20000")
        Server.by_order = {"ORDER1": PAID, "ORDER2": PAID}
        self.assertEqual(self.wait()[1]["otherOpenOrders"], ["ORDER2"])
        self.assertNotIn("otherOpenOrders", self.wait()[1])

    def test_a_file_that_is_not_ours_is_left_alone(self):
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w", encoding="utf-8") as fh:
            fh.write('["x"]')
        self.assertEqual(self.order()[0], 1)
        self.assertEqual((self.saved(), Server.opened), (["x"], 0))

    def test_the_messages_name_the_way_out(self):
        code, out = self.run_script("whatsapp-data.py", "lookup", "12025550143")
        self.assertEqual(code, 1)
        self.assertIn("buy.py plans", out["error"])
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump({"apiKey": "refused"}, fh)
        self.assertIn(self.file, self.run_script("whatsapp-data.py", "lookup", "12025550143")[1]["error"])


if __name__ == "__main__":
    unittest.main()
