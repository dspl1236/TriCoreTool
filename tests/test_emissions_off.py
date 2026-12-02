"""Emissions switches: only real CD codeword bytes are ever written.

Regression tests on the real FlashDaten dumps in dumps/sgo:
  - 06J906026AF (MED17 CB.02.04.03): the CD block is 0x05625E..0x0562A8
    (75 names; CDDCV and CDKATF don't exist in this software), CWADRES at
    0x0562A9. The length comes from the calibration pointer table and the
    names from the order in which the codeword evaluator reads the bytes.
    Without that code, only the tail CDLBK..CDWVERAD is placed.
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
CD_START_06J = CD_END_06J - 75   # 0x05625E
CD_TAIL_06J = CD_END_06J - 28
CODE_FROM_06J = 0x080000         # code and the pointer table lie above this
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
        assert cd.source == "code"
        assert cd.start == CD_START_06J
        assert cd.missing == ["CDDCV", "CDKATF"]
        assert not cd.ambiguous
        assert len(cd.addresses) == 75
        assert cd.addresses["CDTANKL"] == 0x0562A4
        assert cd.addresses["CDTES"] == 0x0562A5
        assert cd.addresses["CDLBK"] == CD_TAIL_06J
        assert engine.original[CD_TAIL_06J] == 7          # CDLBK landmark
        # Front of the block: one byte earlier than the Golf after CDDCV,
        # two after CDKATF
        assert cd.addresses["CDAGR"] == CD_START_06J + 1
        assert cd.addresses["CDDMTL"] == CD_START_06J + 12
        assert cd.addresses["CDHSH"] == CD_START_06J + 34
        assert cd.addresses["CDKAT"] == CD_START_06J + 39
        assert cd.address("CDKATF") is None

    def test_06j_without_code_only_tail(self):
        engine = _load(SGO_06J)
        stock = bytes(engine.original)
        data = stock[:CODE_FROM_06J] + bytes(len(stock) - CODE_FROM_06J)
        cd = find_cd_block(data)
        assert cd is not None and cd.source == "tail" and cd.start is None
        assert cd.addresses["CDTANKL"] == 0x0562A4
        for name in ("CDKAT", "CDAGR", "CDHSH", "CDDMTL"):
            assert name in cd.ambiguous
            assert cd.address(name) is None

    def test_07k_not_found(self):
        engine = _load(SGO_07K)
        assert find_cd_block(engine.original) is None


class TestEmissionsOff:

    def test_06j_only_cd_block(self):
        engine = _load(SGO_06J)
        result = dtc_emissions_off(engine.data)
        assert result.success
        changed = _changed(engine)
        assert len(changed) == len(result.disabled)
        assert set(result.disabled) >= {"CDLSH", "CDLSV", "CDTANKL", "CDTES", "CDHSH"}
        assert all(CD_START_06J <= i < CD_END_06J for i in changed)
        assert all(engine.data[i] == 0 for i in changed)
        assert not any(i in OLD_FALSE_BLOCK for i in changed)
        # Every requested name is accounted for exactly once
        assert sorted(result.disabled + result.already_off + result.not_found) == \
            sorted(EMISSIONS_CODEWORDS)
        assert "CDKAT" in result.already_off        # 0 in this calibration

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
    def test_06j_writes_stay_in_cd_block(self, key):
        engine = _load(SGO_06J)
        apply_preset(engine.data, get_preset(key))
        changed = _changed(engine)
        assert all(CD_START_06J <= i < CD_END_06J + 3 for i in changed), \
            [hex(i) for i in changed]
        assert not any(i in OLD_FALSE_BLOCK for i in changed)

    def test_06j_evap_preset(self):
        engine = _load(SGO_06J)
        result = apply_preset(engine.data, get_preset("emissions_evap"))
        assert engine.data[0x0562A4] == 0 and engine.data[0x0562A5] == 0
        names = {p.param_name: p for p in result.patches}
        assert names["CDTANKL"].success and names["CDTES"].success
        assert names["CDDMTL"].success            # already 0 at 0x05626A
        assert engine.data[CD_START_06J + 12] == 0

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
