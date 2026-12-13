"""End-to-end: the shipped example scripts, run as real processes, against a local fake EXO."""

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from .fake_exo import ACCOUNT, FakeExo

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def server() -> Iterator[FakeExo]:
    fake = FakeExo().start()
    yield fake
    fake.shutdown()
    fake.server_close()


def run_example(server: FakeExo, *args: str, **account: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("EXO_")} | {
        **ACCOUNT,
        **account,
        "EXO_BASE_URL": server.base_url,
        "PYTHONPATH": str(ROOT),
    }
    return subprocess.run(
        [sys.executable, "-I", str(ROOT / "examples" / args[0]), *args[1:]],
        env=env, capture_output=True, text=True, timeout=30, check=False, cwd=ROOT,
    )  # fmt: skip


def test_list_debtors_over_http(server: FakeExo) -> None:
    result = run_example(server, "list_debtors.py")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "1 TEST001 Example Trading Pty Ltd",
        "2 TEST002 Sample Supplies Ltd",
    ]


def test_get_stock_item_over_http(server: FakeExo) -> None:
    result = run_example(server, "get_stock_item.py", "WIDGET-1")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-2:] == ["Retail 9.95", "Trade 8.5"]


def test_missing_stock_item_exits_with_message(server: FakeExo) -> None:
    result = run_example(server, "get_stock_item.py", "999")
    assert result.returncode == 1
    assert "No stock item with id 999" in result.stderr


def test_wrong_password_is_rejected(server: FakeExo) -> None:
    result = run_example(server, "list_debtors.py", EXO_PASSWORD="wrong")
    assert result.returncode != 0
    assert "401" in result.stderr or "nauthori" in result.stderr


def test_a_netrc_entry_does_not_replace_the_account(server: FakeExo, tmp_path: Path) -> None:
    netrc = tmp_path / "netrc"
    netrc.write_text("default login someone-else password unrelated\n")
    result = run_example(server, "list_debtors.py", NETRC=str(netrc))
    assert result.returncode == 0, result.stderr
    assert len(result.stdout.splitlines()) == 2
