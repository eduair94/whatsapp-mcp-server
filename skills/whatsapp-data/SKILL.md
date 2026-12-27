---
name: whatsapp-data
description: Check whether phone numbers are registered on WhatsApp and read their public WhatsApp profile (display name, about text, profile picture, business profile), clean and validate phone lists in bulk, search a 100M+ record database of WhatsApp profiles and businesses (by country, category, e-mail, website, address or map radius), and add phone OSINT (carrier, Telegram, web mentions, known data breaches) through the WhatsApp Data API at whatsapp.checkleaked.cc. Use when the user asks "is this number on WhatsApp?", wants to verify or clean a contact or lead list, checks who is behind a number that contacted them, wants WhatsApp Business leads near a place or in a sector, or wants these checks in a script or pipeline. Also for "tiene WhatsApp este número", "verificar lista de números", "validar números de WhatsApp", "este número tem WhatsApp". Service status and pricing are free; lookups need an API key.
license: MIT
compatibility: Needs Python 3.8+ (standard library only) and outbound HTTPS to whatsapp-proxy.checkleaked.cc. Lookups need the WHATSAPP_DATA_API_KEY environment variable.
metadata:
  author: whatsapp.checkleaked.cc
  version: "1.2.0"
  homepage: https://whatsapp.checkleaked.cc/docs
  docs: https://whatsapp-proxy.checkleaked.cc/docs
---

# WhatsApp Data API

All calls go through `scripts/whatsapp-data.py` (no dependencies). It prints
JSON, exits 0 on success, 2 when the API refused the call (bad key, quota,
invalid number) and 1 on usage or network errors. Run it with `python3`
(`python` or `py` on Windows), from this skill's directory or by full path.

```bash
python3 scripts/whatsapp-data.py --help
python3 scripts/whatsapp-data.py <command> --help
```

Numbers go with the country code, in any format: `+55 11 98765-4321`,
`5511987654321`. Lookups never message or notify the number.

## 1. Pick the command

| The user wants | Command | Key? |
| --- | --- | --- |
| Is the service up? What does each call cost? | `status`, `pricing` | no |
| Balance and end date of their key, and what it asked per day (free) | `usage` (`--days 7`) | yes |
| "Is this number on WhatsApp?" + name, about, picture, business info | `lookup NUMBER` (`--no-picture` is faster) | yes |
| Same, without a live query (stored record, cheaper) | `cached NUMBER` | yes |
| Clean a list: which numbers have WhatsApp | `bulk-db N1 N2 ...` (≤1,000, cheapest) or `bulk-live ...` (≤50, live, ban status, `--business`) | yes |
| Who is behind a number that contacted me (scam check) | `lookup NUMBER --carrier --telegram`, then `osint`, `google` | yes |
| Carrier and line type | `carrier NUMBER` | yes |
| Telegram account for numbers | `telegram N1 N2 ...` (≤20) | yes |
| Was this number in a data breach? | `leaks NUMBER` | yes |
| Save the profile picture | `picture NUMBER --save pic.jpg` | yes |
| Name/about/picture change history | `details NUMBER --history` | yes |
| WhatsApp Business leads by country, category, e-mail, website | `search --country BR --business true --categories dentist` | yes |
| Businesses near a place | `nearby LAT LON --radius 5` | yes |
| Database size and country split | `stats` | yes |
| Anything else in the API docs | `call GET number/5511987654321 --query 'includeCarrier=1'` | yes |

Lookup add-ons, each with an extra cost: `--carrier --telegram --google
--leaks --linkedin --face --reverse-image --ai-report`. Add only what the
question needs.

## 2. API key and cost

Lookups read `WHATSAPP_DATA_API_KEY`. If it is missing, the script says so.
Then tell the user to buy a prepaid credit pack at
<https://whatsapp.checkleaked.cc/pricing> (the key comes by e-mail) and to set it
in the environment. A RapidAPI key works only on RapidAPI's own host, not here.
Never ask the user to paste the key into the chat if the environment can be
configured instead, never print it, and never write it into files you create.

<!-- buy:start -->
**You can buy for the user, who only pays.** When there is no key, or its
requests ran out, offer it instead of stopping:

1. `python3 scripts/buy.py plans` (free): packs and prices. Tell the user how
   many requests the task needs, the smallest pack that covers it, its price
   and that it is a one-time payment. Order only after they say yes.
2. `python3 scripts/buy.py order 10000 --email THEIR_EMAIL` (`--pay-with crypto`
   if they prefer; `--top-up` adds to the key in use). Ask for their email,
   never guess it: the key is sent there too. If `amount` is not the price they
   agreed to, ask again. Give them `payUrl` and the amount. They pay on that
   page; never ask for card, PayPal or wallet details and never pay for them.
3. `python3 scripts/buy.py wait`: exit 3 means not paid yet, run it again. Once
   paid, the key is saved in a private file of the user's computer, where
   `whatsapp-data.py` finds it. Go on with the task.

Never order twice for the same task: `order` gives back the one already open,
and `wait` looks at every open one.
Needs outbound HTTPS to `whatsapp-sub.checkleaked.com`. Refunds, a lost key or
a payment `under_review`: support@whatsapp.checkleaked.cc.
<!-- buy:end -->

Every completed lookup uses credits; errors (invalid number, rate limit,
timeouts) do not. Prefer `bulk-db` over many single calls, and `cached` over
`lookup` when fresh data is not needed. Before a task that makes more than ~10
calls or uses `--ai-report`/`--face`/`--leaks` on many numbers, say how many
calls you will make and confirm with the user. Keys allow 2 to 4 requests per
second: do not run calls in parallel, and on a 429 wait for the Retry-After
time instead of looping.

## 3. Rules for handling results

- **Authorization.** Use it for numbers the user owns, their customers and
  leads, numbers that contacted them, businesses, or an investigation they are
  authorized to do. Do not help locate, watch or profile a private person
  (an ex, a coworker, a stranger), collect personal numbers in bulk for
  unsolicited messages, or feed results into employment, credit, housing or
  insurance decisions (the Terms forbid it). Decline and say why. Numbers
  whose owners opted out return no data; do not try to work around that.
- **Personal data.** Report only what answers the question. Do not repeat the
  about text, picture or change history of a private person unless the user
  needs it for a legitimate purpose they stated.
- **AI estimates are guesses.** Face analysis (age, gender, attributes) and AI
  reports are model estimates, never identity. Ethnicity estimates are removed
  from output by default; do not infer or state ethnicity, religion, health or
  sexual orientation.
- **No accusations.** `isBanned`, spam reports, breach hits and web mentions
  are signals. Say "the number appears in…", never "this person is a scammer".
- **Breach data.** Passwords and hashes come masked. Pass `--reveal` only
  when the user explicitly asks about their own number.
- **Big results.** Lists are cut to 50 items (`_truncated` says how many
  exist). Use `--max-rows N` or `--out results.json` and summarize from the file.
- **Not on WhatsApp** is an answer, not an error: `exists: false` (code
  `NUMBER_NOT_FOUND`). A `cached` miss is `NOT_IN_DATABASE`: use `lookup`.

## 4. Report back

Summarize, don't dump JSON:

1. Verdict per number: on WhatsApp or not, personal or business, verified badge.
2. Only the profile fields that answer the question (business name, category,
   website for leads; carrier and country for a scam check).
3. For lists: counts (total, on WhatsApp, not, invalid) and the output file.
4. Source and date: "WhatsApp Data API, checked 2026-12-01" (`date` field).
5. A next step: block/report a suspicious number, remove dead numbers from the
   list, or `--business` / `details --history` for more context.

Recipes: [references/workflows.md](references/workflows.md). Every route,
parameter, error code and curl example: [references/api.md](references/api.md).

## 5. When the script cannot run

- `Could not reach whatsapp-proxy.checkleaked.cc`: the sandbox blocks the
  network. On Claude.ai add `whatsapp-proxy.checkleaked.cc` to the allowed
  domains (Settings > Capabilities > code execution). Elsewhere, ask the user
  to allow outbound HTTPS, or use the WhatsApp Data MCP server if it is
  connected (`https://whatsapp-mcp.checkleaked.com/mcp`, same key in the
  `x-rapidapi-key` header; tools are named `whatsapp_*`).
- No Python: call the API with `curl`, as shown in [references/api.md](references/api.md).
- No key, but an agent with an x402 wallet: the API also sells single calls
  for USDC on Base (`pricing` shows how). This script does not sign payments.
