"""Emissions switches: only real CD codeword bytes are ever written.

Regression tests on the real FlashDaten dumps in dumps/sgo:
  - 06J906026AF (MED17 CB.02.04.03): the CD block ends at 0x0562A9 (CWADRES).
    Its tail, CDLBK..CDWVERAD at 0x05628D..0x0562A8, has the reference
    layout; names before CDLBK (CDKAT, ...) cannot be placed with certainty
    in this software version and must be left alone.
  - Up to v0.8.4 a 16-byte "signature" put the block at 0x0591A6, which is a
    calibration table (map axes): Emissions Off zeroed 16 map bytes there.
  - 07K906055M (ME17.5.6) has no recognisable CD block: nothing may be written.
"""

from pathlib import Path

import pytest

from tricoretool.cd_block import find_cd_block
from tricoretool.dtc_patches import EMISSIONS_CODEWORDS, dtc_emissions_off
from tricoretool.patch_engine import PatchEngine
from tricoretool.preset_engine import apply_preset
from tricoretool.standalone_presets import get_preset

DUMPS = Path(__file__).resolve().parent.parent / "dumps" / "sgo"
SGO_06J = DUMPS / "06J906026AF_4060.sgo"
SGO_07K = DUMPS / "07K906055M__9971.sgo"

CD_END_06J = 0x0562A9            # CWADRES; block tail CDLBK..CDWVERAD before it
CD_TAIL_06J = CD_END_06J - 28
OLD_FALSE_BLOCK = range(0x059180, 0x059240)   # map data the old signature hit


def _load(path):
    if not path.exists():
        pytest.skip(f"{path.name} not present")
    engine = PatchEngine()
    engine.load(str(path))
    return engine


def _changed(engine):
    stock, data = engine.original, engine.data
    return [i for i in range(len(stock)) if data[i] != stock[i]]


class TestFindCdBlock:

    def test_06j_block_and_evap(self):
        engine = _load(SGO_06J)
        cd = find_cd_block(engine.original)
        assert cd is not None
        assert cd.end == CD_END_06J
        assert not cd.reference_layout
        assert cd.addresses["CDTANKL"] == 0x0562A4
        assert cd.addresses["CDTES"] == 0x0562A5
        assert cd.addresses["CDLBK"] == CD_TAIL_06J
        assert engine.original[CD_TAIL_06J] == 7          # CDLBK landmark
        # Front of the block is not certain in this software version
        for name in ("CDKAT", "CDAGR", "CDHSH", "CDDMTL"):
            assert name in cd.ambiguous
            assert cd.address(name) is None

    def test_07k_not_found(self):
        engine = _load(SGO_07K)
        assert find_cd_block(engine.original) is None


class TestEmissionsOff:

    def test_06j_only_cd_block_tail(self):
        engine = _load(SGO_06J)
        result = dtc_emissions_off(engine.data)
        assert result.success
        changed = _changed(engine)
        assert len(changed) == len(result.disabled)
        assert set(result.disabled) >= {"CDLSH", "CDLSV", "CDTANKL", "CDTES"}
        assert all(CD_TAIL_06J <= i < CD_END_06J for i in changed)
        assert all(engine.data[i] == 0 for i in changed)
        assert not any(i in OLD_FALSE_BLOCK for i in changed)
        # Every requested name is accounted for exactly once
        assert sorted(result.disabled + result.already_off + result.not_found) == \
            sorted(EMISSIONS_CODEWORDS)
        assert "CDKAT" in result.not_found
        assert any("CDKAT" in w for w in result.warnings)

    def test_07k_nothing_changed(self):
        engine = _load(SGO_07K)
        result = dtc_emissions_off(engine.data)
        assert not result.success
        assert "nothing changed" in result.description
        assert not _changed(engine)


class TestEmissionsPresets:

    @pytest.mark.parametrize("key", ["emissions_race", "emissions_full",
                                     "emissions_evap", "emissions_egr",
                                     "emissions_decat", "emissions_o2"])
    def test_06j_writes_stay_in_cd_block_tail(self, key):
        engine = _load(SGO_06J)
        apply_preset(engine.data, get_preset(key))
        changed = _changed(engine)
        assert all(CD_TAIL_06J <= i < CD_END_06J + 3 for i in changed), \
            [hex(i) for i in changed]
        assert not any(i in OLD_FALSE_BLOCK for i in changed)

    def test_06j_evap_preset(self):
        engine = _load(SGO_06J)
        result = apply_preset(engine.data, get_preset("emissions_evap"))
        assert engine.data[0x0562A4] == 0 and engine.data[0x0562A5] == 0
        names = {p.param_name: p for p in result.patches}
        assert names["CDTANKL"].success and names["CDTES"].success
        assert not names["CDDMTL"].success        # position not certain here

    @pytest.mark.parametrize("key", ["emissions_race", "vvt_disable",
                                     "boost_unlimit", "boost_plausibility",
                                     "emissions_egr"])
    def test_07k_no_codeword_writes(self, key):
        engine = _load(SGO_07K)
        result = apply_preset(engine.data, get_preset(key))
        cd_cw = [p for p in result.patches
                 if p.action.value in ("disable_cd", "disable_cw")]
        assert cd_cw and not any(p.success for p in cd_cw)

    def test_scattered_cw_never_written(self):
        # CWPSLDE etc. have only Golf 6 GTI DAMOS addresses; shifting them
        # into 06J lands in map data (e.g. CWPSLBKE -> a table value of 13).
        engine = _load(SGO_06J)
        result = apply_preset(engine.data, get_preset("boost_plausibility"))
        assert not any(p.success for p in result.patches)
        assert not _changed(engine)
