# dyson-mcp

MCP server to control a **Dyson Pure Hot+Cool** purifier heater (HP04 / HP07 / HP09 and related **HP-series** types) from chat clients. Uses [libdyson-neon](https://github.com/libdyson-wg/libdyson-neon) for Dyson cloud login and **local MQTT** on your LAN (same stack as the Home Assistant Dyson Local integration). There is **no cloud control fallback** if LAN MQTT fails.

## Requirements

- Python **3.11+**
- Dyson account (email + password) with OTP email verification
- Purifier on the same network as this server
- `MCP_AUTH_TOKEN` for HTTP mode

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
cp .env.example .env   # edit MCP_AUTH_TOKEN and optional DYSON_HOST
```

### macOS (Homebrew + LaunchAgent)

```bash
chmod +x mac-setup.sh login.sh call.sh run-mac.sh run.sh
./mac-setup.sh
# launchctl load -w ~/Library/LaunchAgents/com.noxhaven.dyson-mcp.plist
```

On macOS Sequoia and later, a LaunchAgent cannot talk to devices on your Wi-Fi until you grant **Local Network** permission. `mac-setup.sh` installs **Noxhaven Home MCP.app** in `~/Applications`. Open it once and click **Allow** if macOS asks, then reload the LaunchAgent:

```bash
open "$HOME/Applications/Noxhaven Home MCP.app"
launchctl kickstart -k "gui/$(id -u)/com.noxhaven.dyson-mcp"
```



## Sign in

```bash
./login.sh request you@example.com
# Export in the shell (do not put DYSON_PASSWORD / DYSON_OTP in .env — empty values override exports)
export DYSON_PASSWORD='your-dyson-password'
export DYSON_OTP='123456'
./login.sh verify
```

Or with the CLI directly (region **GB** by default):

```bash
dyson-mcp login request you@example.com
dyson-mcp login verify
```

Credentials and device local MQTT passwords are stored in `~/.config/dyson-mcp/auth.json` (mode `600`). Override with `DYSON_AUTH_FILE`. Secrets are never logged.

List saved devices (no LAN):

```bash
dyson-mcp devices
```

## LAN connection

1. Set `DYSON_HOST` to the purifier IP, **or**
2. Set `DYSON_HOST_LIVING_ROOM` (device name uppercased, non-alphanumerics → `_`), **or**
3. Rely on **mDNS** discovery (`_dyson_mqtt._tcp.local.`)

If connection fails, fix the IP or network — the server reports a clear error and does not use the cloud for control.

## Run

```bash
export MCP_AUTH_TOKEN='long-random-secret'
./run.sh
```

Defaults (overridable in `.env`):

| Variable | Default |
|----------|---------|
| `MCP_HOST` | `127.0.0.1` |
| `MCP_PORT` | `8001` |
| `MCP_HTTP_PATH` | `/mcp` |

MCP URL: `http://HOST:PORT/mcp` with header `Authorization: Bearer YOUR_TOKEN`.

Stdio: `dyson-mcp serve --transport stdio`

### Quick tool call

```bash
./call.sh --list
./call.sh list_devices
./call.sh get_status '{"device":"Living Room"}'
```

## MCP tools

List schemas from a running server: `./call.sh --list`

| Tool | Arguments |
|------|-----------|
| `list_devices` | _(none)_ |
| `get_status` | `device` (optional string) |
| `get_filter_life` | `device` (optional string) |
| `set_power` | `on` (bool), `device` (optional string) |
| `set_fan_speed` | `speed` (int 1–10 or `"auto"`), `device` (optional string) |
| `set_heat` | `on` (bool), `target_c` (optional float, 5–37), `device` (optional string) |
| `set_night_mode` | `on` (bool), `device` (optional string) |
| `set_oscillation` | `on` (bool), `angle_low` (optional int), `angle_high` (optional int), `device` (optional string) |

If `device` is omitted, the server picks the only Hot+Cool unit or errors when several need an explicit name (e.g. `Living Room`).

## Tests

```bash
pytest
```

## License

MIT