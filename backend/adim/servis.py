from __future__ import annotations

import contextvars
import html
import re

from typing import Dict, List, Optional, Sequence

import sympy as sp

from . import guard
from .curriculum import KAZANIMLAR, root_causes
from .malrules import KURAL, diagnose
from .mathml import expr_mml, line_mml, text_mml
from .parse import ParseError, parse_line, parse_solution
from .verify import _pick_point, _symbols, tanim_kaybi, BILINMIYOR, Step, check_solution, compare_expr, counterexample_expr, first_error


_DERECE = contextvars.ContextVar("derece", default=False)


def _sayi(v) -> str:
    v = sp.nsimplify(v)
    if _DERECE.get() and v.free_symbols == set():
        d = sp.nsimplify(v * 180 / sp.pi)
        if d.is_Rational and d.q <= 12:
            return (f"{d.p}°" if d.q == 1 else f"{d.p}/{d.q}°").replace("-", "−")
    if v.is_Integer:
        return str(int(v)).replace("-", "−")
    if v.is_Rational:
        return f"{v.p}/{v.q}".replace("-", "−")
    try:
        f = float(v)
        return (f"{f:.4g}").replace(".", ",").replace("-", "−")
    except Exception:
        return str(v)


def _degerler(d: Dict) -> str:
    return ", ".join(f"{k} = {_sayi(v)}" for k, v in d.items())


def _ifade_karsi_ornek(ce: Dict, taraf: str = "") -> Optional[Dict]:
    if not ce:
        return None
    bas = f"{_degerler(ce['degerler'])} koyalım:" if ce["degerler"] else "Hesaplayalım:"
    if taraf:
        on = f"Bu adımda denklemin {taraf} tarafı değişmiş. "
        ne = f"{taraf} tarafı"
        metin = (f"{on}{bas} önceki satırın {ne} {_sayi(ce['sol'])}, bu satırın {ne} {_sayi(ce['sag'])} çıkıyor. "
                 "Doğru bir dönüşümde ikisi her sayı için aynı çıkardı.")
    else:
        metin = (f"{bas} önceki satır {_sayi(ce['sol'])}, bu satır {_sayi(ce['sag'])} çıkıyor. "
                 "İki ifade eşit olsaydı her sayı için aynı sonucu verirdi.")
    return {
        "metin": metin,
        "degerler": {k: _sayi(v) for k, v in ce["degerler"].items()},
        "onceki": _sayi(ce["sol"]), "yeni": _sayi(ce["sag"]),
    }


def karsi_ornek_adaylari(step: Step, hedef) -> List[Dict]:
    out: List[Dict] = []
    ce = step.verdict.karsi_ornek
    v = step.verdict
    if v.iliski == "sistem_disi":
        return [{"metin": "Bu satır sorudaki denklemlerden çıkmıyor. Hangi iki denklemi topladığını ya da "
                          "çıkardığını, katsayıları neyle çarptığını kontrol et.", "degerler": {}}]
    if v.iliski == "alan_disi" and ce:
        x, p = next(iter(ce["degerler"].items()))
        return [{"metin": f"{x} = {_sayi(p)} denklemi sağlıyor ama sorudaki aralık koşulunu sağlamıyor. "
                          "Bulduğun değerleri koşulla karşılaştır.", "degerler": {x: _sayi(p)}, "saglayan": "yeni"}]
    if v.iliski == "yabanci_kok" and ce and v.detay.get("onceki_cozum") is sp.S.EmptySet:
        x, p = next(iter(ce["degerler"].items()))
        return [{"metin": f"{x} = {_sayi(p)} değerini ilk denklemde yerine koy: denklem sağlanmıyor. "
                          "Bu değer kare alırken ya da paydayla çarparken aday olarak eklenmişti.",
                 "degerler": {x: _sayi(p)}, "saglayan": "yeni"}]
    iliskili = ("rel", "bilesik")
    if step.onceki.kind not in iliskili or step.yeni.kind not in iliskili:
        a = _ifade_karsi_ornek(ce) if ce and "sol" in ce else None
        if a:
            out.append(a)
        return out
    if step.onceki.kind == "rel" and step.yeni.kind == "rel":
        out += _taraf_karsi_ornekleri(step, hedef)
    return out + _kume_karsi_ornekleri(step)


def _taraf_karsi_ornekleri(step: Step, hedef) -> List[Dict]:
    out: List[Dict] = []
    avoid = list(hedef.cozum) if hedef is not None and isinstance(hedef.cozum, sp.FiniteSet) else []
    (l1, r1), (l2, r2) = step.onceki.parts, step.yeni.parts
    for (x1, x2), (y1, y2), ad in (((l1, l2), (r1, r2), "sol"), ((r1, r2), (l1, l2), "sağ")):
        try:
            ayni = y1 == y2 or compare_expr(y1, y2).dogru
        except Exception:
            ayni = False
        if ayni:
            ce2 = counterexample_expr(x1, x2, avoid=avoid)
            a = _ifade_karsi_ornek(ce2, ad)
            if a:
                out.append(a)
    return out


def _kume_karsi_ornekleri(step: Step) -> List[Dict]:
    out: List[Dict] = []
    det = step.verdict.detay
    if det:
        x = sp.Symbol(det["degisken"], real=True)
        extra = sp.Complement(det["yeni_cozum"], det["onceki_cozum"])
        lost = sp.Complement(det["onceki_cozum"], det["yeni_cozum"])
        for kume, yon in ((extra, "yeni"), (lost, "onceki")):
            if kume is sp.S.EmptySet:
                continue
            v = _pick_point(kume)
            if v is None:
                continue
            if yon == "yeni":
                t = f"{x} = {_sayi(v)} bu satırı sağlıyor ama önceki satırı sağlamıyor."
            else:
                t = f"{x} = {_sayi(v)} önceki satırı sağlıyor ama bu satırı sağlamıyor."
            out.append({"metin": t + " Doğru bir adım çözümleri değiştirmez.", "degerler": {str(x): _sayi(v)},
                        "saglayan": yon})
    if step.verdict.iliski == "kok_kaybi":
        out.append({"metin": "Önceki satırın bir çözümü bu satırda kayboldu. "
                             "Önceki satırı sağlayan başka hangi sayılar olabilir? Negatif sayıları da düşün.",
                    "degerler": {}})
    elif step.verdict.iliski == "yabanci_kok":
        out.append({"metin": "Bu satır, önceki satırın sağlamadığı bir sayıyı da çözüm olarak kabul ediyor.",
                    "degerler": {}})
    else:
        out.append({"metin": "Bu iki satırın çözümleri aynı değil. Bir sayı seçip ikisine de yerleştirerek kontrol et.",
                    "degerler": {}})
    return out


def karsi_ornek_sec(step: Step, hedef) -> Optional[Dict]:
    for a in karsi_ornek_adaylari(step, hedef):
        if hedef is None or guard.denetle(a["metin"], hedef).gecti:
            return a
    return None


HUKUM_METNI = {
    "esdeger_ispat": "Doğru (ispatlı)",
    "esdeger_olasiliksal": "Doğru (olasılıksal)",
    "yanlis": "Hatalı",
    "bilinmiyor": "Denetlenemedi",
}


_US_ICERDE = re.compile(r"\(([^()]*?)\^(\w+|\([^()]*\))\)")
_US_DISARDA = re.compile(r"\(([^()]*)\)\^(\w+|\([^()]*\))")


def okuma_alternatifleri(metin: str) -> List[str]:
    out = []
    for m in _US_ICERDE.finditer(metin):
        out.append(metin[:m.start()] + f"({m.group(1)})^{m.group(2)}" + metin[m.end():])
    for m in _US_DISARDA.finditer(metin):
        out.append(metin[:m.start()] + f"({m.group(1)}^{m.group(2)})" + metin[m.end():])
    return [o for o in dict.fromkeys(out) if o != metin]


def _okuma_onerisi(soru: str, mod: str, satirlar: Sequence[str], fe_index: int) -> Optional[Dict]:
    if fe_index != 1:
        return None
    for alt in okuma_alternatifleri(soru):
        try:
            st = check_solution(parse_solution([alt] + list(satirlar), mod))
        except Exception:
            continue
        yeni = first_error(st)
        if yeni is None or yeni.index > len(satirlar) // 2 + 1:
            return {"soru": alt, "tum_dogru": yeni is None}
    return None


def analiz(soru: str, mod: str, satirlar: Sequence[str], gecmis: Sequence[str] = (), dil: str = "tr") -> Dict:
    from . import fonksiyon
    satirlar = list(satirlar)
    _DERECE.set("°" in (soru or "") + "".join(satirlar))
    d = fonksiyon.donustur(soru, satirlar) if soru else None
    if d is None:
        return _analiz(soru, mod, satirlar, gecmis, dil)
    sonuc = _analiz(d["soru"], d["mod"], d["satirlar"], gecmis, dil)
    if "hata" in sonuc:
        return _analiz(soru, mod, satirlar, gecmis, dil)
    gorulen = set()
    for r in sonuc["satirlar"]:
        k = r["kaynak"]
        if k == -1:
            r["metin"] = soru
            try:
                r["mathml"] = line_mml(parse_line(d["hedef_metin"], d["mod"])[0])
            except Exception:
                pass
        elif 0 <= k < len(satirlar):
            r["metin"] = satirlar[k]
            if k not in gorulen:
                try:
                    r["mathml"] = line_mml(parse_line(satirlar[k], "coz")[0])
                except Exception:
                    pass
        gorulen.add(k)
    sonuc["sayfa_notlari"] = ["Soru bir fonksiyonla verilmiş; tanım yerine konarak denetlendi."] + d["notlar"]
    sonuc["mod"] = d["mod"]
    return sonuc


def _ayrisan_onek(hepsi: List[str], mod: str) -> int:
    for k in range(1, len(hepsi) + 1):
        try:
            parse_solution(hepsi[:k], mod)
        except ParseError:
            return k - 1
    return len(hepsi)


def _analiz(soru: str, mod: str, satirlar: Sequence[str], gecmis: Sequence[str] = (), dil: str = "tr") -> Dict:
    hepsi = ([soru] if soru and soru.strip() else []) + [s for s in satirlar]
    okunamayan: List[str] = []
    try:
        lines = parse_solution(hepsi, mod)
    except ParseError as exc:
        k = _ayrisan_onek(hepsi, mod)
        en_az = 2 if soru and soru.strip() else 1
        if k < en_az:
            return {"hata": str(exc)}
        okunamayan = hepsi[k:]
        hepsi = hepsi[:k]
        satirlar = list(satirlar)[:k - (1 if soru and soru.strip() else 0)]
        lines = parse_solution(hepsi, mod)
    sonuc = _analiz_ayristirilmis(soru, mod, satirlar, gecmis, dil, hepsi, lines)
    if okunamayan:
        bas = len(hepsi) - (1 if soru and soru.strip() else 0)
        for j, ham in enumerate(okunamayan):
            sonuc["satirlar"].append({
                "sira": len(sonuc["satirlar"]), "kaynak": bas + j, "metin": ham,
                "mathml": f"<math><mtext>{html.escape(ham)}</mtext></math>",
                "durum": "sonra" if sonuc.get("ilk_hata") else "okunamadi",
                "hukum": "Bu yazımı tanıyamadım; denetlenmedi", "ust_sinir": None})
        sonuc["denetlenmeyen"] = len(okunamayan)
    return sonuc


def _analiz_ayristirilmis(soru, mod, satirlar, gecmis, dil, hepsi, lines) -> Dict:
    steps = check_solution(lines)
    fe = first_error(steps)
    soru_var = bool(soru and soru.strip())

    goster = []
    for i, ln in enumerate(lines):
        durum = "soru" if (soru_var and ln.src == 0) else "dogru"
        if i > 0:
            v = steps[i - 1].verdict
            if fe is not None and i > fe.index:
                durum = "sonra"
            elif v.hukum == "yanlis":
                durum = "yanlis"
            elif v.hukum == BILINMIYOR and durum != "soru":
                durum = "belirsiz"
        if i == 0 and durum != "soru":
            durum = "baslangic"
        goster.append({
            "sira": i, "kaynak": ln.src - (1 if soru_var else 0), "metin": ln.raw,
            "mathml": line_mml(ln), "durum": durum,
            "hukum": HUKUM_METNI.get(steps[i - 1].verdict.hukum) if i > 0 else None,
            "ust_sinir": steps[i - 1].verdict.yanilma_ust_siniri if i > 0 else None,
        })
        if i > 0 and durum == "dogru" and steps[i - 1].verdict.detay.get("not_"):
            goster[-1]["kosul"] = steps[i - 1].verdict.detay["not_"]
            goster[-1]["hukum"] = (goster[-1]["hukum"] or "") + ". " + steps[i - 1].verdict.detay["not_"]
        if i > 0 and durum in ("dogru",) and lines[i - 1].kind == "expr" and ln.kind == "expr":
            kayip = tanim_kaybi(lines[i - 1].parts[0], ln.parts[0])
            if kayip:
                x = sorted(_symbols(lines[i - 1].parts[0]), key=str)[0]
                kosul = ", ".join(f"{x} ≠ {sp.sstr(r)}" for r in kayip)
                goster[-1]["kosul"] = kosul
                goster[-1]["hukum"] = (goster[-1]["hukum"] or "") + f". Bu eşitlik yalnız {kosul} için geçerli; koşulu yazmayı unutma"

    sonuc: Dict = {"mod": mod, "satirlar": goster, "ilk_hata": None,
                   "adim_sayisi": len(steps),
                   "dogru_adim": sum(1 for s in steps if s.verdict.dogru)}
    if fe is None:
        sonuc["kok_nedenler"] = _kok(gecmis, [])
        return sonuc

    if soru_var:
        sonuc["okuma_onerisi"] = _okuma_onerisi(soru, mod, satirlar, fe.index)

    try:
        eslesmeler = diagnose(fe.onceki, fe.yeni)
    except Exception:
        eslesmeler = []
    kurallar = _kural_ozetleri(eslesmeler)
    hedef = guard.guvenli_hedef(soru, mod) if soru_var else None
    ce = karsi_ornek_sec(fe, hedef)

    no = fe.index if soru_var else fe.index + 1
    merdiven = _ipucu_merdiveni(no, ce, kurallar, hedef)
    try:
        from .aciklama import acikla
        aciklama = acikla(fe, eslesmeler, no, hedef, mod, dil)
    except Exception:
        aciklama = []
    sonuc["ilk_hata"] = {
        "sira": fe.index, "satir_no": no, "iliski": fe.verdict.iliski, "aciklama": fe.verdict.aciklama,
        "karsi_ornek": ce, "kurallar": kurallar, "ipuclari": merdiven, "aciklama": aciklama,
        "onceki_metin": fe.onceki.raw, "yeni_metin": fe.yeni.raw,
        "bilesik": [eslesmeler[0].kural.id, eslesmeler[0].eslik.id] if eslesmeler and eslesmeler[0].eslik else None,
    }
    sonuc["ikincil"] = _ikincil_hatalar(steps, fe, soru_var)
    for h in sonuc["ikincil"]:
        g = goster[h["sira"]]
        g["ikincil"] = True
        g["ikincil_metin"] = h["metin"]
    ilk = [k["id"] for k in kurallar if k.get("birincil")] or [k["id"] for k in kurallar[:1]]
    sonuc["kok_nedenler"] = _kok(list(gecmis) + ilk, [])
    return sonuc


def _kural_ozetleri(eslesmeler) -> List[Dict]:
    def ozet(k, aday, birincil, ile=None):
        return {"id": k.id, "ad": k.ad, "kalip": text_mml(k.kalip, True), "dogrusu": text_mml(k.dogrusu, True),
                "kazanim": k.kazanim, "kazanim_baslik": KAZANIMLAR[k.kazanim]["baslik"],
                "aday": expr_mml(aday, True), "birincil": birincil, "birlikte": ile}
    out = []
    for i, e in enumerate(eslesmeler):
        if e.eslik is None:
            out.append(ozet(e.kural, e.aday, i == 0))
        elif i == 0:
            out.append(ozet(e.kural, e.aday, True, e.eslik.id))
            out.append(ozet(e.eslik, e.aday, True, e.kural.id))
    return out


def _ikincil_hatalar(steps: List[Step], fe: Step, soru_var: bool, en_cok: int = 5) -> List[Dict]:
    out = []
    for st in steps:
        if st.index <= fe.index or st.verdict.hukum != "yanlis":
            continue
        try:
            es = diagnose(st.onceki, st.yeni)
        except Exception:
            es = []
        ids = [k["id"] for k in _kural_ozetleri(es)[:2]]
        adlar = [KURAL[i].ad.lower() for i in ids if i in KURAL]
        no = st.index if soru_var else st.index + 1
        metin = f"Bu satır kendinden önceki satırla da tutarsız"
        metin += f": “{' ve '.join(adlar)}” görünüyor." if adlar else "."
        out.append({"sira": st.index, "satir_no": no, "kurallar": ids, "metin": metin})
        if len(out) >= en_cok:
            break
    return out


def _kok(gozlenen: List[str], gozlenmeyen: List[str]) -> List[Dict]:
    gozlenen = [g for g in gozlenen if g in KURAL]
    return [{"kazanim": k.kazanim, "baslik": k.baslik, "sinif": k.sinif, "olasilik": round(k.olasilik, 3)}
            for k in root_causes(gozlenen, gozlenmeyen)]


def _ipucu_merdiveni(no: int, ce: Optional[Dict], kurallar: List[Dict], hedef) -> List[Dict]:
    if no <= 1:
        yer = "Hata ilk satırda: sorudan bu satıra geçerken bir şey değişmiş."
    else:
        yer = f"{no - 1}. satıra kadar her şey doğru. Hata {no}. satırda, bir önceki satırdan buraya geçişte."
    adaylar = [{"seviye": 1, "baslik": "Hatanın yeri", "metin": yer}]
    if ce:
        adaylar.append({"seviye": 2, "baslik": "Sayı koyarak dene", "metin": ce["metin"]})
    if kurallar:
        k = kurallar[0]
        adaylar.append({"seviye": 3, "baslik": "Kullandığın kural", "metin":
                        f"Bu adımda “{k['ad'].lower()}” yanılgısı görünüyor. "
                        "Yanlış kural ile doğru kuralı karşılaştır.",
                        "mathml": [k["kalip"], k["dogrusu"]], "isaret": ["Yanlış", "Doğru"]})
    adaylar.append({"seviye": 4, "baslik": "Sıra sende",
                    "metin": f"{no}. satırı doğru kuralla yeniden yaz ve tekrar kontrol et."})
    out = []
    for a in adaylar:
        if hedef is not None:
            d = guard.denetle(a["metin"], hedef)
            if not d.gecti:
                a = dict(a, metin="Bu ipucu cevabı açık edeceği için gösterilmiyor.", engellendi=d.nedenler)
        out.append(a)
    return out
