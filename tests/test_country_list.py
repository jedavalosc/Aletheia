import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("country_list", Path(__file__).parent.parent / "scripts" / "country_list.py")
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)


def test_accepts_loose_forms():
    for raw in ('["BR","PE"]', "[BR, PE]", "BR,PE", "br pe", "'BR','PE'"):
        assert cl.normalise(raw) == (["BR", "PE"], [])


def test_empty_and_unknown():
    assert cl.normalise("") == (["BR"], [])
    assert cl.normalise(None) == (["BR"], [])
    assert cl.normalise("BR,XX,BR") == (["BR"], ["XX"])
    assert cl.normalise("CL") == (["BR"], ["CL"])


def test_extra_codes_are_added_once():
    assert cl.normalise("BR,PE", "XW") == (["BR", "PE", "XW"], [])
    assert cl.normalise("", "XW") == (["BR", "XW"], [])
    assert cl.normalise("XW", "XW") == (["XW"], [])
    assert cl.normalise("PE", "") == (["PE"], [])
