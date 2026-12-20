import pytest

from onomalab.normalize import AliasTable, normalize_name


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("Yanis", "yanis"),
        ("Hélène", "helene"),
        ("Işık", "isik"),
        ("İbrahim", "ibrahim"),
        ("Ğ", "g"),
        ("Jean-Pierre", "jeanpierre"),
        ("יוֹחָנָן", "יוחנן"),
    ],
)
def test_normalize(brut, attendu):
    assert normalize_name(brut) == attendu


def test_alias_resolution():
    t = AliasTable({"Yanis": ["Yannis", "Ianis", "ⵢⴰⵏⵉⵙ"]})
    assert t.resolve("yannis") == "Yanis"
    assert t.resolve("ⵢⴰⵏⵉⵙ") == "Yanis"
    assert t.resolve("Inconnu") is None


def test_alias_ambigu_refuse():
    with pytest.raises(ValueError):
        AliasTable({"A": ["Zed"], "B": ["zed"]})


def test_alias_depuis_yaml():
    from pathlib import Path

    t = AliasTable.from_yaml(Path(__file__).parents[1] / "packs/_commun/aliases.yaml")
    assert t.resolve("Ianis") == "Yanis"
