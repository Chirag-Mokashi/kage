"""Global test fixtures -- keeps module-level state from leaking between tests."""

import pytest
from kage import context

@pytest.fixture(autouse=True)
def _reset_server_bind():
    context._server_bind = None
    yield
    context._server_bind = None
