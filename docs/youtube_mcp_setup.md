# YouTube MCP Server Setup

The [youtube-mcp-server](https://github.com/pauling-ai/youtube-mcp-server) provides ~40 MCP tools for the YouTube Data API v3, Analytics, and Reporting APIs.

## Prerequisites

- **uv** (or pip): `winget install astral-sh.uv`
- **YouTube Data API v3 key**: Google Cloud Console → APIs & Services → enable "YouTube Data API v3" → Credentials → API key

## Register with Claude Code

```bash
claude mcp add youtube -e YOUTUBE_API_KEY=<your-key> -- uvx youtube-mcp-server
```

Or if using pip instead of uvx:

```bash
pip install youtube-mcp-server
claude mcp add youtube -e YOUTUBE_API_KEY=<your-key> -- python -m youtube_mcp_server
```

## Verify

```bash
claude mcp list
```

You should see `youtube` in the list of configured MCP servers.

## What It Provides

- YouTube search (videos, channels, playlists)
- Video statistics and metadata
- Comment threads
- Channel analytics
- Reporting data
- Transcript access

## Environment Variable

The server reads `YOUTUBE_API_KEY` from the environment. You can also set it in the harness `.env` file — the `-e` flag on `claude mcp add` passes it to the server process.
