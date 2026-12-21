"""Test setup.

``test_protocol.py`` and ``test_connection.py`` import the wire protocol as a
top-level ``protocol`` module: it only depends on pycryptodome, so it is loaded
straight from its file. (Putting the integration folder on ``sys.path`` instead
would let its ``select.py`` shadow the standard-library ``select`` module.)

``test_init.py`` runs the integration inside Home Assistant via
pytest-homeassistant-custom-component.
"""

import importlib.util
import pathlib
import sys

_PROTOCOL_FILE = (
    pathlib.Path(__file__).resolve().parent.parent
    / "custom_components"
    / "lg_soundbar_improved"
    / "protocol.py"
)
_spec = importlib.util.spec_from_file_location("protocol", _PROTOCOL_FILE)
_protocol = importlib.util.module_from_spec(_spec)
sys.modules["protocol"] = _protocol
_spec.loader.exec_module(_protocol)
