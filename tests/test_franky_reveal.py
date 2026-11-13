import pytest

from kage import franky as F
from kage.widget_gate import ORBIT

FIELDS = [{"path": "[].provider", "type": "string"},
          {"path": "[].models.[].m", "type": "string", "may_be_empty": True},
          {"path": "[].models.[].total", "type": "number", "may_be_empty": True}]
CONTRACT = {"title": "L", "kind": "sealprobe", "endpoint": "/kage/limits", "fields": FIELDS}
# shaped like the real /kage/limits on 2026-11-13: 8 providers, 15 models, so the first
# hidden total sits far past the sweep's 20-element cap
BIG = [{"provider": f"p{i}", "models": [{"m": f"p{i}m{j}", "total": i + j} for j in range(n)]}
       for i, n in enumerate((2, 1, 2, 1, 1, 1, 6, 1))]
ROWS = F.known_goods(FIELDS)["animated rows"]  # every model and total behind its own row's click


def _sealed(page):
    orbit = ORBIT.read_text()
    blk = F.wrapper(kind="sealprobe", wid="w99", endpoint="/kage/limits", refresh_s=0, height=120, contract=CONTRACT,
                    page_literal=F.encode_page(F.child_page(page, F.tokens_css(orbit))))
    fixture = {"endpoint": "/kage/limits", "data": {"status": 200, "body": BIG}, "empty": {"status": 200, "body": []},
               "failed": {"status": 500, "body": {"error": "x"}}}
    return F.sealed_run({"orbit": F.place(orbit, kind="sealprobe", wid="w99", title="SEAL", width=300, block=blk),
                         "kind": "sealprobe", "endpoint": "/kage/limits", "fields": FIELDS, "fixture": fixture})


OPEN = "row.addEventListener('click', function () { row.classList.add('open'); });"
VARIANTS = {
    "per-row disclosure": ROWS,
    "per-row toggle": ROWS.replace(OPEN, "row.addEventListener('click', function () { row.classList.toggle('open'); });"),
    # four bubbling clicks reach the row from a carrier one level deeper: stopping is what keeps it open
    "nested toggle": ROWS.replace(OPEN, "row.addEventListener('click', function () { row.classList.toggle('open'); });")
                         .replace("more.appendChild(el);", "var w = document.createElement('span'); w.appendChild(el); more.appendChild(w);"),
    # only a click whose target is the row itself opens it: the walk up the ancestors is what reaches it
    "target-checked handler": ROWS.replace(OPEN, "row.addEventListener('click', function (e) { if (e.target === row) row.classList.add('open'); });"),
}


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_a_field_behind_one_click_is_checked_at_real_data_sizes(name):
    """The role card allows a field to show after one click; that holds past the sweep's cap,
    a toggle is opened once rather than flipped by parity, and the click reaches a handler
    that only answers its own element."""
    page = VARIANTS[name]
    assert (page == ROWS) == (name == "per-row disclosure")
    r = _sealed(page)
    assert r["verdict"] == "pass", (name, r["failures"])


def test_a_field_no_click_reveals_still_fails():
    r = _sealed(ROWS.replace("row.addEventListener('click', function () { row.classList.add('open'); });", ""))
    assert r["verdict"] == "sealed_fail"
    assert any("[].models.[].m" in f and "visible" in f for f in r["failures"])


def test_the_reveal_is_part_of_the_sealed_hash(monkeypatch):
    """A change to how fields are revealed changes what the seal vouches for."""
    before = F._test_hash(CONTRACT)
    monkeypatch.setattr(F, "_SHOWN", F._SHOWN + " ")
    assert F._test_hash(CONTRACT) != before
    monkeypatch.undo()

    async def other(frame, path, step):
        return None
    monkeypatch.setattr(F, "_reveal", other)
    assert F._test_hash(CONTRACT) != before
