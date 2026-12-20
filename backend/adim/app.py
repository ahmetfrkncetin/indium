from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import alistirma, cozum, kesif, plan, reader, sinif, sohbet, tani
from .dil import DILLER, YON
from .curriculum import KAZANIMLAR, ONKOSUL
from .malrules import KURAL, KUTUPHANE
from .mathml import line_mml, text_mml
from .parse import parse_line
from .servis import analiz

KOK = Path(__file__).resolve().parents[2]
KURAL_IDS = {r.id for r in KUTUPHANE}
ON_YUZ = KOK / "frontend"

app = FastAPI(title="Indium", version="0.1.0")


@app.exception_handler(Exception)
async def beklenmeyen(request, exc):
    import logging
    from fastapi.responses import JSONResponse
    logging.exception("beklenmeyen hata")
    return JSONResponse(status_code=500, content={
        "detail": "Bu çözüm denetlenirken beklenmeyen bir sorun çıktı. Satırların yazımını kontrol edip yeniden dene."})


class DenetimIstegi(BaseModel):
    soru: str = ""
    mod: str = Field("coz", pattern="^(coz|sadelestir)$")
    satirlar: List[str]
    gecmis: List[str] = []
    dil: str = Field("tr", pattern="^(tr|en|ar)$")


class TaniIstegi(BaseModel):
    gozlenen: List[str] = []
    cevaplar: List[List[str]] = []
    cift: Optional[List[str]] = None


class SinifKaydi(BaseModel):
    ogrenci: str
    soru: str = ""
    mod: str = Field("coz", pattern="^(coz|sadelestir)$")
    satirlar: List[str]


class KesifIstegi(BaseModel):
    onceki: str
    yeni: str
    mod: str = Field("coz", pattern="^(coz|sadelestir)$")


class KalipIstegi(KesifIstegi):
    kalip: str
    sonuc: str


class IkizCevap(BaseModel):
    id: str
    cevap: str


class KesifKarari(BaseModel):
    sira: int
    durum: str = Field(..., pattern="^(onaylandi|reddedildi|aday)$")


class SohbetIstegi(DenetimIstegi):
    mesajlar: List[Dict[str, str]]


ACIKLANAMAYAN = Path(__file__).resolve().parents[2] / "data" / "aciklanamayan.jsonl"


def _kovaya_at(sonuc: Dict, mod: str) -> None:
    ih = sonuc.get("ilk_hata")
    if not ih or ih.get("kurallar"):
        return
    import datetime, json as _json
    ACIKLANAMAYAN.parent.mkdir(parents=True, exist_ok=True)
    with ACIKLANAMAYAN.open("a", encoding="utf-8") as f:
        f.write(_json.dumps({"onceki": ih["onceki_metin"], "yeni": ih["yeni_metin"], "mod": mod,
                             "tarih": datetime.date.today().isoformat()}, ensure_ascii=False) + "\n")


@app.post("/api/denetle")
def denetle(ist: DenetimIstegi):
    sonuc = analiz(ist.soru, ist.mod, ist.satirlar, ist.gecmis, ist.dil)
    if "hata" in sonuc:
        raise HTTPException(422, sonuc["hata"])
    try:
        _kovaya_at(sonuc, ist.mod)
    except OSError:
        pass
    sonuc["dil"], sonuc["yon"] = ist.dil, YON[ist.dil]
    return sonuc


_KAPSAM_DISI = [(r"∫|\bdx\b", "integral"), (r"\blim\b", "limit"), (r"f'|d/dx|türev", "türev")]


def _kapsam(metin: str) -> Dict:
    if re.match(r"^\s*[A-Za-z]\s*\(\s*[a-z]\s*\)\s*=", metin):
        from .fonksiyon import donustur
        d = donustur(metin, [])
        if d is None:
            return {"kapsamda": False, "neden": "yalnız bir fonksiyon tanımı; ne istendiği yazmıyor"}
        metin = d["soru"]
    for desen, ad in _KAPSAM_DISI:
        if re.search(desen, metin, re.IGNORECASE):
            return {"kapsamda": False, "neden": f"{ad} henüz kapsam dışı"}
    try:
        parse_line(metin, "coz")
    except Exception:
        try:
            parse_line(metin, "sadelestir")
        except Exception:
            return {"kapsamda": False, "neden": "yazımı tanınmadı"}
    mod = "coz" if re.search(r"(?<![<>!])=|<|>|≤|≥", metin.replace("= ?", "")) else "sadelestir"
    try:
        mml = line_mml(parse_line(metin, mod)[0])
    except Exception:
        mml = None
    return {"kapsamda": True, "mod": mod, "mathml": mml}


@app.post("/api/oku")
async def oku(dosya: UploadFile = File(...)):
    veri = await dosya.read()
    if len(veri) > 15 * 1024 * 1024:
        raise HTTPException(413, "Fotoğraf 15 MB'tan büyük olamaz.")
    try:
        out = reader.oku(veri)
    except reader.OkumaHatasi as exc:
        raise HTTPException(503, str(exc))
    satirlar = [s for s in out.get("satirlar", []) if s.get("metin", "").strip()]
    if not satirlar and not (out.get("soru") or "").strip():
        raise HTTPException(422, "Bu fotoğrafta matematik çözümü bulamadım. Kâğıdı düz, aydınlık bir yerde ve yazı kadrajı dolduracak şekilde yeniden çek.")
    if out.get("tur") == "soru_listesi":
        hepsi = ([{"metin": out["soru"], "guven": out.get("soru_guven")}] if out.get("soru") else []) + satirlar
        out["sorular"] = [dict(s, **_kapsam(s["metin"])) for s in hepsi]
        return out
    guvenler = [s.get("guven", 1) for s in satirlar]
    if guvenler and sum(guvenler) / len(guvenler) < 0.45:
        out["uyari"] = "Fotoğraf çok zor okundu. Satırları kontrol et ya da yeniden çek."
    return out


@app.post("/api/sohbet")
def sohbet_et(ist: SohbetIstegi):
    a = analiz(ist.soru, ist.mod, ist.satirlar, ist.gecmis)
    if "hata" in a:
        raise HTTPException(422, a["hata"])
    try:
        return sohbet.cevapla(ist.soru, ist.mod, ist.satirlar, a, ist.mesajlar)
    except sohbet.SohbetHatasi as exc:
        raise HTTPException(503, str(exc))


@app.get("/api/diller")
def diller():
    return [{"kod": k, "ad": v, "yon": YON[k]} for k, v in DILLER.items()]


@app.post("/api/tani")
def tani_adimi(ist: TaniIstegi):
    gecerli = {s["id"] for s in tani.banka()}
    cevaplar = [(c[0], c[1]) for c in ist.cevaplar if len(c) == 2 and c[0] in gecerli]
    cift = [c for c in (ist.cift or []) if c in KURAL_IDS]
    d = tani.Oturum([g for g in ist.gozlenen if g in KURAL_IDS], cevaplar,
                    cift if len(cift) == 2 and cift[0] != cift[1] else None).durum()
    if d["soru"]:
        d["soru"]["mathml"] = text_mml(d["soru"]["metin"], False)
    adlar = {r.id: r.ad for r in KUTUPHANE}
    if len(cift) == 2:
        adlar[tani.cift_adi(*cift)] = " ve ".join(KURAL[c].ad.lower() for c in sorted(cift)).capitalize() + " (birlikte)"
    adlar.update({tani.DOGRU: "Yanılgı yok", tani.DIKKATSIZ: "Dikkatsizlik (sistematik değil)"})
    d["adlar"] = adlar
    return d


def _kod(kod: str) -> str:
    if not sinif.KOD_RE.match(kod):
        raise HTTPException(422, "Sınıf kodu 2–24 karakter olmalı; harf, rakam, - ve _ kullanılabilir.")
    return kod


@app.post("/api/sinif/{kod}/kayit")
def sinif_kayit(kod: str, ist: SinifKaydi):
    a = analiz(ist.soru, ist.mod, ist.satirlar)
    if "hata" in a:
        raise HTTPException(422, a["hata"])
    return sinif.kaydet(_kod(kod), ist.ogrenci, ist.soru, ist.mod, ist.satirlar, a)


@app.get("/api/sinif/{kod}")
def sinif_pano(kod: str, k: int = 2):
    return sinif.pano(_kod(kod), max(1, min(k, 4)))


@app.post("/api/sinif/{kod}/ornek")
def sinif_ornek(kod: str):
    sinif.ornek_sinif(_kod(kod))
    return sinif.pano(kod)


@app.post("/api/kesif")
def kesif_et(ist: KesifIstegi):
    return kesif.kesfet(ist.onceki, ist.yeni, ist.mod)


@app.post("/api/kesif/dogrula")
def kesif_dogrula(ist: KalipIstegi):
    try:
        return kesif.dogrula(ist.kalip, ist.sonuc, ist.onceki, ist.yeni, ist.mod)
    except kesif.KalipHatasi as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/kesif")
def kesif_adaylari():
    return kesif.adaylar()


@app.post("/api/kesif/karar")
def kesif_karari(ist: KesifKarari):
    try:
        return kesif.karar(ist.sira, ist.durum)
    except IndexError:
        raise HTTPException(404, "Aday bulunamadı.")


kesif.onayli_kurallari_yukle()


@app.get("/ogretmen")
def ogretmen():
    return FileResponse(ON_YUZ / "ogretmen.html")


@app.get("/kanit")
def kanit():
    return FileResponse(ON_YUZ / "kanit.html")


@app.get("/telefon")
def telefon():
    return FileResponse(ON_YUZ / "telefon.html")


@app.get("/api/durum")
def durum():
    return {"okuyucu": reader.hazir_mi(), "model": "Qwen3.8-27B (yerel, llama.cpp)"}


@app.get("/api/saglik")
def saglik():
    model = reader.hazir_mi()
    return {"cekirdek": True, "koruyucu": True, "model": model, "internet_gerekmez": True,
            "kural_sayisi": len(KUTUPHANE), "onayli_kesif": len(kesif.malrules.EK),
            "aciklanamayan": sum(1 for _ in ACIKLANAMAYAN.open()) if ACIKLANAMAYAN.exists() else 0,
        "soru_bankasi": len(tani.banka()),
            "kapali": [] if model else ["fotoğraftan okuma", "sohbet", "yanılgı keşfi"]}


def _soru_cikti(s: Dict, kural: str) -> Dict:
    return {"id": s["id"], "mod": s["mod"], "metin": s["metin"], "mathml": text_mml(s["metin"], False),
            "secenekler": [{"sinif": o["sinif"], "metin": o["metin"], "mathml": text_mml(o["metin"], False)}
                           for o in tani.secenekler(s, kural)]}


@app.get("/api/ikiz/{kural}")
def ikiz_soru(kural: str, haric: str = ""):
    if kural not in KURAL_IDS:
        raise HTTPException(404, "Bu yanılgı için soru yok.")
    s = tani.ikiz(kural, haric)
    if s is None:
        raise HTTPException(404, "Bu yanılgı için soru yok.")
    return _soru_cikti(s, kural)


@app.post("/api/ikiz/denetle")
def ikiz_denetle(ist: IkizCevap):
    bk = {s["id"]: s for s in tani.banka() + alistirma.banka()}
    if ist.id not in bk:
        raise HTTPException(404, "Soru bulunamadı.")
    d = tani.ikiz_denetle(bk[ist.id], ist.cevap)
    adlar = {r.id: r.ad for r in KUTUPHANE}
    d["adlar"] = [adlar[h] for h in d["yanilgilar"] if h in adlar]
    return d


@app.get("/api/coktan")
def coktan(kural: str = ""):
    import random as _r
    b = [s for s in tani.banka() if not kural or kural in s["tetik"]]
    if not b:
        raise HTTPException(404, "Soru yok.")
    s = _r.choice(b)
    return _soru_cikti(s, kural or s["tetik"][0])


class CozumIstegi(BaseModel):
    soru: str = Field("", max_length=300)
    mod: Optional[str] = None
    baslangic: str = Field("", max_length=300)


@app.post("/api/cozum")
def cozum_yolu(ist: CozumIstegi):
    if ist.mod not in (None, "coz", "sadelestir"):
        raise HTTPException(400, "mod coz ya da sadelestir olmalı.")
    try:
        r = cozum.coz(ist.soru, ist.mod, ist.baslangic)
    except cozum.CozulemezHata as h:
        raise HTTPException(422, str(h)) from h
    adlar = {k.id: k.ad for k in KUTUPHANE}
    for a in r["adimlar"]:
        a["kurallar"] = [{"id": k, "ad": adlar[k]} for k in a["kurallar"] if k in adlar]
    return r


class PlanIstegi(BaseModel):
    gozlenen: List[str] = Field(default_factory=list, max_length=200)
    gozlenmeyen: List[str] = Field(default_factory=list, max_length=200)
    gun_dakika: int = 20


@app.post("/api/plan")
def calisma_plani(ist: PlanIstegi):
    return plan.plan_uret(ist.gozlenen, ist.gozlenmeyen, ist.gun_dakika)


@app.get("/api/alistirma")
def alistirma_sorusu(tur: str = "", kural: str = "", kurallar: str = "", son: str = ""):
    hedef = [k for k in kurallar.split(",") if k in KURAL_IDS]
    s = alistirma.sec(tur, kural if kural in KURAL_IDS else "", hedef, [i for i in son.split(",") if i][-12:])
    if s is None:
        raise HTTPException(404, "Bu seçime uyan soru yok.")
    out = _soru_cikti(s, kural or (hedef[0] if hedef else s["tetik"][0]))
    out.update(tur=s["tur"], konu=s["konu"], konu_baslik=s["konu_baslik"], tetik=s["tetik"])
    return out


@app.get("/api/alistirma/konular")
def alistirma_konulari():
    return alistirma.konular()


@app.get("/api/kurallar")
def kurallar():
    from .dil import KURAL_ADI
    return [{"id": r.id, "ad": r.ad, "kazanim": r.kazanim, "onkosul": list(r.onkosul),
             "adlar": {"tr": r.ad, **KURAL_ADI.get(r.id, {})},
             "kalip": text_mml(r.kalip, True), "dogrusu": text_mml(r.dogrusu, True)} for r in KUTUPHANE]


@app.get("/api/kazanimlar")
def kazanimlar():
    return {"dugumler": KAZANIMLAR, "kenarlar": ONKOSUL}


@app.get("/")
def index():
    return FileResponse(ON_YUZ / "index.html")


app.mount("/", StaticFiles(directory=ON_YUZ), name="on_yuz")
