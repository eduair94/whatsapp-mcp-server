# WhatsApp Data MCP Server

Hosted [Model Context Protocol](https://modelcontextprotocol.io) server for the
[WhatsApp Data API](https://whatsapp.checkleaked.cc) by CheckLeaked. It gives AI assistants and agents read-only tools
to check whether a phone number is on WhatsApp, read its public profile (display name, about text, profile picture,
business profile), run bulk checks, search a database of WhatsApp business and profile records, and add phone OSINT
enrichments (carrier, Telegram, Google results, data-breach check, AI face analysis).

- **Hosted:** nothing to install. Point your MCP client at the URL below.
- **Or on your machine:** `npx -y whatsapp-data-sdk mcp`, or `uvx whatsapp-data-sdk mcp`. See [Local server](#local-server-npx-or-uvx).
- **Two ways to pay:** a prepaid API key, or no account at all with [x402](https://www.x402.org) pay-per-call in USDC on Base.
- **Read-only:** no messages are sent and nothing is written. Looking up a number does not notify its owner.
- **Agent Skill:** [`skills/whatsapp-data`](skills/whatsapp-data) gives Claude, ChatGPT / Codex, Gemini CLI, Cursor and
  Copilot the same lookups through a dependency-free Python script. See [Agent Skill](#agent-skill-claude-chatgpt--codex-gemini-cli-cursor).
- **Official MCP Registry:** listed as [`com.checkleaked/whatsapp-data`](https://registry.modelcontextprotocol.io/v0.1/servers?search=com.checkleaked/whatsapp-data).

This repository holds the documentation, client configuration examples, the registry manifest
([`server.json`](server.json)) and the Agent Skill. The server itself runs as a hosted service; its source code is not published here.

## Contents

- [Endpoints](#endpoints)
- [Authentication](#authentication)
- [Tools](#tools)
- [Client setup](#client-setup)
- [Local server](#local-server-npx-or-uvx)
- [Agent Skill](#agent-skill-claude-chatgpt--codex-gemini-cli-cursor)
- [Paying per call with x402](#paying-per-call-with-x402)
- [Try it with curl](#try-it-with-curl)
- [Example prompts](#example-prompts)
- [Privacy, opt-out and acceptable use](#privacy-opt-out-and-acceptable-use)
- [Links](#links)

## Endpoints

| Transport | URL |
| --- | --- |
| Streamable HTTP (stateless, recommended) | `https://whatsapp-mcp.checkleaked.com/mcp` |
| Streamable HTTP with sign-in (Claude, ChatGPT and programs on your computer) | `https://whatsapp-mcp.checkleaked.com/connect` |
| SSE (legacy clients) | `https://whatsapp-mcp.checkleaked.com/sse` |

Plain HTTP helpers on the same host:

| Path | What it returns |
| --- | --- |
| [`GET /health`](https://whatsapp-mcp.checkleaked.com/health) | Liveness, server version, tool count, x402 status |
| [`GET /pricing`](https://whatsapp-mcp.checkleaked.com/pricing) | Live x402 price list (JSON) |
| [`GET /`](https://whatsapp-mcp.checkleaked.com/) | Service description |

## Authentication

The server picks the payment mode per connection, from the headers your client sends.

### Option 1: API key (best for chat apps and volume)

Send your key in the `x-rapidapi-key` header (`Authorization: Bearer <key>` also works). Keys are prepaid credit
packs from [whatsapp.checkleaked.cc/pricing](https://whatsapp.checkleaked.cc/pricing). Calls draw from the key's
quota under the same rules as the REST API: only completed lookups count, and errors (invalid input, rate limits,
timeouts, server errors) never do. See the [API docs](https://whatsapp.checkleaked.cc/docs) for quotas and rate limits.

With a key you get the 18 data tools and `whatsapp_usage`, and never see x402.

### Option 2: Sign in with your email (for apps that cannot send a header)

Use `https://whatsapp-mcp.checkleaked.com/connect`. The app opens a sign-in page (OAuth 2.1 with PKCE). Type the email of
your purchase, then the 6-digit code that we send you.
You can also paste a key that you already have.

The app never sees your API key. Calls draw from that key's quota, under the rules of option 1. The sign-in accepts Claude, ChatGPT and
programs on your own computer.

### Option 3: x402 pay-per-call (no account, for agents)

Connect **without** a key. Listing tools is free, and so are `whatsapp_system_status` and `whatsapp_pricing`. Every
other tool call is paid in USDC on Base (`eip155:8453`) with the x402 v2 MCP transport:

1. The agent calls a tool with no payment. The result is `isError: true` with an x402 `PaymentRequired` object in
   `structuredContent` (also JSON-encoded in `content[0].text`): price, asset, network and recipient.
2. The agent signs an EIP-3009 USDC authorization and repeats the call with it in `params._meta["x402/payment"]`.
3. The server verifies the payment, runs the tool, settles on-chain and returns the answer with the receipt
   (transaction hash) in `result._meta["x402/payment-response"]`.

**You pay only for answers.** Settlement happens only when the call returns a definitive result (found, not on
WhatsApp, no picture, no results). Invalid input, rate limits, timeouts and server errors are never charged, and one
signed payment buys exactly one answer.

Chat apps such as Claude Desktop, Cursor and VS Code cannot sign x402 payments, so use an API key there. x402 is for
agents built with an x402 client (see [below](#paying-per-call-with-x402)).

## Tools

Prices are the x402 per-call prices in USD, settled in USDC. With an API key, calls use your key's quota instead.
The live list is always available from the free `whatsapp_pricing` tool or [`/pricing`](https://whatsapp-mcp.checkleaked.com/pricing).

### Number lookups

| Tool | What it does | x402 price |
| --- | --- | --- |
| `whatsapp_number_lookup` | Full lookup: registration, display name, about text, business profile and picture history, with optional Telegram, carrier, Google, leak check, LinkedIn match, AI face analysis, reverse image search and AI report | $0.02, plus enrichments (below) |
| `whatsapp_number_simple_check` | Fast check of whether a number is registered on WhatsApp, without profile data | $0.01 |
| `whatsapp_osint_info` | Registration status, device information and business profile through a second detection method | $0.02 |

`whatsapp_number_lookup` enrichment surcharges: `includeTelegram` +$0.005, `includeCarrier` +$0.005,
`includeGoogle` +$0.01, `includeFaceAnalysis` +$0.03, `includeReverseImageSearch` +$0.03,
`includeLeakCheckPro` +$0.03, `includeFullAiReport` +$0.05.

### Bulk checks

| Tool | What it does | x402 price |
| --- | --- | --- |
| `whatsapp_bulk_check_live` | Live registration check of up to 50 numbers, with ban status and business info | $0.01 per number |
| `whatsapp_bulk_check_db` | Checks up to 1,000 numbers against the database, without live WhatsApp queries | $0.002 per number (min $0.01) |

### Database search

| Tool | What it does | x402 price |
| --- | --- | --- |
| `whatsapp_phone_details` | Stored record for one number, optionally with its modification history | $0.01 |
| `whatsapp_phone_pagination` | Browse the database by date or number, with text, country and date-range filters | $0.01 |
| `whatsapp_phone_search` | Advanced search by country, business status, username, email, website, address, categories, profile picture, dates and face-analysis attributes | $0.01 |
| `whatsapp_phone_stats` | Aggregate statistics: total records, country distribution, business vs personal accounts | $0.01 |
| `whatsapp_business_address_search` | WhatsApp Business accounts with a registered address, including description, categories, email and website | $0.01 |
| `whatsapp_proximity_search` | WhatsApp Business accounts within a radius (km) of a latitude/longitude | $0.01 |

### Enrichment and OSINT

| Tool | What it does | x402 price |
| --- | --- | --- |
| `whatsapp_profile_picture` | Current profile picture: a URL with an API key, the image itself in x402 mode | $0.02 |
| `whatsapp_carrier_lookup` | Carrier/operator, line type and country | $0.01 |
| `whatsapp_telegram_check` | Telegram registration and available profile data for up to 20 numbers | $0.01 per number |
| `whatsapp_google_search` | Public web results that mention the number | $0.02 |
| `whatsapp_face_analysis` | AI estimate of age, gender and visible attributes from the stored profile picture | $0.05 |
| `whatsapp_leak_check` | Known data breaches that contain the number, with sources and exposed data types | $0.05 |

### System

| Tool | What it does | x402 price |
| --- | --- | --- |
| `whatsapp_system_status` | Service health: availability, working instances and error rates | Free |
| `whatsapp_pricing` | The live x402 price list and how payment works (keyless connections only) | Free |
| `whatsapp_usage` | Balance of your key, its end date, how long it lasts at your pace, and what you asked per day (connections with a key only) | Free |

Phone numbers go in international format with the country code, for example `+1 202 555 0143` or `12025550143`.

## Client setup

### Claude.ai, Claude Desktop and ChatGPT (sign in, no key)

Add a connector with this address, then sign in with the email of your purchase:

```text
https://whatsapp-mcp.checkleaked.com/connect
```

- Claude: open Connectors, select Add, then Add custom connector. On a Team or Enterprise plan, an owner adds it first in
  Organization settings > Connectors. See the
  [Claude guide](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp).
- ChatGPT on the web: open Plugins, select the plus button, then Add custom MCP server. OpenAI lists this for Business,
  Enterprise and Edu plans. See the
  [ChatGPT guide](https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta).

### Clients that send a key

Replace `YOUR_API_KEY` with your key from [whatsapp.checkleaked.cc/pricing](https://whatsapp.checkleaked.cc/pricing).
Keep keys out of files you commit.

### Claude Code

```bash
claude mcp add --transport http whatsapp-data https://whatsapp-mcp.checkleaked.com/mcp \
  --header "x-rapidapi-key: YOUR_API_KEY"
```

Add `--scope user` to make it available in every project. Check it with `claude mcp list` or `/mcp`.

### Claude Desktop

Claude Desktop's JSON config starts local servers, so use the [local command](#local-server-npx-or-uvx) (needs Node.js). Edit `claude_desktop_config.json`
(macOS: `~/Library/Application Support/Claude/`, Windows: `%APPDATA%\Claude\`):

```json
{
  "mcpServers": {
    "whatsapp-data": {
      "command": "npx",
      "args": ["-y", "whatsapp-data-sdk", "mcp"],
      "env": {
        "WHATSAPP_API_KEY": "YOUR_API_KEY"
      }
    }
  }
}
```

Restart Claude Desktop after saving. On Windows, if it cannot start `npx`, use `"command": "cmd"` with
`"args": ["/c", "npx", "-y", "whatsapp-data-sdk", "mcp"]`.

### Cursor

`~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project):

```json
{
  "mcpServers": {
    "whatsapp-data": {
      "url": "https://whatsapp-mcp.checkleaked.com/mcp",
      "headers": {
        "x-rapidapi-key": "YOUR_API_KEY"
      }
    }
  }
}
```

### VS Code (GitHub Copilot)

`.vscode/mcp.json`. VS Code asks for the key once and stores it securely:

```json
{
  "inputs": [
    {
      "type": "promptString",
      "id": "whatsapp-api-key",
      "description": "WhatsApp Data API key",
      "password": true
    }
  ],
  "servers": {
    "whatsapp-data": {
      "type": "http",
      "url": "https://whatsapp-mcp.checkleaked.com/mcp",
      "headers": {
        "x-rapidapi-key": "${input:whatsapp-api-key}"
      }
    }
  }
}
```

### Local server (npx or uvx)

For apps that start a command instead of opening an address. Both read your key from `WHATSAPP_API_KEY` and pass every
message on to the hosted server, so new tools appear without an update.

```bash
npx -y whatsapp-data-sdk mcp      # Node.js 18 or later
uvx whatsapp-data-sdk mcp         # Python 3.8 or later
```

```bash
claude mcp add whatsapp-data -e WHATSAPP_API_KEY=YOUR_API_KEY -- npx -y whatsapp-data-sdk mcp
```

The same packages print the balance and usage of your key, free: `npx -y whatsapp-data-sdk usage`. They are also the API
clients for [TypeScript](https://www.npmjs.com/package/whatsapp-data-sdk) and [Python](https://pypi.org/project/whatsapp-data-sdk/).

### Other clients

Any client that supports Streamable HTTP (or SSE) with a custom header works: use the endpoint URL and send
`x-rapidapi-key: YOUR_API_KEY`. A client that cannot send headers connects in x402 mode, where only the free tools
answer without payment.

## Agent Skill (Claude, ChatGPT / Codex, Gemini CLI, Cursor)

[`skills/whatsapp-data`](skills/whatsapp-data) is an [Agent Skill](https://agentskills.io): a `SKILL.md` that tells the
assistant when and how to check numbers, plus `scripts/whatsapp-data.py` (Python 3.8+, standard library only). It calls
the REST API directly. Use it instead of the MCP server when your client runs skills but not MCP, or next to it when you
want the assistant to follow a set workflow (database check before live check, breach passwords masked, confirmation
before many paid calls, no lookups of private people without a reason).

| Client | Install |
| --- | --- |
| Claude Code | `/plugin install whatsapp-data --marketplace eduair94/whatsapp-mcp-server` (or `/plugin marketplace add eduair94/whatsapp-mcp-server`, then `/plugin install whatsapp-data@whatsapp-data`) |
| Claude.ai / Claude Desktop | Download [whatsapp-data-skill.zip](https://github.com/eduair94/whatsapp-mcp-server/releases/download/skill/whatsapp-data-skill.zip), then Settings > Capabilities > Skills > Upload. Allow `whatsapp-proxy.checkleaked.cc` in the code-execution network settings |
| Codex, Gemini CLI, Cursor, Copilot, OpenCode and other skill-aware agents | `npx skills add eduair94/whatsapp-mcp-server` |
| ChatGPT | Upload the same zip where your workspace offers Skills. Its sandbox must reach `whatsapp-proxy.checkleaked.cc`; if it cannot, add the MCP server (`https://whatsapp-mcp.checkleaked.com/mcp`) as a connector instead |
| Claude API (Skills API) | Upload the zip with `POST /v1/skills` and attach it to the code-execution container |

Then set your key where the agent runs (`status` and `pricing` work without it):

```bash
export WHATSAPP_DATA_API_KEY=YOUR_API_KEY   # https://whatsapp.checkleaked.cc/pricing
```

No key yet? The assistant can buy one for you: it shows the packs and prices (`scripts/buy.py plans`), opens the order you
agreed to and gives you the payment page (PayPal, card or crypto). You only pay; the key is saved in a private file on your
computer (`~/.config/whatsapp-data/credentials.json`) and the task goes on. One-time payment, nothing renews by itself.

The script also works on its own, in CI or cron:

```bash
python3 skills/whatsapp-data/scripts/whatsapp-data.py status                          # free
python3 skills/whatsapp-data/scripts/whatsapp-data.py lookup +12025550143 --carrier    # key
python3 skills/whatsapp-data/scripts/whatsapp-data.py bulk-db --file numbers.txt --out result.json
python3 skills/whatsapp-data/scripts/whatsapp-data.py --help
```

Output is JSON. Breach passwords and hashes are masked and AI ethnicity estimates are removed unless you pass
`--reveal`. Exit code 2 means the API refused the call, 1 a usage or network error.

## Paying per call with x402

Any x402 v2 MCP client works, for example [`@x402/mcp`](https://www.npmjs.com/package/@x402/mcp) in TypeScript.
The payer needs a wallet holding USDC on Base.

```typescript
import { createx402MCPClient } from '@x402/mcp'
import { ExactEvmScheme } from '@x402/evm/exact/client'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import { privateKeyToAccount } from 'viem/accounts'

const client = createx402MCPClient({
  name: 'my-agent',
  version: '1.0.0',
  schemes: [
    {
      network: 'eip155:8453', // Base mainnet
      client: new ExactEvmScheme(privateKeyToAccount(process.env.PAYER_PRIVATE_KEY as `0x${string}`)),
    },
  ],
  autoPayment: true,
})

await client.connect(new StreamableHTTPClientTransport(new URL('https://whatsapp-mcp.checkleaked.com/mcp')))

const result = await client.callTool('whatsapp_number_simple_check', { phoneNumber: '+12025550143' })
console.log(result.content, result.paymentResponse?.transaction)
```

Call `whatsapp_pricing` first to budget a task. Prepaid API keys are cheaper at volume.

## Try it with curl

List the tools (no key needed):

```bash
curl -s https://whatsapp-mcp.checkleaked.com/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

Call a tool with your key:

```bash
curl -s https://whatsapp-mcp.checkleaked.com/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H "x-rapidapi-key: $WHATSAPP_API_KEY" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"whatsapp_number_simple_check","arguments":{"phoneNumber":"+12025550143"}}}'
```

## Example prompts

- "Is +1 202 555 0143 on WhatsApp? If it is, show the public profile and whether it is a business account."
- "Check these 30 numbers live on WhatsApp and give me a table of which ones are registered."
- "Find WhatsApp Business accounts within 5 km of 40.7128, -74.0060 and list their categories and websites."
- "Which carrier does this number use, and does it appear in any known data breach?"
- "How many records does the database hold per country?"

## Privacy, opt-out and acceptable use

- WhatsApp profile fields are what the number's owner makes visible on WhatsApp. Picture and about text come back
  empty when the owner has restricted them in WhatsApp's privacy settings.
- Phone number owners can hide their data from every channel and block future lookups at
  [whatsapp.checkleaked.cc/opt-out](https://whatsapp.checkleaked.cc/opt-out). Opted-out numbers return no data.
- You need a lawful basis (and the person's consent where the law requires it) for every lookup. Do not use results
  for stalking, harassment, discrimination, unsolicited marketing or eligibility decisions (employment, credit,
  housing, insurance). See the [Terms](https://whatsapp.checkleaked.cc/terms) and
  [Privacy Policy](https://whatsapp.checkleaked.cc/privacy).

WhatsApp is a trademark of WhatsApp LLC. This service is independent and is not affiliated with, endorsed by or
sponsored by WhatsApp LLC or Meta Platforms, Inc.

## Links

- Website: [whatsapp.checkleaked.cc](https://whatsapp.checkleaked.cc)
- API docs: [whatsapp.checkleaked.cc/docs](https://whatsapp.checkleaked.cc/docs)
- Pricing and API keys: [whatsapp.checkleaked.cc/pricing](https://whatsapp.checkleaked.cc/pricing)
- API status: [whatsapp.checkleaked.cc/api-status](https://whatsapp.checkleaked.cc/api-status)
- Changelog: [whatsapp.checkleaked.cc/changelog](https://whatsapp.checkleaked.cc/changelog)
- For LLMs: [whatsapp.checkleaked.cc/llms.txt](https://whatsapp.checkleaked.cc/llms.txt)
- MCP Registry entry: [`com.checkleaked/whatsapp-data`](https://registry.modelcontextprotocol.io/v0.1/servers?search=com.checkleaked/whatsapp-data)

Questions or problems with the MCP server: open an issue in this repository.

## License

The documentation and examples in this repository are released under the [MIT License](LICENSE). The hosted service
is governed by its [Terms of Service](https://whatsapp.checkleaked.cc/terms).
