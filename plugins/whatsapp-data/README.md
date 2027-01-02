# WhatsApp Data plugin

Connects Claude to the hosted WhatsApp Data MCP server
(`https://whatsapp-mcp.checkleaked.com/connect`) and adds a skill that tells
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

- **A sign-in.** The first lookup opens a sign-in page (OAuth 2.1 with PKCE).
  Type your email, then the 6-digit code that we send you. Claude never sees
  your API key, and there is no key to copy.
- **Prepaid requests.** Each completed lookup uses requests of the account you
  signed in with. Ask "how many requests do I have left?" to see the balance.
- No requests yet? Claude shows the packs with `whatsapp_plans`. If you choose
  one, `whatsapp_buy_requests` gives you a link to our payment page. Only you
  can pay, on that page. The plugin never moves money and never sees a card.

## Examples

- "Is +55 11 98765-4321 on WhatsApp? Is it a business account?"
- "Here are 200 phone numbers from my customer list. Which ones are not on
  WhatsApp?"
- "Find WhatsApp Business accounts of dentists within 5 km of the centre of
  Montevideo."

## Data handling

- The sign-in stores your email address and links it to your account and its
  requests.
- Phone numbers you look up are sent to the WhatsApp Data API
  (whatsapp.checkleaked.cc), which queries WhatsApp and its own database.
- Some tools also send the number, or its profile picture, to other services:
  search engines, Telegram, carrier and breach-index services, and AI models
  for the picture analysis and the report.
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
