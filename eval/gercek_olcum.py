import argparse, json, os, sys, time
from pathlib import Path
KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))
ap = argparse.ArgumentParser(); ap.add_argument("klasor"); ap.add_argument("--kenar", type=int, default=None)
a = ap.parse_args()
if a.kenar: os.environ["ADIM_MAX_KENAR"] = str(a.kenar)
from adim import reader
from adim.servis import analiz
kayit = []
for f in sorted(Path(a.klasor).glob("*.jpg")):
    t0 = time.time()
    try:
        r = reader.oku(f.read_bytes())
    except Exception as exc:
        kayit.append({"dosya": f.name, "hata": str(exc)}); print(f.name, "HATA", exc); continue
    r.pop("goruntu", None)
    try:
        an = analiz(r["soru"], r.get("mod") or "coz", [s["metin"] for s in r["satirlar"]])
        ih = an.get("ilk_hata"); sonuc = {"ilk_hata": ih and ih["satir_no"], "kural": ih and ih["kurallar"] and ih["kurallar"][0]["id"],
                                          "hata": an.get("hata")}
    except Exception as exc:
        sonuc = {"analiz_hatasi": str(exc)[:200]}
    k = {"dosya": f.name, "sure": round(time.time() - t0, 1), "yon": r.get("yon_duzeltildi", 0), "tur": r.get("tur"), "soru": r["soru"],
         "mod": r.get("mod"), "satirlar": [(s["metin"], s.get("guven")) for s in r["satirlar"]], **sonuc}
    kayit.append(k); print(json.dumps(k, ensure_ascii=False), flush=True)
ad = Path(a.klasor).name + (f"_{a.kenar}" if a.kenar else "")
(KOK / "eval" / "sonuclar" / f"gercek_{ad}.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=2))
