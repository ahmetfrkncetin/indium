"use strict";

const $ = (s) => document.querySelector(s);
const durum = $("#durum");
const GECMIS_ANAHTAR = "indium.gecmis";

let mod = "coz";
let dil = ["tr", "en", "ar"].includes(localStorage.getItem("indium.dil")) ? localStorage.getItem("indium.dil") : "tr";
let sonAnaliz = null;
let mesajlar = [];

const ORNEKLER = {
  coz: { soru: "2(x+3) = 10", satirlar: "2x + 3 = 10\n2x = 7\nx = 3.5" },
  sadelestir: { soru: "(x+3)^2 - x^2", satirlar: "= x^2 + 9 - x^2\n= 9" },
};

const ISARET = {
  dogru: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path pathLength="1" d="M4 10.5l4 4 8-9"/></svg>',
  yanlis: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path class="c1" pathLength="1" d="M5.5 5.5l9 9"/><path class="c2" pathLength="1" d="M14.5 5.5l-9 9"/></svg>',
  belirsiz: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path pathLength="1" d="M6 10h8"/></svg>',
};

const hareketAzalt = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
async function jsonOku(r) {
  const metin = await r.text();
  try { return JSON.parse(metin); } catch { return { detail: r.ok ? "Sunucudan beklenmeyen cevap geldi." : `Sunucu hatası (${r.status}).` }; }
}

const bekle = (ms) => new Promise((r) => setTimeout(r, hareketAzalt ? 0 : ms));

function gecmis() {
  try { return JSON.parse(localStorage.getItem(GECMIS_ANAHTAR)) || []; } catch { return []; }
}
function gecmiseEkle(id) {
  const g = gecmis();
  g.push(id);
  localStorage.setItem(GECMIS_ANAHTAR, JSON.stringify(g.slice(-30)));
}

function bilgi(metin, hata = false) {
  durum.textContent = metin;
  durum.classList.toggle("hata", hata);
}

document.querySelectorAll(".mod button").forEach((b) => {
  b.addEventListener("click", () => {
    mod = b.dataset.mod;
    document.querySelectorAll(".mod button").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
    $("#soru").placeholder = ORNEKLER[mod].soru;
    $("#satirlar").placeholder = ORNEKLER[mod].satirlar.replace("3.5", "3,5");
  });
});

$("#ornek").addEventListener("click", () => {
  $("#soru").value = ORNEKLER[mod].soru;
  $("#satirlar").value = ORNEKLER[mod].satirlar;
  $("#satirlar").focus();
});

$("#temizle").addEventListener("click", () => {
  $("#soru").value = "";
  $("#satirlar").value = "";
  okuma = null;
  sonAnaliz = null;
  mesajlar = [];
  ["#kagit", "#sayfa", "#tani"].forEach((s) => { $(s).hidden = true; });
  document.body.classList.remove("calisiyor");
  $("#bos-kenar").hidden = false;
  $("#bos-kenar").innerHTML = BOS_KENAR;
  $("#kutular").innerHTML = "";
  bilgi("");
  $("#soru").focus();
});

let okuma = null;
const SUPHE_ESIGI = 0.8;
const SVG_NS = "http://www.w3.org/2000/svg";

function kutulariCiz(kutular, guvenler) {
  const svg = $("#kutular");
  svg.innerHTML = "";
  svg.classList.remove("okundu");
  kutular.forEach((k, i) => {
    if (!k) return;
    const [x0, y0, x1, y1] = k;
    const r = document.createElementNS(SVG_NS, "rect");
    const pay = 8;
    r.setAttribute("x", Math.max(0, x0 - pay));
    r.setAttribute("y", Math.max(0, y0 - pay));
    r.setAttribute("width", Math.min(1000, x1 + pay) - Math.max(0, x0 - pay));
    r.setAttribute("height", Math.min(1000, y1 + pay) - Math.max(0, y0 - pay));
    r.setAttribute("rx", 6);
    r.classList.add("kutu");
    r.dataset.sira = i;
    if (guvenler[i] != null && guvenler[i] < SUPHE_ESIGI) r.classList.add("supheli");
    svg.appendChild(r);
  });
  requestAnimationFrame(() => svg.classList.add("okundu"));
}

function kutu(i) { return $(`#kutular .kutu[data-sira="${i}"]`); }

const BOS_KENAR = $("#bos-kenar").innerHTML;
let karaResim = null, karaKutular = [], karaBas = null;
const karaTuval = $("#karalama");

function karaCiz() {
  const c = karaTuval.getContext("2d");
  c.drawImage(karaResim, 0, 0);
  c.fillStyle = "#141413";
  karaKutular.forEach(([x, y, w, h]) => c.fillRect(x, y, w, h));
}
function karaNokta(e) {
  const r = karaTuval.getBoundingClientRect();
  return [(e.clientX - r.left) * karaTuval.width / r.width, (e.clientY - r.top) * karaTuval.height / r.height];
}
karaTuval.addEventListener("pointerdown", (e) => { karaBas = karaNokta(e); karaTuval.setPointerCapture(e.pointerId); });
karaTuval.addEventListener("pointermove", (e) => {
  if (!karaBas) return;
  const [x, y] = karaNokta(e);
  karaCiz();
  const c = karaTuval.getContext("2d");
  c.fillStyle = "rgba(20,20,19,.75)";
  c.fillRect(Math.min(x, karaBas[0]), Math.min(y, karaBas[1]), Math.abs(x - karaBas[0]), Math.abs(y - karaBas[1]));
});
karaTuval.addEventListener("pointerup", (e) => {
  if (!karaBas) return;
  const [x, y] = karaNokta(e);
  const k = [Math.min(x, karaBas[0]), Math.min(y, karaBas[1]), Math.abs(x - karaBas[0]), Math.abs(y - karaBas[1])];
  karaBas = null;
  if (k[2] > 6 && k[3] > 6) karaKutular.push(k);
  karaCiz();
});
$("#karala-geri").addEventListener("click", () => { karaKutular.pop(); karaCiz(); });
$("#karala-vazgec").addEventListener("click", () => { $("#kagit").hidden = true; karaResim = null; });

$("#foto").addEventListener("change", (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  const img = new Image();
  img.onload = () => {
    const k = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight));
    karaTuval.width = Math.round(img.naturalWidth * k);
    karaTuval.height = Math.round(img.naturalHeight * k);
    karaTuval.getContext("2d").drawImage(img, 0, 0, karaTuval.width, karaTuval.height);
    karaResim = new Image();
    karaResim.onload = () => karaCiz();
    karaResim.src = karaTuval.toDataURL("image/jpeg", 0.92);
    karaKutular = [];
    $("#kagit-img").src = karaResim.src || img.src;
  };
  img.src = URL.createObjectURL(f);
  $("#kutular").innerHTML = "";
  $("#kagit-not").textContent = "";
  $("#sayfa").hidden = true;
  $("#kagit").hidden = false;
  karaTuval.hidden = false;
  $("#karala-arac").hidden = false;
  bilgi("");
});

$("#karala-oku").addEventListener("click", () => {
  karaTuval.toBlob((b) => fotoOku(b, karaTuval.toDataURL("image/jpeg", 0.9)), "image/jpeg", 0.92);
});

async function fotoOku(f, onizleme) {
  const kagit = $("#kagit");
  karaTuval.hidden = true;
  $("#karala-arac").hidden = true;
  $("#kagit-img").src = onizleme;
  $("#tani").hidden = true;
  const ic = kagit.querySelector(".kagit-ic");
  requestAnimationFrame(() => ic.style.setProperty("--tarama-boy", `${Math.max(ic.clientHeight - 1, 0)}px`));
  kagit.classList.add("okunuyor");
  okuma = null;
  bilgi("Fotoğraf okunuyor. Bu bilgisayardaki model satırları çıkarıyor, yaklaşık 10 saniye sürer.");
  const fd = new FormData();
  fd.append("dosya", f, "kagit.jpg");
  try {
    const r = await fetch("/api/oku", { method: "POST", body: fd });
    const j = await jsonOku(r);
    if (!r.ok) throw new Error(j.detail || "Fotoğraf okunamadı.");
    if (j.goruntu) $("#kagit-img").src = j.goruntu;
    if (j.tur === "soru_listesi" && j.sorular) { kagit.classList.remove("okunuyor"); soruListesi(j); return; }
    if (j.mod && j.mod !== mod) document.querySelector(`.mod button[data-mod="${j.mod}"]`).click();
    $("#soru").value = j.soru || "";
    $("#satirlar").value = j.satirlar.map((s) => s.metin).join("\n");
    const kutular = [j.soru ? j.soru_kutu : undefined, ...j.satirlar.map((s) => s.kutu)].filter((k) => k !== undefined);
    const guvenler = [j.soru ? j.soru_guven : undefined, ...j.satirlar.map((s) => s.guven)].filter((g) => g !== undefined);
    okuma = { kutular, guvenler, metin: $("#satirlar").value };
    kagit.classList.remove("okunuyor");
    kutulariCiz(kutular, guvenler);
    const supheli = guvenler.filter((g) => g != null && g < SUPHE_ESIGI).length;
    $("#kagit-not").textContent =
      `${j.satirlar.length + (j.soru ? 1 : 0)} satır ${String(j.sure_sn).replace(".", ",")} saniyede okundu. ` +
      (j.yon_duzeltildi ? "Fotoğraf yan çekilmişti, düzeltildi. " : "") +
      (j.egiklik_duzeltildi ? `Fotoğraf ${String(Math.abs(j.egiklik_duzeltildi)).replace(".", ",")}° eğikti, düzeltildi. ` : "") +
      (j.iki_sutun ? "Çözüm iki sütuna yazılmış; önce sol, sonra sağ sütun okundu. " : "") +
      (j.cizili && j.cizili.length ? `Üstü çizili ${j.cizili.length} satır atlandı. ` : "") +
      "Okumayı model yapıyor; bir adımın doğru olup olmadığına model değil, sembolik hesap karar veriyor." +
      (supheli ? ` Kesik çizgili ${supheli} satırı okurken emin olunamadı; o satıra dokunup düzeltebilirsin.` : "") +
      (j.uyari ? " " + j.uyari : "");
    await denetle();
  } catch (err) {
    kagit.classList.remove("okunuyor");
    bilgi(err.message, true);
  }
}

function soruListesi(j) {
  $("#kagit").hidden = false;
  $("#kagit-not").textContent = `${j.sorular.length} soru ${String(j.sure_sn).replace(".", ",")} saniyede okundu.` +
    (j.yon_duzeltildi ? " Fotoğraf yan çekilmişti, düzeltildi." : "") +
    (j.egiklik_duzeltildi ? ` Fotoğraf ${String(Math.abs(j.egiklik_duzeltildi)).replace(".", ",")}° eğikti, düzeltildi.` : "");
  const kenar = $("#bos-kenar");
  kenar.hidden = false;
  const uygun = j.sorular.filter((q) => q.kapsamda).length;
  kenar.innerHTML = `<h2>Bu sayfada çözüm yok, ${j.sorular.length} soru var</h2>
    <p class="not">Hangisini çözmek istersin? Seçtiğin soru yukarıya yazılır; çözümünü satır satır yaz ya da kâğıda çözüp fotoğrafını çek.
    ${uygun < j.sorular.length ? `Soluk görünen ${j.sorular.length - uygun} soruyu Indium henüz denetleyemiyor.` : ""}</p>
    <ol class="soru-listesi"></ol>`;
  const ol = kenar.querySelector(".soru-listesi");
  j.sorular.forEach((q) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "soru-sec";
    b.disabled = !q.kapsamda;
    if (q.mathml) b.innerHTML = q.mathml; else b.textContent = q.metin;
    li.appendChild(b);
    if (!q.kapsamda) {
      const n = document.createElement("span"); n.className = "neden"; n.textContent = q.neden;
      li.appendChild(n);
    }
    b.addEventListener("click", () => {
      if (q.mod && q.mod !== mod) document.querySelector(`.mod button[data-mod="${q.mod}"]`).click();
      $("#soru").value = q.metin;
      $("#satirlar").value = "";
      okuma = null;
      $("#kagit").hidden = true;
      kenar.innerHTML = BOS_KENAR;
      bilgi("Soru yazıldı. Şimdi çözümünü satır satır yaz ya da kâğıda çözüp fotoğrafını çek.");
      $("#satirlar").focus();
    });
    ol.appendChild(li);
  });
  bilgi("");
}

$("#denetle").addEventListener("click", denetle);
$("#satirlar").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) denetle();
});

async function denetle() {
  const fotoGecerli = okuma && satirSayisi($("#satirlar").value) === satirSayisi(okuma.metin);
  if (!fotoGecerli) { $("#kagit").hidden = true; okuma = null; }
  const satirlar = $("#satirlar").value.split("\n").map((s) => s.trim()).filter(Boolean);
  if (!satirlar.length) { bilgi("Önce çözümünü yaz ya da fotoğrafını yükle.", true); return; }
  const btn = $("#denetle");
  btn.disabled = true;
  bilgi("Kontrol ediliyor…");
  try {
    const r = await fetch("/api/denetle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ soru: $("#soru").value, mod, satirlar, gecmis: gecmis(), dil }),
    });
    const j = await jsonOku(r);
    if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Bu satırlar okunamadı. Yazımı kontrol et.");
    sonAnaliz = j;
    bilgi("");
    sinifaGonder(satirlar);
    await ciz(j);
  } catch (err) {
    bilgi(err.message, true);
  } finally {
    btn.disabled = false;
  }
}

function kanitKutusu(s, i, a, guven) {
  const sar = document.createElement("div");
  sar.className = "kanit";
  const ic = document.createElement("div");
  ic.className = "kanit-ic";
  const p = document.createElement("p");
  if (s.durum === "soru") p.textContent = "Soru. Diğer satırlar buna göre denetlenir.";
  else if (s.durum === "baslangic") p.textContent = "İlk satır. Sonraki satırlar buna göre denetlenir.";
  else if (s.durum === "sonra") p.textContent = "Bu satır ilk hatanın üzerine kurulu, o yüzden ayrıca denetlenmedi.";
  else if (s.durum === "yanlis") {
    const ce = a.ilk_hata && a.ilk_hata.karsi_ornek;
    p.textContent = "Bir önceki satırla aynı şeyi söylemiyor. " + (ce ? ce.metin : "Sembolik hesap iki satırın farklı olduğunu gösterdi.");
  } else if (s.hukum) {
    p.textContent = s.hukum + "." + (s.ust_sinir ? ` Rastgele sayılarla denendi; yanılma olasılığı en fazla ${s.ust_sinir.toExponential(1).replace(".", ",")}.` : "");
  }
  const n = document.createElement("p");
  n.className = "not";
  n.textContent = "Bu kararı dil modeli değil, sembolik hesap (SymPy) verdi." +
    (guven != null ? ` Fotoğraftan okuma güveni %${Math.round(guven * 100)}.` : "");
  ic.append(p, n);
  if (s.durum !== "soru" && s.kaynak >= 0) {
    const f = document.createElement("form");
    f.innerHTML = '<input aria-label="Satırı düzelt" spellcheck="false"><button class="ikincil" type="submit">Düzelt ve yeniden kontrol et</button>';
    f.querySelector("input").value = s.metin;
    f.addEventListener("submit", (e) => {
      e.preventDefault();
      const satirlar = $("#satirlar").value.split("\n").map((x) => x.trim()).filter(Boolean);
      satirlar[s.kaynak] = f.querySelector("input").value.trim();
      $("#satirlar").value = satirlar.join("\n");
      if (okuma) okuma.metin = $("#satirlar").value;
      denetle();
    });
    ic.appendChild(f);
  } else if (s.durum === "soru") {
    const f = document.createElement("form");
    f.innerHTML = '<input aria-label="Soruyu düzelt" spellcheck="false"><button class="ikincil" type="submit">Düzelt ve yeniden kontrol et</button>';
    f.querySelector("input").value = $("#soru").value;
    f.addEventListener("submit", (e) => { e.preventDefault(); $("#soru").value = f.querySelector("input").value.trim(); denetle(); });
    ic.appendChild(f);
  }
  const d = document.createElement("div");
  d.appendChild(ic);
  sar.appendChild(d);
  return sar;
}

function satirSayisi(t) { return t.split("\n").map((s) => s.trim()).filter(Boolean).length; }

async function ciz(a) {
  const liste = $("#liste");
  liste.innerHTML = "";
  $("#tani").hidden = true;
  $("#sayfa").hidden = false;
  document.body.classList.add("calisiyor");
  ipucuKaydet(a);
  const bos = $("#bos-kenar");
  bos.hidden = Boolean(a.ilk_hata);
  if (!a.ilk_hata) {
    bos.innerHTML = '<h2 class="bolum">Bütün adımlar doğru</h2><p class="aciklama-metni">Her satır bir öncekinden doğru çıkıyor. Defterde bir satıra dokunursan bunun nasıl kanıtlandığını görürsün. İstersen alıştırmaya geç: her yanlış şık bir yanılgıyı yoklar.</p><button type="button" class="ikincil" onclick="alistirmaAc()">Alıştırmaya geç</button>';
  }

  let no = 0;
  const kutuSira = (i) => (okuma ? i : -1);
  document.querySelectorAll("#kutular .kutu").forEach((r) => r.classList.remove("dogru", "yanlis", "sonra"));
  const ogeler = a.satirlar.map((s, i) => {
    const li = document.createElement("li");
    li.className = `satir ${s.durum}`;
    li.dataset.kutu = kutuSira(i);
    const g = okuma ? okuma.guvenler[kutuSira(i)] : null;
    if (g != null && g < SUPHE_ESIGI) {
      li.classList.add("supheli");
      li.dataset.supheli = `Okurken emin olunamadı (güven %${Math.round(g * 100)}).`;
    }
    const numara = s.durum === "soru" ? "" : String(++no);
    li.innerHTML = `<span class="no">${numara}</span><div class="ifade">${s.mathml}</div><span class="isaret"></span>`;
    const isaretTur = s.durum === "yanlis" ? "yanlis" : s.durum === "belirsiz" ? "belirsiz"
      : (s.durum === "dogru" ? "dogru" : null);
    if (isaretTur) li.querySelector(".isaret").innerHTML = ISARET[isaretTur];
    if (s.ikincil) {
      li.classList.add("ikincil-hata");
      li.querySelector(".isaret").innerHTML = ISARET.yanlis;
      const not = document.createElement("p");
      not.className = "ikincil-not";
      not.textContent = s.ikincil_metin;
      li.querySelector(".ifade").appendChild(not);
    }
    li.appendChild(kanitKutusu(s, i, a, g));
    li.addEventListener("click", (e) => {
      if (e.target.closest(".kanit-ic")) return;
      const acik = li.classList.toggle("acik");
      li.setAttribute("aria-expanded", String(acik));
    });
    li.tabIndex = 0;
    li.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === li) { e.preventDefault(); li.click(); } });
    liste.appendChild(li);
    return li;
  });

  await bekle(240);
  for (const li of ogeler) {
    const r = kutu(li.dataset.kutu);
    if (li.classList.contains("sonra")) continue;
    if (li.classList.contains("yanlis")) {
      await bekle(420);
      li.classList.add("islendi");
      if (r) r.classList.add("yanlis");
      await bekle(340);
      ogeler.filter((x) => x.classList.contains("sonra")).forEach((x) => {
        x.classList.add("soldu");
        const rk = kutu(x.dataset.kutu);
        if (rk) rk.classList.add("sonra");
      });
      await bekle(380);
      break;
    }
    li.classList.add("islendi");
    if (r && li.classList.contains("dogru")) r.classList.add("dogru");
    await bekle(170);
  }

  const ozet = $("#ozet");
  if (!a.ilk_hata) {
    ozet.textContent = a.adim_sayisi
      ? `${a.adim_sayisi} adımın hepsi doğru.`
      : "Kontrol edilecek adım yok. En az iki satır yaz.";
    return;
  }
  ozet.textContent = `İlk hata ${a.ilk_hata.satir_no}. satırda. Ondan sonraki satırlar bu hatanın üzerine kurulu olduğu için soluk gösterildi. Yandaki kenar notlarında hatayı adım adım açıkladık.`;
  if (a.ilk_hata.bilesik) {
    ozet.append(" Bu satırda iki yanılgı birlikte görünüyor; ikisi de açıklamada.");
  }
  ikincilDugme(a);
  if (a.okuma_onerisi) okumaOnerisiGoster(a.okuma_onerisi);
  if (a.ilk_hata.bilesik) a.ilk_hata.bilesik.forEach(gecmiseEkle);
  else if (a.ilk_hata.kurallar.length) gecmiseEkle(a.ilk_hata.kurallar[0].id);
  taniGoster(a);
}

const OGRETMEN_GORUNUMU = new URLSearchParams(location.search).has("ogretmen");
function ikincilDugme(a) {
  const liste = $("#liste");
  const n = (a.ikincil || []).length;
  const acik = OGRETMEN_GORUNUMU || localStorage.getItem("indium_ikincil") === "1";
  liste.classList.toggle("ikincil-acik", acik && n > 0);
  const sonraki = a.satirlar.filter((s) => s.durum === "sonra").length;
  if (!sonraki) return;
  const p = document.createElement("p");
  p.className = "ikincil-satir";
  const b = document.createElement("button");
  b.type = "button";
  b.className = "ikincil";
  const yaz = () => {
    const ac = liste.classList.contains("ikincil-acik");
    b.textContent = ac ? "Sonraki satırları yine soluk göster" : "Devamını da kontrol et";
    b.setAttribute("aria-pressed", String(ac));
    durumMetni.textContent = !ac ? "" : n
      ? ` İlk hatadan sonra ${n} satır kendinden önceki satırla da tutarsız; kesik kırmızı çizgiyle gösterildi.`
      : " İlk hatadan sonraki satırlar kendi aralarında tutarlı: hata yalnızca o satırdan geliyor.";
  };
  const durumMetni = document.createElement("span");
  b.addEventListener("click", () => {
    const ac = !liste.classList.contains("ikincil-acik");
    liste.classList.toggle("ikincil-acik", ac);
    if (!OGRETMEN_GORUNUMU) localStorage.setItem("indium_ikincil", ac ? "1" : "0");
    yaz();
  });
  if (acik && !n) liste.classList.add("ikincil-acik");
  yaz();
  p.append(b, durumMetni);
  $("#ozet").appendChild(p);
}

function okumaOnerisiGoster(o) {
  const kutu = document.createElement("div");
  kutu.className = "oneri";
  const p = document.createElement("p");
  p.textContent = "Soruyu hangisi olarak yazdın? İkinci okunuşta " +
    (o.tum_dogru ? "çözümünün bütün adımları doğru çıkıyor." : "hata daha sonraki bir satıra kayıyor.");
  const sec = document.createElement("div");
  sec.className = "eylemler";
  const a = document.createElement("button");
  a.type = "button"; a.className = "ikincil"; a.textContent = $("#soru").value;
  a.addEventListener("click", () => kutu.remove());
  const b = document.createElement("button");
  b.type = "button"; b.className = "ikincil"; b.textContent = o.soru;
  b.addEventListener("click", () => { $("#soru").value = o.soru; denetle(); });
  sec.append(a, b);
  kutu.append(p, sec);
  $("#ozet").appendChild(kutu);
}

function taniGoster(a) {
  mesajlar = [];
  $("#mesajlar").innerHTML = "";
  $("#tani").hidden = false;
  const ol = $("#aciklama");
  const bh = $("#tani .bolum");
  bh.textContent = (ARAYUZ[a.dil] || ARAYUZ.tr).baslik;
  bh.dir = a.yon || "ltr";
  ol.dir = a.yon || "ltr";
  ol.lang = a.dil || "tr";
  aciklamaCiz(a.ilk_hata.aciklama || []);
  const kural = a.ilk_hata.kurallar.length ? a.ilk_hata.kurallar[0].id : null;
  taniCift = a.ilk_hata.bilesik || null;
  const ilkSatir = $("#satirlar").value.split("\n").map((t) => t.trim()).find(Boolean) || "";
  yolBaglam = { soru: $("#soru").value.trim(), onceki: a.ilk_hata.onceki_metin, ilk: ilkSatir, mod: a.mod || mod, kural };
  $("#yol-kap").innerHTML = "";
  uyarlanirSifirla(kural);
  ikizGetir(kural);
  kesifSifirla(kural || a.ilk_hata.iliski === "sistem_disi" ? null : a.ilk_hata);
  kokleriCiz(a.kok_nedenler || []);
}

function cumle(adim) {
  const p = document.createElement("p");
  if (adim.parcalar) {
    adim.parcalar.forEach((x) => {
      if (x.t != null) p.appendChild(document.createTextNode(x.t));
      else { const sp = document.createElement("span"); sp.innerHTML = x.m; p.appendChild(sp); }
    });
  } else {
    p.textContent = adim.metin;
  }
  return p;
}

function formuller(liste) {
  const k = document.createElement("div");
  k.className = "formuller";
  liste.forEach((f) => {
    const et = document.createElement("span");
    et.className = "etiket" + (f.tur ? " " + f.tur : "");
    et.textContent = f.etiket;
    const d = document.createElement("div");
    d.innerHTML = f.mathml;
    k.append(et, d);
  });
  return k;
}

async function aciklamaCiz(adimlar) {
  const ol = $("#aciklama");
  ol.innerHTML = "";
  const ogeler = adimlar.map((ad) => {
    const li = document.createElement("li");
    if (ad.engellendi) li.classList.add("engelli");
    const h = document.createElement("h3");
    h.textContent = ad.baslik;
    const govde = document.createElement("div");
    govde.appendChild(cumle(ad));
    if (ad.formuller) govde.appendChild(formuller(ad.formuller));
    if (ad.kazanim) {
      const kz = document.createElement("p");
      kz.className = "kazanim";
      kz.textContent = ad.kazanim;
      govde.appendChild(kz);
    }
    li.appendChild(h);
    if (ad.gizli) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "ikincil goster";
      b.textContent = (ARAYUZ[dil] || ARAYUZ.tr).goster;
      b.addEventListener("click", () => li.classList.add("acik"));
      const sar = document.createElement("div");
      sar.className = "gizli-icerik";
      sar.appendChild(govde);
      li.append(b, sar);
    } else {
      li.appendChild(govde);
    }
    ol.appendChild(li);
    return li;
  });
  ipucuSeviye = 1;
  ipucuGuncelle();
  for (const li of ogeler) {
    await bekle(90);
    li.classList.add("gorunur");
  }
}

let ipucuSeviye = 1;
let ipucuKaydi = null;
function ipucuGuncelle() {
  const lis = [...$("#aciklama").children];
  lis.forEach((li, i) => li.classList.toggle("kapali", i >= ipucuSeviye));
  const kalan = lis.length - ipucuSeviye;
  $("#ipucu-daha").hidden = kalan <= 0;
  $("#ipucu-daha").textContent = `Bir ipucu daha (${ipucuSeviye}/${lis.length})`;
  if (sonAnaliz && sonAnaliz.ilk_hata) {
    const k = sonAnaliz.ilk_hata.kurallar[0];
    ipucuKaydi = { kural: k ? k.id : null, satir: sonAnaliz.ilk_hata.satir_no, seviye: ipucuSeviye };
  }
}
$("#ipucu-daha").addEventListener("click", () => {
  ipucuSeviye += 1;
  ipucuGuncelle();
  const li = $("#aciklama").children[ipucuSeviye - 1];
  if (li) li.scrollIntoView({ block: "nearest", behavior: hareketAzalt ? "auto" : "smooth" });
});
$("#kendim").addEventListener("click", () => {
  const ta = $("#satirlar");
  ta.focus();
  ta.scrollIntoView({ block: "center", behavior: hareketAzalt ? "auto" : "smooth" });
});
function ipucuKaydet(a) {
  if (!ipucuKaydi) return;
  const duzeldi = !a.ilk_hata || a.ilk_hata.satir_no > ipucuKaydi.satir;
  if (duzeldi) {
    const g = JSON.parse(localStorage.getItem("indium.ipucu") || "[]");
    g.push({ ...ipucuKaydi, zaman: Date.now() });
    localStorage.setItem("indium.ipucu", JSON.stringify(g.slice(-50)));
    bilgi(`Hatayı ${ipucuKaydi.seviye}. ipucunda kendin düzelttin.`);
  }
  ipucuKaydi = null;
}

function kokleriCiz(kokler) {
  const ul = $("#kok-liste");
  ul.innerHTML = "";
  kokler.slice(0, 4).forEach((k) => {
    const li = document.createElement("li");
    li.className = "kok";
    const yuzde = Math.round(k.olasilik * 100);
    li.innerHTML = `<span><span class="kod"></span> <span class="bas"></span></span><span class="yuzde">%${yuzde}</span><span class="bar"><i></i></span>`;
    li.querySelector(".kod").textContent = `${k.sinif}. sınıf · ${k.kazanim}`;
    li.querySelector(".bas").textContent = k.baslik;
    ul.appendChild(li);
    requestAnimationFrame(() => requestAnimationFrame(() => { li.querySelector(".bar i").style.width = yuzde + "%"; }));
  });
}

$("#sohbet-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const girdi = $("#mesaj");
  const metin = girdi.value.trim();
  if (!metin || !sonAnaliz) return;
  girdi.value = "";
  mesajEkle("ogrenci", metin);
  mesajlar.push({ rol: "user", metin });
  try {
    const r = await fetch("/api/sohbet", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        soru: $("#soru").value, mod,
        satirlar: $("#satirlar").value.split("\n").map((s) => s.trim()).filter(Boolean),
        gecmis: gecmis(), mesajlar,
      }),
    });
    const j = await jsonOku(r);
    if (!r.ok) throw new Error(j.detail || "Cevap alınamadı.");
    mesajlar.push({ rol: "assistant", metin: j.metin });
    mesajEkle("asistan", j.metin, j.engellenen > 0);
  } catch (err) {
    mesajEkle("asistan", err.message);
  }
});

function mesajEkle(kim, metin, korundu = false) {
  const d = document.createElement("div");
  d.className = `mesaj ${kim}`;
  d.textContent = metin.replace(/\$([^$]+)\$/g, "$1");
  if (korundu) {
    const k = document.createElement("span");
    k.className = "koruma";
    k.textContent = "İlk cevap cevabı açık ettiği için denetimden geçmedi ve yeniden yazıldı.";
    d.appendChild(k);
  }
  $("#mesajlar").appendChild(d);
}

const ARAYUZ = {
  tr: { baslik: "Hata adım adım", goster: "Doğrusunu göster" },
  en: { baslik: "The error, step by step", goster: "Show the correct form" },
  ar: { baslik: "الخطأ خطوة بخطوة", goster: "أظهر الصواب" },
};
function dilSec(d) {
  dil = d;
  localStorage.setItem("indium.dil", d);
  document.querySelectorAll(".diller button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.dil === d)));
}
document.querySelectorAll(".diller button").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.dil === dil) return;
  dilSec(b.dataset.dil);
  if (sonAnaliz && sonAnaliz.ilk_hata) denetle();
}));
dilSec(dil);

const sinifKod = $("#sinif-kod"), sinifAd = $("#sinif-ad");
sinifKod.value = localStorage.getItem("indium.sinif.kod") || "";
sinifAd.value = localStorage.getItem("indium.sinif.ad") || "";
if (sinifKod.value) $("#sinif-bag").open = true;
[sinifKod, sinifAd].forEach((el) => el.addEventListener("change", () => {
  localStorage.setItem("indium.sinif.kod", sinifKod.value.trim());
  localStorage.setItem("indium.sinif.ad", sinifAd.value.trim());
}));

async function sinifaGonder(satirlar) {
  const kod = sinifKod.value.trim(), ad = sinifAd.value.trim();
  if (!kod || !ad) return;
  try {
    const r = await fetch(`/api/sinif/${encodeURIComponent(kod)}/kayit`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ogrenci: ad, soru: $("#soru").value, mod, satirlar }),
    });
    const j = await jsonOku(r);
    if (!r.ok) throw new Error(j.detail || "Sınıfa gönderilemedi.");
    bilgi(`Çözüm ${kod} sınıfının paneline eklendi.`);
  } catch (err) {
    bilgi(err.message, true);
  }
}

let taniDurum = { gozlenen: [], cevaplar: [], soru: null };
let taniCift = null;

function uyarlanirSifirla(kural) {
  $("#uyarlanir").hidden = !kural;
  taniDurum = { gozlenen: kural ? [kural] : [], cevaplar: [], soru: null };
  $("#tani-govde").hidden = true;
  $("#tani-basla").hidden = false;
  $("#tani-sonuc").textContent = "";
  $("#tani-olasilik").innerHTML = "";
}

async function taniIstek() {
  const r = await fetch("/api/tani", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ gozlenen: taniDurum.gozlenen, cevaplar: taniDurum.cevaplar, cift: taniCift }),
  });
  const j = await jsonOku(r);
  if (!r.ok) throw new Error(j.detail || "Tanı sorusu alınamadı.");
  return j;
}

function olasiliklariCiz(d) {
  const ol = $("#tani-olasilik");
  const ilk = Object.entries(d.sonsal).slice(0, 4);
  const mevcut = new Map([...ol.children].map((li) => [li.dataset.h, li]));
  ol.innerHTML = "";
  ilk.forEach(([h, p]) => {
    const li = mevcut.get(h) || document.createElement("li");
    li.dataset.h = h;
    li.className = "olasilik";
    if (!li.firstChild) li.innerHTML = '<span class="ad"></span><span class="yuzde"></span><span class="bar"><i></i></span>';
    li.querySelector(".ad").textContent = d.adlar[h] || h;
    li.querySelector(".yuzde").textContent = `%${Math.round(p * 100)}`;
    ol.appendChild(li);
    requestAnimationFrame(() => requestAnimationFrame(() => { li.querySelector(".bar i").style.width = `${p * 100}%`; }));
  });
}

function taniSoruGoster(d) {
  taniDurum.soru = d.soru;
  const kutu = $("#tani-soru");
  kutu.innerHTML = "";
  const no = document.createElement("p");
  no.className = "not";
  no.textContent = `Soru ${taniDurum.cevaplar.length + 1} · ${d.soru.mod === "coz" ? "Çöz" : "Sadeleştir"}`;
  const m = document.createElement("div");
  m.className = "tani-ifade";
  m.innerHTML = d.soru.mathml;
  kutu.append(no, m);
  $("#tani-ipucu").textContent = d.soru.mod === "coz"
    ? "Cevabın (ör. x = 3, x < 2 ya da x = 3, x = −3)"
    : "Sadeleştirilmiş hali";
  const girdi = $("#tani-cevap");
  girdi.value = "";
  girdi.focus();
}

function taniSonuc(d) {
  const en = d.en_olasi, p = Math.round(d.sonsal[en] * 100), n = taniDurum.cevaplar.length;
  let metin;
  if (en === "DOGRU") {
    metin = `${n} sorunun cevapları yerleşik bir yanılgı göstermiyor (%${p}). İlk hatan büyük olasılıkla tek seferlikti; satırını düzeltmen yeterli.`;
  } else if (en === "DIKKATSIZ") {
    metin = `Cevaplarında tutarlı bir kural görünmüyor, hatalar dağınık (%${p}). İşlemleri daha yavaş ve her satırı kontrol ederek yapmak işe yarar.`;
  } else {
    metin = `${n === 1 ? "Bu sorudaki cevabın" : `${n} sorudaki cevapların`} tutarlı biçimde “${d.adlar[en].toLowerCase()}” yanılgısını gösteriyor (%${p}). Bu bir dikkatsizlik değil; yukarıdaki doğru kuralı birkaç örnekle yeniden çalışmak gerekir.`;
    gecmiseEkle(en);
  }
  if (d.sonsal[en] < 0.9) metin += " Kesin bir sonuç için soru sayısı yetmedi; bu bir tahmin.";
  $("#tani-sonuc").textContent = metin;
  $("#tani-form").hidden = true;
  $("#tani-soru").innerHTML = "";
}

$("#tani-basla").addEventListener("click", async () => {
  $("#tani-basla").hidden = true;
  $("#tani-govde").hidden = false;
  $("#tani-form").hidden = false;
  try {
    const d = await taniIstek();
    olasiliklariCiz(d);
    taniSoruGoster(d);
  } catch (err) {
    $("#tani-sonuc").textContent = err.message;
  }
});

$("#tani-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const cevap = $("#tani-cevap").value.trim();
  if (!cevap || !taniDurum.soru) return;
  taniDurum.cevaplar.push([taniDurum.soru.id, cevap]);
  const btn = e.submitter;
  if (btn) btn.disabled = true;
  try {
    const d = await taniIstek();
    olasiliklariCiz(d);
    if (d.bitti) taniSonuc(d);
    else taniSoruGoster(d);
  } catch (err) {
    $("#tani-sonuc").textContent = err.message;
  } finally {
    if (btn) btn.disabled = false;
  }
});

let kesifAdim = null;

function kesifSifirla(ilk) {
  kesifAdim = ilk;
  $("#kesif").hidden = !ilk;
  $("#kesif-liste").innerHTML = "";
  $("#kesif-basla").hidden = false;
  $("#kesif-basla").disabled = false;
}

const SINAVLAR = [
  ["aciklama", "Öğrencinin satırını üretiyor"],
  ["yanlis", "Gerçekten yanlış bir kural"],
  ["genellik", "Örneklerin çoğunda yanlış sonuç veriyor"],
  ["yeni_davranis", "Kütüphanedeki yanılgılardan farklı davranıyor"],
];

$("#kesif-basla").addEventListener("click", async () => {
  if (!kesifAdim) return;
  const b = $("#kesif-basla");
  b.disabled = true;
  b.textContent = "Model kural öneriyor…";
  try {
    const r = await fetch("/api/kesif", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ onceki: kesifAdim.onceki_metin.replace(/^\s*=/, ""), yeni: kesifAdim.yeni_metin.replace(/^\s*=/, ""), mod }),
    });
    const j = await jsonOku(r);
    if (!r.ok || j.hata) throw new Error(j.hata || j.detail || "Öneri alınamadı.");
    const ol = $("#kesif-liste");
    ol.innerHTML = "";
    if (!j.oneriler.length) ol.innerHTML = "<li>Model bir kural öneremedi.</li>";
    j.oneriler.forEach((o) => {
      const li = document.createElement("li");
      li.className = "kesif-oneri" + (o.gecti ? " gecti" : "");
      const bas = document.createElement("p");
      bas.className = "kesif-kalip";
      bas.textContent = `${guzel(o.kalip)}  →  ${guzel(o.sonuc)}`;
      const ad = document.createElement("p");
      ad.className = "not";
      ad.textContent = o.ad || "";
      const ul = document.createElement("ul");
      ul.className = "sinavlar";
      if (o.okunamadi) {
        const x = document.createElement("li");
        x.textContent = o.okunamadi;
        ul.appendChild(x);
      } else {
        SINAVLAR.forEach(([k, metin]) => {
          const v = o[k];
          const ok = typeof v === "number" ? v >= 0.5 : Boolean(v);
          const x = document.createElement("li");
          x.className = ok ? "tamam" : "olmadi";
          x.textContent = metin + (typeof v === "number" ? ` (%${Math.round(v * 100)})` : "");
          ul.appendChild(x);
        });
      }
      const sonuc = document.createElement("p");
      sonuc.className = "kesif-sonuc";
      sonuc.textContent = o.gecti
        ? "Dört sınavı geçti; öğretmen onayına gönderildi."
        : (o.benzedigi && o.benzedigi.length ? `Elendi: ${o.benzedigi.join(", ")} ile aynı davranıyor.` : "Elendi.");
      li.append(bas, ad, ul, sonuc);
      ol.appendChild(li);
    });
    b.hidden = true;
  } catch (err) {
    bilgi(err.message, true);
    b.disabled = false;
  } finally {
    b.textContent = "Kural ara";
  }
});

function guzel(k) { return k.replace(/sqrt/g, "√").replace(/\s*\*\s*/g, "·").replace(/-/g, "−"); }

const HARF = "ABCDE";
function yanlislar() { try { return JSON.parse(localStorage.getItem("indium.yanlislar")) || []; } catch { return []; } }
function yanlisEkle(k) {
  const g = yanlislar();
  g.push(k);
  localStorage.setItem("indium.yanlislar", JSON.stringify(g.slice(-40)));
  yanlisCiz();
}

function soruKarti(kap, q, kural, sonra) {
  kap.innerHTML = "";
  const kart = document.createElement("div");
  kart.className = "soru-kart";
  const ust = document.createElement("p");
  ust.className = "not";
  ust.textContent = (q.tur ? `${q.tur}. ` : "") + (q.mod === "coz" ? "Çöz." : "Sadeleştir.");
  const m = document.createElement("div");
  m.className = "tani-ifade";
  m.innerHTML = q.mathml;
  const ol = document.createElement("ol");
  ol.className = "siklar";
  const geri = document.createElement("p");
  geri.className = "geri-bildirim";
  geri.hidden = true;
  const dugmeler = [];
  async function sec(cevap, btn) {
    dugmeler.forEach((d) => { d.disabled = true; });
    let d;
    try {
      const r = await fetch("/api/ikiz/denetle", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: q.id, cevap }) });
      d = await jsonOku(r);
      if (!r.ok) throw new Error(d.detail || "Cevap denetlenemedi.");
    } catch (err) { geri.hidden = false; geri.textContent = err.message; return; }
    geri.hidden = false;
    geri.className = "geri-bildirim " + (d.dogru ? "dogru" : "yanlis");
    if (btn) btn.classList.add("secildi", d.dogru ? "dogru" : "yanlis");
    if (d.dogru) {
      geri.textContent = kural ? "Doğru. Bu kez kuralı doğru uyguladın; az önceki hata büyük olasılıkla tek seferlikti." : "Doğru.";
    } else if (d.okunamadi) {
      geri.textContent = "Bu cevabı okuyamadım. x = 3, x < 2 ya da x = 3, x = −3 biçiminde yaz.";
      dugmeler.forEach((x) => { x.disabled = false; });
      return;
    } else if (kural && d.yanilgilar.includes(kural)) {
      geri.textContent = `Aynı yanılgı yine çıktı: “${d.adlar[d.yanilgilar.indexOf(kural)] ? d.adlar[d.yanilgilar.indexOf(kural)].toLowerCase() : ""}”. Bu tesadüf değil; yukarıdaki yanlış ve doğru kuralı yan yana tekrar oku.`;
      yanlisEkle({ soru: q.metin, cevap, yanilgi: d.adlar[0] || "" });
    } else if (d.adlar.length) {
      geri.textContent = `Bu cevap şu yanılgının sonucu: “${d.adlar[0].toLowerCase()}”.`;
      yanlisEkle({ soru: q.metin, cevap, yanilgi: d.adlar[0], kurallar: d.yanilgilar });
    } else {
      geri.textContent = "Bu cevap doğru değil, ama bildiğimiz bir yanılgıyla da açıklanmıyor. İşlemi bir kez daha yap.";
      yanlisEkle({ soru: q.metin, cevap, yanilgi: "" });
    }
    if (!d.dogru) {
      const dogruBtn = dugmeler.find((x) => x.dataset.sinif === "0");
      if (dogruBtn) dogruBtn.classList.add("cevap");
    }
    if (!kart.querySelector(".yol-ac")) {
      const yb = document.createElement("button");
      yb.type = "button"; yb.className = "sessiz yol-ac"; yb.textContent = "Çözümü adım adım gör";
      const yk = document.createElement("div");
      yb.addEventListener("click", () => { yb.remove(); yolGetir(yk, q.metin, "", q.mod, d.yanilgilar[0] || null); });
      kart.append(yb, yk);
    }
    if (sonra) sonra(d);
  }
  q.secenekler.forEach((o, i) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.sinif = String(o.sinif);
    b.innerHTML = `<span class="harf">${HARF[i]}</span><span class="m"></span><span class="etiket"></span>`;
    b.querySelector(".m").innerHTML = o.mathml;
    b.addEventListener("click", () => sec(o.metin, b));
    dugmeler.push(b);
    li.appendChild(b);
    ol.appendChild(li);
  });
  const serbest = document.createElement("form");
  serbest.className = "serbest";
  serbest.innerHTML = '<input placeholder="ya da cevabını yaz" spellcheck="false" aria-label="Cevabın"><button class="ikincil" type="submit">Cevapla</button>';
  serbest.addEventListener("submit", (e) => { e.preventDefault(); const v = serbest.querySelector("input").value.trim(); if (v) sec(v, null); });
  kart.append(ust, m, ol, serbest, geri);
  kap.appendChild(kart);
}

async function ikizGetir(kural) {
  $("#ikiz").hidden = !kural;
  if (!kural) return;
  try {
    const r = await fetch(`/api/ikiz/${kural}?haric=${encodeURIComponent($("#soru").value)}`);
    const q = await jsonOku(r);
    if (!r.ok) throw new Error(q.detail);
    soruKarti($("#ikiz-kart"), q, kural);
  } catch { $("#ikiz").hidden = true; }
}

let alistirmaTur = "";
let alistirmaHedefi = null;
const alistirmaSon = [];
const USTALIK_ANAHTAR = "indium.ustalik";
function ustaliklar() { try { return JSON.parse(localStorage.getItem(USTALIK_ANAHTAR)) || {}; } catch { return {}; } }

function ustalikCiz(mesaj) {
  const el = $("#ustalik");
  const h = alistirmaHedefi;
  el.hidden = !h;
  if (!h) return;
  el.innerHTML = "";
  const p = document.createElement("p");
  p.textContent = mesaj || `${h.baslik}. Art arda doğru: ${h.seri} / ${h.hedef}.`;
  const nokta = document.createElement("span");
  nokta.className = "seri";
  for (let i = 0; i < h.hedef; i++) nokta.appendChild(Object.assign(document.createElement("i"), { className: i < h.seri ? "dolu" : "" }));
  const b = Object.assign(document.createElement("button"), { type: "button", className: "sessiz", textContent: "Hedefi bırak, karışık çöz" });
  b.addEventListener("click", () => { alistirmaHedefi = null; ustalikCiz(); konuCiz(); alistirmaSoru(); });
  el.append(nokta, p, b);
}

function alistirmaSonra(d) {
  const h = alistirmaHedefi;
  if (!h || d.okunamadi) return;
  h.seri = d.dogru ? h.seri + 1 : 0;
  if (h.seri >= h.hedef) {
    if (h.kazanim) {
      const u = ustaliklar();
      u[h.kazanim] = new Date().toISOString().slice(0, 10);
      localStorage.setItem(USTALIK_ANAHTAR, JSON.stringify(u));
    }
    ustalikCiz(`Art arda ${h.hedef} doğru. ${h.baslik} şimdilik tamam; plandaki sıradaki adıma geçebilirsin.`);
    return;
  }
  ustalikCiz(d.dogru ? null : `${h.baslik}. Seri sıfırlandı; aynı yanılgı yeniden çıktıysa önce çözümlü örneğe bak. Art arda doğru: 0 / ${h.hedef}.`);
}

let konuListesi = null;
async function konuCiz() {
  const kap = $("#konu-sec");
  if (!konuListesi) {
    try { konuListesi = await (await fetch("/api/alistirma/konular")).json(); } catch { konuListesi = []; }
  }
  kap.innerHTML = "";
  const secenekler = [{ tur: "", ad: "Karışık" }, ...konuListesi.map((k) => ({ tur: k.tur, ad: k.tur }))];
  secenekler.forEach((k) => {
    const b = Object.assign(document.createElement("button"), { type: "button", textContent: k.ad });
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(!alistirmaHedefi && alistirmaTur === k.tur));
    b.addEventListener("click", () => { alistirmaTur = k.tur; alistirmaHedefi = null; ustalikCiz(); konuCiz(); alistirmaSoru(); });
    kap.appendChild(b);
  });
}

async function alistirmaSoru() {
  const p = new URLSearchParams();
  if (alistirmaTur) p.set("tur", alistirmaTur);
  if (alistirmaHedefi) p.set("kurallar", alistirmaHedefi.kurallar.join(","));
  p.set("son", alistirmaSon.slice(-12).join(","));
  const r = await fetch(`/api/alistirma?${p}`);
  const q = await jsonOku(r);
  if (!r.ok) { $("#alistirma-kart").textContent = q.detail || "Soru gelmedi."; return; }
  alistirmaSon.push(q.id);
  soruKarti($("#alistirma-kart"), q, null, alistirmaSonra);
}

function alistirmaHedefle(h) {
  alistirmaHedefi = { hedef: 3, seri: 0, ...h };
  alistirmaTur = "";
  $("#alistirma").hidden = false;
  konuCiz();
  ustalikCiz();
  alistirmaSoru();
  yanlisCiz();
  $("#alistirma").scrollIntoView({ behavior: hareketAzalt ? "auto" : "smooth" });
}

function alistirmaAc() {
  $("#alistirma").hidden = false;
  konuCiz();
  if (!$("#alistirma-kart").children.length) alistirmaSoru();
  yanlisCiz();
  $("#alistirma").scrollIntoView({ behavior: hareketAzalt ? "auto" : "smooth" });
}
window.alistirmaAc = alistirmaAc;
$("#alistirma-ac").addEventListener("click", (e) => { e.preventDefault(); alistirmaAc(); });
$("#alistirma-yeni").addEventListener("click", alistirmaSoru);
function yanlisCiz() {
  const ol = $("#yanlis-liste");
  ol.innerHTML = "";
  yanlislar().slice().reverse().forEach((y) => {
    const li = document.createElement("li");
    li.textContent = `${y.soru}: “${y.cevap}” yazdın.` + (y.yanilgi ? ` Yanılgı: ${y.yanilgi.toLowerCase()}.` : "");
    ol.appendChild(li);
  });
}
$("#yanlis-yazdir").addEventListener("click", () => window.print());

async function yolGetir(kap, soru, baslangic, m, hataKural) {
  kap.innerHTML = '<p class="not">Yol kuruluyor…</p>';
  let d;
  try {
    const r = await fetch("/api/cozum", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ soru, baslangic: baslangic || "", mod: m || null }) });
    d = await jsonOku(r);
    if (!r.ok) throw new Error(d.detail || "Yol kurulamadı.");
  } catch (e) {
    kap.innerHTML = "";
    kap.appendChild(Object.assign(document.createElement("p"), { className: "not", textContent: e.message }));
    return;
  }
  yolCiz(kap, d, hataKural);
}

function yolCiz(kap, d, hataKural) {
  kap.innerHTML = "";
  const ol = document.createElement("ol");
  ol.className = "yol";
  const ogeler = d.adimlar.map((a, i) => {
    const li = document.createElement("li");
    li.className = "yol-adim";
    li.innerHTML = '<span class="yol-bas"></span><div class="yol-ifade"></div><p class="yol-neden"></p>';
    li.querySelector(".yol-bas").textContent = a.baslik;
    li.querySelector(".yol-ifade").innerHTML = a.mathml;
    li.querySelector(".yol-neden").textContent = a.neden;
    if (a.denetlendi) {
      const t = Object.assign(document.createElement("span"), { className: "yol-onay", title: "Bu satırın bir öncekine denk olduğu ayrıca denetlendi." });
      t.innerHTML = ISARET.dogru;
      li.appendChild(t);
    }
    if (hataKural && a.kurallar.some((k) => k.id === hataKural)) {
      li.classList.add("senin");
      li.appendChild(Object.assign(document.createElement("p"), { className: "yol-not", textContent: "Senin hatan bu adıma denk geliyor." }));
    } else if (a.kurallar.length) {
      li.appendChild(Object.assign(document.createElement("p"), { className: "yol-uyari",
        textContent: "Bu adımda sık yapılan hata: " + a.kurallar.map((k) => k.ad.toLowerCase()).join("; ") + "." }));
    }
    if (i > 0) li.hidden = true;
    ol.appendChild(li);
    return li;
  });
  const eylem = document.createElement("div");
  eylem.className = "eylemler";
  const sonraki = Object.assign(document.createElement("button"), { type: "button", className: "ikincil", textContent: "Sonraki adım" });
  const hepsi = Object.assign(document.createElement("button"), { type: "button", className: "sessiz", textContent: "Hepsini göster" });
  const ilerleme = Object.assign(document.createElement("span"), { className: "ilerleme" });
  let acik = 1;
  const guncelle = () => {
    ilerleme.textContent = `${acik} / ${ogeler.length}`;
    if (acik >= ogeler.length) {
      sonraki.remove(); hepsi.remove();
      ilerleme.textContent = `Yolun sonu. ${d.denetlenen_adim} satırın denkliği ayrıca denetlendi; sonuç, sorunun bağımsız çözümüyle aynı.`;
    }
  };
  const ac = (li) => { li.hidden = false; li.classList.add("yeni"); };
  sonraki.addEventListener("click", () => { ac(ogeler[acik]); acik += 1; guncelle(); });
  hepsi.addEventListener("click", () => { ogeler.forEach(ac); acik = ogeler.length; guncelle(); });
  eylem.append(sonraki, hepsi, ilerleme);
  kap.append(ol, eylem);
  guncelle();
}

let yolBaglam = null;
$("#yol-devam").addEventListener("click", () => {
  if (yolBaglam) yolGetir($("#yol-kap"), yolBaglam.soru, yolBaglam.onceki, yolBaglam.mod, yolBaglam.kural);
});
$("#yol-bastan").addEventListener("click", () => {
  if (yolBaglam) yolGetir($("#yol-kap"), yolBaglam.soru, yolBaglam.soru ? "" : yolBaglam.ilk, yolBaglam.mod, yolBaglam.kural);
});
$("#yol-goster").addEventListener("click", () => {
  const soru = $("#soru").value.trim();
  if (!soru) { bilgi("Önce soruyu yaz; yolu ondan kuralım.", true); $("#soru").focus(); return; }
  bilgi("");
  $("#tani").hidden = true;
  const bos = $("#bos-kenar");
  bos.hidden = false;
  bos.innerHTML = '<h2 class="bolum">Doğru yol</h2><p class="aciklama-metni">Satırları birer birer aç. Her satırı açmadan önce bir sonrakini kendin tahmin etmeye çalış; ezberlemekten daha çok işe yarar.</p><div id="yol-kenar"></div>';
  yolGetir($("#yol-kenar"), soru, "", mod, null);
});

function gozlenenler() {
  return [...gecmis(), ...yanlislar().flatMap((y) => y.kurallar || [])];
}

async function planAc(liste) {
  const sec = $("#plan");
  sec.hidden = false;
  const govde = $("#plan-govde");
  govde.innerHTML = '<p class="not">Plan hazırlanıyor…</p>';
  let p;
  try {
    const r = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ gozlenen: liste || gozlenenler() }) });
    p = await jsonOku(r);
    if (!r.ok) throw new Error(p.detail || "Plan çıkarılamadı.");
  } catch (e) { govde.textContent = e.message; return; }
  planCiz(govde, p);
  sec.scrollIntoView({ behavior: hareketAzalt ? "auto" : "smooth" });
}

function el(tag, cls, metin) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (metin != null) e.textContent = metin;
  return e;
}

function planCiz(govde, p) {
  govde.innerHTML = "";
  if (p.bos) {
    govde.appendChild(el("p", "aciklama-metni", p.mesaj));
    const b = el("button", "ikincil", "Alıştırmaya geç");
    b.type = "button";
    b.addEventListener("click", alistirmaAc);
    govde.appendChild(b);
    return;
  }
  const u = ustaliklar();
  govde.appendChild(el("p", "plan-ozet", p.ozet));
  const konular = el("ol", "plan-konular");
  p.konular.forEach((k) => {
    const li = el("li", "plan-konu");
    const bas = el("h3", null, k.kisa);
    li.appendChild(bas);
    li.appendChild(el("p", "not", `${k.sinif}. sınıf kazanımı ${k.kazanim}: ${k.baslik}. Eksik olma olasılığı %${Math.round(k.olasilik * 100)}.` +
      (u[k.kazanim] ? ` Hedefli alıştırması ${u[k.kazanim]} tarihinde tamamlandı.` : "")));
    li.appendChild(el("p", null, k.neden));
    const adimlar = el("ol", "plan-adimlar");
    k.adimlar.forEach((a) => {
      const ai = el("li");
      const ust = el("div", "plan-adim-bas");
      ust.append(el("strong", null, a.baslik), el("span", "dakika", `${a.dakika} dk`));
      ai.appendChild(ust);
      ai.appendChild(el("p", null, a.metin));
      if (a.tur === "fikir") {
        const t = el("div", "ciftler");
        a.ciftler.forEach((c) => {
          const r = el("div", "cift");
          r.appendChild(el("span", "cift-ad", c.ad));
          const y = el("div", "cift-yanlis"); y.innerHTML = c.yanlis;
          const d = el("div", "cift-dogru"); d.innerHTML = c.dogru;
          y.prepend(el("span", "etiket yanlis", "yanlış"));
          d.prepend(el("span", "etiket", "doğrusu"));
          r.append(y, d);
          t.appendChild(r);
        });
        ai.appendChild(t);
      } else if (a.tur === "ornek" && a.soru && a.soru.metin) {
        const kap = el("div", "plan-yol");
        const b = el("button", "ikincil", `Çözümlü örneği aç: ${a.soru.metin}`);
        b.type = "button";
        b.addEventListener("click", () => { b.remove(); yolGetir(kap, a.soru.metin, "", a.soru.mod, k.kurallar[0]); });
        ai.append(b, kap);
      } else if (a.tur === "hedefli") {
        const b = el("button", "ikincil", "Hedefli alıştırmaya başla");
        b.type = "button";
        b.addEventListener("click", () => alistirmaHedefle({ kurallar: a.kurallar, baslik: k.kisa, kazanim: k.kazanim, hedef: a.hedef }));
        ai.appendChild(b);
      }
      adimlar.appendChild(ai);
    });
    li.appendChild(adimlar);
    konular.appendChild(li);
  });
  govde.appendChild(konular);

  const kr = el("div", "plan-karisik");
  const kb = el("div", "plan-adim-bas");
  kb.append(el("strong", null, p.karisik.baslik), el("span", "dakika", `${p.karisik.dakika} dk`));
  kr.append(kb, el("p", null, p.karisik.metin));
  const kbtn = el("button", "ikincil", "Karışık tekrara başla");
  kbtn.type = "button";
  kbtn.addEventListener("click", () => alistirmaHedefle({ kurallar: p.karisik.kurallar, baslik: "Karışık tekrar", hedef: p.karisik.soru }));
  kr.appendChild(kbtn);
  govde.appendChild(kr);

  govde.appendChild(el("h3", "plan-alt", "Takvim"));
  const tk = el("ol", "takvim");
  p.takvim.forEach((g) => {
    const li = el("li");
    li.append(el("span", "gun", `${g.gun}. gün`), el("span", "isler", g.isler.join(". ") + "."), el("span", "dakika", `${g.dakika} dk`));
    tk.appendChild(li);
  });
  govde.appendChild(tk);

  const dt = el("details", "ilkeler");
  dt.appendChild(el("summary", null, "Bu sıra neye dayanıyor?"));
  const ul = el("ul");
  p.ilkeler.forEach((i) => {
    const li = el("li");
    li.append(el("strong", null, i.ad + ". "), document.createTextNode(i.metin + " "), el("span", "kaynak", i.kaynak + "."));
    ul.appendChild(li);
  });
  dt.appendChild(ul);
  govde.appendChild(dt);
}

$("#plan-cikar").addEventListener("click", () => planAc());
$("#plan-ac").addEventListener("click", (e) => { e.preventDefault(); planAc(); });
$("#plan-yazdir").addEventListener("click", () => {
  document.body.classList.add("plan-baski");
  window.print();
  setTimeout(() => document.body.classList.remove("plan-baski"), 500);
});
$("#plan-sifirla").addEventListener("click", () => {
  localStorage.removeItem(GECMIS_ANAHTAR);
  localStorage.removeItem("indium.yanlislar");
  localStorage.removeItem(USTALIK_ANAHTAR);
  yanlisCiz();
  planAc();
});
{
  const pq = new URLSearchParams(location.search).get("plan");
  if (pq != null) planAc(pq.split(",").filter(Boolean));
  else if (location.hash === "#plan") planAc();
}
$("#yanlis-sil").addEventListener("click", () => { localStorage.removeItem("indium.yanlislar"); yanlisCiz(); });
if (location.hash === "#alistirma") alistirmaAc();

(async () => {
  const el = $("#saglik");
  try {
    const d = await (await fetch("/api/saglik")).json();
    el.classList.add(d.model ? "hazir" : "kapali");
    el.textContent = d.model ? "Yerel model hazır, internet gerekmez" : "Model kapalı: yazarak çalışabilirsin";
    el.title = `${d.kural_sayisi} yanılgı kuralı, ${d.soru_bankasi} tanı sorusu. Koruyucu açık.` +
      (d.kapali.length ? ` Kapalı: ${d.kapali.join(", ")}.` : "");
    if (!d.model) {
      $("#foto").disabled = true;
      $("#foto-etiket").classList.add("kapali");
      $("#foto-etiket").title = "Fotoğraftan okuma için yerel model gerekiyor.";
      $("#kesif-basla").disabled = true;
    }
  } catch { el.textContent = ""; }
})();
