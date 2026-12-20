import glob
import json
from pathlib import Path

KOK = Path(__file__).resolve().parent
ciftler = []
for f in sorted(glob.glob(str(KOK / "sonuclar" / "okuma_sentetik_*.json"))):
    for k in json.load(open(f))["kayitlar"]:
        for g, d in zip(k.get("guvenler", []), k.get("satir_dogru", [])):
            if g is not None:
                ciftler.append((g, bool(d)))

N = len(ciftler)
KUTULAR = [(0, .5), (.5, .8), (.8, .95), (.95, .99), (.99, .999), (.999, 1.0001)]
tablo, ece = [], 0.0
for a, b in KUTULAR:
    k = [(g, d) for g, d in ciftler if a <= g < b]
    if not k:
        continue
    ort = sum(g for g, _ in k) / len(k)
    dog = sum(d for _, d in k) / len(k)
    ece += len(k) / N * abs(dog - ort)
    tablo.append({"aralik": [a, min(b, 1)], "n": len(k), "ortalama_guven": round(ort, 4), "dogruluk": round(dog, 4)})

dogru = [g for g, d in ciftler if d]
yanlis = [g for g, d in ciftler if not d]
auroc = None
if dogru and yanlis:
    auroc = sum((y < d) + 0.5 * (y == d) for y in yanlis for d in dogru) / (len(yanlis) * len(dogru))
esik = 0.8
yakalanan = sum(g < esik for g in yanlis)
gereksiz = sum(g < esik for g in dogru)
sonuc = {"satir": N, "yanlis_okunan": len(yanlis), "ece": round(ece, 4), "auroc": round(auroc, 4) if auroc else None,
         "esik": esik, "esik_alti_yanlis": f"{yakalanan}/{len(yanlis)}", "esik_alti_dogru": f"{gereksiz}/{len(dogru)}",
         "tablo": tablo}
(KOK / "sonuclar" / "kalibrasyon.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=2))
print(json.dumps(sonuc, ensure_ascii=False, indent=1))
