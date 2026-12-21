from pathlib import Path

import pytest

from onomalab.schema import load_pack

PACKS = Path(__file__).parents[1] / "packs"


@pytest.mark.parametrize("pack_id", ["francais", "amazigh", "hebreu", "turc", "perse"])
def test_pack_charge(pack_id):
    pack = load_pack(PACKS / pack_id / "pack.yaml")
    assert pack.id == pack_id


def test_packs_graphie_coherents():
    for pid in ("amazigh", "hebreu", "perse"):
        assert load_pack(PACKS / pid / "pack.yaml").graphie_obligatoire


def test_pack_avec_bom(tmp_path):
    f = tmp_path / "pack.yaml"
    f.write_bytes(b"\xef\xbb\xbf" + (PACKS / "turc" / "pack.yaml").read_bytes())
    assert load_pack(f).id == "turc"
