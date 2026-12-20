import re
import subprocess
import sys
from pathlib import Path

BURASI = Path(__file__).resolve().parent
KOK = BURASI.parents[1]
sys.path.insert(0, str(BURASI))
from tex import cevir

icerik = cevir((BURASI / "icerik.html").read_text())

basliklar = re.findall(r"<h2>(.+?)</h2>", icerik)
for i, b in enumerate(basliklar):
    icerik = icerik.replace(f"<h2>{b}</h2>", f'<h2 id="b{i}">{b}</h2>', 1)
icindekiler = "".join(f'<li><a href="#b{i}">{re.sub("<.*?>", "", b)}</a></li>' for i, b in enumerate(basliklar))

SITE = f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Indium · Nasıl çalışır</title>
  <link rel="stylesheet" href="/style.css?v=6">
  <link rel="stylesheet" href="/kanit.css?v=2">
</head>
<body class="kanit-sayfasi">
  <header class="ust">
    <div class="ust-ic">
      <a class="marka" href="/">Indium</a>
      <nav class="sayfalar" aria-label="Sayfalar">
        <a href="/">Çöz</a>
        <a href="/#alistirma">Alıştır</a>
        <a href="/ogretmen">Öğretmen</a>
        <a href="/kanit" aria-current="page">Nasıl çalışır</a>
        <a href="/telefon">Telefonda</a>
      </nav>
      <div class="ust-sag"><a class="sayfa-bag" href="/Indium-Teknik-Belge.pdf">PDF olarak indir</a></div>
    </div>
    <div class="cetvel" aria-hidden="true"></div>
  </header>
  <div class="kanit-duzen">
    <nav class="icindekiler" aria-label="İçindekiler"><ol>{icindekiler}</ol></nav>
    <article class="metin">{icerik}</article>
  </div>
</body>
</html>
"""
(KOK / "frontend" / "kanit.html").write_text(SITE)

duz_liste = re.sub(r'<a href="#b\d+">|</a>', '', icindekiler)
baski_govde = icerik.replace('</header>', '</header><ol class="icindekiler">' + duz_liste + '</ol>', 1)

BASKI = f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>Indium: Nasıl çalışır</title>
<style>
  @page {{ size: A4; margin: 24mm 22mm 22mm; }}
  html {{ background: #fff; }}
  body {{ font-family: "Times New Roman", Times, serif; font-size: 11.5pt; line-height: 1.45; color: #000; margin: 0; }}
  math {{ font-family: "STIX Two Math", "Times New Roman", serif; font-size: 1.05em; }}
  math[display="block"] {{ margin: 8pt 0; }}
  h1 {{ font-size: 22pt; font-weight: normal; margin: 0 0 6pt; }}
  h2 {{ font-size: 14pt; font-weight: bold; margin: 20pt 0 6pt; break-after: avoid; }}
  h3 {{ font-size: 12pt; font-weight: bold; font-style: italic; margin: 12pt 0 4pt; break-after: avoid; }}
  p {{ margin: 0 0 7pt; text-align: justify; hyphens: auto; }}
  ul, ol {{ margin: 0 0 8pt; padding-left: 18pt; }}
  li {{ margin-bottom: 3pt; }}
  table {{ border-collapse: collapse; margin: 6pt 0 10pt; width: 100%; break-inside: avoid; }}
  th, td {{ border-top: 0.5pt solid #000; border-bottom: 0.5pt solid #000; padding: 3pt 6pt; text-align: left; font-weight: normal; }}
  thead th {{ font-weight: bold; }}
  code {{ font-family: "Courier New", monospace; font-size: 10pt; }}
  a {{ color: #000; text-decoration: none; }}
  .kapak {{ margin-bottom: 18pt; }}
  .alt-baslik {{ font-size: 13pt; font-style: italic; margin: 0 0 4pt; }}
  .kunye {{ font-size: 10.5pt; }}
  .icindekiler {{ margin: 0 0 14pt; columns: 2; font-size: 10.5pt; list-style: none; padding-left: 0; }}
  .kaynaklar li {{ font-size: 10.5pt; text-align: left; }}
  .ispat {{ font-size: 11pt; }}
</style>
</head>
<body>
{baski_govde}
</body>
</html>
"""
baski = KOK / "docs" / "kanit" / "baski.html"
baski.write_text(BASKI)

pdf = KOK / "docs" / "Indium-Teknik-Belge.pdf"
tarayici = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
subprocess.run([tarayici, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={pdf}", baski.as_uri()], check=True, capture_output=True, timeout=120)
(KOK / "frontend" / "Indium-Teknik-Belge.pdf").write_bytes(pdf.read_bytes())
sayfa = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
print(f"kanit.html yazıldı; PDF {sayfa} sayfa: {pdf}")
