from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))

from adim import tani

EN_COK = 10


def cevap_uret(soru, gercek, eps, g):
    K = len(soru["siniflar"])
    if g.random() < eps or gercek == [tani.DIKKATSIZ]:
        return g.randrange(-1, K)
    tetikleyen = [h for h in gercek if h in soru["tetik"]]
    h = g.choice(tetikleyen) if tetikleyen else gercek[0]
    if h == tani.DOGRU:
        return 0
    pay = soru["pay"].get(h, {"0": 1.0})
    r, acc = g.random(), 0.0
    for i, w in pay.items():
        acc += w
        if r <= acc:
            return int(i)
    return 0


def sabit_test(banka):
    gorulen, test = set(), []
    for s in banka:
        anahtar = (s["mod"], tuple(sorted(s["tetik"])))
        if anahtar not in gorulen:
            gorulen.add(anahtar)
            test.append(s)
    return test


def ilk_hata(gercek, eps, g):
    h = gercek[0]
    adaylar = [s for s in tani.banka() if h in s["tetik"]] if h.startswith("MR") else tani.banka()
    s = g.choice(adaylar)
    return s, cevap_uret(s, gercek, eps, g)


def calistir(gercek, politika, eps_gercek, g, sabit, hata_sonrasi=False):
    p = tani.oncul()
    sorulan, dogru_k, durdu = [], [], None
    if hata_sonrasi:
        s0, a0 = ilk_hata(gercek, eps_gercek, g)
        p = tani.guncelle(p, s0, a0)
        sorulan.append(s0["id"])
    for k in range(EN_COK):
        if politika == "sabit":
            s = sabit[k % len(sabit)]
        else:
            s = tani.soru_sec(p, sorulan, politika, g)
        sorulan.append(s["id"])
        a = cevap_uret(s, gercek, eps_gercek, g)
        p = tani.guncelle(p, s, a)
        en = max(p, key=p.get)
        dogru_k.append(en in gercek)
        if durdu is None and p[en] >= tani.ESIK:
            durdu = (k + 1, en in gercek)
    if durdu is None:
        durdu = (EN_COK, dogru_k[-1])
    return dogru_k, durdu


def cift_calistir(a, b, eps, g, cift_modeli: bool):
    ad = tani.cift_adi(a, b)
    havuz = [tani.cift_sorusu(s, a, b) if (a in s["tetik"] or b in s["tetik"]) else
             dict(s, pay=dict(s["pay"], **{ad: {"0": 1.0}})) for s in tani.banka()]
    p = tani.oncul([], [a, b]) if cift_modeli else tani.oncul([a, b])
    if not cift_modeli:
        p.pop(ad, None)
    sorulan, durdu = [], None
    for k in range(EN_COK):
        s = tani.soru_sec(p, sorulan, "bilgi", g, havuz=havuz)
        if s is None:
            break
        sorulan.append(s["id"])
        if g.random() < eps:
            cevap = g.randrange(-1, len(s["siniflar"]))
        else:
            pay = s["pay"][ad]
            r, acc, cevap = g.random(), 0.0, 0
            for i, w in pay.items():
                acc += w
                if r <= acc:
                    cevap = int(i)
                    break
        p = tani.guncelle(p, s, cevap)
        en = max(p, key=p.get)
        if p[en] >= tani.ESIK:
            durdu = (k + 1, en)
            break
    if durdu is None:
        durdu = (len(sorulan), max(p, key=p.get))
    basari = durdu[1] == ad if cift_modeli else durdu[1] in (a, b)
    return durdu[0], basari


def ozet(sonuclar):
    n = len(sonuclar)
    egri = [round(sum(r[0][k] for r in sonuclar) / n, 3) for k in range(EN_COK)]
    soru = sum(r[1][0] for r in sonuclar) / n
    dogru = sum(r[1][1] for r in sonuclar) / n
    return {"n": n, "k_soru_sonra_dogruluk": egri, "durma_ortalama_soru": round(soru, 2),
            "durma_dogruluk": round(dogru, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ogrenci", type=int, default=30, help="her hipotez için öğrenci sayısı")
    args = ap.parse_args()
    banka = tani.banka()
    sabit = sabit_test(banka)
    t0 = time.time()
    rapor = {"banka_soru": len(banka), "hipotez": len(tani.HIPOTEZLER), "eps_model": tani.EPS,
             "esik": tani.ESIK, "ogrenci_hipotez_basina": args.ogrenci, "deneyler": {}}

    senaryolar = {
        "tek_yanilgi_eps0.10": ([[h] for h in tani.HIPOTEZLER], 0.10),
        "tek_yanilgi_eps0.20": ([[h] for h in tani.HIPOTEZLER], 0.20),
        "hata_sonrasi_eps0.10": ([[h] for h in tani.HIPOTEZLER if h.startswith("MR")], 0.10),
    }
    g0 = random.Random(1)
    ciftler = []
    kurallar = [h for h in tani.HIPOTEZLER if h.startswith("MR")]
    for _ in range(len(tani.HIPOTEZLER)):
        ciftler.append(g0.sample(kurallar, 2))
    senaryolar["iki_yanilgi_eps0.10"] = (ciftler, 0.10)

    for ad, (gercekler, eps) in senaryolar.items():
        rapor["deneyler"][ad] = {}
        for politika in ("bilgi", "rastgele", "sabit"):
            g = random.Random(42)
            sonuclar = []
            hipotez_basina = {}
            for gercek in gercekler:
                rs = [calistir(gercek, politika, eps, g, sabit, ad.startswith("hata_sonrasi"))
                      for _ in range(args.ogrenci)]
                sonuclar += rs
                hipotez_basina["+".join(gercek)] = ozet(rs)["durma_dogruluk"]
            o = ozet(sonuclar)
            o["hipotez_basina_durma_dogruluk"] = hipotez_basina
            rapor["deneyler"][ad][politika] = o
            print(f"{ad:24s} {politika:9s} soru={o['durma_ortalama_soru']:5.2f} "
                  f"dogruluk={o['durma_dogruluk']:.3f} egri={o['k_soru_sonra_dogruluk'][:6]}", flush=True)
    ortak = sorted({tuple(sorted((x, y))) for s in banka for x in s["tetik"] for y in s["tetik"] if x < y})
    g1 = random.Random(7)
    secilen = g1.sample(ortak, min(40, len(ortak)))
    rapor["deneyler"]["cift_hipotez_eps0.10"] = {}
    for model in (True, False):
        g = random.Random(42)
        rs = [cift_calistir(a, b, 0.10, g, model) for a, b in secilen for _ in range(max(5, args.ogrenci // 3))]
        o = {"n": len(rs), "cift_sayisi": len(secilen), "durma_ortalama_soru": round(sum(r[0] for r in rs) / len(rs), 2),
             "basari": round(sum(r[1] for r in rs) / len(rs), 3),
             "basari_tanimi": "en olası hipotez a+b" if model else "en olası hipotez a ya da b (yarısı)"}
        rapor["deneyler"]["cift_hipotez_eps0.10"]["cift_modeli" if model else "tek_model"] = o
        print(f"cift_hipotez {'cift' if model else 'tek '}  soru={o['durma_ortalama_soru']:5.2f} basari={o['basari']:.3f}", flush=True)
    rapor["sure_sn"] = round(time.time() - t0, 1)
    cikti = KOK / "eval" / "sonuclar" / "uyarlanir_tani.json"
    cikti.write_text(json.dumps(rapor, ensure_ascii=False, indent=1))
    print("yazıldı:", cikti)


if __name__ == "__main__":
    main()
