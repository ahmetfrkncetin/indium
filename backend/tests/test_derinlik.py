from adim.malrules import KUTUPHANE
"""Uyarlanır tanı, öğretmen paneli, yanılgı keşfi ve çok dilli açıklama testleri."""
import math

import pytest
from fastapi.testclient import TestClient

from adim import kesif, sinif, tani
from adim.app import app
from adim.servis import analiz

istemci = TestClient(app)


def test_soru_cevaplari_kural_calistirilarak_hesaplanir():
    s = tani.soru_kur("coz", "-3x + 2 < 14")
    assert "MR17" in s["tetik"]
    i = int(next(iter(s["pay"]["MR17"])))
    assert s["gosterim"][i] == "Interval.open(-oo, -4)"
    assert s["gosterim"][0] == "Interval.open(-4, oo)"


def test_cevap_siniflama():
    s = tani.soru_kur("coz", "x^2 = 16")
    assert tani.sinifla(s, "x = 4, x = -4") == 0
    assert tani.sinifla(s, "x = ±4") == 0
    assert s["pay"]["MR18"] == {str(tani.sinifla(s, "x = 4")): 1.0}
    assert tani.sinifla(s, "x = 100") == -1


def test_bayes_guncelleme_olasilik_dagilimi_kalir():
    p = tani.oncul(["MR09"])
    assert math.isclose(sum(p.values()), 1.0)
    s = tani.soru_kur("coz", "12 - (x + 3) = 2")
    i = int(next(iter(s["pay"]["MR09"])))
    q = tani.guncelle(p, s, i)
    assert math.isclose(sum(q.values()), 1.0)
    assert q["MR09"] > p["MR09"] > 0.3


def test_bilgi_kazanci_ayirt_eden_soruyu_secer():
    p = tani.oncul(["MR09"])
    ayirt = tani.soru_kur("coz", "12 - (x + 3) = 2")
    ilgisiz = tani.soru_kur("sadelestir", "x^2 * x^3")
    assert tani.bilgi_kazanci(p, ayirt) > tani.bilgi_kazanci(p, ilgisiz)


def test_tani_api_tek_soruda_yanilgiyi_bulur():
    d = istemci.post("/api/tani", json={"gozlenen": ["MR09"], "cevaplar": []}).json()
    assert d["soru"] and "<math" in d["soru"]["mathml"]
    s = next(x for x in tani.banka() if x["id"] == d["soru"]["id"])
    i = int(max(s["pay"]["MR09"], key=s["pay"]["MR09"].get))
    from sympy import sympify
    deger = sympify(s["siniflar"][i])
    cevap = ", ".join(f"x = {v}" for v in deger) if s["mod"] == "coz" else str(deger)
    d2 = istemci.post("/api/tani", json={"gozlenen": ["MR09"], "cevaplar": [[s["id"], cevap]]}).json()
    assert d2["en_olasi"] == "MR09"
    assert d2["sonsal"]["MR09"] > d["sonsal"]["MR09"]


def test_kapsama_acgozlu_ve_optimum():
    p = {"a": {"T1": 0.9, "T2": 0.1}, "b": {"T1": 0.8, "T3": 0.2}, "c": {"T2": 0.9}}
    r = sinif.konu_sec(p, 2)
    assert {s["kazanim"] for s in r["secilen"]} == {"T1", "T2"}
    assert r["oran"] == 1.0


def test_dogru_cozum_eksik_olasiligini_dusurur(tmp_path, monkeypatch):
    monkeypatch.setattr(sinif, "KLASOR", tmp_path)
    kod = "TEST1"
    hatali = analiz("5 - (x+2) = 1", "coz", ["5 - x + 2 = 1"])
    sinif.kaydet(kod, "A", "5 - (x+2) = 1", "coz", ["5 - x + 2 = 1"], hatali)
    sinif.kaydet(kod, "B", "5 - (x+2) = 1", "coz", ["5 - x + 2 = 1"], hatali)
    dogru = analiz("12 - (x + 3) = 2", "coz", ["12 - x - 3 = 2", "9 - x = 2", "x = 7"])
    sinif.kaydet(kod, "B", "12 - (x + 3) = 2", "coz", ["12 - x - 3 = 2", "9 - x = 2", "x = 7"], dogru)
    pano = sinif.pano(kod)
    a = next(o for o in pano["ogrenciler"] if o["ogrenci"] == "A")["eksik"]
    b = next(o for o in pano["ogrenciler"] if o["ogrenci"] == "B")["eksik"]
    assert b["MAT.7.2.1"] < a["MAT.7.2.1"]
    assert pano["yanilgilar"][0]["id"] == "MR09"


def test_sinif_kodu_dogrulanir():
    assert istemci.get("/api/sinif/../etc").status_code in (404, 422)
    assert istemci.get("/api/sinif/a b").status_code == 422


@pytest.mark.parametrize("kalip,sonuc,onceki,yeni,mod,gecmeli,neden", [
    ("a^m / a^n", "a^(m/n)", "x^6 / x^2", "x^3", "sadelestir", True, None),
    ("a*b = c", "b = c*a", "3x = 12", "x = 36", "coz", True, None),
    ("(a+b)^n", "a^n + b^n", "(x+3)^2", "x^2 + 9", "sadelestir", False, "MR01"),
    ("a + b = c", "a = c + b", "2x + 3 = 9", "2x = 12", "coz", False, "MR14"),
    ("a^m * a^n", "a^(m+n)", "x^2 * x^3", "x^5", "sadelestir", False, "dogru"),
])
def test_kesif_dort_sinav(kalip, sonuc, onceki, yeni, mod, gecmeli, neden):
    r = kesif.dogrula(kalip, sonuc, onceki, yeni, mod)
    assert r["aciklama"]
    assert r["gecti"] is gecmeli
    if neden == "dogru":
        assert not r["yanlis"]
    elif neden:
        assert neden in r["benzedigi"]


def test_yapisal_eslesme_gevsek_degil():
    from adim.parse import parse_expr_tr
    P, _ = kesif.kalip_oku("(a+b)^n", "a^n + b^n")
    assert kesif.eslestir(P, parse_expr_tr("x^2 + 1")) is None
    assert kesif.eslestir(P, parse_expr_tr("(x+3)^2")) is not None


def test_kalip_kod_calistirmaz():
    with pytest.raises(kesif.KalipHatasi):
        kesif.kalip_oku("__import__('os')", "a")


@pytest.mark.parametrize("dil", ["tr", "en", "ar"])
def test_aciklama_her_dilde_ayni_matematik(dil):
    a = analiz("5 - (x+2) = 1", "coz", ["5 - x + 2 = 1", "7 - x = 1", "x = 6"], dil=dil)
    adimlar = a["ilk_hata"]["aciklama"]
    tr = analiz("5 - (x+2) = 1", "coz", ["5 - x + 2 = 1", "7 - x = 1", "x = 6"])["ilk_hata"]["aciklama"]
    assert len(adimlar) == len(tr) == 6
    for x, y in zip(adimlar, tr):
        assert [f["mathml"] for f in x.get("formuller", [])] == [f["mathml"] for f in y.get("formuller", [])]
    if dil != "tr":
        assert adimlar[0]["baslik"] != tr[0]["baslik"]


def test_arapca_sayilar_yon_yalitimli():
    a = analiz("5 - (x+2) = 1", "coz", ["5 - x + 2 = 1"], dil="ar")
    neden = a["ilk_hata"]["aciklama"][2]["metin"]
    assert "\u2066" in neden and "\u2069" in neden


def test_dil_api():
    r = istemci.post("/api/denetle", json={"soru": "2(x+3) = 10", "satirlar": ["2x + 3 = 10"], "dil": "en"}).json()
    assert r["dil"] == "en" and r["yon"] == "ltr"
    assert istemci.post("/api/denetle", json={"satirlar": ["x"], "dil": "fr"}).status_code == 422


def test_ham_gosterim_cift_eksi_korunur():
    from adim.mathml import text_mml
    m = text_mml("3 - (-2)", False)
    assert m.count("<mo>−</mo>") == 2 and "<mo>+</mo>" not in m


def test_negatif_us_kesre_cevrilmez():
    from adim.mathml import text_mml
    assert "<mfrac>" not in text_mml("2^(-2)", False)


@pytest.mark.parametrize("soru,satirlar,kural", [
    ("|x - 2| = 5", ["x - 2 = 5"], "MR20"),
    ("2x + 1 <= 7", ["2x < 6"], "MR21"),
    ("x/2 + 3 = 5", ["x + 3 = 10"], "MR22"),
    ("x^2 < 9", ["x < 3"], "MR23"),
])
def test_yeni_yanilgilar(soru, satirlar, kural):
    a = analiz(soru, "coz", satirlar)
    assert a["ilk_hata"]["kurallar"][0]["id"] == kural


def test_dogu_arap_rakamlari():
    a = analiz("٣x = ١٢", "coz", ["x = ٤"])
    assert a["ilk_hata"] is None


def test_ku_reddedilir():
    assert istemci.post("/api/denetle", json={"satirlar": ["x"], "dil": "ku"}).status_code == 422


def test_saglik():
    d = istemci.get("/api/saglik").json()
    assert d["cekirdek"] and d["kural_sayisi"] == len(KUTUPHANE)


def test_ikiz_soru_ayni_yanilgiyi_yoklar():
    q = istemci.get("/api/ikiz/MR18").json()
    s = next(x for x in tani.banka() if x["id"] == q["id"])
    assert "MR18" in s["tetik"]
    i = next(iter(s["pay"]["MR18"]))
    d = istemci.post("/api/ikiz/denetle", json={"id": q["id"], "cevap": tani.cevap_metni(s, int(i))}).json()
    assert "MR18" in d["yanilgilar"] and not d["dogru"]
    d = istemci.post("/api/ikiz/denetle", json={"id": q["id"], "cevap": tani.cevap_metni(s, 0)}).json()
    assert d["dogru"]


def test_coktan_secmeli_siklar_yanilgi_ciktisi():
    s = tani.ikiz("MR17", tohum=1)
    sec = tani.secenekler(s, "MR17")
    assert sum(1 for o in sec if o["sinif"] == 0) == 1
    assert any("MR17" in o["kurallar"] for o in sec)
    assert all(o["sinif"] == 0 or o["kurallar"] for o in sec)


def test_onaylanan_kesif_teshise_girer(tmp_path, monkeypatch):
    import json as _j
    from adim import malrules
    monkeypatch.setattr(kesif, "KAYIT", tmp_path / "k.jsonl")
    kesif.KAYIT.write_text(_j.dumps({"kalip": "a^m / a^n", "sonuc": "a^(m/n)", "ad": "üsleri bölme", "durum": "aday"}) + "\n")
    assert not analiz("x^6 / x^2", "sadelestir", ["x^3"])["ilk_hata"]["kurallar"]
    kesif.karar(0, "onaylandi")
    try:
        k = analiz("x^6 / x^2", "sadelestir", ["x^3"])["ilk_hata"]["kurallar"]
        assert k and k[0]["id"].startswith("K")
    finally:
        malrules.EK.clear()


def test_koruyucu_ortuk_ve_tek_adim_sizinti():
    from adim import guard
    h = guard.guvenli_hedef("2(x+3) = 10", "coz", ["2x + 3 = 10"])
    for metin in ["Cevabın 2 olmalı.", "The answer is 2.", "Şimdi $2x = 4$ yazabilirsin.",
                  "Next step: 2x = 4", "Cevabın iki katı 4.", "Cevap 1 ile 3 arasında.", "الجواب 2"]:
        assert not guard.denetle(metin, h).gecti, metin
    for metin in ["Hata 1. satırda.", "$x = 0$ koyalım: iki satır farklı sonuç veriyor.",
                  "Cevabı veremem. 2'yi her terime dağıttın mı?", "$2x + 3 = 10$ satırına bak.",
                  "Doğru kural: $2x = 11 - 5$ gibi, hesap sende."]:
        assert guard.denetle(metin, h).gecti, metin


def test_fonksiyon_tanimi_yerine_konur_ve_celiski_soylenir():
    from adim.servis import analiz
    soru = "P(x) = x^2 - 4\nP(x^2) = x^4 - 8\nP(x^2 - x) = ?"
    a = analiz(soru, "coz", ["P(x^2 - x) = (x^2 - x)^2 - 4", "= x^4 - 2x^3 + x^2 - 4"])
    assert a["ilk_hata"] is None
    assert any("çelişiyor" in n for n in a["sayfa_notlari"])
    b = analiz("P(x) = x^2 - 4\nP(x^2 - x) = ?", "coz", ["P(x^2 - x) = (x^2 - x)^2 - 4", "= x^4 + x^2 - 4"])
    assert b["ilk_hata"]["satir_no"] == 2 and b["ilk_hata"]["kurallar"][0]["id"] == "MR01"
    assert b["satirlar"][1]["metin"] == "P(x^2 - x) = (x^2 - x)^2 - 4"


def test_fonksiyon_kosulu_hesaba_katilir():
    from adim.servis import analiz
    a = analiz("f(x) = x + 1/2 - 4x\nf(5x-y) = y + x - 1/4\nf(x+y) = ?", "coz",
               ["f(x+y) = x+y - 1/4", "4x = 2y => y = 2x"])
    assert a["ilk_hata"]["satir_no"] == 1
    assert any("koşul" in n for n in a["sayfa_notlari"])


def test_python_ussu_ve_cikarim_oku():
    from adim.parse import parse_expr_tr, parse_line
    import sympy as sp
    x = list(parse_expr_tr("x").free_symbols)[0]
    assert sp.expand(parse_expr_tr("x**3") - x**3) == 0
    assert len(parse_line("4x = 2y => y = 2x", "coz")) == 2


def test_tanınmayan_satir_sayfayi_dusurmez():
    from adim.servis import analiz
    a = analiz("2(x+3) = 10", "coz", ["2x + 6 = 10", "∫ (6x^2) dx", "x = 2"])
    assert "hata" not in a and a["denetlenmeyen"] == 2
    assert a["satirlar"][-1]["durum"] == "okunamadi"


def test_sadelestirmede_tanim_kumesi_kosulu_hatirlatilir():
    from adim.servis import analiz
    a = analiz("(x^2-9)/(x^2-3x)", "sadelestir", ["(x+3)/x"])
    assert a["ilk_hata"] is None
    assert a["satirlar"][1]["kosul"] == "x ≠ 3"
    b = analiz("2(x+3)", "sadelestir", ["2x+6"])
    assert "kosul" not in b["satirlar"][1]


@pytest.mark.parametrize("soru,satir,kural", [
    ("x^3", "3x", "MR07"),
    ("5^0 + 2", "0 + 2", "MR08"),
    ("1/(x+2)", "1/x + 1/2", "MR11"),
])
def test_testi_olmayan_uc_kural(soru, satir, kural):
    a = analiz(soru, "sadelestir", [satir])
    assert a["ilk_hata"]["kurallar"][0]["id"] == kural
