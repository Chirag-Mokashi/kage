import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest


def _extract_receipt():
    cockpit_path = Path(__file__).resolve().parent.parent / "src" / "kage" / "static" / "cockpit.html"
    cockpit_content = cockpit_path.read_text()

    escape_html_match = re.search(r"function escapeHtml\(s\) \{.*?\n  \}", cockpit_content, re.DOTALL)
    receipt_match = re.search(
        r"// CYCLE58-RECEIPT-START\n(.*?)// CYCLE58-RECEIPT-END", cockpit_content, re.DOTALL
    )

    assert escape_html_match is not None, "Could not find escapeHtml function in cockpit.html"
    assert receipt_match is not None, "Could not find CYCLE58-RECEIPT block in cockpit.html"

    return escape_html_match.group(0), receipt_match.group(1)


def _run_node(js_source: str):
    node_path = shutil.which("node")
    if node_path is None:
        pytest.skip("node is not installed, skipping JS-backed receipt tests")

    with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", delete=False) as f:
        f.write(js_source)
        temp_path = f.name

    try:
        result = subprocess.run(
            [node_path, temp_path], capture_output=True, text=True, timeout=30
        )
    finally:
        Path(temp_path).unlink(missing_ok=True)

    return result


def test_agent_receipt_never_claims_nothing_left_the_machine():
    _, receipt_js = _extract_receipt()

    script = receipt_js + "\n" + """
const out1 = agentReceiptHtml({step_count: 3});
const out2 = agentReceiptHtml({});
const out3 = agentReceiptHtml({step_count: 0});
const failures = [];
[out1, out2, out3].forEach((out, i) => {
  if (out.includes('nothing left your machine')) failures.push('case ' + i + ' claims nothing left the machine: ' + out);
});
if (!out1.includes('commands not audited for network use')) failures.push('missing honest unknown-network label');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"agentReceiptHtml test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_local_masked_turn_uses_arm_copy_not_cloud_copy():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'ollama',
  arm_names: ['browser'],
  egressing_arms: ['browser'],
  masked_count: 1,
  egress_diff: [{placeholder: '[EMAIL_1]', value: 'leakme@synthetic.test'}],
};
const out = receiptHtml(prov, 'local:qwen3:14b', 42);
const failures = [];
if (!out.includes('what the arm actually sent')) failures.push('missing arm-copy title');
if (out.includes('what the cloud actually saw')) failures.push('wrongly shows cloud-copy title');
if (out.includes('restored in your copy')) failures.push('wrongly claims a restore that never happened on a local turn');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml local-arm test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_cloud_masked_turn_still_uses_cloud_copy():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'claude',
  arm_names: [],
  egressing_arms: [],
  masked_count: 1,
  egress_diff: [{placeholder: '[EMAIL_1]', value: 'leakme@synthetic.test'}],
};
const out = receiptHtml(prov, 'claude', 42);
const failures = [];
if (!out.includes('what the cloud actually saw')) failures.push('missing cloud-copy title');
if (!out.includes('restored in your copy')) failures.push('missing restore claim for a real cloud turn');
if (out.includes('what the arm actually sent')) failures.push('wrongly shows arm-copy title on a cloud turn');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml cloud test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_local_confirmed_device_keeps_original_claim():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'ollama', arm_names: [], egressing_arms: [], masked_count: 0, egress_diff: [], client_device: 'local'
};
const out = receiptHtml(prov, 'local:qwen3:14b', 42);
const failures = [];
if (!out.includes('Stayed fully local — nothing left your machine.')) failures.push('missing local confirmation message');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml local confirmed test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_unknown_device_does_not_claim_nothing_left_the_machine():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'ollama', arm_names: [], egressing_arms: [], masked_count: 0, egress_diff: [], client_device: 'unknown'
};
const out = receiptHtml(prov, 'local:qwen3:14b', 42);
const failures = [];
if (out.includes('nothing left your machine')) failures.push('incorrectly shows nothing left your machine for unknown device');
if (!out.includes("isn't declared")) failures.push('missing undeclared device message');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml unknown device test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_missing_client_device_defaults_to_undeclared_not_local():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'ollama', arm_names: [], egressing_arms: [], masked_count: 0, egress_diff: []
};
const out = receiptHtml(prov, 'local:qwen3:14b', 42);
const failures = [];
if (out.includes('nothing left your machine')) failures.push('incorrectly shows nothing left your machine for missing client_device');
if (!out.includes("isn't declared")) failures.push('missing undeclared device message');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml missing client_device test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_declared_remote_device_names_itself():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'ollama', arm_names: [], egressing_arms: [], masked_count: 0, egress_diff: [], client_device: 'vivobook'
};
const out = receiptHtml(prov, 'local:qwen3:14b', 42);
const failures = [];
if (out.includes('nothing left your machine')) failures.push('incorrectly shows nothing left your machine for declared remote device');
if (!out.includes('vivobook')) failures.push('missing declared remote device name');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml declared remote device test failed:\n{result.stdout}\n{result.stderr}"


def test_receipt_html_client_device_is_html_escaped():
    escape_html_js, receipt_js = _extract_receipt()

    script = escape_html_js + "\n" + receipt_js + "\n" + """
const prov = {
  destination: 'ollama', arm_names: [], egressing_arms: [], masked_count: 0, egress_diff: [], client_device: '<img src=x onerror=alert(1)>'
};
const out = receiptHtml(prov, 'local:qwen3:14b', 42);
const failures = [];
if (out.includes('<img')) failures.push('XSS risk: client_device HTML not escaped');
if (!out.includes('&lt;img')) failures.push('missing HTML-escaped client_device');
if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }
console.log('ok');
"""
    result = _run_node(script)
    assert result.returncode == 0, f"receiptHtml client_device HTML escaping test failed:\n{result.stdout}\n{result.stderr}"
