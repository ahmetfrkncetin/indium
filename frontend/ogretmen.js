"use strict";

const $ = (s) => document.querySelector(s);
const hareketAzalt = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

async function jsonOku(r) {
  const t = await r.text();
  try { return JSON.parse(t); } catch { return { detail: t.slice(0, 200) || "Sunucudan geçerli cevap gelmedi." }; }
}

function bilgi(metin, hata = false) {
  $("#durum").textContent = metin;
  $("#durum").classList.toggle("hata", hata);
}

const kodGirdi = $("#kod");
kodGirdi.value = new URLSearchParams(location.search).get("kod") || localStorage.getItem("indium.ogretmen.kod") || "";

async function yukle(kod, istek = "GET") {
  const yol = istek === "ORNEK" ? `/api/sinif/${encodeURIComponent(kod)}/ornek` : `/api/sinif/${encodeURIComponent(kod)}`;
  const r = await fetch(yol, { method: istek === "ORNEK" ? "POST" : "GET" });
  const j = await jsonOku(r);
  if (!r.ok) throw new Error(j.detail || "Panel açılamadı.");
  localStorage.setItem("indium.ogretmen.kod", kod);
  history.replaceState(null, "", `?kod=${encodeURIComponent(kod)}`);
  return j;
}

$("#sinif-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const kod = kodGirdi.value.trim();
  if (!kod) { bilgi("Sınıf kodunu yaz.", true); return; }
  try { ciz(await yukle(kod)); bilgi(""); } catch (err) { bilgi(err.message, true); }
});

$("#ornek-sinif").addEventListener("click", async () => {
  const kod = "ORNEK";
  kodGirdi.value = kod;
  try {
    ciz(await yukle(kod, "ORNEK"));
    bilgi("24 öğrencilik örnek sınıf, kök neden modelinin kendi varsayımlarıyla üretildi. Gerçek öğrenci verisi değildir.");
  } catch (err) { bilgi(err.message, true); }
});

function yuzde(p) { return `%${Math.round(p * 100)}`; }

function ciz(p) {
  $("#pano").hidden = false;
  if (!p.ogrenci_sayisi) {
    $("#ozet").textContent = `${p.kod} sınıfında henüz çözüm yok. Öğrenciler öğrenci sayfasında “Sınıfına gönder” bölümüne bu kodu yazınca çözümleri burada görünür.`;
    ["#oneri", "#harita", "#yanilgilar"].forEach((s) => { $(s).innerHTML = ""; });
    $("#oneri-not").textContent = "";
    adaylariCiz();
    return;
  }
  const dogru = p.ogrenciler.reduce((a, o) => a + o.dogru, 0);
  $("#ozet").textContent = `${p.kod}: ${p.ogrenci_sayisi} öğrenci, ${p.cozum_sayisi} çözüm. Bunların ${dogru} tanesi baştan sona doğru.`;
  oneriCiz(p);
  haritaCiz(p);
  gruplariCiz(p);
  yanilgiCiz(p);
  adaylariCiz();
}

function oneriCiz(p) {
  const ol = $("#oneri");
  ol.innerHTML = "";
  const o = p.oneri;
  if (!o) return;
  o.secilen.forEach((s, i) => {
    const li = document.createElement("li");
    li.style.animationDelay = hareketAzalt ? "0ms" : `${i * 120}ms`;
    const h = document.createElement("h3");
    h.textContent = s.baslik;
    const a = document.createElement("p");
    a.textContent = `${s.sinif}. sınıf · ${s.kazanim}. Bu konu, eksiği olma olasılığı yüksek ${s.ogrenciler.length} öğrenciye dokunuyor` +
      (s.ogrenciler.length ? ` (${s.ogrenciler.slice(0, 6).join(", ")}${s.ogrenciler.length > 6 ? "…" : ""})` : "") + ".";
    const b = document.createElement("p");
    b.textContent = s.ornek_yanilgi ? `Sınıfta görülen örnek yanılgı: ${s.ornek_yanilgi.toLowerCase()}.` : "";
    li.append(h, a, b);
    ol.appendChild(li);
  });
  const oranMetni = o.oran >= 0.999 ? "Bu seçim, tüm olası konu ikilileri tek tek denenerek bulunan en iyi seçimle aynı."
    : `Bu seçim, en iyi seçimin %${Math.round(o.oran * 100)}'i kadar öğrenciye ulaşıyor.`;
  $("#oneri-not").textContent =
    `Bu ${o.secilen.length} konu anlatılırsa eksiği kapanması beklenen öğrenci sayısı: ${o.beklenen_ogrenci.toString().replace(".", ",")}. ${oranMetni}`;
}

function haritaCiz(p) {
  const t = $("#harita");
  t.innerHTML = "";
  const bas = document.createElement("thead");
  const tr = document.createElement("tr");
  tr.appendChild(Object.assign(document.createElement("th"), { textContent: "Öğrenci" }));
  p.kazanimlar.forEach((k) => {
    const th = document.createElement("th");
    const ab = document.createElement("abbr");
    ab.title = k.baslik;
    ab.textContent = k.kod.replace("MAT.", "");
    th.appendChild(ab);
    tr.appendChild(th);
  });
  tr.appendChild(Object.assign(document.createElement("th"), { textContent: "Doğru / çözüm" }));
  bas.appendChild(tr);
  t.appendChild(bas);
  const govde = document.createElement("tbody");
  [...p.ogrenciler].sort((a, b) => maks(b) - maks(a)).forEach((o) => {
    const r = document.createElement("tr");
    const th = Object.assign(document.createElement("th"), { textContent: o.ogrenci, scope: "row" });
    const vb = Object.assign(document.createElement("button"), { type: "button", className: "veli", textContent: "veli kartı" });
    vb.addEventListener("click", () => veliKarti(o));
    th.appendChild(vb);
    const pb = Object.assign(document.createElement("a"), { className: "veli", textContent: "çalışma planı", target: "_blank",
      href: `/?plan=${encodeURIComponent((o.yanilgilar || []).join(","))}#plan` });
    th.appendChild(pb);
    r.appendChild(th);
    p.kazanimlar.forEach((k) => {
      const td = document.createElement("td");
      const v = o.eksik[k.kod];
      if (v == null) {
        td.className = "yok";
        td.textContent = "·";
        td.title = "Bu öğrencinin çözümlerinde bu kazanımla ilgili kanıt yok.";
      } else {
        td.textContent = yuzde(v);
        td.style.backgroundColor = `rgba(20, 20, 19, ${(v * 0.62).toFixed(3)})`;
        td.style.color = v > 0.55 ? "var(--kagit)" : "var(--murekkep)";
        td.title = `${o.ogrenci}: ${k.kod} eksik olma olasılığı ${yuzde(v)}`;
      }
      r.appendChild(td);
    });
    r.appendChild(Object.assign(document.createElement("td"), { className: "ozet-hucre", textContent: `${o.dogru} / ${o.cozum}` }));
    govde.appendChild(r);
  });
  t.appendChild(govde);
}

function maks(o) { return Math.max(0, ...Object.values(o.eksik)); }

function yanilgiCiz(p) {
  const ol = $("#yanilgilar");
  ol.innerHTML = "";
  const enCok = Math.max(1, ...p.yanilgilar.map((y) => y.ogrenci_sayisi));
  if (!p.yanilgilar.length) ol.innerHTML = "<li>Henüz yanılgı görülmedi.</li>";
  p.yanilgilar.forEach((y) => {
    const li = document.createElement("li");
    li.innerHTML = '<span class="ad"></span><span class="sayi"></span><span class="bar"><i></i></span>';
    li.querySelector(".ad").textContent = `${y.ad} · ${y.kazanim}`;
    li.querySelector(".sayi").textContent = `${y.ogrenci_sayisi} öğrenci`;
    ol.appendChild(li);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      li.querySelector(".bar i").style.width = `${(y.ogrenci_sayisi / enCok) * 100}%`;
    }));
  });
}

async function adaylariCiz() {
  const ol = $("#adaylar");
  ol.innerHTML = "";
  try {
    const r = await fetch("/api/kesif");
    const j = await jsonOku(r);
    if (!r.ok) throw new Error();
    if (!j.length) { ol.innerHTML = '<li class="not">Şimdilik aday yok.</li>'; return; }
    j.map((a, i) => [a, i]).reverse().forEach(([a, sira]) => {
      const li = document.createElement("li");
      li.className = "kesif-oneri gecti " + (a.durum || "aday");
      const k = document.createElement("p");
      k.className = "kesif-kalip";
      k.textContent = `${guzel(a.kalip)}  →  ${guzel(a.sonuc)}`;
      const n = document.createElement("p");
      n.className = "not";
      n.textContent = `${a.ad || "Adsız"} · görüldüğü adım: ${a.onceki} ⇒ ${a.yeni} · ` +
        `örneklerin %${Math.round(a.genellik * 100)}'inde yanlış, %${Math.round(a.yeni_davranis * 100)}'inde mevcut kurallardan farklı`;
      const karar = document.createElement("div");
      karar.className = "karar";
      const durumMetni = { aday: "Onay bekliyor", onaylandi: "Onaylandı; teşhiste kullanılıyor", reddedildi: "Reddedildi" };
      const etiket = Object.assign(document.createElement("span"), { textContent: durumMetni[a.durum || "aday"] });
      [["onaylandi", "Onayla"], ["reddedildi", "Reddet"]].forEach(([d, ad]) => {
        if ((a.durum || "aday") === d) return;
        const b = Object.assign(document.createElement("button"), { type: "button", className: "ikincil", textContent: ad });
        b.addEventListener("click", async () => {
          const r = await fetch("/api/kesif/karar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sira, durum: d }) });
          if (r.ok) adaylariCiz();
        });
        karar.appendChild(b);
      });
      karar.appendChild(etiket);
      li.append(k, n, karar);
      ol.appendChild(li);
    });
  } catch {
    ol.innerHTML = '<li class="not">Adaylar okunamadı.</li>';
  }
}

$("#toplu").addEventListener("change", async (e) => {
  const kod = kodGirdi.value.trim();
  if (!kod) { bilgi("Önce sınıf kodunu yazıp paneli aç.", true); return; }
  const dosyalar = [...e.target.files];
  const ol = $("#kuyruk");
  ol.innerHTML = "";
  const satirlar = dosyalar.map((f) => {
    const li = document.createElement("li");
    li.innerHTML = '<span class="kim"></span><span class="ne">sırada</span>';
    li.querySelector(".kim").textContent = f.name.replace(/\.[^.]+$/, "");
    ol.appendChild(li);
    return li;
  });
  for (let i = 0; i < dosyalar.length; i++) {
    const f = dosyalar[i], li = satirlar[i], ne = li.querySelector(".ne");
    ne.textContent = "okunuyor…";
    try {
      const fd = new FormData();
      fd.append("dosya", f);
      const r = await fetch("/api/oku", { method: "POST", body: fd });
      const j = await jsonOku(r);
      if (!r.ok) throw new Error(j.detail || "okunamadı");
      ne.textContent = "denetleniyor…";
      const r2 = await fetch(`/api/sinif/${encodeURIComponent(kod)}/kayit`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ogrenci: f.name.replace(/\.[^.]+$/, ""), soru: j.soru || "", mod: j.mod || "coz",
                               satirlar: j.satirlar.map((s) => s.metin) }),
      });
      const k = await jsonOku(r2);
      if (!r2.ok) throw new Error(k.detail || "denetlenemedi");
      li.classList.add("bitti");
      ne.textContent = k.dogru ? "doğru" : [
        `${k.hata_satiri}. satırda hata`,
        k.kural ? (k.bilesik && k.ek && k.ek.length ? `${k.kural} ve ${k.ek[0]} birlikte` : k.kural) : null,
        k.ikincil && k.ikincil.length ? `sonra ${k.ikincil.join(", ")}. satırlar da tutarsız` : null,
      ].filter(Boolean).join(" · ");
    } catch (err) {
      li.classList.add("hata");
      ne.textContent = err.message;
    }
  }
  e.target.value = "";
  try { ciz(await yukle(kod)); } catch (err) { bilgi(err.message, true); }
});

if (kodGirdi.value) yukle(kodGirdi.value).then(ciz).catch(() => {});

function guzel(k) { return k.replace(/sqrt/g, "√").replace(/\s*\*\s*/g, "·").replace(/-/g, "−"); }

let sonPano = null;
function gruplariCiz(p) {
  sonPano = p;
  const ol = $("#gruplar");
  ol.innerHTML = "";
  p.kazanimlar.forEach((k) => {
    const eksik = p.ogrenciler.filter((o) => (o.eksik[k.kod] || 0) >= 0.5);
    if (!eksik.length) return;
    const kavramis = p.ogrenciler.filter((o) => o.eksik[k.kod] != null && o.eksik[k.kod] < 0.1 && o.dogru >= 3)
      .sort((a, b) => b.dogru - a.dogru);
    const li = document.createElement("li");
    const b = document.createElement("strong");
    b.textContent = `${k.kod}: ${eksik.length} öğrenci`;
    const ad = document.createElement("span");
    ad.textContent = eksik.map((o) => o.ogrenci).join(", ") + ".";
    li.append(b, ad);
    if (kavramis.length) {
      const e = document.createElement("p");
      e.className = "esle";
      e.style.margin = "4px 0 0";
      e.textContent = `Yanlarına: ${kavramis.slice(0, Math.max(1, Math.ceil(eksik.length / 3))).map((o) => o.ogrenci).join(", ")}.`;
      li.appendChild(e);
    }
    ol.appendChild(li);
  });
  if (!ol.children.length) ol.innerHTML = '<li class="not">Belirgin bir ortak eksik yok.</li>';
}

let kurallar = null;
async function kuralBilgi() {
  if (!kurallar) kurallar = Object.fromEntries((await (await fetch("/api/kurallar")).json()).map((r) => [r.id, r]));
  return kurallar;
}
async function ikizler(id, n) {
  const out = [];
  for (let i = 0; i < n * 3 && out.length < n; i++) {
    const r = await fetch(`/api/ikiz/${id}`);
    if (!r.ok) break;
    const q = await r.json();
    if (!out.some((x) => x.id === q.id)) out.push(q);
  }
  return out;
}
const KART = {
  tr: { veli: "Veli notu", zor: "Bu hafta zorlanılan nokta", ne: "Ne oluyor?", ev: "Evde beş dakika", evAcik: "Aşağıdaki iki soruyu birlikte çözün. Cevabı söylemek yerine “Bu satırdan bir sonrakine nasıl geçtin?” diye sorun; açıklarken hatayı çoğu zaman kendisi fark eder.",
        yanlis: "Yanlış kural", dogru: "Doğrusu", not: "Bu not bir not ortalaması ya da sıralama değildir; yalnızca tek bir alışkanlığı düzeltmeye yöneliktir.", yok: "Bu hafta belirgin bir zorluk görünmedi." },
  en: { veli: "Note for families", zor: "What was hard this week", ne: "What is happening?", ev: "Five minutes at home", evAcik: "Solve the two questions below together. Instead of giving the answer, ask “How did you get from this line to the next?”; while explaining, children often spot the mistake themselves.",
        yanlis: "Wrong rule", dogru: "Correct rule", not: "This note is not a grade or a ranking; it is about one habit only.", yok: "No clear difficulty this week." },
  ar: { veli: "ملاحظة للأسرة", zor: "ما كان صعبًا هذا الأسبوع", ne: "ماذا يحدث؟", ev: "خمس دقائق في البيت", evAcik: "حُلّا السؤالين أدناه معًا. بدل إعطاء الجواب اسألوا: «كيف انتقلت من هذا السطر إلى التالي؟»؛ كثيرًا ما يكتشف الطفل الخطأ بنفسه وهو يشرح.",
        yanlis: "قاعدة خاطئة", dogru: "الصواب", not: "هذه الملاحظة ليست درجة ولا ترتيبًا؛ إنها تخص عادة واحدة فقط.", yok: "لا توجد صعوبة واضحة هذا الأسبوع." },
};
let kartYap = null;
function kartAc(yap) {
  kartYap = yap;
  $("#kart").hidden = false;
  document.body.classList.add("kart-acik");
  yap();
}
$("#kart-kapat").addEventListener("click", () => { $("#kart").hidden = true; document.body.classList.remove("kart-acik", "tahta"); });
$("#kart-yazdir").addEventListener("click", () => window.print());
$("#kart-tahta").addEventListener("click", () => {
  const t = document.body.classList.toggle("tahta");
  $("#kart-tahta").textContent = t ? "Kâğıt görünümü" : "Tahtada göster";
});
$("#kart-dil").addEventListener("change", () => kartYap && kartYap());

async function veliKarti(o) {
  kartAc(async () => {
    const dil = $("#kart-dil").value, T = KART[dil], K = await kuralBilgi();
    const el = $("#kart-icerik");
    el.dir = dil === "ar" ? "rtl" : "ltr";
    el.lang = dil;
    const say = {};
    o.yanilgilar.forEach((g) => { say[g] = (say[g] || 0) + 1; });
    const en = Object.entries(say).sort((a, b) => b[1] - a[1])[0];
    el.innerHTML = "";
    const h = document.createElement("h1"); h.textContent = T.veli;
    const ad = document.createElement("p"); ad.className = "alt-bilgi ogrenci-adi"; ad.textContent = o.ogrenci;
    el.append(h, ad);
    if (!en) { el.append(Object.assign(document.createElement("p"), { textContent: T.yok })); return; }
    const k = K[en[0]];
    const h2 = document.createElement("h2"); h2.textContent = T.zor;
    const p = document.createElement("p"); p.textContent = (k.adlar[dil] || k.ad).replace(/^./, (c) => c.toUpperCase()) + ".";
    const yy = document.createElement("div"); yy.className = "yan-yana"; yy.dir = "ltr";
    yy.innerHTML = `<span>${T.yanlis}</span><div>${k.kalip}</div><span>${T.dogru}</span><div>${k.dogrusu}</div>`;
    const h3 = document.createElement("h2"); h3.textContent = T.ev;
    const p2 = document.createElement("p"); p2.textContent = T.evAcik;
    const ol = document.createElement("ol");
    (await ikizler(en[0], 2)).forEach((q) => {
      const li = document.createElement("li");
      li.innerHTML = `<div dir="ltr">${q.mathml}</div><div class="bosluk"></div>`;
      ol.appendChild(li);
    });
    const n = document.createElement("p"); n.className = "alt-bilgi"; n.style.marginTop = "24px"; n.textContent = T.not;
    el.append(h2, p, yy, h3, p2, ol, n);
  });
}

$("#ders-karti-ac").addEventListener("click", () => {
  if (!sonPano) return;
  kartAc(async () => {
    const K = await kuralBilgi();
    const el = $("#kart-icerik");
    el.dir = "ltr"; el.lang = "tr";
    const p = sonPano;
    el.innerHTML = "";
    const h = document.createElement("h1");
    h.textContent = "Sınıfın ortak yanılgıları";
    const alt = document.createElement("p"); alt.className = "alt-bilgi";
    const ilk = p.oneri && p.oneri.secilen && p.oneri.secilen[0] ? ` Önerilen ilk konu: ${p.oneri.secilen[0].baslik}.` : "";
    alt.textContent = `${p.kod} sınıfı, ${p.cozum_sayisi} çözümden. Öğrenci adı yok; tahtaya yansıtılabilir.${ilk}`;
    const h2 = document.createElement("h2"); h2.textContent = "Sınıfta en sık görülen üç yanılgı";
    const ol = document.createElement("ol");
    p.yanilgilar.slice(0, 3).forEach((y) => {
      const k = K[y.id];
      const li = document.createElement("li");
      li.innerHTML = `<strong></strong> <span class="alt-bilgi"></span><div class="yan-yana"><span>Yanlış</span><div>${k.kalip}</div><span>Doğru</span><div>${k.dogrusu}</div></div>`;
      li.querySelector("strong").textContent = y.ad;
      li.querySelector(".alt-bilgi").textContent = `(${y.ogrenci_sayisi} öğrenci)`;
      ol.appendChild(li);
    });
    const h3 = document.createElement("h2"); h3.textContent = "Tartışma sorusu";
    const t = document.createElement("p");
    t.textContent = "Tahtaya yazın, önce herkes tek başına çözsün, sonra farklı cevaplar karşılaştırılsın. Her yanlış cevap yukarıdaki yanılgılardan birinin izini taşır.";
    const ol2 = document.createElement("ol");
    if (p.yanilgilar[0]) (await ikizler(p.yanilgilar[0].id, 2)).forEach((q) => {
      const li = document.createElement("li"); li.innerHTML = q.mathml; ol2.appendChild(li);
    });
    el.append(h, alt, h2, ol, h3, t, ol2);
  });
});
