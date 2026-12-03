import subprocess
import sys


def test_reset_requires_explicit_confirmation():
    result = subprocess.run(
        [sys.executable, "-m", "scripts.seed_demo", "--reset"], capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "also pass --confirm-reset" in result.stderr
