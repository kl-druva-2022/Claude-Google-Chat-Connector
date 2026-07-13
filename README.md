# Google Chat Connector for Claude

Connect Claude to **Google Chat** to **review and search your direct messages
and spaces** — all **read-only** (nothing can post, edit, or delete).

There are two ways to do this. **We recommend the first.**

| | Recommended: Google's hosted connector | Alternative: this self-hosted connector |
| --- | --- | --- |
| Server-side keyword search (`is_unread()`, mentions, etc.) | ✅ Yes, as the authenticated user | ⚠️ Client-side substring scan only |
| Maintained by | Google | You |
| Runs | Nothing to host | A local Python process |
| Works on consumer (`@gmail.com`) accounts | ❌ Workspace only | ✅ (review tools; search is limited) |
| Customizable tool surface | ❌ Google's fixed set | ✅ Fully |

> **Why hosted?** True server-side search over Google Chat exists **only** in
> Google's hosted Chat MCP server — the Chat REST API has no full-text message
> search for end users. So if search matters to you, prefer the hosted connector.
> Use the self-hosted option when you want a curated/locked-down tool surface, or
> need the review tools on a non-Workspace account.

---

## Recommended: Google's hosted Chat connector

Google publishes an official, OAuth-secured remote MCP server for Chat at
`https://chatmcp.googleapis.com/mcp/v1`. You add it to Claude as a **custom
connector**. Full details in Google's guide,
[Configure the Chat MCP server](https://developers.google.com/workspace/chat/api/guides/configure-mcp-server).

### Step 1 — Google Cloud setup

In the [Google Cloud Console](https://console.cloud.google.com/):

1. **OAuth consent screen** — Google Auth Platform → *Branding*. Set the audience
   to **Internal** (recommended for a Workspace org) or **External**.
2. **Scopes** — add these read-only scopes:
   - `https://www.googleapis.com/auth/chat.spaces.readonly`
   - `https://www.googleapis.com/auth/chat.messages.readonly`
   - `https://www.googleapis.com/auth/chat.memberships.readonly`
   - `https://www.googleapis.com/auth/chat.users.readstate.readonly` (powers `is_unread()`)
3. **OAuth client** — Google Auth Platform → *Clients* → **Create client** →
   **Web application**. Under *Authorized redirect URIs* add:
   ```
   https://claude.ai/api/mcp/auth_callback
   ```
   Create it, then copy the **Client ID** and **Client Secret**.
4. **Enable the Chat API** — enable *Google Chat API*, then open its
   **Configuration**. Turn **off** "Enable interactive features" (the MCP server
   only reads/queries), and optionally set *Log errors to Logging*.

### Step 2 — Add the connector in Claude

In Claude (Pro/Max: **Settings → Connectors**; Team/Enterprise: **Organization
settings → Connectors**):

1. Click **+ Add custom connector**.
2. **Name:** `Google Chat`
3. **Remote MCP server URL:** `https://chatmcp.googleapis.com/mcp/v1`
4. Open **Advanced settings** and paste your **OAuth Client ID** and **Client
   Secret** from Step 1.
5. Save, then **Connect** and complete the Google sign-in / consent.

See Claude's help article
[Get started with custom connectors using remote MCP](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
for plan-specific menu paths.

### Using it

Ask Claude things like:

- "Search my Google Chat for unread messages about release notes."
- "Find Chat messages that mention me and contain a link."
- "Show my recent direct messages."

The hosted `search_messages` tool accepts Google Chat's search filter language:
free-text keywords, optionally combined with `AND` and operators such as
`is_unread()`, `has_link()`, `attachment:*`, `sender.name = "users/me"`, and
`annotations.user_mentions.user.name:"users/me"`. Results are permission-trimmed
to what you can see, across every space you belong to.

---

## Alternative: self-hosted connector (this repo)

A small local MCP server that exposes read-only Chat tools. Use it when you want
a curated tool surface or need the review tools on a non-Workspace account.
Keyword search here is a **client-side** scan (see the caveat below).

### Tools

| Tool | Description |
| --- | --- |
| `list_spaces` | List spaces you belong to (filter by `SPACE`, `GROUP_CHAT`, or `DIRECT_MESSAGE`). |
| `list_direct_messages` | Shortcut for your 1:1 DM conversations. |
| `get_space` | Details about a single space or DM. |
| `list_messages` | Read messages in a space/DM, newest-first, with an optional time window. |
| `get_message` | Fetch the full content of one message. |
| `list_members` | List members of a space. |
| `search_messages` | Client-side substring search across one space or all of them. |

> **Search caveat:** the Chat REST API has no server-side full-text search for
> end users, so `search_messages` scans recent messages (newest first) and
> matches text client-side. For real keyword search, use the hosted connector
> above. Narrow the scan with a `space` and/or a `start_time`/`end_time` window.

### Prerequisites

- Python 3.10+
- A Google account with Google Chat access
- A Google Cloud project

### 1. Enable the API and create OAuth credentials

1. Enable the **Google Chat API** in the [Google Cloud Console](https://console.cloud.google.com/).
2. Configure the **OAuth consent screen** and add yourself as a **test user** if
   the app is in "Testing".
3. Add these read-only **scopes**:
   - `https://www.googleapis.com/auth/chat.spaces.readonly`
   - `https://www.googleapis.com/auth/chat.messages.readonly`
   - `https://www.googleapis.com/auth/chat.memberships.readonly`
4. Create an **OAuth client ID** of type **Desktop app** and download the JSON,
   e.g. to `~/.google-chat/credentials.json`.

### 2. Install

Pick whichever fits your setup — all provide the `google-chat-connector` command:

```bash
# From a local checkout
git clone https://github.com/kl-druva-2022/google-chat-connector.git
cd google-chat-connector
pip install .

# Or straight from GitHub
pip install "git+https://github.com/kl-druva-2022/google-chat-connector.git"

# Or isolated in its own venv (recommended for a CLI)
pipx install "git+https://github.com/kl-druva-2022/google-chat-connector.git"
```

Verify it's installed and inspect the resolved configuration:

```bash
google-chat-connector version
google-chat-connector config     # prints non-secret settings; never leaks secrets
```

### 3. Authorize (one time)

```bash
export GOOGLE_CHAT_CREDENTIALS=~/.google-chat/credentials.json
export GOOGLE_CHAT_TOKEN=~/.google-chat/token.json

google-chat-connector authorize
```

A browser opens for sign-in; on success a refreshable `token.json` is written.

### 4. Add to Claude

**Claude Desktop** — edit `claude_desktop_config.json`:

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

If `google-chat-connector` isn't on Claude Desktop's `PATH`, use
`"command": "python", "args": ["-m", "google_chat_connector"]` instead.

**Claude Code**

```bash
claude mcp add google-chat \
  --env GOOGLE_CHAT_CREDENTIALS=/absolute/path/to/credentials.json \
  --env GOOGLE_CHAT_TOKEN=/absolute/path/to/token.json \
  -- google-chat-connector
```

---

## Configuration

The self-hosted connector is configured entirely through `GOOGLE_CHAT_*`
environment variables (set them in your shell, the Claude `env` block, or a
container's environment). Secrets can be a **file path** or **inline JSON** —
inline is handy for containers/hosted deploys where mounting a file is awkward.

| Variable | Default | Description |
| --- | --- | --- |
| `GOOGLE_CHAT_CREDENTIALS` | `credentials.json` | Path to the OAuth client secret JSON. |
| `GOOGLE_CHAT_CREDENTIALS_JSON` | — | The client secret JSON itself, inline (overrides the path). |
| `GOOGLE_CHAT_TOKEN` | `token.json` | Path to the cached user token JSON. |
| `GOOGLE_CHAT_TOKEN_JSON` | — | The token JSON itself, inline (read-only; not written back). |
| `GOOGLE_CHAT_SCOPES` | the 3 read-only scopes | Space-separated OAuth scopes. |
| `GOOGLE_CHAT_OAUTH_PORT` | `0` (auto) | Local port for the one-time consent flow. |
| `GOOGLE_CHAT_PAGE_SIZE` | `100` | Per-request Chat API page size. |
| `GOOGLE_CHAT_MAX_SCAN` | `1000` | Cap on messages scanned by `search_messages`. |
| `GOOGLE_CHAT_SERVER_NAME` | `google-chat` | MCP server name shown to clients. |

Run `google-chat-connector config` to print the resolved settings (secret
contents are never shown — only whether they're set and their source).

---

## Security & privacy

- All scopes are **read-only**; neither option can send or change messages.
- `credentials.json` / `token.json` are secrets — they are git-ignored, and the
  token file is written with `0600` permissions. Never commit them.

## Development

```bash
pip install -e ".[dev]"
pytest
```

`config.py` resolves all settings from the environment, and it plus
`formatting.py` hold the pure (network-free) helpers covered by the unit tests;
`chat_client.py` wraps the Chat REST API and `server.py` defines the MCP tools.

## License

MIT — see [LICENSE](LICENSE).
