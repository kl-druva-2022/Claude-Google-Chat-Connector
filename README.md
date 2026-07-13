# Google Chat Connector for Claude

A **Claude Connector** ([Model Context Protocol](https://modelcontextprotocol.io)
server) that lets Claude **review and search your Google Chat direct messages and
spaces**. It is strictly **read-only** — the connector can list and search your
conversations, but it cannot post, edit, or delete anything.

## What Claude can do with it

| Tool | Description |
| --- | --- |
| `list_spaces` | List spaces you belong to (filter by `SPACE`, `GROUP_CHAT`, or `DIRECT_MESSAGE`). |
| `list_direct_messages` | Shortcut for your 1:1 DM conversations. |
| `get_space` | Details about a single space or DM. |
| `list_messages` | Read messages in a space/DM, newest-first, with an optional time window. |
| `get_message` | Fetch the full content of one message. |
| `list_members` | List members of a space (handy for resolving who said what). |
| `search_messages` | **Server-side** keyword search across all your spaces/DMs, as the authenticated user. |
| `search_messages_local` | Client-side substring fallback for accounts that can't reach the hosted search. |

### Server-side search (`search_messages`)

The Google Chat **REST** API has no full-text message search for end users — it
can only filter by create time and thread. The real, permission-trimmed keyword
search that runs *as the authenticated user* lives in Google's **hosted Chat MCP
server** (`https://chatmcp.googleapis.com/mcp/v1`). This connector's
`search_messages` tool delegates to that server, forwarding your OAuth token, so
you get one connector with both curated review tools and true server-side search.

`query` is a Google Chat search filter: free-text keywords, optionally combined
with `AND` and operators such as:

| Operator | Meaning |
| --- | --- |
| `is_unread()` | Only unread messages |
| `has_link()` | Messages containing a link |
| `attachment:*` | Messages with attachments |
| `sender.name = "users/me"` | Messages you sent |
| `annotations.user_mentions.user.name:"users/me"` | Messages that mention you |

Examples: `tasks AND is_unread()`, `"quarterly planning"`, `budget AND has_link()`.

> **Fallback:** if your account can't use the hosted server (e.g. some consumer
> accounts), `search_messages_local` scans recent messages via REST and matches
> text client-side. Narrow it with a `space` and/or a `start_time`/`end_time`
> window.

> **Alternative:** you can also add Google's hosted Chat MCP server to Claude
> *directly* as a remote connector (URL `https://chatmcp.googleapis.com/mcp/v1`,
> OAuth) instead of using this tool. This connector wraps it so you don't have to
> manage a second connector, and so it sits alongside the curated review tools.

## Prerequisites

- Python 3.10+
- A Google account with access to Google Chat
- A Google Cloud project where you can enable APIs

## 1. Enable the API and create OAuth credentials

1. In the [Google Cloud Console](https://console.cloud.google.com/), create or
   select a project.
2. Enable the **Google Chat API**
   (APIs & Services → Library → "Google Chat API").
3. Configure the **OAuth consent screen** (External or Internal). Add your
   account as a **test user** if the app is in "Testing".
4. Add these **scopes** (all read-only). They match the scopes Google's hosted
   Chat MCP server uses, so one token serves both the REST tools and server-side
   search:
   - `https://www.googleapis.com/auth/chat.spaces.readonly`
   - `https://www.googleapis.com/auth/chat.messages.readonly`
   - `https://www.googleapis.com/auth/chat.memberships.readonly`
   - `https://www.googleapis.com/auth/chat.users.readstate.readonly` (powers `is_unread()`)
5. Create an **OAuth client ID** of type **Desktop app** and download the JSON.
   Save it somewhere safe, e.g. `~/.google-chat/credentials.json`.

## 2. Install

```bash
git clone <this-repo>
cd Claude-Google-Chat-Connector
pip install .
```

## 3. Authorize (one time)

Point the connector at your downloaded client secret and sign in:

```bash
export GOOGLE_CHAT_CREDENTIALS=~/.google-chat/credentials.json
export GOOGLE_CHAT_TOKEN=~/.google-chat/token.json

google-chat-connector authorize
```

A browser window opens for Google sign-in and consent. On success a
`token.json` is written to `GOOGLE_CHAT_TOKEN` and refreshed automatically from
then on.

> **Upgrading from an earlier version?** The read-state scope was added for
> server-side search. Delete your existing `token.json` and re-run `authorize`
> so the new scope is granted.

## 4. Add the connector to Claude

### Claude Desktop

Edit your `claude_desktop_config.json`
(Settings → Developer → Edit Config) and add:

```json
{
  "mcpServers": {
    "google-chat": {
      "command": "google-chat-connector",
      "env": {
        "GOOGLE_CHAT_CREDENTIALS": "/absolute/path/to/credentials.json",
        "GOOGLE_CHAT_TOKEN": "/absolute/path/to/token.json"
      }
    }
  }
}
```

If `google-chat-connector` isn't on Claude Desktop's `PATH`, use the Python
module form instead:

```json
{
  "mcpServers": {
    "google-chat": {
      "command": "python",
      "args": ["-m", "google_chat_connector"],
      "env": {
        "GOOGLE_CHAT_CREDENTIALS": "/absolute/path/to/credentials.json",
        "GOOGLE_CHAT_TOKEN": "/absolute/path/to/token.json"
      }
    }
  }
}
```

Restart Claude Desktop. The Google Chat tools will appear in the connector list.

### Claude Code

```bash
claude mcp add google-chat \
  --env GOOGLE_CHAT_CREDENTIALS=/absolute/path/to/credentials.json \
  --env GOOGLE_CHAT_TOKEN=/absolute/path/to/token.json \
  -- google-chat-connector
```

## Example prompts

- "List my Google Chat direct messages."
- "Show the last 10 messages in spaces/AAAAAAAAAAA."
- "Search my Chat for unread messages about release notes." → `search_messages("release notes AND is_unread()")`
- "Find messages that mention me and have a link." → `search_messages('has_link() AND annotations.user_mentions.user.name:"users/me"')`
- "Who's in the Engineering space?"

## Security & privacy

- All scopes are **read-only**; the connector cannot send or change messages.
- `credentials.json` and `token.json` are secrets — they are git-ignored and the
  token file is written with `0600` permissions. Never commit them.
- The connector only ever talks to Google's API and your local Claude client.

## Development

```bash
pip install -e ".[dev]"
pytest
```

`src/google_chat_connector/formatting.py` and the arg-builder in
`hosted_search.py` hold the pure (network-free) helpers covered by the unit
tests; `chat_client.py` wraps the Chat REST API, `hosted_search.py` is an MCP
client to Google's hosted search server, and `server.py` defines the MCP tools.

## License

MIT — see [LICENSE](LICENSE).
