---
name: whatsapp-data-connector
description: Check whether phone numbers are registered on WhatsApp and read their public WhatsApp profile (display name, about text, profile picture, business profile), clean phone lists in bulk, search a 100M+ record database of WhatsApp profiles and businesses (by country, category, e-mail, website or map radius), and add phone OSINT (carrier, Telegram, web mentions, known data breaches) with the WhatsApp Data connector tools (whatsapp_*). Use when the user asks "is this number on WhatsApp?", wants to verify or clean a contact or lead list, checks who is behind a number that contacted them, or wants WhatsApp Business leads near a place or in a sector. The user signs in with an email.
license: MIT
metadata:
  author: whatsapp.checkleaked.cc
  version: "1.1.0"
  homepage: https://whatsapp.checkleaked.cc/docs
---

# WhatsApp Data API

This plugin connects the WhatsApp Data MCP server
(`https://whatsapp-mcp.checkleaked.com/connect`). Every lookup is a
`whatsapp_*` tool call on the account the user signed in with. Lookups never
message or notify the number.

Numbers go with the country code, in any format: `+55 11 98765-4321`,
`5511987654321`.

## 1. Pick the tool

| The user wants | Tool | Uses requests? |
| --- | --- | --- |
| Is the service up? | `whatsapp_system_status` | no |
| Which packs exist and what they cost | `whatsapp_plans` (works before the sign-in) | no |
| Buy a pack they chose, then check the payment | `whatsapp_buy_requests`, `whatsapp_purchase_status` | no |
| How many requests are left, and what they were used for | `whatsapp_usage` | no |
| "Is this number on WhatsApp?" + name, about, picture, business info | `whatsapp_number_lookup` | yes |
| Only whether it is registered (fast) | `whatsapp_number_simple_check` | yes |
| Clean a list: which numbers have WhatsApp | `whatsapp_bulk_check_db` (≤1,000, cheapest), then `whatsapp_bulk_check_live` (≤50, live) for numbers the database does not know | yes |
| Who is behind a number that contacted me | `whatsapp_number_lookup` with `includeCarrier`, then `whatsapp_osint_info`, `whatsapp_google_search` | yes |
| Carrier and line type | `whatsapp_carrier_lookup` | yes |
| Telegram account | `whatsapp_telegram_check` (≤20) | yes |
| Was this number in a data breach? | `whatsapp_leak_check` | yes |
| Profile picture | `whatsapp_profile_picture` | yes |
| Stored record and change history | `whatsapp_phone_details` with `includeHistory` | yes |
| WhatsApp Business leads by country, category, e-mail, website | `whatsapp_phone_search` | yes |
| Businesses near a place | `whatsapp_proximity_search` | yes |
| Businesses with an address | `whatsapp_business_address_search` | yes |
| Database size and country split | `whatsapp_phone_stats` | yes |

`whatsapp_number_lookup` options (`includeTelegram`, `includeCarrier`,
`includeGoogle`, `includeLeakCheckPro`, `linkedin`, `includeFaceAnalysis`,
`includeReverseImageSearch`, `includeFullAiReport`) each cost extra. Add only
what the question needs.

## 2. Sign-in and requests

- A tool that needs the sign-in makes the app show its "Connect" button. Tell
  the user to sign in with their email and the 6-digit code they receive.
- When a tool says the user has no requests, tell them. Do not start a
  purchase on your own. If they want more, call `whatsapp_plans`, agree on the
  pack and its price, and only then call `whatsapp_buy_requests`. It returns a
  link to our payment page, where the user pays.
- Never ask for a card, a password, a sign-in code or an API key in the chat.

## 3. Cost and pacing

Every completed lookup uses credits; errors (invalid number, rate limit,
timeouts) do not. Prefer `whatsapp_bulk_check_db` over many single lookups.
Before a task that makes more than ~10 calls, or uses face analysis, leak
check or AI report on many numbers, say how many calls you will make and
confirm with the user. Run calls one after another, not in parallel; on a
rate-limit answer, wait instead of retrying in a loop.

## 4. Rules for handling results

- **Authorization.** Use it for numbers the user owns, their customers and
  leads, numbers that contacted them, businesses, or an investigation they are
  authorized to do. Do not help locate, watch or profile a private person,
  collect personal numbers in bulk for unsolicited messages, or feed results
  into employment, credit, housing or insurance decisions (the Terms forbid
  it). Decline and say why. Numbers whose owners opted out return no data.
- **Personal data.** Report only what answers the question. Do not repeat the
  about text, picture or change history of a private person unless the user
  needs it for a purpose they stated.
- **AI estimates are guesses.** Face analysis and AI reports are model
  estimates, never identity. Do not state ethnicity, religion, health or
  sexual orientation, even if a field contains a guess.
- **No accusations.** Ban status, spam reports, breach hits and web mentions
  are signals. Say "the number appears in…", never "this person is a scammer".
- **Breach data.** Do not repeat passwords or hashes unless the user asks
  about their own number.
- **Not on WhatsApp** is an answer (`exists: false`), not an error.

## 5. Report back

1. Verdict per number: on WhatsApp or not, personal or business, verified badge.
2. Only the profile fields that answer the question.
3. For lists: counts (total, on WhatsApp, not, invalid), not every number.
4. Source and date: "WhatsApp Data API, checked <date>".
5. A next step: block or report a suspicious number, remove dead numbers from
   the list, or a deeper lookup if the user needs it.
