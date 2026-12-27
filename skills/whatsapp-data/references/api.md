# WhatsApp Data API reference (for the skill)

Base URL: `https://whatsapp-proxy.checkleaked.cc` (override with `WHATSAPP_DATA_API_URL`).
Auth: header `x-rapidapi-key: YOUR_API_KEY` (a direct key from
https://whatsapp.checkleaked.cc/pricing). Full docs: https://whatsapp.checkleaked.cc/docs
and https://whatsapp-proxy.checkleaked.cc/docs.

Phone numbers: digits with country code (`5511987654321`); the script strips
spaces, dashes and `+`. 7 to 15 digits.

## Routes

| Script command | Route | Notes |
| --- | --- | --- |
| `status` | `GET /status` | Free. `{status, errorCount, totalSessions}` |
| `pricing` | `GET /x402/pricing` | Free. Per-route USD price and surcharges (x402 pay-per-call; key holders pay with credits instead) |
| `usage` | `GET /usage?days=30` | Free. Balance, end date, forecast, and requests per day and endpoint. It answers for an ended key too |
| `account` | `GET /api-key-stats` | Role, `requestRemaining`, `expiresAt`. The API echoes the key; the script drops it |
| `lookup N` | `GET /number/:n` | Live profile. Flags below. 404 + `exists:false` = not on WhatsApp |
| `lookup N --no-picture` | `GET /number/no_picture/:n` | Same without the picture fetch |
| `cached N` | `GET /number_cache/:n` | Stored record only. 404 `NOT_IN_DATABASE` = never seen |
| `check N` | `GET /number-simple/:n` | Fast registration check with basic profile |
| `osint N` | `GET /osint/info/:n` | `hasWhatsapp`, `isBanned`, second detection method |
| `carrier N` | `GET /carrier/:n` | Carrier, `lineType`, country, formats |
| `telegram N...` | `GET /telegram/check?phones=a,b` | ≤20 numbers. snake_case fields (`first_name`) |
| `google N` | `GET /google/check/:n` | Public web results |
| `leaks N` | `GET /leakcheck/:n?limit&offset` | `{found, result[]}`; each result has `source{name, breach_date}` and `fields` |
| `face N` | `GET /face-analysis/:n` | AI estimate from the stored picture |
| `picture N --save F` | `GET /picture/:n` | JPEG bytes; 404 = no picture |
| `bulk-live N...` | `POST /bulk_check` `{numbers, includeBusiness}` `?noBanStatus=1` | ≤50, live. Returns an array |
| `bulk-db N...` | `POST /phone-numbers/bulk-check` `{numbers:["+E164"], fullInfo}` | ≤1,000, database only. The script adds the `+` |
| `details N` | `GET /phone-numbers/:n?includeHistory=true` | Stored record + change history |
| `search` | `GET /phone-numbers/search` | Filters below; `{data:{docs, totalDocs, page, ...}}` |
| `browse` | `GET /phone-numbers?page&limit&search&country&dateFrom&dateTo` | |
| `stats` | `GET /phone-numbers/stats` | `total`, `last24Hours`, `topCountries` |
| `nearby LAT LON` | `GET /phone-numbers/proximity/search?latitude&longitude&radiusKm` | Businesses with a location |
| `addresses` | `GET /phone-numbers/business-address?page&limit` | Businesses with an address |

### `lookup` flags → query parameters

| Flag | Parameter | What it adds |
| --- | --- | --- |
| `--carrier` | `includeCarrier=1` | `carrierData` |
| `--telegram` | `telegram=1` | `telegram` |
| `--google` | `google=1` | web results |
| `--leaks` | `includeLeakCheckPro=1` | breach hits |
| `--linkedin` | `linkedin=1` | up to 3 LinkedIn matches |
| `--face` | `enableGeminiFaceAnalysis=1` | `faceAnalysis` |
| `--reverse-image` | `reverseImageSearch=1` | reverse image results |
| `--ai-report` | `fullAiReport=1` | AI report over every source (slow) |

Other documented parameters go through `call`, e.g.
`call GET number/5511987654321 --query 'includeDeviceCount=1&businessVerification=1'`.
`pricing` lists every parameter each route accepts.

### `search` filters

`--search` (text), `--country` (`countryCode`), `--business true|false`,
`--username`, `--email`, `--domain`, `--address`, `--categories a,b`,
`--has-pic true|false`, `--date-from/--date-to YYYY-MM-DD`, `--sort-by`,
`--sort-order asc|desc`, `--page`, `--limit`. More through
`--param key=value`: `hasUsername`, `hasWebsite`, `hasEmail`, `hasAddress`,
`categoriesMode` (`any|all`), `faceGender`, `faceMinAge`, `faceMaxAge`,
`faceHasGlasses`, `faceHasBeard`, `faceTags`, `hasFaceAnalysis`. No match =
404 with an empty page (the script returns it as a result).

## Errors

Errors are real HTTP status codes with `{error, code, message}`.

| HTTP | code | Meaning / what to do |
| --- | --- | --- |
| 400 | `INVALID_PHONE_NUMBER` | Fix the number (country code, 7-15 digits) |
| 401 | `KEY_REQUIRED` / `KEY_INVALID` | No key / unknown key. RapidAPI keys only work on `*.p.rapidapi.com` |
| 402 | | No key sent: the route is x402 pay-per-call. Set the key |
| 403 | | The key's plan does not include this route |
| 404 | `NUMBER_NOT_FOUND` | Not on WhatsApp: an answer (`exists:false`) |
| 404 | `NOT_IN_DATABASE` | `cached` miss: use `lookup` |
| 429 | | Rate limited. Honor `Retry-After`; keys allow 2 req/s (MEGA 4 req/s) |
| 5xx | | Temporary. Retry later, once |

Only completed lookups use credits. Errors never do.

## curl

```bash
curl -s https://whatsapp-proxy.checkleaked.cc/status
curl -s -H "x-rapidapi-key: YOUR_API_KEY" \
  "https://whatsapp-proxy.checkleaked.cc/number/5511987654321?includeCarrier=1"
curl -s -X POST -H "x-rapidapi-key: YOUR_API_KEY" -H "Content-Type: application/json" \
  -d '{"numbers":["+5511987654321","+12025550143"]}' \
  https://whatsapp-proxy.checkleaked.cc/phone-numbers/bulk-check
```

## SDKs and MCP

- npm `whatsapp-data-sdk`, PyPI `whatsapp-data-sdk`.
- Remote MCP server: `https://whatsapp-mcp.checkleaked.com/mcp` (Streamable
  HTTP; same key in `x-rapidapi-key` or `Authorization: Bearer`). Docs:
  https://github.com/eduair94/whatsapp-mcp-server
