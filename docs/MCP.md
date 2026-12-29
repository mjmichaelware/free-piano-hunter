# MCP server

```sh
.venv/bin/free-piano-hunter mcp
```

The server speaks MCP over stdio (JSON-RPC, newline-delimited). Tools:

| Tool | Purpose |
| --- | --- |
| `scan` | Run a scan. Optional `craigslist_only`, `near_misses`, `include_all`, `dry_run` |
| `list_candidates` | Read SQLite. Optional `status`, `limit` |
| `mark_listing` | Mark `key` as `match`, `possible`, `rejected`, or `near_miss` |
| `show_status` | Last run and database counts |

Set `FPH_CONFIG` to your local `config.toml` if the server does not start in the project directory.

## Cursor

`~/.cursor/mcp.json` or the project MCP config:

```json
{
  "mcpServers": {
    "free-piano-hunter": {
      "command": "/absolute/path/to/free-piano-hunter/.venv/bin/free-piano-hunter",
      "args": ["mcp"],
      "env": {
        "FPH_CONFIG": "/absolute/path/to/free-piano-hunter/config.toml"
      }
    }
  }
}
```

## Claude Desktop

`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, or `%APPDATA%\Claude\claude_desktop_config.json` on Windows:

```json
{
  "mcpServers": {
    "free-piano-hunter": {
      "command": "/absolute/path/to/free-piano-hunter/.venv/bin/free-piano-hunter",
      "args": ["mcp"],
      "env": {
        "FPH_CONFIG": "/absolute/path/to/free-piano-hunter/config.toml"
      }
    }
  }
}
```

## VS Code / GitHub Copilot

`.vscode/mcp.json`:

```json
{
  "servers": {
    "free-piano-hunter": {
      "type": "stdio",
      "command": "${workspaceFolder}/.venv/bin/free-piano-hunter",
      "args": ["mcp"],
      "env": {
        "FPH_CONFIG": "${workspaceFolder}/config.toml"
      }
    }
  }
}
```

## Continue

`~/.continue/config.json`:

```json
{
  "mcpServers": [
    {
      "name": "free-piano-hunter",
      "command": "/absolute/path/to/free-piano-hunter/.venv/bin/free-piano-hunter",
      "args": ["mcp"],
      "env": {
        "FPH_CONFIG": "/absolute/path/to/free-piano-hunter/config.toml"
      }
    }
  ]
}
```
