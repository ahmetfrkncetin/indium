from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Dict, List, Sequence

from .malrules import KURAL

KAZANIMLAR: Dict[str, Dict] = {
    "MAT.6.1.5": {"sinif": 6, "baslik": "Gerçek yaşam durumlarında ondalık gösterimlerin basamak değerlerini kesirlerden yararlanarak yorumlayabilme"},
    "MAT.6.1.6": {"sinif": 6, "baslik": "Kesir ve bölme işlemi arasındaki ilişkiye yönelik tümevarımsal akıl yürütebilme"},
    "MAT.6.1.7": {"sinif": 6, "baslik": "Gerçek yaşam durumlarında karşılaşılan kesir, ondalık ve yüzde gösterimleri ile ilgili dört işlem gerektiren problemleri çözebilme"},
    "MAT.7.1.1": {"sinif": 7, "baslik": "Gerçek yaşam ya da matematiksel durumlarda doğal sayı, tam sayı ve rasyonel sayıları yorumlayabilme"},
    "MAT.7.1.4": {"sinif": 7, "baslik": "Rasyonel sayılar ve işlemler içeren gerçek yaşam problemlerini çözebilme"},
    "MAT.7.1.6": {"sinif": 7, "baslik": "Gerçek yaşam durumları üzerinden orantılı durumları yorumlayabilme"},
    "MAT.7.2.1": {"sinif": 7, "baslik": "Gerçek yaşam durumları ya da matematiksel durumlar üzerinden cebirsel ifadelerle toplama, çıkarma ve bir rasyonel sayıyla çarpma işlemlerini yorumlayabilme"},
    "MAT.7.2.2": {"sinif": 7, "baslik": "Birinci dereceden bir bilinmeyenli denklem ve birinci dereceden bir bilinmeyenli eşitsizlik içeren gerçek yaşam problemlerini çözebilme"},
    "MAT.8.1.1": {"sinif": 8, "baslik": "Farklı bağlamlardaki üslü ifadelere, özelliklerine ve üslü ifadelerle yapılan işlemlere ilişkin çıkarım yapabilme"},
    "MAT.8.1.2": {"sinif": 8, "baslik": "Karşılaştığı problem durumlarında kareköklü ifadeler ile ilgili muhakeme yapabilme"},
    "MAT.9.1.1": {"sinif": 9, "baslik": "Gerçek sayıların üslü ve köklü gösterimleriyle yapılan işlemlere dair muhakeme yapabilme"},
    "MAT.9.1.4": {"sinif": 9, "baslik": "Gerçek sayıların işlem özelliklerini cebirsel olarak ifade etmede analojik akıl yürütebilme"},
    "MAT.9.2.3": {"sinif": 9, "baslik": "Doğrusal fonksiyonlarla ifade edilebilen denklem ve eşitsizlikler içeren problem çözebilme"},
    "MAT.10.1.1": {"sinif": 10, "baslik": "Dik üçgende trigonometrik oranlara (sinüs, kosinüs, tanjant, kotanjant) ve trigonometrik özdeşliklere ilişkin çıkarım yapabilme"},
    "MAT.11.3.2": {"sinif": 11, "baslik": "Trigonometrik fonksiyonlarla ifade edilebilen denklemleri içeren problemleri çözebilme"},
    "MAT.11.3.4": {"sinif": 11, "baslik": "Üstel fonksiyonların ters fonksiyonlarını inceleyerek logaritmik fonksiyona dair çıkarım yapabilme"},
    "MAT.11.3.5": {"sinif": 11, "baslik": "f(x) = logₐx biçiminde tanımlı logaritmik referans fonksiyon ve özellikleri", "ozet": True},
}

ONKOSUL = [
    ("MAT.8.1.1", "MAT.9.1.1"),
    ("MAT.8.1.2", "MAT.9.1.1"),
    ("MAT.7.2.1", "MAT.9.1.4"),
    ("MAT.7.1.4", "MAT.9.1.4"),
    ("MAT.7.2.2", "MAT.9.2.3"),
    ("MAT.9.1.4", "MAT.9.2.3"),
    ("MAT.7.1.4", "MAT.7.2.2"),
    ("MAT.6.1.5", "MAT.6.1.7"),
    ("MAT.6.1.6", "MAT.6.1.7"),
    ("MAT.6.1.7", "MAT.7.1.4"),
    ("MAT.7.1.1", "MAT.7.1.4"),
    ("MAT.7.1.4", "MAT.7.1.6"),
    ("MAT.7.1.4", "MAT.7.2.1"),
    ("MAT.7.1.1", "MAT.8.1.1"),
    ("MAT.9.1.1", "MAT.11.3.4"),
    ("MAT.11.3.4", "MAT.11.3.5"),
    ("MAT.9.1.4", "MAT.10.1.1"),
    ("MAT.10.1.1", "MAT.11.3.2"),
]

ON_EKSIK = 0.25
Q_DOGRUDAN = 0.6
Q_ONKOSUL = 0.35
SIZINTI = 0.05


@dataclass
class KokNeden:
    kazanim: str
    baslik: str
    sinif: int
    olasilik: float


def _parents(rule_id: str) -> Dict[str, float]:
    r = KURAL[rule_id]
    par = {r.kazanim: Q_DOGRUDAN}
    for p in r.onkosul:
        par[p] = max(par.get(p, 0.0), Q_ONKOSUL)
    return par


def root_causes(gozlenen: Sequence[str], gozlenmeyen: Sequence[str] = ()) -> List[KokNeden]:
    nodes = sorted({c for e in list(gozlenen) + list(gozlenmeyen) for c in _parents(e)})
    if not nodes:
        return []
    post = {c: 0.0 for c in nodes}
    z = 0.0
    for state in itertools.product((0, 1), repeat=len(nodes)):
        eksik = dict(zip(nodes, state))
        p = 1.0
        for c in nodes:
            p *= ON_EKSIK if eksik[c] else 1 - ON_EKSIK
        for e, obs in [(e, True) for e in gozlenen] + [(e, False) for e in gozlenmeyen]:
            stay = 1 - SIZINTI
            for c, q in _parents(e).items():
                if eksik[c]:
                    stay *= 1 - q
            pe = 1 - stay
            p *= pe if obs else 1 - pe
        z += p
        for c in nodes:
            if eksik[c]:
                post[c] += p
    out = [KokNeden(c, KAZANIMLAR[c]["baslik"], KAZANIMLAR[c]["sinif"], post[c] / z) for c in nodes]
    out.sort(key=lambda k: -k.olasilik)
    return out
