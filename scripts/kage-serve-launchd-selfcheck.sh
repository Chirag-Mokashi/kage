#!/bin/bash
set -uo pipefail

TMPDIR=$(mktemp -d)
trap "rm -rf $TMPDIR" EXIT
mkdir -p "$TMPDIR/fakebin"
export PATH="$TMPDIR/fakebin:$PATH"
export HOME="$TMPDIR/fakehome"
mkdir -p "$HOME"

passes=0
fails=0

write_fake_uv() {
    cat > "$TMPDIR/fakebin/uv" <<'EOF'
#!/bin/bash
exit 0
EOF
    chmod +x "$TMPDIR/fakebin/uv"
}

write_fake_launchctl() {
    local mode="$1"
    cat > "$TMPDIR/fakebin/launchctl" <<EOF
#!/bin/bash
if [[ "\$*" == *print* ]]; then
    case "$mode" in
        running)
            echo "state = running"
            exit 0
            ;;
        not_running)
            echo "state = not running"
            exit 0
            ;;
        not_installed)
            echo "Could not find service" >&2
            exit 1
            ;;
    esac
fi
exit 0
EOF
    chmod +x "$TMPDIR/fakebin/launchctl"
}
check() {
    local label="$1"
    local expected_exit="$2"
    local expected_pattern="$3"
    shift 3
    local output
    local exit_code
    output=$("$@" 2>&1)
    exit_code=$?
    local ok=1
    if [ "$exit_code" -ne "$expected_exit" ]; then ok=0; fi
    if [ -n "$expected_pattern" ] && ! grep -q "$expected_pattern" <<< "$output"; then
        ok=0
    fi
    if [ "$ok" -eq 1 ]; then
        echo "PASS: $label"
        passes=$((passes+1))
    else
        echo "FAIL: $label (exit=$exit_code, expected=$expected_exit)"
        fails=$((fails+1))
    fi
}

SCRIPT="$(dirname "$0")/kage-serve-launchd.sh"

write_fake_launchctl "not_installed"
check "status when not installed -> NOT INSTALLED, exit 0" 0 "NOT INSTALLED" "$SCRIPT" status

write_fake_launchctl "running"
check "status when running -> RUNNING, exit 0" 0 "RUNNING" "$SCRIPT" status

write_fake_launchctl "not_running"
check "status when installed but not running -> reports that, exit 0" 0 "installed but not running" "$SCRIPT" status

check "bad argument -> usage message, exit 2" 2 "Usage:" "$SCRIPT" bogus

write_fake_uv
write_fake_launchctl "not_installed"
check "install with uv present -> succeeds, exit 0" 0 "installed" "$SCRIPT" install
rm -f "$TMPDIR/fakebin/uv"
rm -f "$HOME/Library/LaunchAgents/dev.kage.serve.plist"
install_output=$(PATH="$TMPDIR/fakebin:/usr/bin:/bin" "$SCRIPT" install 2>&1)
install_exit=$?
if [ "$install_exit" -eq 1 ] && grep -q "uv not found" <<< "$install_output" && [ ! -f "$HOME/Library/LaunchAgents/dev.kage.serve.plist" ]; then
    echo "PASS: install with no uv on PATH fails loudly and writes no plist"
    passes=$((passes+1))
else
    echo "FAIL: install with no uv on PATH fails loudly and writes no plist (exit=$install_exit)"
    fails=$((fails+1))
fi

mkdir -p "$HOME/Library/LaunchAgents"
echo "placeholder" > "$HOME/Library/LaunchAgents/dev.kage.serve.plist"
write_fake_launchctl "running"
check "uninstall -> succeeds, exit 0" 0 "uninstalled" "$SCRIPT" uninstall
if [ ! -f "$HOME/Library/LaunchAgents/dev.kage.serve.plist" ]; then
    echo "PASS: uninstall removes the plist file"
    passes=$((passes+1))
else
    echo "FAIL: uninstall removes the plist file"
    fails=$((fails+1))
fi

echo "Total passes: $passes, fails: $fails"
exit $((fails == 0 ? 0 : 1))
