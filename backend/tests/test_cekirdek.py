import pytest

from adim.malrules import diagnose
from adim.parse import parse_solution
from adim.verify import YANLIS, check_solution, first_error


def ilk_hata(lines, mode="coz"):
    st = check_solution(parse_solution(lines, mode))
    return st, first_error(st)


def test_dogru_cozum_hatasiz():
    st, fe = ilk_hata(["2(x+3) = 10", "2x + 6 = 10", "2x = 4", "x = 2"])
    assert fe is None
    assert all(s.verdict.dogru for s in st)


def test_ilk_hata_yeri_ve_karsi_ornek():
    st, fe = ilk_hata(["2(x+3) = 10", "2x + 3 = 10", "2x = 7", "x = 3,5"])
    assert fe.index == 1
    ce = fe.verdict.karsi_ornek
    assert ce["onceki_saglar"] is True and ce["yeni_saglar"] is False


def test_sadelestirme_karsi_ornegi():
    _, fe = ilk_hata(["(x+3)^2 - x^2", "= x^2 + 9 - x^2", "= 9"], "sadelestir")
    assert fe.index == 1
    ce = fe.verdict.karsi_ornek
    assert ce["degerler"] == {"x": 2} and int(ce["sol"]) == 21 and int(ce["sag"]) == 9


def test_kok_kaybi_ayri_hukum():
    _, fe = ilk_hata(["x^2 = 16", "x = 4"])
    assert fe.verdict.iliski == "kok_kaybi"
    assert fe.verdict.karsi_ornek["degerler"]["x"] == -4


def test_olasiliksal_hukum_ust_sinir():
    from adim.verify import compare_expr, ESDEGER_ISPAT, ESDEGER_OLASILIKSAL
    from adim.parse import parse_expr_tr
    v = compare_expr(parse_expr_tr("(x+1)^2"), parse_expr_tr("x^2+2x+1"))
    assert v.hukum in (ESDEGER_ISPAT, ESDEGER_OLASILIKSAL)


def test_unicode_girdi():
    _, fe = ilk_hata(["√(x²+9)", "= x + 3"], "sadelestir")
    assert fe is not None and fe.verdict.hukum == YANLIS


VAKALAR = [
    (["(x+3)^2 - x^2", "= x^2 + 9 - x^2"], "sadelestir", "MR01"),
    (["(x-2)^2", "= x^2 - 4"], "sadelestir", "MR01"),
    (["√(x²+16)", "= x + 4"], "sadelestir", "MR02"),
    (["2^3 · 2^4", "= 2^12"], "sadelestir", "MR03"),
    (["(x^2)^3", "= x^5"], "sadelestir", "MR04"),
    (["(2x)^3", "= 2x^3"], "sadelestir", "MR05"),
    (["2^(-3)", "= -8"], "sadelestir", "MR06"),
    (["5 - (x + 2)", "= 5 - x + 2"], "sadelestir", "MR09"),
    (["3(x + 4)", "= 3x + 4"], "sadelestir", "MR10"),
    (["1/x + 1/y", "= 2/(x+y)"], "sadelestir", "MR12"),
    (["(x + 5)/x", "= 5"], "sadelestir", "MR13"),
    (["2x + 5 = 11", "2x = 16"], "coz", "MR14"),
    (["3x = 12", "x = 9"], "coz", "MR15"),
    (["3x = 12", "x = 1/4"], "coz", "MR16"),
    (["-2x < 6", "x < -3"], "coz", "MR17"),
    (["x^2 = 25", "x = 5"], "coz", "MR18"),
    (["x(x-2)=3x", "x-2=3"], "coz", "MR19"),
    (["2(x+3) = 10", "2x + 3 = 10"], "coz", "MR10"),
    (["4 - 2(x - 1) = 10", "4 - 2x - 2 = 10"], "coz", "MR09"),
]


@pytest.mark.parametrize("lines,mode,beklenen", VAKALAR)
def test_kural_teshisi(lines, mode, beklenen):
    _, fe = ilk_hata(lines, mode)
    assert fe is not None
    ids = [e.kural.id for e in diagnose(fe.onceki, fe.yeni)]
    assert ids and ids[0] == beklenen, ids


@pytest.mark.parametrize("lines,mode", [
    (["2x + 5 = 11", "2x = 3"], "coz"),
    (["3(x+4)", "= 3x + 13"], "sadelestir"),
])
def test_tesadufi_eslesme_yok(lines, mode):
    _, fe = ilk_hata(lines, mode)
    assert fe is not None
    assert diagnose(fe.onceki, fe.yeni) == []
