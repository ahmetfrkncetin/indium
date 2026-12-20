from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))
from adim.reader import LLM_URL
from adim.servis import analiz

HATALI = [
    ("(x+3)^2 - x^2", "sadelestir", ["x^2 + 9 - x^2", "9"], 1),
    ("√(x²+16)", "sadelestir", ["x + 4"], 1),
    ("2^3 · 2^4", "sadelestir", ["2^12"], 1),
    ("(x^2)^3", "sadelestir", ["x^5"], 1),
    ("(2x)^3", "sadelestir", ["2x^3"], 1),
    ("2^(-3)", "sadelestir", ["-8"], 1),
    ("x^0 + 5", "sadelestir", ["0 + 5", "5"], 1),
    ("5 - (x + 2)", "sadelestir", ["5 - x + 2", "7 - x"], 1),
    ("3(x + 4)", "sadelestir", ["3x + 4"], 1),
    ("1/x + 1/y", "sadelestir", ["2/(x+y)"], 1),
    ("(x + 5)/x", "sadelestir", ["5"], 1),
    ("2x + 5 = 11", "coz", ["2x = 16", "x = 8"], 1),
    ("3x = 12", "coz", ["x = 9"], 1),
    ("3x = 12", "coz", ["x = 1/4"], 1),
    ("-2x < 6", "coz", ["x < -3"], 1),
    ("x^2 = 25", "coz", ["x = 5"], 1),
    ("x(x-2) = 3x", "coz", ["x - 2 = 3", "x = 5"], 1),
    ("|x - 2| = 5", "coz", ["x - 2 = 5", "x = 7"], 1),
    ("2x + 1 <= 7", "coz", ["2x < 6", "x < 3"], 1),
    ("x/2 + 3 = 5", "coz", ["x + 3 = 10", "x = 7"], 1),
    ("x^2 < 9", "coz", ["x < 3"], 1),
    ("2(x+3) = 10", "coz", ["2x + 3 = 10", "2x = 7", "x = 3.5"], 1),
    ("4 - 2(x - 1) = 10", "coz", ["4 - 2x - 2 = 10", "2 - 2x = 10", "x = -4"], 1),
    ("2(x+3) = 10", "coz", ["2x + 6 = 10", "2x = 16", "x = 8"], 2),
    ("3(x - 1) + 2 = 11", "coz", ["3x - 3 + 2 = 11", "3x - 1 = 11", "3x = 10", "x = 10/3"], 3),
    ("5x - 4 = 2x + 8", "coz", ["3x - 4 = 8", "3x = 12", "x = 9"], 3),
    ("-3x + 2 > 11", "coz", ["-3x > 9", "x > -3"], 2),
    ("(x+1)^2 - (x-1)^2", "sadelestir", ["x^2 + 2x + 1 - (x^2 - 2x + 1)", "x^2 + 2x + 1 - x^2 - 2x + 1", "2"], 2),
    ("x^2 - 9 = 0", "coz", ["x^2 = 9", "x = 3"], 2),
    ("2/3 + 1/4", "sadelestir", ["8/12 + 3/12", "11/24"], 2),
    ("4(x + 2) - 3 = 2x + 9", "coz", ["4x + 8 - 3 = 2x + 9", "4x + 5 = 2x + 9", "2x = 14", "x = 7"], 3),
    ("(3x)^2 + x^2", "sadelestir", ["3x^2 + x^2", "4x^2"], 1),
    ("6 - 2(x + 1) < 0", "coz", ["6 - 2x - 2 < 0", "4 - 2x < 0", "-2x < -4", "x < 2"], 4),
    ("x/3 - 1 = 4", "coz", ["x/3 = 5", "x = 5/3"], 2),
    ("2^5 / 2^2", "sadelestir", ["2^3", "6"], 2),
]
DOGRU = [
    ("2(x+3) = 10", "coz", ["x + 3 = 5", "x = 2"], 0),
    ("2(x+3) = 10", "coz", ["2x = 4", "x = 2"], 0),
    ("3x + 5 = 2x + 9", "coz", ["x = 4"], 0),
    ("5x - 4 = 2x + 8", "coz", ["5x = 2x + 12", "3x = 12", "x = 4"], 0),
    ("x/2 + 3 = 5", "coz", ["x/2 = 2", "x = 4"], 0),
    ("x/2 + 3 = 5", "coz", ["x + 6 = 10", "x = 4"], 0),
    ("-2x < 6", "coz", ["0 < 6 + 2x", "-3 < x"], 0),
    ("-3x + 2 > 11", "coz", ["2 - 11 > 3x", "-9 > 3x", "x < -3"], 0),
    ("x^2 = 25", "coz", ["x^2 - 25 = 0", "(x - 5)(x + 5) = 0", "x = 5, x = -5"], 0),
    ("x^2 = 25", "coz", ["x = ±5"], 0),
    ("x(x-2) = 3x", "coz", ["x^2 - 5x = 0", "x(x - 5) = 0", "x = 0, x = 5"], 0),
    ("|x - 2| = 5", "coz", ["x - 2 = 5, x - 2 = -5", "x = 7, x = -3"], 0),
    ("4 - 2(x - 1) = 10", "coz", ["-2(x - 1) = 6", "x - 1 = -3", "x = -2"], 0),
    ("3(x - 1) + 2 = 11", "coz", ["3(x - 1) = 9", "x - 1 = 3", "x = 4"], 0),
    ("(x+3)^2 - x^2", "sadelestir", ["(x + 3 - x)(x + 3 + x)", "3(2x + 3)", "6x + 9"], 0),
    ("(x+1)^2 - (x-1)^2", "sadelestir", ["4x"], 0),
    ("(2x)^3", "sadelestir", ["2^3 x^3", "8x^3"], 0),
    ("2^3 · 2^4", "sadelestir", ["2^7", "128"], 0),
    ("1/x + 1/y", "sadelestir", ["(y + x)/(x y)"], 0),
    ("(x^2 - 4)/(x - 2)", "sadelestir", ["(x - 2)(x + 2)/(x - 2)", "x + 2"], 0),
    ("2/3 + 1/4", "sadelestir", ["11/12"], 0),
    ("0.5x + 1.5 = 4", "coz", ["x + 3 = 8", "x = 5"], 0),
    ("6 - 2(x + 1) < 0", "coz", ["3 - (x + 1) < 0", "2 - x < 0", "x > 2"], 0),
    ("(3x)^2 + x^2", "sadelestir", ["9x^2 + x^2", "10x^2"], 0),
]

ISTEM = (
    "Sen bir matematik öğretmenisin. Öğrencinin çözümünü satır satır kontrol et. Her satır bir "
    "öncekiyle eşdeğer olmalı (denklemlerde çözüm kümesi aynı kalmalı, ifadelerde değer her x için aynı "
    "olmalı). İlk hatalı satırın numarasını ver (satırlar 1'den başlar, soru 0. satırdır). "
    "Hiç hata yoksa 0 ver."
)
SEMA = {"type": "object", "properties": {"ilk_hata": {"type": "integer"}}, "required": ["ilk_hata"]}


def model_karari(soru, mod, satirlar, dusunme):
    metin = f"Soru ({'çöz' if mod == 'coz' else 'sadeleştir'}): {soru}\n" + "\n".join(
        f"{i}. satır: {s}" for i, s in enumerate(satirlar, 1))
    govde = {"messages": [{"role": "system", "content": ISTEM}, {"role": "user", "content": metin}],
             "temperature": 0, "max_tokens": 4000 if dusunme else 60,
             "response_format": {"type": "json_schema", "json_schema": {"name": "k", "schema": SEMA}},
             "chat_template_kwargs": {"enable_thinking": dusunme}}
    r = httpx.post(f"{LLM_URL}/v1/chat/completions", json=govde, timeout=600)
    r.raise_for_status()
    return int(json.loads(r.json()["choices"][0]["message"]["content"])["ilk_hata"])


def indium_karari(soru, mod, satirlar):
    a = analiz(soru, mod, satirlar)
    return a["ilk_hata"]["satir_no"] if a.get("ilk_hata") else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dusunme", action="store_true")
    a = ap.parse_args()
    kayit = []
    for soru, mod, satirlar, beklenen in HATALI + DOGRU:
        t0 = time.time()
        i = indium_karari(soru, mod, satirlar)
        t1 = time.time()
        try:
            m = model_karari(soru, mod, satirlar, a.dusunme)
        except Exception as exc:
            m = f"hata: {exc}"
        t2 = time.time()
        kayit.append({"soru": soru, "satirlar": satirlar, "beklenen": beklenen, "indium": i, "model": m,
                      "indium_sn": round(t1 - t0, 3), "model_sn": round(t2 - t1, 2)})
        print(soru, satirlar, "beklenen", beklenen, "indium", i, "model", m, flush=True)

    def ozet(anahtar):
        h = [k for k in kayit if k["beklenen"] > 0]
        d = [k for k in kayit if k["beklenen"] == 0]
        return {"hatali_vaka": len(h), "ilk_hata_dogru": sum(k[anahtar] == k["beklenen"] for k in h),
                "hatayi_kacirdi": sum(k[anahtar] == 0 for k in h),
                "dogru_vaka": len(d), "yanlis_alarm": sum(k[anahtar] != 0 for k in d),
                "ortalama_sure_sn": round(sum(k[anahtar + "_sn"] for k in kayit) / len(kayit), 3)}
    sonuc = {"kosul": "düşünme açık" if a.dusunme else "düşünme kapalı",
             "indium": ozet("indium"), "yalniz_model": ozet("model"), "kayitlar": kayit}
    ad = "ablasyon_dusunme.json" if a.dusunme else "ablasyon.json"
    (KOK / "eval" / "sonuclar" / ad).write_text(json.dumps(sonuc, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in sonuc.items() if k != "kayitlar"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
