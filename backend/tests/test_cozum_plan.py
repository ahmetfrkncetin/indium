import random

import pytest
import sympy as sp

from adim import alistirma
from adim.cozum import CozulemezHata, coz
from adim.parse import parse_line
from adim.plan import plan_uret
from adim.tani import SABLONLAR
from adim.verify import _solution_set

SORULAR = [
    "2(x+3) = 10", "x/3 + 2 = 5", "5 - (x + 2) = 2x", "-3x + 4 < 10", "2x + 1 >= x + 5",
    "x^2 = 9", "x^2 - 5x + 6 = 0", "x^2 + 2x - 1 = 0", "x(x+3) = 5x", "x^2 < 16", "x^2 - x - 6 > 0",
    "abs(x-3) = 5", "abs(2x+1) < 7", "abs(x-1) >= 2", "2abs(x-1)+1 = 7", "sqrt(x+3) = x - 3",
    "2^(x+1) = 8", "9^x = 27", "1/x + 1/2 = 3/4", "x^3 - 4x = 0", "x^2+1 = 0", "3(x-1) = 3x - 3",
    "x^2 + 4x + 4 = 0", "(x+2)^2 = x^2 + 20",
]


def _kume(metin):
    R = parse_line(metin, "coz")[0].as_relation()
    x = sorted(R.free_symbols, key=str)[0]
    return R, x


@pytest.mark.parametrize("soru", SORULAR)
def test_yol_sorunun_bagimsiz_cozumune_varir(soru):
    r = coz(soru)
    assert r["dogrulandi"]
    assert len(r["adimlar"]) >= 2
    assert all(a["mathml"].startswith("<math>") for a in r["adimlar"])


def test_adimlar_ilgili_yanilgiyi_isaretler():
    def kurallar(s):
        return {k for a in coz(s)["adimlar"] for k in a["kurallar"]}
    assert "MR18" in kurallar("x^2 = 9")
    assert "MR20" in kurallar("abs(x-3) = 5")
    assert "MR17" in kurallar("-3x + 4 < 10")
    assert "MR19" in kurallar("x(x+3) = 5x")
    assert "MR01" in kurallar("(x+3)^2")
    assert "MR09" in kurallar("2(x+3) - (x-1)")


def test_koklu_denklemde_yabanci_kok_atilir():
    r = coz("sqrt(x+3) = x - 3")
    assert r["sonuc"] == "x = 6"
    assert "atılır" in r["adimlar"][-1]["neden"]


def test_son_dogru_satirdan_devam():
    r = coz("2(x+3) = 10", baslangic="2x + 6 = 10")
    assert r["adimlar"][0]["baslik"] == "Senin son doğru satırın"
    assert r["sonuc"] == "x = 2"


def test_ifade_sonucu_soruya_denk():
    for s in ["(x+3)^2", "3^0 + 2", "2^3 + 4*2 - (6-1)", "1/2 + 1/5", "x^2*x^3 + (2x)^3", "(x^2-9)/(x^2-3x)"]:
        r = coz(s, "sadelestir")
        assert r["dogrulandi"]


def test_rasyonel_sadelestirmede_kosul_yazilir():
    r = coz("(x^2-9)/(x^2-3x)", "sadelestir")
    assert "x ≠ 3" in r["adimlar"][-1]["neden"]


def test_banka_sorulari_cokmeden_cozulur_ya_da_durustce_reddedilir():
    g = random.Random(5)
    for mod, uret in SABLONLAR:
        for _ in range(4):
            m = uret(g)
            try:
                coz(m, mod)
            except CozulemezHata:
                pass


def test_cozulemeyen_tur_uydurulmaz():
    with pytest.raises(CozulemezHata):
        coz("x + y = 5")


def test_hata_yoksa_plan_bos():
    assert plan_uret([])["bos"]


def test_plan_on_kosulu_once_koyar():
    p = plan_uret(["MR22", "MR14", "MR14", "MR15", "MR17"])
    sira = [k["kazanim"] for k in p["konular"]]
    if "MAT.7.2.2" in sira and "MAT.9.2.3" in sira:
        assert sira.index("MAT.7.2.2") < sira.index("MAT.9.2.3")
    assert all(k["olasilik"] >= 0.5 for k in p["konular"]) or len(p["konular"]) == 1


def test_plan_her_konuda_uc_adim_ve_tekrar_takvimi():
    p = plan_uret(["MR10", "MR01", "MR17"])
    for k in p["konular"]:
        assert [a["tur"] for a in k["adimlar"]] == ["fikir", "ornek", "hedefli"]
        assert k["adimlar"][1]["soru"]["metin"]
        assert coz(k["adimlar"][1]["soru"]["metin"], k["adimlar"][1]["soru"]["mod"])["dogrulandi"]
    gunler = [g["gun"] for g in p["takvim"]]
    assert gunler == sorted(gunler) and max(gunler) >= 8
    assert all(g["dakika"] <= p["gun_dakika"] + 8 for g in p["takvim"])


def test_alistirma_ayni_sablonu_arka_arkaya_vermez():
    g = random.Random(1)
    son = []
    for _ in range(30):
        s = alistirma.sec(son=son, g=g)
        if son:
            onceki = {x["id"]: x for x in alistirma.banka()}[son[-1]]
            assert s["sablon"] != onceki["sablon"]
            assert s["tur"] != onceki["tur"]
        son.append(s["id"])


def test_alistirma_konu_ve_yanilgi_suzgeci():
    s = alistirma.sec(tur="Mutlak değer", g=random.Random(2))
    assert s["tur"] == "Mutlak değer"
    s = alistirma.sec(kurallar=["MR18"], g=random.Random(2))
    assert "MR18" in s["tetik"]
    assert len(alistirma.konular()) >= 10


def test_api_uclari():
    from fastapi.testclient import TestClient
    from adim.app import app
    c = TestClient(app)
    r = c.post("/api/cozum", json={"soru": "2(x+3) = 10", "baslangic": "2x + 6 = 10"})
    assert r.status_code == 200 and r.json()["sonuc"] == "x = 2"
    assert c.post("/api/cozum", json={"soru": "x + y = 5"}).status_code == 422
    p = c.post("/api/plan", json={"gozlenen": ["MR10", "MR17"]}).json()
    assert not p["bos"] and p["konular"]
    q = c.get("/api/alistirma", params={"tur": "İkinci derece denklem"}).json()
    assert q["tur"] == "İkinci derece denklem" and q["secenekler"]
    d = c.post("/api/ikiz/denetle", json={"id": q["id"], "cevap": q["secenekler"][0]["metin"]})
    assert d.status_code == 200
