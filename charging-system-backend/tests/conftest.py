import os
from pathlib import Path


TEST_STORE_PATH = Path(__file__).parent / "tmp_store.json"
os.environ["CHARGING_STORE_PATH"] = str(TEST_STORE_PATH)


def pytest_sessionfinish(session, exitstatus):
    if TEST_STORE_PATH.exists():
        TEST_STORE_PATH.unlink()
