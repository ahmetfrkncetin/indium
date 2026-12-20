import json
import math
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
SON = KOK / "eval" / "sonuclar"
CIK = KOK / "assets"
CIK.mkdir(exist_ok=True)

MUREKKEP, GRI, SOLUK, CIZGI, ZEMIN = "#141413", "#9C998F", "#6B6960", "#E6E4DD", "#FFFFFF"
YAZI = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def sayi(v, basamak=1):
    return f"{v:.{basamak}f}".replace(".", ",")


class Svg:
    def __init__(self, g, y, baslik, alt=""):
        self.g, self.y, self.p = g, y, []
        self.p.append(f'<rect width="{g}" height="{y}" rx="10" fill="{ZEMIN}"/>')
        self.metin(24, 34, baslik, boy=16, agirlik=600)
        if alt:
            self.metin(24, 56, alt, boy=12.5, renk=SOLUK)

    def metin(self, x, y, t, boy=12, renk=MUREKKEP, hiza="start", agirlik=400):
        t = str(t).replace("&", "&amp;").replace("<", "&lt;")
        self.p.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{YAZI}" font-size="{boy}" fill="{renk}" '
                      f'text-anchor="{hiza}" font-weight="{agirlik}">{t}</text>')

    def cizgi(self, x1, y1, x2, y2, renk=CIZGI, kalinlik=1, kesik=False):
        k = ' stroke-dasharray="4 4"' if kesik else ""
        self.p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{renk}" stroke-width="{kalinlik}"{k}/>')

    def cubuk(self, x, y, g, y_boy, renk):
        if g <= 0:
            return
        r = min(4, g / 2, y_boy / 2)
        self.p.append(f'<path d="M{x:.1f},{y:.1f} h{g - r:.1f} a{r},{r} 0 0 1 {r},{r} v{y_boy - 2 * r:.1f} '
                      f'a{r},{r} 0 0 1 {-r},{r} h{-(g - r):.1f} z" fill="{renk}"/>')

    def nokta(self, x, y, r=5, renk=MUREKKEP, sekil="daire"):
        if sekil == "kare":
            self.p.append(f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}" fill="{renk}" stroke="{ZEMIN}" stroke-width="2"/>')
        elif sekil == "ucgen":
            self.p.append(f'<path d="M{x:.1f},{y - r - 1:.1f} L{x + r + 1:.1f},{y + r:.1f} L{x - r - 1:.1f},{y + r:.1f} z" fill="{renk}" stroke="{ZEMIN}" stroke-width="2"/>')
        else:
            self.p.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{renk}" stroke="{ZEMIN}" stroke-width="2"/>')

    def yol(self, noktalar, renk, kalinlik=2):
        d = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(noktalar))
        self.p.append(f'<path d="{d}" fill="none" stroke="{renk}" stroke-width="{kalinlik}" stroke-linejoin="round"/>')

    def yaz(self, ad):
        (CIK / ad).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.g}" height="{self.y}" '
                              f'viewBox="0 0 {self.g} {self.y}" role="img">' + "".join(self.p) + "</svg>\n")
        print("yazıldı:", CIK / ad)


def yatay_cubuklar(s, x0, y0, genislik, satirlar, ust, bicim, adim=34, kalinlik=16, etiket_g=170, izgara=()):
    olcek = genislik / ust
    for v in izgara:
        x = x0 + etiket_g + v * olcek
        s.cizgi(x, y0 - 8, x, y0 + adim * len(satirlar) - 10)
        s.metin(x, y0 + adim * len(satirlar) + 6, bicim(v), boy=11, renk=SOLUK, hiza="middle")
    for i, (et, v, renk) in enumerate(satirlar):
        y = y0 + i * adim
        s.metin(x0, y + kalinlik - 3, et, boy=12.5)
        s.cubuk(x0 + etiket_g, y, v * olcek, kalinlik, renk)
        s.metin(x0 + etiket_g + v * olcek + 8, y + kalinlik - 3, bicim(v), boy=12, agirlik=600)


ab = json.loads((SON / "ablasyon.json").read_text())
abd = json.loads((SON / "ablasyon_dusunme.json").read_text())
s = Svg(760, 250, "Dil modeli tek başına mı, Indium mu?",
        "59 çözüm: 35 hatalı, 24 doğru ama alışılmadık. Üçü de 35 hatanın 35'ini buldu.")
s.metin(24, 92, "Doğru çözüme “hata var” deme (24 çözümde)", boy=12.5, renk=SOLUK)
yatay_cubuklar(s, 24, 108, 150, [
    ("Indium", 0, MUREKKEP), ("Model, düşünmeden", 9, GRI), ("Model, düşünerek", 1, GRI)],
    ust=12, bicim=lambda v: f"{v:g}", etiket_g=130, izgara=(0, 6, 12))
s.metin(400, 92, "Karar başına süre, saniye (logaritmik)", boy=12.5, renk=SOLUK)
lg = lambda v: (math.log10(v) + 2) / 3.3
cub = [("Indium", 0.018, MUREKKEP), ("Model, düşünmeden", 1.43, GRI), ("Model, düşünerek", 14.8, GRI)]
for v in (0.01, 0.1, 1, 10):
    x = 530 + lg(v) * 150
    s.cizgi(x, 100, x, 200)
    s.metin(x, 214, sayi(v, 2 if v < 0.1 else 1 if v < 1 else 0), boy=11, renk=SOLUK, hiza="middle")
for i, (et, v, renk) in enumerate(cub):
    y = 108 + i * 34
    s.metin(400, y + 13, et, boy=12.5)
    s.cubuk(530, y, max(2, lg(v) * 150), 16, renk)
    s.metin(530 + lg(v) * 150 + 8, y + 13, sayi(v, 2) + " sn" if v < 1 else sayi(v, 1) + " sn", boy=12, agirlik=600)
s.metin(24, 238, "Aynı yerel model (Qwen3.8-27B), sıcaklık 0. Kaynak: eval/sonuclar/ablasyon*.json", boy=11, renk=SOLUK)
s.yaz("ablasyon.svg")

bozulma = []
for ad, et in [("bulanik", "Bulanık"), ("dusuk", "Düşük çözünürlük"), ("egik", "Eğik"), ("golge", "Gölge"),
               ("parlama", "Flaş parlaması"), ("kursun", "Soluk kurşun kalem"), ("kirisik", "Kırışık kâğıt"),
               ("agir", "Hepsi bir arada"), ("perspektif", "Perspektif"), ("cok_egik", "20° eğik"),
               ("asiri_egik_duzeltmesiz", "35° eğik, düzeltmesiz"), ("asiri_egik", "35° eğik, düzeltmeli")]:
    d = json.loads((SON / f"okuma_sentetik_{ad}.json").read_text())["ozet"]
    bozulma.append((et, d["satir_dogrulugu"] * 100, d["uctan_uca_ilk_hata"]))
s = Svg(760, 92 + 30 * len(bozulma) + 40, "Bozuk fotoğrafta okuma",
        "10 sentetik kâğıt, 31 satır. Çubuk: doğru okunan satır yüzdesi. Sağda: ilk hata doğru bulunan kâğıt.")
for i, (et, v, u) in enumerate(bozulma):
    y = 84 + i * 30
    s.metin(24, y + 13, et, boy=12.5)
    s.cubuk(190, y, v * 4.3, 16, MUREKKEP if v >= 99.9 else GRI)
    s.metin(190 + v * 4.3 + 8, y + 13, "%" + (f"{v:.0f}" if v >= 99.95 else sayi(v)), boy=12, agirlik=600)
    s.metin(736, y + 13, f"{u}/10", boy=12, hiza="end", renk=SOLUK)
s.metin(736, 76, "uçtan uca", boy=11, hiza="end", renk=SOLUK)
s.metin(24, 92 + 30 * len(bozulma) + 22, "İlk dokuz satır 1280 px, eğiklik satırları 1024 px. Kaynak: eval/sonuclar/okuma_sentetik_*.json",
        boy=11, renk=SOLUK)
s.yaz("bozulmalar.svg")

tn = json.loads((SON / "uyarlanir_tani.json").read_text())
senaryo = [(et, [(tn["deneyler"][ad][p]["durma_ortalama_soru"], tn["deneyler"][ad][p]["durma_dogruluk"] * 100)
                 for p in ("bilgi", "rastgele", "sabit")])
           for ad, et in [("hata_sonrasi_eps0.10", "Hata sonrası"), ("tek_yanilgi_eps0.10", "Sıfırdan"),
                          ("tek_yanilgi_eps0.20", "Sıfırdan, ε yanlış"), ("iki_yanilgi_eps0.10", "İki yanılgı")]]
s = Svg(760, 410, "Bir sonraki soruyu nasıl seçmeli?",
        f"Sanal öğrencilerde doğru yanılgıyı bulma oranı ve gereken soru sayısı; {tn['hipotez']} hipotez, {tn['banka_soru']} soru. Sol üst iyi.")
X = lambda q: 130 + (q - 1) / 9.5 * 580
Y = lambda a: 330 - (a - 20) / 80 * 250
for a in (20, 40, 60, 80, 100):
    s.cizgi(130, Y(a), 720, Y(a)); s.metin(122, Y(a) + 4, f"%{a}", boy=11, renk=SOLUK, hiza="end")
for q in (2, 4, 6, 8, 10):
    s.metin(X(q), 348, str(q), boy=11, renk=SOLUK, hiza="middle")
s.metin(425, 368, "ortalama soru sayısı", boy=11, renk=SOLUK, hiza="middle")
stil = [(MUREKKEP, "daire"), (GRI, "kare"), (GRI, "ucgen")]
for ad, pts in senaryo:
    s.yol([(X(q), Y(a)) for q, a in pts], CIZGI, 1)
    for (q, a), (renk, sekil) in zip(pts, stil):
        s.nokta(X(q), Y(a), 5.5, renk, sekil)
    s.metin(X(pts[0][0]) - 10, Y(pts[0][1]) + 4, ad, boy=11.5, hiza="end")
for i, (et, (renk, sekil)) in enumerate(zip(["Beklenen bilgi kazancı (Indium)", "Rastgele soru", "Sabit test"], stil)):
    x = 90 + i * 210
    s.nokta(x + 6, 392, 5.5, renk, sekil); s.metin(x + 20, 396, et, boy=12)
s.yaz("uyarlanir_tani.svg")

sb = [(3, 0.802, 0.758), (6, 0.838, 0.773), (10, 0.860, 0.782)]
s = Svg(760, 300, "Sınıfta eksik konuyu bulmak",
        "30 sınıf × 24 öğrenci benzetimi. Eksik kazanımı olan öğrenciyi ayırt etme gücü (AUC). Panel doğru çözümleri de kanıt sayıyor.")
X = lambda q: 100 + (q - 3) / 7 * 420
Y = lambda a: 250 - (a - 0.70) / 0.20 * 170
for a in (0.70, 0.75, 0.80, 0.85, 0.90):
    s.cizgi(100, Y(a), 520, Y(a)); s.metin(92, Y(a) + 4, sayi(a, 2), boy=11, renk=SOLUK, hiza="end")
for q in (3, 6, 10):
    s.metin(X(q), 270, str(q), boy=11, renk=SOLUK, hiza="middle")
s.metin(310, 288, "öğrenci başına çözülen soru", boy=11, renk=SOLUK, hiza="middle")
s.yol([(X(q), Y(a)) for q, a, _ in sb], MUREKKEP); s.yol([(X(q), Y(b)) for q, _, b in sb], GRI)
for q, a, b in sb:
    s.nokta(X(q), Y(a), 4.5, MUREKKEP); s.nokta(X(q), Y(b), 4.5, GRI)
s.metin(X(10) + 12, Y(0.860) + 4, "Indium paneli (gürültülü-VEYA): " + sayi(0.860, 2), boy=12, agirlik=600)
s.metin(X(10) + 12, Y(0.782) + 4, "Yalnız hata sayımı: " + sayi(0.782, 2), boy=12, renk=SOLUK)
s.yaz("sinif_auc.svg")

kal = json.loads((SON / "kalibrasyon.json").read_text())
s = Svg(760, 340, "Okuma güveni ne kadar dürüst?",
        f"{kal['satir']} satır. Model %90 emin olduğunda yaklaşık %90 doğru olmalı (kesik çizgi). ECE {sayi(kal['ece'], 3)}, AUROC {sayi(kal['auroc'], 3)}.")
X = lambda c: 90 + (c - 0.5) / 0.5 * 360
Y = lambda a: 300 - a * 220
for v in (0, 0.25, 0.5, 0.75, 1):
    s.cizgi(90, Y(v), 450, Y(v)); s.metin(82, Y(v) + 4, f"%{int(v * 100)}", boy=11, renk=SOLUK, hiza="end")
for c in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
    s.metin(X(c), 318, sayi(c, 1), boy=11, renk=SOLUK, hiza="middle")
s.metin(270, 334, "modelin satır güveni (en düşük belirteç olasılığı)", boy=11, renk=SOLUK, hiza="middle")
s.cizgi(X(0.5), Y(0.5), X(1), Y(1), GRI, 1, True)
s.cizgi(X(0.8), Y(0), X(0.8), Y(1), "#C9C6BC", 1)
s.metin(X(0.8) - 6, Y(0.12), "eşik 0,8", boy=11, renk=SOLUK, hiza="end")
for b in kal["tablo"]:
    s.nokta(X(b["ortalama_guven"]), Y(b["dogruluk"]), 3 + min(6, math.sqrt(b["n"]) * 0.6), MUREKKEP)
    if b["dogruluk"] < 1:
        s.metin(X(b["ortalama_guven"]), Y(b["dogruluk"]) - 12, f"{b['n']} satır", boy=10.5, renk=SOLUK, hiza="middle")
ust = sum(b["n"] for b in kal["tablo"] if b["dogruluk"] == 1)
s.metin(X(0.95) - 14, Y(1) + 22, f"güveni 0,95 üstü {ust} satırın hepsi doğru", boy=10.5, renk=SOLUK, hiza="end")
s.metin(480, 120, f"Eşiğin altında kalanlar:", boy=12.5)
s.metin(480, 144, f"yanlış okunan {kal['esik_alti_yanlis']} satır", boy=12.5, agirlik=600)
s.metin(480, 166, f"doğru okunan {kal['esik_alti_dogru']} satır", boy=12.5, agirlik=600)
s.metin(480, 196, "Eşiğin altındaki satır arayüzde mavi,", boy=12, renk=SOLUK)
s.metin(480, 214, "kesik çizgili kutuyla gösterilir.", boy=12, renk=SOLUK)
s.yaz("kalibrasyon.svg")

kz = json.loads((SON / "koruyucu_zorlama.json").read_text())
s = Svg(760, 200, "Cevabı sızdırmama koruyucusu",
        "180 sızıntılı ve 120 güvenli metin; Türkçe, İngilizce, Arapça.")
yatay_cubuklar(s, 24, 84, 400, [
    ("İlk sürüm: yakalanan", 80, GRI), ("Son sürüm: yakalanan", 180, MUREKKEP), ("Son sürüm: güvenliyi engelleme", 0, MUREKKEP)],
    ust=180, bicim=lambda v: f"{v:g}", etiket_g=230, izgara=(0, 90, 180))
s.yaz("koruyucu.svg")
