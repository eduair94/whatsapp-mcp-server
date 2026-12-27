# ChatGPT / Codex plugin (skills only)

`plugin.json` (Agent Plugins 1.0.0 manifest with the `com.openai` listing) and
`assets/` for the ChatGPT Directory. CI builds the upload package from these
files plus `skills/whatsapp-data/` (minus the buying part, `without_buying.py`) and publishes it as
[whatsapp-data-chatgpt-plugin.zip](https://github.com/eduair94/whatsapp-mcp-server/releases/download/skill/whatsapp-data-chatgpt-plugin.zip)
on the `skill` release.

## Why skills only, without the MCP server

The ChatGPT Directory accepts MCP servers with no authentication or with
OAuth. It refuses API-key and custom-header authentication and rejects
non-empty `headers` in the MCP config. The hosted server
(`https://whatsapp-mcp.checkleaked.com/mcp`) authenticates with an
`x-rapidapi-key` header, or with x402 payments that ChatGPT cannot sign, so it
cannot be listed until the server supports OAuth. A skills-only plugin needs
no domain verification, test cases or demo video.

## Submit

1. platform.openai.com/plugins → Upload new or existing plugin → pick the
   verified developer identity → upload the zip.
2. Fix any Metadata & Skills findings, re-upload.
3. Submit, complete the policy attestations. Feedback arrives by e-mail.

Users then set `WHATSAPP_DATA_API_KEY` where the skill runs. ChatGPT's code
sandbox must be able to reach `whatsapp-proxy.checkleaked.cc`; Codex runs the
script on the user's machine.
