# WhatsApp Data plugin

Connects Claude to the hosted WhatsApp Data MCP server
(`https://whatsapp-mcp.checkleaked.com/mcp`) and adds a skill that tells
Claude which tool to use, how to keep costs down and how to handle personal
data.

## What it does

- Checks whether phone numbers are registered on WhatsApp, one at a time or
  in bulk (up to 1,000 per database call, 50 per live call).
- Reads the public WhatsApp profile: display name, about text, profile
  picture, business profile (category, website, e-mail, address).
- Searches a database of 100M+ WhatsApp profile and business records by
  country, category, e-mail, website, address or map radius.
- Adds phone enrichment: carrier and line type, Telegram account, public web
  mentions, known data breaches.

The service is read-only: it sends no messages and does not notify the
number's owner.

## What it needs

- `whatsapp_system_status` and `whatsapp_pricing` work without a key.
- Every other tool needs a prepaid WhatsApp Data API key from
  <https://whatsapp.checkleaked.cc/pricing>. Enter it as `api_key` when you
  enable the plugin; it is stored as a sensitive value and sent only to the
  MCP server in the `Authorization` header. Only completed lookups use
  credits.

## Data handling

- Phone numbers you look up are sent to the WhatsApp Data API
  (whatsapp.checkleaked.cc), which queries WhatsApp and its own database.
- The service stores looked-up WhatsApp profile records in its database and
  keeps per-key usage counts. See the
  [Privacy Policy](https://whatsapp.checkleaked.cc/privacy).
- Number owners can hide their data and block future lookups at
  <https://whatsapp.checkleaked.cc/opt-out>.
- You need a lawful basis for every lookup. The
  [Terms](https://whatsapp.checkleaked.cc/terms) forbid stalking, harassment,
  unsolicited marketing and eligibility decisions (employment, credit,
  housing, insurance).

## Links

- Docs: <https://whatsapp.checkleaked.cc/docs>
- MCP server docs and issues: <https://github.com/eduair94/whatsapp-mcp-server>
- Support: support@whatsapp.checkleaked.cc

WhatsApp is a trademark of WhatsApp LLC. This service is independent and is
not affiliated with, endorsed by or sponsored by WhatsApp LLC or Meta
Platforms, Inc.
