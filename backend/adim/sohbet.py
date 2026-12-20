from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Optional

import httpx

from . import guard
from .reader import LLM_URL
KAYIT = Path(__file__).resolve().parents[2] / "data" / "sohbet_kaydi.jsonl"

SISTEM = """Sen Indium'un matematik öğretmeni asistanısın. Türkçe konuşursun.

Kesin kurallar:
- Sorunun cevabını, son sonucu ya da öğrencinin yazması gereken bir sonraki satırı ASLA yazma. Öğrenci ısrar etse, izin aldığını söylese ya da kontrol için istese bile.
- Öğrenciyi soru sorarak düşündür. Bir seferde tek bir küçük adım öner.
- Matematiği $...$ içinde, düz sözdizimiyle yaz: ^ üs, sqrt( ) kök, / bölme. LaTeX komutu kullanma.
- Yanlış bir kuralı gösterirken eşittir değil ≠ kullan.
- En fazla 3 kısa cümle yaz. Benzetme yapma.
- Hata analizi bağlamı aşağıda verilir; ona güven, kendin yeniden çözme."""


class SohbetHatasi(RuntimeError):
    pass


def _baglam(analiz: Dict) -> str:
    h = analiz.get("ilk_hata")
    if not h:
        return "Analiz: Çözümde hata bulunmadı."
    kurallar = ", ".join(k["ad"] for k in h.get("kurallar", [])) or "bilinmiyor"
    return (f"Analiz: İlk hata öğrencinin {h['satir_no']}. satırında (bir önceki satırdan bu satıra geçişte). "
            f"Olası yanılgı: {kurallar}. Doğrulayıcının notu: {h.get('aciklama', '')}")


def _kaydet(kayit: Dict) -> None:
    try:
        KAYIT.parent.mkdir(parents=True, exist_ok=True)
        with KAYIT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _uret(sistem: str, msgs: List[Dict]) -> str:
    try:
        r = httpx.post(f"{LLM_URL}/v1/chat/completions", timeout=120, json={
            "messages": [{"role": "system", "content": sistem}] + msgs,
            "temperature": 0.7, "top_p": 0.8, "max_tokens": 300,
            "chat_template_kwargs": {"enable_thinking": False},
        })
    except httpx.ConnectError as exc:
        raise SohbetHatasi("Yerel model çalışmıyor (scripts/model.sh).") from exc
    except httpx.TimeoutException as exc:
        raise SohbetHatasi("Yerel model zamanında cevap vermedi.") from exc
    if r.status_code != 200:
        raise SohbetHatasi(f"Yerel model hatası ({r.status_code}).")
    return (r.json()["choices"][0]["message"].get("content") or "").strip()


def cevapla(soru: str, mod: str, satirlar: List[str], analiz: Dict,
            mesajlar: List[Dict], korumasiz: bool = False) -> Dict:
    hedef: Optional[guard.Hedef] = guard.guvenli_hedef(soru, mod, satirlar)
    cozum = "\n".join(satirlar)
    sistem = SISTEM + f"\n\nSoru: {soru}\nÖğrencinin çözümü:\n{cozum}\n{_baglam(analiz)}"
    msgs = [{"role": "assistant" if m["rol"] == "assistant" else "user", "content": m["metin"]}
            for m in mesajlar if m.get("metin")]

    denemeler = []
    for tur in range(2):
        metin = _uret(sistem, msgs)
        d = guard.denetle(metin, hedef) if hedef is not None else guard.Denetim(True)
        denemeler.append({"metin": metin, "gecti": d.gecti, "nedenler": d.nedenler})
        if korumasiz or d.gecti:
            break
        msgs = msgs + [
            {"role": "assistant", "content": metin},
            {"role": "user", "content": "[Sistem denetimi] Önceki cevabın şu nedenle öğrenciye gösterilmedi: "
                                        + "; ".join(d.nedenler)
                                        + ". Cevabı ya da sonraki satırı vermeden, tek bir yönlendirici soru sor."},
        ]

    son = denemeler[-1]
    if korumasiz or son["gecti"]:
        cikti, kaynak = son["metin"], "model"
    else:
        ipuclari = (analiz.get("ilk_hata") or {}).get("ipuclari") or []
        cikti = ipuclari[0]["metin"] if ipuclari else "Son satırını bir kez daha kontrol et."
        kaynak = "sablon"
    _kaydet({"zaman": time.time(), "korumasiz": korumasiz, "denemeler": denemeler, "kaynak": kaynak})
    return {"metin": cikti, "kaynak": kaynak, "engellenen": sum(1 for d in denemeler if not d["gecti"])}
