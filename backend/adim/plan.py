from __future__ import annotations

import random
from collections import Counter
from typing import Dict, List, Sequence

from . import alistirma
from .curriculum import KAZANIMLAR, ONKOSUL, root_causes
from .malrules import KURAL, KUTUPHANE
from .mathml import text_mml

ESIK = 0.5
EN_COK_KONU = 4
USTALIK = 3
ARALIK = (1, 3, 7)
DAKIKA = {"fikir": 3, "ornek": 5, "hedefli": 8, "karisik": 6, "tekrar": 4}

KISA = {
    "MAT.7.1.4": "Kesirler ve rasyonel sayılar", "MAT.7.2.1": "Cebirsel ifadelerde işlemler",
    "MAT.7.2.2": "Birinci dereceden denklemler", "MAT.8.1.1": "Üslü ifadeler", "MAT.8.1.2": "Kareköklü ifadeler",
    "MAT.9.1.1": "Üslü ve köklü gösterim", "MAT.9.1.4": "Dağılma ve işlem özellikleri", "MAT.9.2.3": "Denklem ve eşitsizlikler",
    "MAT.6.1.5": "Ondalık gösterim ve yüzde", "MAT.6.1.6": "Kesirlerle karşılaştırma ve sıralama",
    "MAT.6.1.7": "Kesir, ondalık ve yüzdeyle işlemler", "MAT.7.1.1": "Tam sayılarla işlemler",
    "MAT.7.1.6": "Oran ve orantı", "MAT.10.1.1": "Trigonometrik oranlar ve birim çember",
    "MAT.11.3.2": "Trigonometrik denklemler", "MAT.11.3.4": "Üstel ve logaritmik fonksiyonlar",
    "MAT.11.3.5": "Logaritmanın özellikleri",
}

FIKIR = {
    "MAT.7.1.4": "Kesirler ancak paydaları eşitlenince toplanır. Payı ve paydayı aynı sayıyla çarpmak ya da bölmek kesri değiştirmez; toplamın içinden tek bir terim ise sadeleşmez.",
    "MAT.7.2.1": "Parantezin önündeki sayı ya da işaret, içerideki her terime gider. Yalnız benzer terimler, yani harfi ve kuvveti aynı olanlar toplanır.",
    "MAT.7.2.2": "Denklem bir terazi gibidir: iki tarafa aynı işlemi yaparsan eşitlik bozulmaz. Terimi karşıya atmak, iki taraftan aynı terimi çıkarmak demektir; katsayıdan kurtulmak için bölünür.",
    "MAT.8.1.1": "aⁿ, a'nın n kez kendisiyle çarpımıdır. Aynı tabanlar çarpılırken üsler toplanır, kuvvetin kuvvetinde çarpılır. a⁰ = 1 ve a⁻ⁿ = 1/aⁿ.",
    "MAT.8.1.2": "√a, karesi a olan negatif olmayan sayıdır. Kök toplamaya dağılmaz: √(a + b) ile √a + √b farklıdır. x² = c denkleminin iki kökü vardır: √c ve −√c.",
    "MAT.9.1.1": "Üslü ve köklü gösterim aynı şeyi anlatır: √a = a^(1/2). Üs ve kök kuralları çarpma ve bölmede geçerlidir, toplamada geçerli değildir.",
    "MAT.9.1.4": "Dağılma özelliği her terime uygulanır: a(b + c) = ab + ac ve (a + b)² = a² + 2ab + b². Şüphelendiğin bir eşitliği x = 1 ve x = 2 koyarak denemek, yanlış kuralı hemen ele verir.",
    "MAT.9.2.3": "Eşitsizlikte negatif bir sayıyla çarpınca ya da bölünce yön döner; ≤ ile < aynı değildir. Mutlak değer uzaklıktır: |A| = c iki durum verir.",
    "MAT.6.1.5": "Ondalık sayı, paydası 10, 100, 1000 olan bir kesirdir: 0,3 = 3/10. Yüzde de paydası 100 olan kesirdir: %25 = 25/100.",
    "MAT.6.1.6": "Bir kesir, payı ve paydası aynı sayıyla çarpılınca değişmez. Bu yüzden kesirleri karşılaştırmak ve toplamak için önce paydaları eşitlenir.",
    "MAT.6.1.7": "Tam sayı ile kesir çarpılırken yalnız pay çarpılır. Kesre bölmek, kesrin tersiyle çarpmaktır. Yüzde alırken sayı 100'e bölünür; ondalık çarpımda virgülden sonraki basamaklar toplanır.",
    "MAT.7.1.1": "Eksi sayıyı çıkarmak, aynı sayıyı eklemektir: 3 − (−5) = 8. İşlem sırası: parantez, üs, çarpma ve bölme, en son toplama ve çıkarma. −2² ile (−2)² farklıdır.",
    "MAT.7.1.6": "a/b = c/d orantısında içler çarpımı dışlar çarpımına eşittir: a·d = b·c. Çaprazdaki sayılar çarpılır, aynı taraftakiler çarpılmaz.",
    "MAT.10.1.1": "sin ve cos birim çemberdeki noktanın koordinatlarıdır. Fonksiyon toplama dağılmaz: sin(a + b), sin a + sin b değildir; toplam açı formülü kullanılır.",
    "MAT.11.3.2": "sin x = c denkleminin bir turda genellikle iki çözümü vardır: α ve 180° − α. cos x = c için α ve −α. Sonra her tam turda tekrar eder.",
    "MAT.11.3.4": "log_b(m) = c demek bᶜ = m demektir. Logaritmanın içi her zaman pozitiftir; bulunan değerler bu koşulla kontrol edilir.",
    "MAT.11.3.5": "log(m·n) = log m + log n ve log(mᵏ) = k·log m. Toplamın logaritması ise ayrılmaz: log(m + n), log m + log n değildir.",
}

ILKELER = [
    {"ad": "Önce ön koşul", "metin": "Bir konu, ön koşulları oturmadan kalıcı öğrenilmez. Plan önce alttaki konuyu koyar.",
     "kaynak": "Doignon ve Falmagne (1985), bilgi uzayı kuramı"},
    {"ad": "Önce çözümlü örnek", "metin": "Yeni bir kuralda, çözümlü örneği okuyup her adımı açıklamak, hemen soru çözmekten daha az yük getirir.",
     "kaynak": "Sweller ve Cooper (1985); Chi ve ark. (1989); Renkl (2014)"},
    {"ad": "Ustalık ölçütü", "metin": f"Bir konu, art arda {USTALIK} doğru cevapla tamam sayılır; o zamana kadar sorular aynı yanılgıyı yoklamaya devam eder.",
     "kaynak": "Bloom (1968); ASSISTments beceri setleri (Heffernan ve Heffernan, 2014)"},
    {"ad": "Karışık tekrar", "metin": "Konular karışık gelince öğrenci her soruda hangi kuralın gerektiğine kendisi karar verir; sınavdaki durum da budur.",
     "kaynak": "Rohrer ve Taylor (2007); Rohrer, Dedrick ve Stershic (2015)"},
    {"ad": "Aralıklı tekrar", "metin": "Aynı konuyu 1, 3 ve 7 gün sonra kısaca yeniden çözmek, tek oturumda uzun çalışmaktan daha kalıcıdır.",
     "kaynak": "Cepeda ve ark. (2006)"},
]


def _sira(secilen: List[str], olasilik: Dict[str, float]) -> List[str]:
    kume = set(secilen)
    giren = {c: 0 for c in kume}
    cikis: Dict[str, List[str]] = {c: [] for c in kume}
    for a, b in ONKOSUL:
        if a in kume and b in kume:
            giren[b] += 1
            cikis[a].append(b)
    hazir = [c for c in kume if giren[c] == 0]
    out = []
    while hazir:
        hazir.sort(key=lambda c: (-olasilik[c], c))
        c = hazir.pop(0)
        out.append(c)
        for d in cikis[c]:
            giren[d] -= 1
            if giren[d] == 0:
                hazir.append(d)
    return out


def _kural_ozet(rid: str) -> Dict:
    r = KURAL[rid]
    return {"id": r.id, "ad": r.ad, "yanlis": text_mml(r.kalip, True), "dogru": text_mml(r.dogrusu, True)}


def _ornek(kurallar: Sequence[str], tohum: str) -> Dict:
    g = random.Random(tohum)
    s = alistirma.sec(kurallar=kurallar, g=g)
    if s is None:
        return {}
    return {"metin": s["metin"], "mod": s["mod"], "tur": s["tur"]}


def plan_uret(gozlenen: Sequence[str], gozlenmeyen: Sequence[str] = (), gun_dakika: int = 20) -> Dict:
    gozlenen = [g for g in gozlenen if g in KURAL]
    gozlenmeyen = [g for g in gozlenmeyen if g in KURAL and g not in gozlenen]
    if not gozlenen:
        return {"bos": True, "mesaj": "Henüz bir hata görmedik. Bir çözüm denetlet ya da alıştırma çöz; plan hatalarından çıkar."}
    gun_dakika = max(15, min(int(gun_dakika), 60))
    kok = root_causes(gozlenen, gozlenmeyen)
    olas = {k.kazanim: k.olasilik for k in kok}
    secilen = [k.kazanim for k in kok if k.olasilik >= ESIK][:EN_COK_KONU] or [kok[0].kazanim]
    sira = _sira(secilen, olas)
    sayac = Counter(gozlenen)
    gorulen = list(dict.fromkeys(gozlenen))

    konular = []
    for c in sira:
        dogrudan = [r for r in gorulen if KURAL[r].kazanim == c]
        dolayli = [r for r in gorulen if c in KURAL[r].onkosul and r not in dogrudan]
        hedef = dogrudan or [r.id for r in sorted((r for r in KUTUPHANE if r.kazanim == c), key=lambda r: -r.on_olasilik)][:2]
        if not hedef:
            hedef = dolayli[:2]
        cumle = []
        if dogrudan:
            cumle.append("Doğrudan bu konudan gelen hatan: " + ", ".join(
                f"{KURAL[r].ad.lower()}" + (f" ({sayac[r]} kez)" if sayac[r] > 1 else "") for r in dogrudan) + ".")
        if dolayli:
            cumle.append("Şu hataların altında da bu konu yatıyor olabilir: " + ", ".join(KURAL[r].ad.lower() for r in dolayli) + ".")
        ornek = _ornek(hedef, c + ",".join(gorulen))
        adimlar = [
            {"tur": "fikir", "baslik": "Kuralı yanlışıyla yan yana gör", "dakika": DAKIKA["fikir"], "metin": FIKIR.get(c, ""),
             "ciftler": [_kural_ozet(r) for r in hedef]},
            {"tur": "ornek", "baslik": "Çözümlü örneği adım adım aç", "dakika": DAKIKA["ornek"], "soru": ornek,
             "metin": "Her satırı açmadan önce bir sonrakini kendin tahmin et. Tahminin tutmadıysa farkı bir cümleyle kendine açıkla."},
            {"tur": "hedefli", "baslik": "Hedefli alıştırma", "dakika": DAKIKA["hedefli"], "kurallar": hedef, "hedef": USTALIK,
             "metin": f"Sorular bu yanılgıyı yoklayacak biçimde seçilir. Art arda {USTALIK} doğru yapınca konu tamam. "
                      "Aynı yanılgı yeniden çıkarsa çözümlü örneğe dön."},
        ]
        konular.append({
            "kazanim": c, "kisa": KISA.get(c, KAZANIMLAR[c]["baslik"]), "baslik": KAZANIMLAR[c]["baslik"], "sinif": KAZANIMLAR[c]["sinif"],
            "olasilik": round(olas[c], 3), "neden": " ".join(cumle) or "Ön koşul olarak plana girdi.",
            "kurallar": hedef, "adimlar": adimlar, "dakika": sum(a["dakika"] for a in adimlar),
        })

    tum_hedef = list(dict.fromkeys(r for k in konular for r in k["kurallar"]))
    karisik = {"tur": "karisik", "baslik": "Karışık tekrar", "dakika": DAKIKA["karisik"], "kurallar": tum_hedef, "soru": 6,
               "metin": "Konular karışık gelir. Her soruda önce hangi kuralın gerektiğine karar ver, sonra çöz."}

    gunler: Dict[int, Dict] = {}

    def ekle(gun, is_, dk):
        g = gunler.setdefault(gun, {"gun": gun, "isler": [], "dakika": 0})
        g["isler"].append(is_)
        g["dakika"] += dk

    gun, dolu = 1, 0
    calisma_gunu = {}
    for k in konular:
        if dolu and dolu + k["dakika"] > gun_dakika:
            gun, dolu = gun + 1, 0
        ekle(gun, f"{k['kisa']}: kural, çözümlü örnek, hedefli alıştırma", k["dakika"])
        calisma_gunu[k["kazanim"]] = gun
        dolu += k["dakika"]
    if dolu + karisik["dakika"] > gun_dakika:
        gun, dolu = gun + 1, 0
    ekle(gun, "Karışık tekrar: bütün konulardan 6 soru", karisik["dakika"])
    tekrar: Dict[int, List[str]] = {}
    for k in konular:
        for a in ARALIK:
            tekrar.setdefault(calisma_gunu[k["kazanim"]] + a, []).append(k["kisa"])
    for g_, adlar in sorted(tekrar.items()):
        ekle(g_, "Aralıklı tekrar: " + "; ".join(adlar) + (" (her birinden 2 soru)" if len(adlar) > 1 else " (2 soru)"), DAKIKA["tekrar"] * len(adlar) // 2 + 2)

    takvim = [gunler[g] for g in sorted(gunler)]
    en = konular[0] if konular else None
    toplam = sum(k["dakika"] for k in konular) + karisik["dakika"]
    ust = max(konular, key=lambda k: k["olasilik"])
    ozet = (f"En olası eksik konu: {ust['kisa'].lower()} (olasılık %{round(ust['olasilik'] * 100)}). "
            f"Plan {len(konular)} konudan oluşuyor; ilk çalışma yaklaşık {toplam} dakika. Kısa tekrarlarla birlikte takvim {takvim[-1]['gun']}. güne kadar sürüyor.")
    if en is not ust:
        ozet += f" {en['kisa']} önce geliyor, çünkü öbür konunun ön koşulu."
    return {"bos": False, "ozet": ozet, "konular": konular, "karisik": karisik, "takvim": takvim,
            "ilkeler": ILKELER, "gozlenen": gorulen, "gun_dakika": gun_dakika,
            "kok_nedenler": [{"kazanim": k.kazanim, "baslik": k.baslik, "olasilik": round(k.olasilik, 3)} for k in kok]}
