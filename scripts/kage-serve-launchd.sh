#!/usr/bin/env bash
set -euo pipefail

SERVE_LABEL="dev.kage.serve"
PLIST_PATH="$HOME/Library/LaunchAgents/${SERVE_LABEL}.plist"
STATE_DIR="$HOME/.kage/state/serve"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

_serve_domain() {
    echo "gui/$(id -u)"
}

_resolve_uv() {
    local uv_path
    uv_path=$(command -v uv 2>/dev/null || true)
    if [[ -z "$uv_path" ]]; then
        echo "ERROR: uv not found on PATH -- cannot generate a working launchd job" >&2
        return 1
    fi
    echo "$uv_path"
}

_generate_serve_plist() {
    local uv_path
    uv_path=$(_resolve_uv) || return 1
    echo "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\"
  \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\"><dict>
  <key>Label</key><string>${SERVE_LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>${uv_path}</string>
    <string>run</string>
    <string>--directory</string>
    <string>${REPO_DIR}</string>
    <string>kage</string>
    <string>serve</string>
  </array>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>${STATE_DIR}/serve-launchd.log</string>
  <key>StandardErrorPath</key><string>${STATE_DIR}/serve-launchd.log</string>
</dict></plist>"
}
cmd_install() {
    mkdir -p "$(dirname "$PLIST_PATH")"
    mkdir -p "$STATE_DIR"
    local plist_content
    plist_content=$(_generate_serve_plist) || { echo "Failed to generate plist" >&2; return 1; }
    echo "$plist_content" > "$PLIST_PATH"
    launchctl bootout "$(_serve_domain)/${SERVE_LABEL}" 2>/dev/null || true
    launchctl bootstrap "$(_serve_domain)" "$PLIST_PATH"
    echo "kage serve launchd job installed: ${SERVE_LABEL}"
}

cmd_uninstall() {
    launchctl bootout "$(_serve_domain)/${SERVE_LABEL}" 2>/dev/null || true
    rm -f "$PLIST_PATH"
    echo "kage serve launchd job uninstalled"
}

cmd_status() {
    local out
    out=$(launchctl print "$(_serve_domain)/${SERVE_LABEL}" 2>&1) || true
    if [[ "$out" == *"state = running"* ]]; then
        echo "kage serve: RUNNING (managed by launchd)"
    elif [[ "$out" == *"Could not find service"* ]]; then
        echo "kage serve: NOT INSTALLED"
    else
        echo "kage serve: installed but not running"
    fi
}

main() {
    local cmd="${1:-}"
    case "$cmd" in
        install)
            cmd_install
            ;;
        uninstall)
            cmd_uninstall
            ;;
        status)
            cmd_status
            ;;
        *)
            echo "Usage: $0 {install|uninstall|status}" >&2
            exit 2
            ;;
    esac
}

main "$@"
