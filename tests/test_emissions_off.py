"""Emissions Off / Emissions Race only touch the named emissions switches.

Regression tests on the real FlashDaten dumps in dumps/sgo:
  - 06J906026AF (MED17.5) carries the CD block signature at 0x0591C6, so the
    CD block starts at 0x0591A6 and every write must land inside it.
  - 07K906055M (ME17.5.6) has no signature: nothing may be written. (The old
    structural fallback "found" a block at 0x50000 and corrupted calibration;
    the old Emissions Off cleared 13 category enable blocks.)
"""

from pathlib import Path

import pytest

from tricoretool.dtc_patches import EMISSIONS_CODEWORDS, dtc_emissions_off
from tricoretool.patch_engine import PatchEngine
from tricoretool.preset_engine import apply_preset
from tricoretool.standalone_presets import get_preset

DUMPS = Path(__file__).resolve().parent.parent / "dumps" / "sgo"
SGO_06J = DUMPS / "06J906026AF_4060.sgo"
SGO_07K = DUMPS / "07K906055M__9971.sgo"

CD_START_06J = 0x0591A6
CD_END_06J = CD_START_06J + 0x50


def _load(path):
    if not path.exists():
        pytest.skip(f"{path.name} not present")
    engine = PatchEngine()
    engine.load(str(path))
    return engine


def _changed(engine):
    stock, data = engine.original, engine.data
    return [i for i in range(len(stock)) if data[i] != stock[i]]


class TestEmissionsOff:

    def test_06j_only_cd_block(self):
        engine = _load(SGO_06J)
        result = dtc_emissions_off(engine.data)
        assert result.success
        changed = _changed(engine)
        assert len(changed) == len(result.disabled) == 16
        assert all(CD_START_06J <= i < CD_END_06J for i in changed)
        assert all(engine.data[i] == 0 for i in changed)
        # Every requested name is accounted for exactly once
        assert sorted(result.disabled + result.already_off + result.not_found) == \
            sorted(EMISSIONS_CODEWORDS)
        assert "CDTKS1" in result.not_found       # no EVAP address known

    def test_07k_nothing_changed(self):
        engine = _load(SGO_07K)
        result = dtc_emissions_off(engine.data)
        assert not result.success
        assert "nothing changed" in result.description
        assert not _changed(engine)


class TestEmissionsRacePreset:

    def test_06j_writes_stay_in_cd_block(self):
        # CDKAT (+0x28) sits inside the signature; once it was zeroed, later
        # codes were written around 0x50000.
        engine = _load(SGO_06J)
        result = apply_preset(engine.data, get_preset("emissions_race"))
        assert result.applied >= 19
        changed = _changed(engine)
        assert changed
        assert all(CD_START_06J <= i < CD_END_06J for i in changed)

    def test_07k_nothing_written(self):
        engine = _load(SGO_07K)
        apply_preset(engine.data, get_preset("emissions_race"))
        assert not _changed(engine)
