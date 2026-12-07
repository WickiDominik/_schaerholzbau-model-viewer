"""Echte .3d-Datei konvertieren. Läuft nur mit SHB_TEST_3D=<pfad.3d> und installiertem Firebird 3 (gbak)."""

import json
import os
import shutil
from pathlib import Path

import pytest

from shb_konverter import cli

DATEI = os.environ.get("SHB_TEST_3D")


@pytest.mark.skipif(not DATEI or not shutil.which("gbak"), reason="SHB_TEST_3D nicht gesetzt oder gbak fehlt")
def test_konvertieren(tmp_path):
    pfade = cli.konvertieren(Path(DATEI), tmp_path, quiet=True)
    assert pfade
    for p in pfade:
        m = json.loads((p / "manifest.json").read_text(encoding="utf-8"))
        assert m["schema"] == "shb-fabrication/1"
        assert (p / "model.glb").stat().st_size > 0
        assert all(e["guid"] for e in m["elemente"])
    assert (tmp_path / "projekte.json").exists()
