import sys
from pathlib import Path

import pytest

from config import FixConfig

REPO_ROOT = Path(__file__).parent

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

@pytest.fixture
def config_factory():
    def create_config(**overrides)->FixConfig:

        defaults = {
            "host": "127.0.0.1",
            "port": 12345,
            "sender_comp_id": "TEST_INITIATOR",
            "target_comp_id": "TEST_ACCEPTOR",
            "reconnect_interval": 0.05,
            "max_reconnect_interval": 0.2,
            "connect_timeout": 1.0

        }
        defaults.update(overrides)
        return FixConfig(**defaults)
    return create_config
