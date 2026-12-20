from __future__ import annotations

import base64
import io
import json
import math
import re
import os
import time
from typing import Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageOps

LLM_URL = os.environ.get("ADIM_LLM_URL", "http://127.0.0.1:7350")
MAX_KENAR = int(os.environ.get("ADIM_MAX_KENAR", "1024"))

SISTEM = """Sen bir el yazısı matematik okuyucususun. Görevin YALNIZCA okumak.

Kurallar:
- Öğrencinin yazdığı her satırı yazıldığı gibi aktar. Hataları DÜZELTME; yanlış bir adım da olduğu gibi yazılmalı.
- Satır sırasını koru. Çözüm iki sütuna yazılmışsa önce sol sütunu yukarıdan aşağı, sonra sağ sütunu oku.
- Üstü çizilmiş ya da karalanmış bir satırı da yaz ama "ustu_cizili": true işaretle; öbür satırlarda bu alanı yazma.
- Düz matematik sözdizimi kullan: ^ üs (birden fazla karakterli üsse parantez: x^(2n)), sqrt( ) kök, / bölme, yan yana yazım çarpma, = < > <= >= bağıntılar. LaTeX kullanma.
- "=" ile başlayan devam satırlarını "= ..." biçiminde yaz.
- Ondalık için nokta kullan. Bölme işaretini (÷ ya da :) / olarak yaz.
- Denklem sistemi verilmişse denklemleri tek satırda ; ile ayırarak yaz: 2x + y = 7; x - y = 2.
- Çözüm kümesini yazıldığı gibi aktar: Ç = {2, 3}, Ç = (-1, 4], x = 2 veya x = 3.
- Trigonometri ve logaritmayı sin(x), cos(x), tan(x), cot(x), log_2(x), log(x), ln(x) biçiminde yaz; derece işaretini ° ile koru: 30°.
- Soru dahil her satır için kutu ver (sorununki "soru_kutu"): satırın görüntüdeki yeri, [x0, y0, x1, y1], görüntü genişliği ve yüksekliği 1000 kabul edilerek.
- Kâğıttaki İLK satır sorudur: onu yalnızca "soru" alanına yaz. "satirlar" listesi ikinci satırdan başlar; soruyu satırlarda tekrar etme.
- mod: denklem/eşitsizlik çözülüyorsa "coz", bir ifade sadeleştiriliyorsa "sadelestir".
- yon: Görüntüdeki yazı yan ya da ters duruyorsa, düz okunabilmesi için görüntünün SAAT YÖNÜNDE kaç derece döndürülmesi gerektiğini yaz (0, 90, 180, 270). Yazı zaten düzse 0.
- tur: Kâğıtta bir soru ve onun çözüm satırları varsa "cozum". Kâğıtta yalnızca birbirinden bağımsız sorular varsa (ödev listesi, çözüm yok) "soru_listesi"; bu durumda ilk soruyu "soru"ya, kalan soruları sırayla "satirlar"a yaz.
- Kesirli katsayıyı parantezle yaz: ½x için (1/2)x; paydası birden çok terimliyse 1/(2x).
- Fonksiyon gösterimini koru: P(x), f(5x-y).
- Yorum, ipucu ya da değerlendirme ekleme."""

SEMA = {
    "type": "object",
    "properties": {
        "yon": {"type": "integer", "enum": [0, 90, 180, 270]},
        "tur": {"type": "string", "enum": ["cozum", "soru_listesi"]},
        "soru": {"type": "string"},
        "soru_kutu": {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4},
        "mod": {"type": "string", "enum": ["coz", "sadelestir"]},
        "satirlar": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "metin": {"type": "string"},
                    "kutu": {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4},
                    "ustu_cizili": {"type": "boolean"},
                },
                "required": ["metin", "kutu"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["yon", "tur", "soru", "soru_kutu", "mod", "satirlar"],
    "additionalProperties": False,
}


class OkumaHatasi(RuntimeError):
    pass


EGIKLIK_SINIR = float(os.environ.get("ADIM_EGIKLIK_SINIR", "45"))
EGIKLIK_ALT = float(os.environ.get("ADIM_EGIKLIK_ALT", "25"))


def _profil_puani(ikili: Image.Image, aci: float) -> float:
    import numpy as np
    d = np.asarray(ikili.rotate(aci, resample=Image.BILINEAR, expand=True, fillcolor=0), dtype=np.float32)
    satir = d.sum(axis=1)
    return float(np.square(np.diff(satir)).sum())


def egiklik_bul(img: Image.Image) -> float:
    import numpy as np
    from PIL import ImageFilter
    g = ImageOps.grayscale(img)
    g.thumbnail((600, 600))
    a = np.asarray(g, dtype=np.float32)
    h, w = a.shape
    r = 0.48 * min(h, w)
    yy, xx = np.ogrid[:h, :w]
    daire = (yy - h / 2) ** 2 + (xx - w / 2) ** 2 <= r * r
    ic = a[daire]
    esik = ic.mean() - 1.2 * ic.std()
    ikili = Image.fromarray((((a < esik) & daire) * 255).astype(np.uint8))
    if np.count_nonzero(np.asarray(ikili)) < 200:
        return 0.0
    ikili = ikili.filter(ImageFilter.GaussianBlur(4))
    acilar = np.arange(-EGIKLIK_SINIR, EGIKLIK_SINIR + 0.1, 1.0)
    puanlar = np.array([_profil_puani(ikili, float(x)) for x in acilar])
    puan0 = _profil_puani(ikili, 0)
    i = int(puanlar.argmax())
    en_aci, en_puan = float(acilar[i]), float(puanlar[i])
    uzak = puanlar[np.abs(acilar - en_aci) > 10]
    if abs(en_aci) < EGIKLIK_ALT or en_puan < 1.15 * puan0 or (len(uzak) and en_puan < 1.5 * uzak.max()):
        return 0.0
    for x in np.arange(en_aci - 0.75, en_aci + 0.8, 0.25):
        p = _profil_puani(ikili, float(x))
        if p > en_puan:
            en_aci, en_puan = float(x), p
    return round(en_aci, 2)


def _zemin_rengi(img: Image.Image) -> Tuple[int, int, int]:
    k = img.copy()
    k.thumbnail((64, 64))
    renkler = sorted(k.getdata(), key=lambda c: sum(c))
    return renkler[int(len(renkler) * 0.8)]


def _yaziya_kirp(img: Image.Image, zemin: Tuple[int, int, int]) -> Image.Image:
    import numpy as np
    g = np.asarray(img.convert("L"), dtype=np.int16)
    koyu = g < (sum(zemin) / 3 - 60)
    satir, sutun = np.where(koyu.any(axis=1))[0], np.where(koyu.any(axis=0))[0]
    if len(satir) < 2 or len(sutun) < 2:
        return img
    w, h = img.size
    pay = int(0.04 * max(w, h))
    kutu = (max(0, sutun[0] - pay), max(0, satir[0] - pay), min(w, sutun[-1] + pay + 1), min(h, satir[-1] + pay + 1))
    if (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]) > 0.9 * w * h:
        return img
    return img.crop(kutu)


def hazirla(goruntu: bytes, saat_yonu: int = 0, egiklik: Optional[float] = None) -> Tuple[str, Tuple[int, int]]:
    img = Image.open(io.BytesIO(goruntu))
    img = ImageOps.exif_transpose(img).convert("RGB")
    if saat_yonu:
        img = img.rotate(-saat_yonu, expand=True)
    aci = egiklik_bul(img) if egiklik is None else egiklik
    if aci:
        zemin = _zemin_rengi(img)
        img = _yaziya_kirp(img.rotate(aci, resample=Image.BICUBIC, expand=True, fillcolor=zemin), zemin)
    hazirla.son_aci = aci
    img.thumbnail((MAX_KENAR, MAX_KENAR))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return base64.standard_b64encode(buf.getvalue()).decode("ascii"), img.size


def _satir_guvenleri(icerik: str, logprobs: List[Dict], satirlar: List[Dict]) -> List[Optional[float]]:
    if not logprobs:
        return [None] * len(satirlar)
    araliklar, konum = [], 0
    for lp in logprobs:
        tok = lp.get("token", "")
        araliklar.append((konum, konum + len(tok), lp.get("logprob", 0.0)))
        konum += len(tok)
    out, ara = [], 0
    for s in satirlar:
        hedef = json.dumps(s["metin"], ensure_ascii=False)[1:-1]
        bas = icerik.find(hedef, ara)
        if bas < 0 or not hedef:
            out.append(None)
            continue
        son = bas + len(hedef)
        ara = son
        lps = [lp for (a, b, lp) in araliklar if a < son and b > bas]
        out.append(round(math.exp(min(lps)), 4) if lps else None)
    return out


def _hizala(out: Dict) -> None:
    from .parse import ParseError, parse_line

    satirlar = out.get("satirlar") or []
    if not satirlar:
        return
    out.setdefault("soru_kutu", None)
    if not out.get("soru"):
        ilk = satirlar.pop(0)
        out["soru"], out["soru_kutu"], out["soru_guven"] = ilk["metin"], ilk.get("kutu"), ilk.get("guven")
        return

    def imza(m):
        try:
            return [(l.kind, l.rel, tuple(l.parts)) for l in parse_line(m, out.get("mod") or "coz")]
        except ParseError:
            return m.replace(" ", "")

    if imza(satirlar[0]["metin"]) == imza(out["soru"]):
        ilk = satirlar.pop(0)
        out["soru_kutu"] = ilk.get("kutu")
        out["soru_guven"] = min(g for g in (out.get("soru_guven"), ilk.get("guven"), 1.0) if g is not None)


def _sutun_sirala(out: Dict) -> None:
    satirlar = [s for s in out.get("satirlar") or [] if isinstance(s.get("kutu"), list) and len(s["kutu"]) == 4]
    if len(satirlar) < 4 or len(satirlar) != len(out["satirlar"]):
        return
    merkez = sorted(((s["kutu"][0] + s["kutu"][2]) / 2, i) for i, s in enumerate(satirlar))
    bosluk, kesim = 0.0, None
    for (a, _), (b, _) in zip(merkez, merkez[1:]):
        if b - a > bosluk:
            bosluk, kesim = b - a, (a + b) / 2
    if kesim is None or bosluk < 250:
        return
    sol = [s for s in satirlar if (s["kutu"][0] + s["kutu"][2]) / 2 < kesim]
    sag = [s for s in satirlar if (s["kutu"][0] + s["kutu"][2]) / 2 >= kesim]
    if len(sol) < 2 or len(sag) < 2:
        return
    if max(s["kutu"][2] for s in sol) > min(s["kutu"][0] for s in sag):
        return
    out["satirlar"] = sorted(sol, key=lambda s: s["kutu"][1]) + sorted(sag, key=lambda s: s["kutu"][1])
    out["iki_sutun"] = True


def oku(goruntu: bytes, dusunme: bool = False) -> Dict:
    t0 = time.time()
    out = _oku(goruntu, 0, dusunme)
    yon = out.get("yon") or 0
    if yon:
        out = _oku(goruntu, yon, dusunme)
        out["yon_duzeltildi"] = yon
    if yon or out.get("egiklik_duzeltildi"):
        data, _ = hazirla(goruntu, yon, out.get("egiklik_duzeltildi") or 0)
        out["goruntu"] = f"data:image/jpeg;base64,{data}"
    out["sure_sn"] = round(time.time() - t0, 2)
    return out


def _oku(goruntu: bytes, saat_yonu: int, dusunme: bool) -> Dict:
    data, boyut = hazirla(goruntu, saat_yonu)
    aci = hazirla.son_aci
    govde = {
        "messages": [
            {"role": "system", "content": SISTEM},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}},
                {"type": "text", "text": "Bu kâğıttaki çözümü satır satır oku."},
            ]},
        ],
        "response_format": {"type": "json_schema", "json_schema": {"name": "okuma", "schema": SEMA}},
        "temperature": 0,
        "max_tokens": 3000,
        "logprobs": True,
        "chat_template_kwargs": {"enable_thinking": dusunme},
    }
    govde["stream"] = True
    icerik, lps, usage = "", [], None
    try:
        with httpx.stream("POST", f"{LLM_URL}/v1/chat/completions", json=govde, timeout=300) as r:
            if r.status_code != 200:
                raise OkumaHatasi(f"Yerel model hatası ({r.status_code}): {r.read()[:200]!r}")
            for satir in r.iter_lines():
                if not satir.startswith("data: ") or satir == "data: [DONE]":
                    continue
                parca = json.loads(satir[6:])
                usage = parca.get("usage") or usage
                if not parca.get("choices"):
                    continue
                ch = parca["choices"][0]
                icerik += (ch.get("delta") or {}).get("content") or ""
                lps += ((ch.get("logprobs") or {}).get("content") or [])
                if not saat_yonu and '"soru"' in icerik:
                    m = re.search(r'"yon"\s*:\s*(\d+)', icerik)
                    if m and int(m.group(1)) != 0:
                        return {"yon": int(m.group(1)), "kesildi": True}
    except httpx.ConnectError as exc:
        raise OkumaHatasi("Yerel model çalışmıyor. scripts/model.sh ile başlatın; "
                          "bu sırada satırları elle yazabilirsiniz.") from exc
    except httpx.TimeoutException as exc:
        raise OkumaHatasi("Yerel model zamanında cevap vermedi.") from exc
    try:
        out = json.loads(icerik)
    except json.JSONDecodeError as exc:
        raise OkumaHatasi("Model geçerli bir okuma sonucu üretmedi.") from exc
    hepsi = ([{"metin": out["soru"]}] if out.get("soru") else []) + out["satirlar"]
    gs = _satir_guvenleri(icerik, lps, hepsi)
    if out.get("soru"):
        out["soru_guven"] = gs.pop(0)
    for s, g in zip(out["satirlar"], gs):
        s["guven"] = g
    cizili = [s["metin"] for s in out["satirlar"] if s.get("ustu_cizili")]
    out["satirlar"] = [s for s in out["satirlar"] if not s.get("ustu_cizili")]
    for s in out["satirlar"]:
        s.pop("ustu_cizili", None)
    if cizili:
        out["cizili"] = cizili
    _sutun_sirala(out)
    _hizala(out)
    if aci:
        out["egiklik_duzeltildi"] = aci
    if saat_yonu:
        out["yon"] = 0
    out["goruntu_boyutu"] = list(boyut)
    out["kullanim"] = usage
    return out


def hazir_mi() -> bool:
    try:
        return httpx.get(f"{LLM_URL}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False
