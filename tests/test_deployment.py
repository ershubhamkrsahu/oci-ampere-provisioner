import importlib.util
import shutil
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("render_units", "scripts/render_units.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_render_units(tmp_path):
    shutil.copytree("deployment", tmp_path / "deployment")
    shutil.copy("config/config.example.toml", tmp_path / "config.local.toml")
    module.render(tmp_path, "serviceuser", tmp_path / "units")
    service = (tmp_path / "units/oci-provisioner.service").read_text()
    assert "@ROOT@" not in service
    assert "User=serviceuser" in service
    assert f"--state {tmp_path}/.state provision" in service
    timer = (tmp_path / "units/oci-provisioner.timer").read_text()
    assert "OnUnitInactiveSec=300s" in timer
    assert "RandomizedDelaySec=300s" in timer


@pytest.mark.parametrize(
    "path,user", [("/tmp/space here", "user"), ("/tmp/%n", "user"), ("/tmp/safe", "bad\nuser")]
)
def test_reject_systemd_injection(path, user, tmp_path):
    with pytest.raises(ValueError):
        module.render(Path(path), user, tmp_path)
