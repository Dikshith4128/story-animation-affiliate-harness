# Blender MCP Setup

The Blender MCP server (`mcp-for-blender`) is registered with Claude Code. One manual step remains: installing the Blender add-on that opens the socket Blender-side.

## Already done (automatic)
- `uv` / `uvx` installed
- `claude mcp add blender -- uvx mcp-for-blender` registered

## Manual step: install the Blender add-on

1. Open Blender 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`)
2. Go to **Edit → Preferences → Add-ons**
3. Click **Get Extensions** (top-right) and search for **"MCP for Blender"**
   - If not listed in the extension marketplace, install from the GitHub release:
     - Download the latest `.zip` from https://github.com/ahujasid/mcp-for-blender/releases
     - In Blender: Edit → Preferences → Add-ons → Install from Disk → select the `.zip`
4. Enable the add-on (tick the checkbox)
5. In Blender's **sidebar** (press N), find the **MCP** tab and click **Connect**
6. The status should show "Connected" with the socket address (default: `localhost:9876`)

## Verify it works

After the add-on is running in Blender, restart Claude Code (or start a new session). The MCP tools from `blender` should appear. You can test with:
- Ask Claude: "List all objects in the Blender scene"
- Ask Claude: "Create a simple cube and render it"

## Security note

The add-on socket has no authentication — anyone who can reach the port can run Python in Blender. Keep it on localhost. An optional safe mode is available in the add-on preferences.
