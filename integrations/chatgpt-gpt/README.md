# Custom GPT: WhatsApp Data

Files to build a ChatGPT Custom GPT that calls the WhatsApp Data API through
Actions. Works on any ChatGPT plan that can create GPTs; no review queue.

## Set it up (chatgpt.com/gpts/editor → Configure)

| Field | Value |
| --- | --- |
| Name | WhatsApp Number Checker (Data API) |
| Description | Check if numbers are on WhatsApp, read public profiles, clean lists, find WhatsApp Business leads. Needs a WhatsApp Data API key. |
| Instructions | Paste [`instructions.md`](instructions.md) |
| Conversation starters | "Is +1 202 555 0143 on WhatsApp?" · "Check which of these numbers have WhatsApp: …" · "Find WhatsApp Business dentists in Madrid with a website" · "Who is behind this number that texted me: …" |
| Capabilities | Web search off, Code Interpreter off, Image generation off |
| Actions → Create new action → Schema | Paste [`openapi-actions.json`](openapi-actions.json) (16 read-only operations) |
| Actions → Authentication | API Key, Auth Type **Custom**, header name `x-rapidapi-key`, value = your key from <https://whatsapp.checkleaked.cc/pricing> |
| Actions → Privacy policy | <https://whatsapp.checkleaked.cc/privacy> |
| Profile picture | `../../plugins/whatsapp-data/.claude-plugin/icon.png` |

The key in the Action is the GPT owner's key: every user of a public GPT
spends the owner's credits. Share the GPT as "Only me" or "Anyone with the
link" unless you want to pay for everyone's lookups.

To publish in the GPT Store the builder profile needs a verified domain
(Settings → Builder profile → verify `checkleaked.cc` with a DNS TXT record).

`/api-key-stats` and `/picture` are left out on purpose: the first echoes the
key, the second returns image bytes that Actions cannot show.
