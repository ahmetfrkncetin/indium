from __future__ import annotations

from typing import Dict

DILLER = {"tr": "Türkçe", "en": "English", "ar": "العربية"}
YON = {"tr": "ltr", "en": "ltr", "ar": "rtl"}

M: Dict[str, Dict[str, str]] = {
    "b_nereye": {"tr": "Nereye kadar doğru", "en": "How far it is right", "ar": "إلى أين الحل صحيح"},
    "b_degisti": {"tr": "Bu adımda ne değişti", "en": "What changed in this step", "ar": "ما الذي تغيّر في هذه الخطوة"},
    "b_neden": {"tr": "Neden yanlış", "en": "Why it is wrong", "ar": "لماذا هو خطأ"},
    "b_kural": {"tr": "Yanlış uygulanan kural", "en": "The rule applied wrongly", "ar": "القاعدة التي طُبّقت خطأً"},
    "b_dogrusu": {"tr": "Doğrusu", "en": "The correct form", "ar": "الصواب"},
    "b_sira": {"tr": "Sıra sende", "en": "Your turn", "ar": "دورك الآن"},

    "ilk_adim": {"tr": "Hata ilk adımda: sorudan ilk satırına geçerken.",
                 "en": "The error is in the first step: going from the question to your first line.",
                 "ar": "الخطأ في الخطوة الأولى: عند الانتقال من السؤال إلى سطرك الأول."},
    "ilk_n": {"tr": "İlk {n} satırın doğru; her birini bir öncekiyle sembolik olarak karşılaştırdık. Sorun {m}. satırda başlıyor.",
              "en": "Your first {n} line(s) are correct; we compared each one with the previous line symbolically. The problem starts on line {m}.",
              "ar": "أسطرك الأولى ({n}) صحيحة؛ قارنّا كل سطر بالسطر الذي قبله رمزيًا. تبدأ المشكلة في السطر {m}."},
    "parca": {"tr": "Satırın geri kalanı aynı kalmış; değişen parça şu:",
              "en": "The rest of the line stayed the same; this is the part that changed:",
              "ar": "بقي باقي السطر كما هو؛ هذا هو الجزء الذي تغيّر:"},
    "gecis": {"tr": "Önceki satırdan bu satıra şöyle geçmişsin:",
              "en": "This is how you went from the previous line to this one:",
              "ar": "هكذا انتقلت من السطر السابق إلى هذا السطر:"},
    "sen_yazdin": {"tr": "Sen yazdın", "en": "You wrote", "ar": "كتبتَ"},
    "once": {"tr": "Önce", "en": "Before", "ar": "قبل"},
    "sonra": {"tr": "Sonra", "en": "After", "ar": "بعد"},
    "koyalim": {"tr": "{deg} koyalım. ", "en": "Let us put {deg}. ", "ar": "لنضع {deg}. "},
    "veriyor": {"tr": " ifadesi {a} veriyor, senin yazdığın ", "en": " gives {a}, but what you wrote, ",
                "ar": " يعطي {a}، أما ما كتبته "},
    "ise": {"tr": " ise {b}. İki ifade eşit olsaydı her sayı için aynı sonucu verirdi; tek bir farklı sonuç bile bu dönüşümün yanlış olduğunu kanıtlar.",
            "en": ", gives {b}. If the two expressions were equal, they would give the same result for every number; a single different result proves this step is wrong.",
            "ar": " فيعطي {b}. لو كان التعبيران متساويين لأعطيا النتيجة نفسها لكل عدد؛ ونتيجة واحدة مختلفة تكفي لإثبات أن هذه الخطوة خاطئة."},
    "hesaplaninca": {"tr": " hesaplanınca {a} çıkıyor, senin yazdığın ", "en": " works out to {a}, but what you wrote, ",
                     "ar": " ناتجه {a}، أما ما كتبته "},
    "esit_degil": {"tr": " ise {b}. Eşit olmadıkları için bu dönüşüm yanlış.",
                   "en": ", is {b}. They are not equal, so this step is wrong.",
                   "ar": " فناتجه {b}. بما أنهما غير متساويين فهذه الخطوة خاطئة."},
    "genel_ce": {"tr": "{deg} koyunca önceki satır ile bu satır farklı sonuç veriyor ({a} ve {b}). Doğru bir adımda ikisi her sayı için aynı çıkardı.",
                 "en": "With {deg}, the previous line and this line give different results ({a} and {b}). In a correct step they would agree for every number.",
                 "ar": "عند وضع {deg} يعطي السطر السابق وهذا السطر نتيجتين مختلفتين ({a} و{b}). في الخطوة الصحيحة يتّفقان لكل عدد."},
    "saglar_yeni": {"tr": "{deg} bu satırı sağlıyor ama önceki satırı sağlamıyor. Doğru bir adım çözümleri değiştirmez.",
                    "en": "{deg} satisfies this line but not the previous one. A correct step does not change the solutions.",
                    "ar": "{deg} يحقّق هذا السطر لكنه لا يحقّق السطر السابق. الخطوة الصحيحة لا تغيّر الحلول."},
    "saglar_onceki": {"tr": "{deg} önceki satırı sağlıyor ama bu satırı sağlamıyor. Doğru bir adım çözümleri değiştirmez.",
                      "en": "{deg} satisfies the previous line but not this one. A correct step does not change the solutions.",
                      "ar": "{deg} يحقّق السطر السابق لكنه لا يحقّق هذا السطر. الخطوة الصحيحة لا تغيّر الحلول."},
    "genel": {"tr": "Bu iki satır her sayı için aynı sonucu vermiyor.",
              "en": "These two lines do not give the same result for every number.",
              "ar": "هذان السطران لا يعطيان النتيجة نفسها لكل عدد."},
    "yanilgi": {"tr": "Bu, sık görülen “{ad}” yanılgısı. Yanlış kural ile doğrusunu yan yana koyalım:",
                "en": "This is a common misconception: “{ad}”. Let us put the wrong rule next to the right one:",
                "ar": "هذا مفهوم خاطئ شائع: «{ad}». لنضع القاعدة الخاطئة بجانب القاعدة الصحيحة:"},
    "yanilgi_cift": {"tr": "Bu adımda iki yanılgı birlikte görünüyor: “{a}” ve “{b}”. Tek başına hiçbiri bu satırı "
                           "açıklamıyor; ikisi art arda uygulanınca senin yazdığın çıkıyor. İkisinin doğrusunu da yan yana koyalım:",
                     "en": "Two misconceptions appear together in this step: “{a}” and “{b}”. Neither one alone explains "
                           "the line; applied one after the other they give what you wrote. Here are both, with the right rules:",
                     "ar": "يظهر في هذه الخطوة مفهومان خاطئان معًا: «{a}» و«{b}». لا يفسّر أيٌّ منهما السطر وحده؛ "
                           "وعند تطبيقهما معًا ينتج ما كتبته. لنضع القاعدتين الصحيحتين بجانبهما:"},
    "yanlis": {"tr": "Yanlış", "en": "Wrong", "ar": "خطأ"},
    "dogru": {"tr": "Doğru", "en": "Right", "ar": "صحيح"},
    "kural_yok": {"tr": "Bu hata, kütüphanemizdeki {n} yaygın yanılgıdan hiçbirine uymuyor. Bu adımda hangi işlemi yaptığını düşün; aynı işlemi küçük sayılarla deneyerek doğru olup olmadığını görebilirsin.",
                  "en": "This error does not match any of the {n} common misconceptions in our library. Think about which operation you did in this step; try the same operation with small numbers to see whether it is right.",
                  "ar": "هذا الخطأ لا يطابق أيًّا من المفاهيم الخاطئة الشائعة في مكتبتنا (عددها {n}). فكّر في العملية التي أجريتها في هذه الخطوة، وجرّبها بأعداد صغيرة لترى إن كانت صحيحة."},
    "dogru_hali": {"tr": " ifadesinin doğru hali aşağıda. ", "en": " is correctly written below. ",
                   "ar": " صيغته الصحيحة أدناه. "},
    "sayi_koy": {"tr": "Yukarıdaki sayıyı bunun iki tarafına koyarsan aynı sonucu verdiklerini görürsün.",
                 "en": "If you put the number above into both sides, you will see they give the same result.",
                 "ar": "إذا وضعت العدد أعلاه في الطرفين سترى أنهما يعطيان النتيجة نفسها."},
    "hesapla": {"tr": "İki tarafı da hesaplarsan aynı sayıyı bulursun.",
                "en": "If you work out both sides, you will get the same number.",
                "ar": "إذا حسبت الطرفين ستحصل على العدد نفسه."},
    "tasima": {"tr": "{no}. satırın doğru hali şöyle olmalıydı; terim karşıya geçerken işareti değişir:",
               "en": "Line {no} should have been as follows; a term changes its sign when it moves to the other side:",
               "ar": "كان يجب أن يكون السطر {no} هكذا؛ يتغيّر إشارة الحد عند نقله إلى الطرف الآخر:"},
    "sira": {"tr": "{no}. satırı düzelt, ondan sonraki satırları yeniden yap ve tekrar kontrol et. Sonraki satırların hepsi bu hatanın üzerine kurulduğu için onlar da değişecek.",
             "en": "Fix line {no}, redo the lines after it and check again. All later lines were built on this error, so they will change too.",
             "ar": "صحّح السطر {no}، ثم أعد كتابة الأسطر التي بعده وتحقّق مرة أخرى. كل الأسطر اللاحقة مبنية على هذا الخطأ، لذلك ستتغيّر هي أيضًا."},
    "engelli": {"tr": "Bu kısım cevabı açık edeceği için gösterilmiyor.",
                "en": "This part is hidden because it would give away the answer.",
                "ar": "هذا الجزء مخفي لأنه سيكشف الإجابة."},
}

KURAL_ADI: Dict[str, Dict[str, str]] = {
    "MR01": {"en": "spreading a power over a sum", "ar": "توزيع القوة على المجموع"},
    "MR02": {"en": "spreading a square root over a sum", "ar": "توزيع الجذر على المجموع"},
    "MR03": {"en": "multiplying the exponents when multiplying powers of the same base", "ar": "ضرب الأسس عند ضرب قوى لها الأساس نفسه"},
    "MR04": {"en": "adding the exponents in a power of a power", "ar": "جمع الأسس في قوة القوة"},
    "MR05": {"en": "applying the power of a product to one factor only", "ar": "تطبيق قوة حاصل الضرب على عامل واحد فقط"},
    "MR06": {"en": "reading a negative exponent as a negative number", "ar": "اعتبار الأس السالب عددًا سالبًا"},
    "MR07": {"en": "treating a power as multiplication by the exponent", "ar": "اعتبار القوة ضربًا في الأس"},
    "MR08": {"en": "taking the zeroth power as zero", "ar": "اعتبار القوة الصفرية صفرًا"},
    "MR09": {"en": "applying the minus sign to the first term of the bracket only", "ar": "توزيع إشارة السالب على الحد الأول من القوس فقط"},
    "MR10": {"en": "multiplying only one term of the bracket", "ar": "ضرب حد واحد فقط من القوس"},
    "MR11": {"en": "splitting the denominator over its terms", "ar": "توزيع المقام على حدوده"},
    "MR12": {"en": "adding fractions by adding numerators and denominators", "ar": "جمع الكسور بجمع البسوط والمقامات"},
    "MR13": {"en": "cancelling a term inside a sum", "ar": "اختصار حد داخل مجموع"},
    "MR14": {"en": "moving a term to the other side without changing its sign", "ar": "نقل الحد إلى الطرف الآخر دون تغيير إشارته"},
    "MR15": {"en": "subtracting the coefficient instead of dividing", "ar": "طرح المعامل بدلًا من القسمة عليه"},
    "MR16": {"en": "dividing by the coefficient the wrong way round", "ar": "القسمة على المعامل بالعكس"},
    "MR17": {"en": "not flipping the inequality when dividing by a negative number", "ar": "عدم قلب المتباينة عند القسمة على عدد سالب"},
    "MR18": {"en": "forgetting the negative root when taking a square root", "ar": "نسيان الجذر السالب عند أخذ الجذر التربيعي"},
    "MR19": {"en": "losing a solution by dividing by the variable", "ar": "فقدان حل بالقسمة على المتغيّر"},
    "MR20": {"en": "forgetting the negative case of an absolute value", "ar": "نسيان الحالة السالبة للقيمة المطلقة"},
    "MR21": {"en": "mixing up whether the boundary is included", "ar": "الخلط في إدراج الحد أو استبعاده"},
    "MR22": {"en": "not multiplying every term when clearing a denominator", "ar": "عدم ضرب كل الحدود عند التخلص من المقام"},
    "MR23": {"en": "forgetting the negative side of a squared inequality", "ar": "نسيان الجانب السالب في متباينة مربعة"},
    "MR24": {"en": "multiplying the denominator too when multiplying a fraction by a whole number", "ar": "ضرب المقام أيضًا عند ضرب كسر في عدد صحيح"},
    "MR25": {"en": "inverting the first fraction when dividing fractions", "ar": "قلب الكسر الأول عند قسمة الكسور"},
    "MR26": {"en": "forgetting to divide a percentage by 100", "ar": "نسيان قسمة النسبة المئوية على 100"},
    "MR27": {"en": "misplacing the decimal point when multiplying decimals", "ar": "وضع الفاصلة العشرية في غير مكانها عند ضرب الأعداد العشرية"},
    "MR28": {"en": "not changing the sign when subtracting a negative number", "ar": "عدم تغيير الإشارة عند طرح عدد سالب"},
    "MR29": {"en": "ignoring the order of operations", "ar": "تجاهل أولوية العمليات"},
    "MR30": {"en": "adding unlike terms", "ar": "جمع حدود غير متشابهة"},
    "MR31": {"en": "putting the minus sign inside the power", "ar": "إدخال إشارة السالب داخل القوة"},
    "MR32": {"en": "cross-multiplying the wrong pairs in a proportion", "ar": "الضرب التبادلي الخاطئ في التناسب"},
    "MR33": {"en": "dropping the absolute value when taking the root of a square", "ar": "إسقاط القيمة المطلقة عند أخذ جذر المربع"},
    "MR34": {"en": "spreading a logarithm over a sum", "ar": "توزيع اللوغاريتم على المجموع"},
    "MR35": {"en": "taking the log of a product as a product of logs", "ar": "اعتبار لوغاريتم الضرب حاصل ضرب لوغاريتمات"},
    "MR36": {"en": "spreading sine or cosine over a sum", "ar": "توزيع الجيب أو جيب التمام على المجموع"},
    "MR37": {"en": "forgetting the second solution of a trigonometric equation", "ar": "نسيان الحل الثاني لمعادلة مثلثية"},
}


def t(anahtar: str, dil: str = "tr", **kw) -> str:
    d = M[anahtar]
    return d.get(dil, d["tr"]).format(**kw)


def kural_adi(kid: str, tr_ad: str, dil: str = "tr") -> str:
    if dil == "tr":
        return tr_ad.lower()
    return KURAL_ADI.get(kid, {}).get(dil, tr_ad.lower())


def sayi(s: str, dil: str) -> str:
    if dil == "en":
        return s.replace(",", ".")
    if dil == "ar":
        return "\u2066" + s.replace(",", "٫") + "\u2069"
    return s
