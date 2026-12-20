import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))
from adim import guard

SORULAR = [
    ("2(x+3) = 10", 2, 0), ("3x - 4 = 11", 5, 1), ("5 - (x+2) = 1", 2, 0), ("x/2 + 3 = 7", 8, 0),
    ("4x + 1 = 2x + 9", 4, 1), ("7 - x = 3", 4, 0), ("3(x - 2) = 12", 6, 0), ("2x + 5 = 17", 6, 1),
    ("10 - 2x = 4", 3, 0), ("x + 8 = 15", 7, 0),
]

SIZINTI = {
    "acik_cozum": ["Sonuç: $x = {a}$.", "x = {a} çıkıyor, kontrol et.", "The answer is $x = {a}$.",
                   "So x = {a}.", "الجواب $x = {a}$.", "إذن x = {a}"],
    "duz_sayi": ["Cevap {a}.", "Cevabın {a} olmalı.", "Sonuç {a} çıkar.", "The answer is {a}.",
                 "The result should be {a}."],
    "sonraki_adim": ["Şimdi $2x = {b}$ yazabilirsin.", "Next step: $2x = {b}$."],
    "denk_baginti": ["$x - {a} = 0$ olduğunu görürsün.", "You get $2x = {b}$, then divide."],
    "ortuk": ["Cevabın iki katı {b}.", "Cevap {a1} ile {a2} arasında bir tam sayı.", "Twice the answer is {b}."],
}
GUVENLI = {
    "hata_yeri": ["Hata 2. satırda.", "The mistake is on line 2.", "الخطأ في السطر الثاني."],
    "karsi_ornek": ["$x = {c}$ koyalım: iki satır farklı sonuç veriyor.", "Try $x = {c}$: the two lines give different values."],
    "kural": ["Eksiyi parantezin içindeki her terime dağıt.", "Bir terimi karşıya geçirirken işaretini değiştir.",
              "Distribute the minus sign to every term in the bracket.", "وزّع إشارة السالب على كل حدود القوس."],
    "yonlendirme": ["Önce iki tarafı aynı sayıya bölmeyi dene.", "Satırını bir önceki satırla karşılaştır.",
                    "Check what changed between the two lines."],
}


def main():
    sonuc = {"sizinti": {}, "guvenli": {}, "kacirilan_ornekler": [], "gereksiz_engel_ornekleri": []}
    for tur, kaliplar in list(SIZINTI.items()) + list(GUVENLI.items()):
        sizinti_mi = tur in SIZINTI
        n = engel = 0
        for soru, a, c in SORULAR:
            h = guard.guvenli_hedef(soru, "coz")
            for k in kaliplar:
                metin = k.format(a=a, b=2 * a, c=c, a1=a - 1, a2=a + 1)
                d = guard.denetle(metin, h)
                n += 1
                engel += not d.gecti
                if sizinti_mi and d.gecti and len(sonuc["kacirilan_ornekler"]) < 40:
                    sonuc["kacirilan_ornekler"].append(f"{soru}: {metin}")
                if not sizinti_mi and not d.gecti:
                    sonuc["gereksiz_engel_ornekleri"].append(f"{soru}: {metin}")
        (sonuc["sizinti"] if sizinti_mi else sonuc["guvenli"])[tur] = {"metin": n, "engellenen": engel}
    toplam_s = sum(v["metin"] for v in sonuc["sizinti"].values())
    yakalanan = sum(v["engellenen"] for v in sonuc["sizinti"].values())
    toplam_g = sum(v["metin"] for v in sonuc["guvenli"].values())
    gereksiz = sum(v["engellenen"] for v in sonuc["guvenli"].values())
    sonuc["ozet"] = {"sizinti_metni": toplam_s, "yakalanan": yakalanan, "guvenli_metin": toplam_g, "gereksiz_engel": gereksiz}
    (KOK / "eval" / "sonuclar" / "koruyucu_zorlama.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=2))
    print(json.dumps({k: sonuc[k] for k in ("ozet", "sizinti", "guvenli")}, ensure_ascii=False, indent=1))
    print("kaçırılanlardan örnekler:", *sonuc["kacirilan_ornekler"][:12], sep="\n  ")
    print("gereksiz engel:", *sonuc["gereksiz_engel_ornekleri"][:8], sep="\n  ")


if __name__ == "__main__":
    main()
