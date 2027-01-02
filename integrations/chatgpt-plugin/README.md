# ChatGPT / Codex plugin (skills only)

`plugin.json` (Agent Plugins 1.0.0 manifest with the `com.openai` listing) and
`assets/` for the ChatGPT Directory. CI builds the upload package from these
files plus `skills/whatsapp-data/` (minus the buying part, `without_buying.py`) and publishes it as
[whatsapp-data-chatgpt-plugin.zip](https://github.com/eduair94/whatsapp-mcp-server/releases/download/skill/whatsapp-data-chatgpt-plugin.zip)
on the `skill` release.

## Why skills only, without the MCP server

The server has an address with OAuth sign-in
(`https://whatsapp-mcp.checkleaked.com/connect`), and anyone can add it to
ChatGPT on the web as a custom MCP server. It is not in this package, because
the directory rules
(<https://developers.openai.com/apps-sdk/app-submission-guidelines>, read on
2027-01-02) do not admit it as it is:

- Rule 5.1: a listed plugin may not sell digital products, tokens or credits,
  show plans, or link to a checkout. The server sells prepaid requests.
- Rule 1.4: the reviewer needs a login and a password with no extra step. The
  server signs people in with a code sent by email.

Rule 3.5b also refuses plugins that are mainly "unofficial connectors to
third-party services". This service is independent of WhatsApp, so the rule can
stop this skills-only package too. Say so to the reviewer if they ask.

## Submit

1. platform.openai.com/plugins → Upload new or existing plugin → pick the
   verified developer identity → upload the zip.
2. Fix any Metadata & Skills findings, re-upload.
3. Submit, complete the policy attestations. Feedback arrives by e-mail.

Users then set `WHATSAPP_DATA_API_KEY` where the skill runs. ChatGPT's code
sandbox must be able to reach `whatsapp-proxy.checkleaked.cc`; Codex runs the
script on the user's machine.
