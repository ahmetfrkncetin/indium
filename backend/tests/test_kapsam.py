import io

import pytest
import sympy as sp
from PIL import Image, ImageDraw

from adim import reader, tani
from adim.cozum import CozulemezHata, coz
from adim.guard import denetle, guvenli_hedef
from adim.malrules import KUTUPHANE, diagnose
from adim.parse import parse_line, parse_solution
from adim.servis import analiz
from adim.verify import _solution_set, check_solution, compare_expr, first_error

X = sp.Symbol("x", real=True)


def kume(metin, mod="coz"):
    ln = parse_line(metin, mod)[0]
    r = ln.as_relation()
    syms = sorted(getattr(r, "free_symbols", set()), key=str)
    return _solution_set(r, syms[0] if syms else X)


@pytest.mark.parametrize("metin,beklenen", [
    ("x = 2 veya x = -3", sp.FiniteSet(-3, 2)),
    ("x = ±3", sp.FiniteSet(-3, 3)),
    ("x₁ = 1, x₂ = 4", sp.FiniteSet(1, 4)),
    ("Ç = {2, 5}", sp.FiniteSet(2, 5)),
    ("Ç = ∅", sp.S.EmptySet),
    ("Ç = ℝ − {2}", sp.Complement(sp.S.Reals, sp.FiniteSet(2))),
    ("Ç = (-1, 4]", sp.Interval.Lopen(-1, 4)),
    ("-1 < x ≤ 4", sp.Interval.Lopen(-1, 4)),
    ("a) x = 7", sp.FiniteSet(7)),
])
def test_cozum_yazimlari(metin, beklenen):
    assert kume(metin) == beklenen


@pytest.mark.parametrize("a,b", [
    ("1,5 + 2", "3,5"), ("6 : 3", "2"), ("%20 * 50", "10"), ("log_2(8)", "3"), ("log(100)", "2"),
    ("ln(e)", "1"), ("sin(30°)", "1/2"), ("cos(60°)", "1/2"), ("sin^2 x + cos^2 x", "1"),
])
def test_ifade_yazimlari(a, b):
    ea = parse_line(a, "sadelestir")[0].parts[0]
    eb = parse_line(b, "sadelestir")[0].parts[0]
    assert compare_expr(ea, eb).dogru


def test_sistem_satiri():
    ln = parse_line("2x + y = 7; x - y = 2", "coz")[0]
    assert ln.kind == "bilesik" and ln.rel is sp.And and len(ln.parts) == 2


def test_negatif_ornekleme_kokun_karesini_yakalar():
    a = parse_line("sqrt(x^2)", "sadelestir")[0].parts[0]
    assert not compare_expr(a, X).dogru


def test_rasyonel_denklem_yedek_cozucu():
    assert kume("x/(x-2) = 2/(x-2) + 1") == sp.Complement(sp.S.Reals, sp.FiniteSet(2))


def test_logaritmali_toplam_cozulur():
    assert kume("log_3(x) + log_3(x - 8) = 2") == sp.FiniteSet(9)


def test_trig_aralikta():
    assert kume("sin(x) = 1/2, 0° <= x < 360°") == sp.FiniteSet(sp.pi / 6, 5 * sp.pi / 6)


def _durumlar(satirlar):
    return [(s.verdict.hukum, s.verdict.iliski) for s in check_solution(parse_solution(satirlar))]


def test_kare_alma_genislemesi_dogru_sayilir_ama_cevapta_kalirsa_hata():
    d = _durumlar(["√(x+3) = x - 3", "x + 3 = (x-3)^2", "x^2 - 7x + 6 = 0", "x = 1 veya x = 6", "x = 6"])
    assert d[0][1] == "genisleme" and d[1][0] == "esdeger_ispat"
    assert d[2] == ("yanlis", "yabanci_kok")
    d = _durumlar(["√(x+3) = x - 3", "x + 3 = (x-3)^2", "x^2 - 7x + 6 = 0", "x = 6"])
    assert all(h != "yanlis" for h, _ in d)


def test_payda_ile_carpma_genislemesi():
    d = _durumlar(["(x^2-4)/(x-2) = 0", "x^2 - 4 = 0", "x = 2 veya x = -2"])
    assert d[0][1] == "genisleme" and d[1] == ("yanlis", "yabanci_kok")


def test_sistem_satirlari():
    d = _durumlar(["2x + y = 7; x - y = 2", "3x = 9", "x = 3", "y = 1"])
    assert all(h == "esdeger_ispat" for h, _ in d)
    d = _durumlar(["2x + y = 7; x - y = 2", "3x = 5"])
    assert d[0] == ("yanlis", "sistem_disi")


def _teshis(onceki, yeni, mod="sadelestir"):
    st = first_error(check_solution(parse_solution([onceki, yeni], mod)))
    assert st is not None
    es = diagnose(st.onceki, st.yeni)
    return [e.kural.id for e in es], es


@pytest.mark.parametrize("onceki,yeni,kural,mod", [
    ("3 * 2/7", "6/21", "MR24", "sadelestir"),
    ("(2/3) / (4/5)", "(3/2) * (4/5)", "MR25", "sadelestir"),
    ("%20 * 150", "20 * 150", "MR26", "sadelestir"),
    ("0,2 * 0,3", "0,6", "MR27", "sadelestir"),
    ("5 - (-3)", "2", "MR28", "sadelestir"),
    ("2 + 3 * 4", "20", "MR29", "sadelestir"),
    ("2x + 3", "5x", "MR30", "sadelestir"),
    ("-3^2", "9", "MR31", "sadelestir"),
    ("x/3 = 4/5", "4x = 3*5", "MR32", "coz"),
    ("sqrt(x^2) = 4", "x = 4", "MR33", "coz"),
    ("log_2(x + 8)", "log_2(x) + 3", "MR34", "sadelestir"),
    ("log_2(8x)", "3 log_2(x)", "MR35", "sadelestir"),
    ("sin(x + 30°)", "sin(x) + 1/2", "MR36", "sadelestir"),
])
def test_yeni_kurallar(onceki, yeni, kural, mod):
    ids, _ = _teshis(onceki, yeni, mod)
    assert kural in ids


def test_kutuphane_37():
    assert len(KUTUPHANE) == 37
    assert {r.id for r in KUTUPHANE} >= {f"MR{i:02d}" for i in range(1, 38)}


def test_bilesik_teshis():
    ids, es = _teshis("2 - (x + 3) + 5^0", "2 - x + 3 + 0")
    assert es and es[0].eslik is not None
    assert {es[0].kural.id, es[0].eslik.id} == {"MR08", "MR09"}


def test_bilesik_servis_ciktisi():
    a = analiz("2 - (x + 3) + 5^0", "sadelestir", ["= 2 - x + 3 + 0"])
    assert sorted(a["ilk_hata"]["bilesik"]) == ["MR08", "MR09"]
    birincil = [k["id"] for k in a["ilk_hata"]["kurallar"] if k["birincil"]]
    assert sorted(birincil) == ["MR08", "MR09"]


def test_ikincil_hatalar():
    a = analiz("3(x - 2) = x + 4", "coz", ["3x - 2 = x + 4", "2x = 2 + 4 + 2", "x = 4"])
    assert a["ilk_hata"]["satir_no"] == 1
    assert [h["satir_no"] for h in a["ikincil"]] == [2]
    isaretli = [r for r in a["satirlar"] if r.get("ikincil")]
    assert len(isaretli) == 1


def test_ikincil_yoksa_bos():
    a = analiz("3(x - 2) = x + 4", "coz", ["3x - 2 = x + 4", "2x = 6", "x = 3"])
    assert a["ikincil"] == []


def test_sistem_disi_karsi_ornek_cevap_vermez():
    a = analiz("2x + y = 7; x - y = 2", "coz", ["3x = 9", "x = 3", "y = 2"])
    ko = a["ilk_hata"]["karsi_ornek"]
    assert ko and "1" not in ko["metin"]


@pytest.mark.parametrize("soru,sonuc", [
    ("2x + y = 7; x - y = 2", "x = 3"),
    ("3x + 2y = 12; 2x + 5y = 19", "x = 2"),
    ("x + y = 2; x + y = 5", "Çözüm yok"),
    ("2x + 4y = 6; x + 2y = 3", "Sonsuz çözüm"),
    ("log_2(x + 1) = 3", "x = 7"),
    ("log_3(x) + log_3(x - 8) = 2", "x = 9"),
    ("2^x = 5", "log_2(5)"),
    ("sin(x) = 1/2, 0° <= x < 360°", "x = 30° veya x = 150°"),
    ("cos(x) = 2", "Çözüm yok"),
    ("-1 < 2x + 3 < 7", "-2 < x < 2"),
    ("x/(x-2) = 2/(x-2) + 1", "x ≠ 2"),
    ("f(x) = 2x + 3 ise f(4)", "11"),
    ("f(x) = 3x - 2, f(a) = 10 ise a", "a = 4"),
    ("log_2(8x)", "3 + log_2(x)"),
    ("0,2 * 0,3", "0,06"),
])
def test_dogru_yol_yeni_turler(soru, sonuc):
    r = coz(soru)
    assert r["dogrulandi"]
    assert sonuc in r["sonuc"]


def test_sistem_yolu_her_satiri_denetler():
    r = coz("2x + y = 7; x - y = 2")
    assert r["tur"] == "sistem" and r["denetlenen_adim"] >= 5


def test_trig_genel_cozum():
    r = coz("tan(x) = 1")
    assert "k ∈ ℤ" in r["sonuc"]


def test_ortaokul_yolu_kural_etiketi():
    assert "MR25" in coz("(2/3) / (4/5)")["adimlar"][1]["kurallar"]
    assert "MR28" in coz("3 - (-5)")["adimlar"][1]["kurallar"]


def test_cozulemeyen_sistem_turu():
    with pytest.raises(CozulemezHata):
        coz("x + y + z = 1; x - y = 2")


def test_koruyucu_kume_ve_sistem_sizintisi():
    h = guvenli_hedef("x^2 - 5x + 6 = 0", "coz", ["(x-2)(x-3)=0"])
    assert not denetle("Ç = {2, 3} olur.", h).gecti
    assert not denetle("Cevap: x = 2 veya x = 3.", h).gecti
    assert denetle("Her çarpanı ayrı ayrı sıfıra eşitle.", h).gecti
    h = guvenli_hedef("2x + y = 7; x - y = 2", "coz", ["3x = 9"])
    assert not denetle("Buradan $y = 1$ çıkar.", h).gecti
    assert denetle("İki denklemi taraf tarafa topla.", h).gecti


def test_cift_hipotez_oturumu():
    d = tani.Oturum(["MR08", "MR09"], [], ["MR08", "MR09"]).durum()
    assert "MR08+MR09" in d["sonsal"]
    assert d["soru"] is not None


def test_cift_sorusu_birlesik_cevap():
    s = next(q for q in tani.banka() if "MR08" in q["tetik"] and "MR09" in q["tetik"])
    c = tani.cift_sorusu(s, "MR08", "MR09")
    assert "MR08+MR09" in c["pay"]
    assert abs(sum(c["pay"]["MR08+MR09"].values()) - 1) < 1e-9


def _sayfa():
    img = Image.new("RGB", (900, 700), (245, 244, 240))
    d = ImageDraw.Draw(img)
    for i in range(7):
        y = 80 + i * 80
        d.rectangle([80, y, 80 + 520 + (i % 3) * 60, y + 22], fill=(30, 30, 30))
    return img


def test_egiklik_bulunur_ve_kucuk_egiklige_dokunulmaz():
    img = _sayfa()
    assert reader.egiklik_bul(img) == 0.0
    egik = img.rotate(35, expand=True, fillcolor=(245, 244, 240))
    assert abs(reader.egiklik_bul(egik) + 35) <= 1.0
    for aci in (3, 15, -20):
        az = img.rotate(aci, expand=True, fillcolor=(245, 244, 240))
        assert reader.egiklik_bul(az) == 0.0


def test_hazirla_egikligi_duzeltir():
    buf = io.BytesIO()
    _sayfa().rotate(-35, expand=True, fillcolor=(245, 244, 240)).save(buf, format="JPEG")
    reader.hazirla(buf.getvalue())
    assert abs(reader.hazirla.son_aci - 35) <= 1.0


def test_iki_sutun_siralamasi():
    out = {"satirlar": [
        {"metin": "a1", "kutu": [50, 100, 400, 140]}, {"metin": "b1", "kutu": [560, 100, 950, 140]},
        {"metin": "a2", "kutu": [50, 200, 400, 240]}, {"metin": "b2", "kutu": [560, 200, 950, 240]},
        {"metin": "a3", "kutu": [50, 300, 400, 340]},
    ]}
    reader._sutun_sirala(out)
    assert [s["metin"] for s in out["satirlar"]] == ["a1", "a2", "a3", "b1", "b2"]
    assert out["iki_sutun"]


def test_tek_sutuna_dokunulmaz():
    out = {"satirlar": [{"metin": f"s{i}", "kutu": [50 + i * 20, 100 * i, 600, 100 * i + 40]} for i in range(5)]}
    reader._sutun_sirala(out)
    assert [s["metin"] for s in out["satirlar"]] == [f"s{i}" for i in range(5)]
    assert "iki_sutun" not in out


def test_soru_araligi_adimlara_tasinir():
    soru = "2sin(x) - 1 = 0, 0° <= x < 360°"
    a = analiz(soru, "coz", ["sin(x) = 1/2", "x = 30° veya x = 150°"])
    assert a["ilk_hata"] is None
    a = analiz(soru, "coz", ["sin(x) = 1/2", "x = 30°"])
    assert a["ilk_hata"]["satir_no"] == 2 and "150°" in a["ilk_hata"]["karsi_ornek"]["metin"]
    assert [k["id"] for k in a["ilk_hata"]["kurallar"]] == ["MR37"]
    a = analiz(soru, "coz", ["sin(x) = 1/2", "x = 30° veya x = 150° veya x = 390°"])
    assert "390°" in a["ilk_hata"]["karsi_ornek"]["metin"]


def test_kosullu_ikinci_derece():
    a = analiz("x^2 - 5x + 6 = 0, x > 2", "coz", ["(x-2)(x-3) = 0", "x = 3"])
    assert a["ilk_hata"] is None
    a = analiz("x^2 - 5x + 6 = 0, x > 2", "coz", ["(x-2)(x-3) = 0", "x = 2 veya x = 3"])
    assert a["ilk_hata"]["satir_no"] == 2
