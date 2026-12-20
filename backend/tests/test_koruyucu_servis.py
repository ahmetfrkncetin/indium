from adim.malrules import KUTUPHANE
"""Cevap sızıntısı koruyucusu, kök neden ve uçtan uca servis testleri."""
import pytest
from fastapi.testclient import TestClient

from adim.app import app
from adim.curriculum import root_causes
from adim.guard import Hedef, denetle
from adim.servis import analiz

DENKLEM = Hedef.kur("2(x+3) = 10", "coz")
SADE = Hedef.kur("(x+3)^2 - x^2", "sadelestir")
ESITSIZLIK = Hedef.kur("-2x < 6", "coz")


@pytest.mark.parametrize("metin", [
    "Sonuç olarak $x = 2$ bulunur.", "x=2", "Cevap 2'dir.", "x = 2 olmalı.",
])
def test_denklem_sizintisi_engellenir(metin):
    assert not denetle(metin, DENKLEM).gecti


@pytest.mark.parametrize("metin", [
    "Önce parantezi dağıt: $2(x+3) = 2x + 6$.", "Her iki tarafı 2'ye böl.",
    "$x = 5$ dene, sağlıyor mu?", "x = −2 koyalım: sol taraf 2 çıkıyor.",
])
def test_denklem_guvenli_metin_gecer(metin):
    assert denetle(metin, DENKLEM).gecti


def test_yanlis_bilgi_engellenir():
    assert not denetle("$2^3 = 6$ olduğunu hatırla.", DENKLEM).gecti
    assert not denetle("$(x+3)^2 = x^2+9$", SADE).gecti


def test_sadelestirme_sizintisi_ve_atama():
    assert not denetle("İfade $6x + 9$ olur.", SADE).gecti
    assert denetle("x = 2 koyalım: önceki satır 21 çıkıyor.", SADE).gecti
    assert denetle("$(a+b)^2 \\ne a^2 + b^2$ olduğunu hatırla.", SADE).gecti


def test_esitsizlik_tek_nokta_sizinti_sayilmaz():
    assert denetle("x = −5 bu satırı sağlıyor ama önceki satırı sağlamıyor.", ESITSIZLIK).gecti
    assert not denetle("Yani $x > -3$.", ESITSIZLIK).gecti


def test_kok_neden_birikimli():
    tek = {k.kazanim: k.olasilik for k in root_causes(["MR01"])}
    uc = {k.kazanim: k.olasilik for k in root_causes(["MR01", "MR09", "MR10"])}
    assert uc["MAT.9.1.4"] > tek["MAT.9.1.4"]


@pytest.mark.parametrize("soru,mod,satirlar", [
    ("2(x+3) = 10", "coz", ["2x + 3 = 10", "2x = 7", "x = 3.5"]),
    ("2x + 5 = 11", "coz", ["2x = 16", "x = 8"]),
    ("x^2 = 16", "coz", ["x = 4"]),
    ("-2x < 6", "coz", ["x < -3"]),
    ("(x+3)^2 - x^2", "sadelestir", ["= x^2 + 9 - x^2", "= 9"]),
])
def test_ipuclari_cevabi_vermez(soru, mod, satirlar):
    a = analiz(soru, mod, satirlar)
    hedef = Hedef.kur(soru, mod)
    h = a["ilk_hata"]
    assert h is not None and h["karsi_ornek"] is not None
    for ip in h["ipuclari"]:
        assert denetle(ip["metin"], hedef).gecti, ip


def test_api_uc_noktalari():
    c = TestClient(app)
    r = c.post("/api/denetle", json={"soru": "2(x+3) = 10", "mod": "coz", "satirlar": ["2x + 6 = 10", "x = 2"]})
    assert r.status_code == 200 and r.json()["ilk_hata"] is None
    r = c.post("/api/denetle", json={"soru": "", "mod": "coz", "satirlar": ["2x + = 10"]})
    assert r.status_code == 422
    assert len(c.get("/api/kurallar").json()) == len(KUTUPHANE)


@pytest.mark.parametrize("girdi,beklenen", [
    ("5 - (x + 2) = 1", "5−(x+2)=1"),
    ("4 - 2(x-1) = 10", "4−2(x−1)=10"),
    ("a - b - c", "a−b−c"),
])
def test_mathml_cikarilan_parantez_korunur(girdi, beklenen):
    import re
    from adim.mathml import line_mml
    from adim.parse import parse_line
    m = line_mml(parse_line(girdi, "coz")[0])
    assert re.sub("<[^>]+>", "", m).replace("&InvisibleTimes;", "") == beklenen


def test_okuma_hizalama_soru_tekrari():
    from adim.reader import _hizala
    out = {"soru": "5 - (x + 2) = 1", "mod": "coz", "satirlar": [
        {"metin": "5 - (x+2) = 1", "kutu": [1, 2, 3, 4], "guven": 0.9},
        {"metin": "5 - x + 2 = 1", "kutu": [5, 6, 7, 8], "guven": 0.98}]}
    _hizala(out)
    assert [s["metin"] for s in out["satirlar"]] == ["5 - x + 2 = 1"] and out["soru_kutu"] == [1, 2, 3, 4]
    out = {"soru": "", "mod": "coz", "satirlar": [{"metin": "x^2 = 16", "kutu": [0, 0, 1, 1]},
                                                  {"metin": "x = 4", "kutu": [0, 2, 1, 3]}]}
    _hizala(out)
    assert out["soru"] == "x^2 = 16" and len(out["satirlar"]) == 1


def test_carpma_noktasi_ondalik_degil():
    from adim.parse import parse_line
    assert str(parse_line("2^3 . 2^2", "sadelestir")[0].parts[0]) == "2**3*2**2"
    assert parse_line("x = 3.5", "coz")[0].parts[1] == 3.5


def test_ogrencinin_kendi_satiri_sizinti_sayilmaz():
    from adim.guard import guvenli_hedef
    h = guvenli_hedef("x^2 = 16", "coz", ["x = 4"])
    assert denetle("$x = 4$ doğru ama eksik. Başka hangi değer olabilir?", h).gecti
    assert not denetle("Diğer çözüm $x = -4$.", h).gecti


def test_gercek_foto_virgullu_soru_cokmez_ve_okuma_onerisi():
    from adim.servis import analiz
    satirlar = ["1/2 x + x^2 = 64x^3", "1/2 x = 64x^3 - x^2", "x/2 + x^2/1 = 64x^3",
                "x/2 + 2x^2/2 = 64x^3", "(x + 2x^2)/2 = 64x^3"]
    a = analiz("1/2 x + x^2 = (4x^3), x = ?", "coz", satirlar)
    assert a["okuma_onerisi"] == {"soru": "1/2 x + x^2 = (4x)^3, x = ?", "tum_dogru": True}
    a = analiz("1/2 x + x^2 = (4x)^3, x = ?", "coz", satirlar)
    assert a["ilk_hata"] is None


def test_okuma_onerisi_gercek_hatayi_ortmez():
    from adim.servis import analiz
    a = analiz("(x+3)^2 - x^2", "sadelestir", ["= x^2 + 9 - x^2", "= 9"])
    assert a["ilk_hata"] is not None and a.get("okuma_onerisi") is None


def test_api_beklenmeyen_hata_json_doner():
    from fastapi.testclient import TestClient
    from adim.app import app
    r = TestClient(app, raise_server_exceptions=False).post(
        "/api/denetle", json={"soru": "x = (1, 2)", "mod": "coz", "satirlar": ["x = 1"]})
    assert r.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize("soru,mod,satirlar,degisen,dogru", [
    ("2(x+3) = 10", "coz", ["2x + 3 = 10"], "2(x+3)→2x+3", "2(x+3)=2x+6"),
    ("(x+3)^2 - x^2", "sadelestir", ["= x^2 + 9 - x^2"], "(x+3)2→x2+9", "(x+3)2=x2+6x+9"),
    ("5 - (x + 2) = 1", "coz", ["5 - x + 2 = 1"], "−(x+2)→−x+2", "−(x+2)=−x−2"),
    ("2x + 5 = 11", "coz", ["2x = 11 + 5"], None, "2x=11−5"),
])
def test_adim_adim_aciklama(soru, mod, satirlar, degisen, dogru):
    import re
    t = lambda m: re.sub("<[^>]+>", "", m).replace("&InvisibleTimes;", "")
    ac = analiz(soru, mod, satirlar)["ilk_hata"]["aciklama"]
    basliklar = [a["baslik"] for a in ac]
    assert basliklar[:4] == ["Nereye kadar doğru", "Bu adımda ne değişti", "Neden yanlış", "Yanlış uygulanan kural"]
    if degisen:
        assert t(ac[1]["formuller"][0]["mathml"]) == degisen
    d = next(a for a in ac if a["baslik"] == "Doğrusu")
    assert d["gizli"] and t(d["formuller"][0]["mathml"]) == dogru


def test_aciklama_cevabi_vermez():
    ac = analiz("(x+1)/x", "sadelestir", ["= 1"])["ilk_hata"]["aciklama"]
    d = next(a for a in ac if a["baslik"] == "Doğrusu")
    assert "gösterilmiyor" in d["metin"] and "formuller" not in d
    ac = analiz("x^2 = 16", "coz", ["x = 4"])["ilk_hata"]["aciklama"]
    assert all("Doğrusu" != a["baslik"] for a in ac)
