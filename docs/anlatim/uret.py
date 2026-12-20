import os
import re
import subprocess
import sys
from pathlib import Path

BURASI = Path(__file__).resolve().parent
KOK = BURASI.parents[1]
sys.path.insert(0, str(BURASI.parent / "kanit"))
from tex import cevir

icerik = cevir((BURASI / "icerik.html").read_text())
basliklar = re.findall(r"<h2>(.+?)</h2>", icerik)
liste = "".join(f"<li>{re.sub('<.*?>', '', b)}</li>" for b in basliklar)
icerik = icerik.replace("</header>", f'</header><ol class="icindekiler">{liste}</ol>', 1)

BASKI = f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>Indium'u sıfırdan anlamak</title>
<style>
  @page {{ size: A4; margin: 22mm 21mm 20mm; @bottom-center {{ content: counter(page); }} }}
  html {{ background: #fff; }}
  body {{ font-family: "Times New Roman", Times, serif; font-size: 11pt; line-height: 1.42; color: #000; margin: 0; }}
  math {{ font-family: "STIX Two Math", "Times New Roman", serif; font-size: 1.05em; }}
  math[display="block"] {{ margin: 7pt 0; }}
  h1 {{ font-size: 22pt; font-weight: normal; margin: 0 0 6pt; }}
  h2 {{ font-size: 14pt; font-weight: bold; margin: 18pt 0 6pt; break-after: avoid; }}
  h3 {{ font-size: 11.5pt; font-weight: bold; font-style: italic; margin: 11pt 0 4pt; break-after: avoid; }}
  p {{ margin: 0 0 6.5pt; text-align: justify; hyphens: auto; }}
  ul, ol {{ margin: 0 0 7pt; padding-left: 17pt; }}
  li {{ margin-bottom: 2.5pt; text-align: justify; }}
  table {{ border-collapse: collapse; margin: 6pt 0 9pt; width: 100%; break-inside: avoid; font-size: 10pt; }}
  th, td {{ border-top: 0.5pt solid #000; border-bottom: 0.5pt solid #000; padding: 2.5pt 5pt; text-align: left; font-weight: normal; vertical-align: top; }}
  thead th {{ font-weight: bold; }}
  table.uzun {{ break-inside: auto; }}
  tr {{ break-inside: avoid; }}
  table.sik {{ font-size: 9.5pt; }}
  code {{ font-family: "Courier New", monospace; font-size: 9.5pt; }}
  pre {{ margin: 4pt 0 8pt; padding: 5pt 0 5pt 9pt; border-left: 0.6pt solid #000; break-inside: avoid; }}
  pre code {{ font-size: 9pt; line-height: 1.35; }}
  .kapak {{ margin-bottom: 14pt; }}
  .alt-baslik {{ font-size: 13pt; font-style: italic; margin: 0 0 4pt; text-align: left; }}
  .kunye {{ font-size: 10.5pt; text-align: left; }}
  .icindekiler {{ margin: 0 0 12pt; columns: 2; font-size: 10.5pt; list-style: none; padding-left: 0; }}
  .kaynaklar li {{ font-size: 10pt; text-align: left; }}
</style>
</head>
<body>
{icerik}
</body>
</html>
"""
baski = BURASI / "baski.html"
baski.write_text(BASKI)
pdf = KOK / "docs" / "Indium-Sifirdan-Anlatim.pdf"
tarayici = os.environ.get("CHROME", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
subprocess.run([tarayici, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={pdf}", baski.as_uri()], check=True, capture_output=True, timeout=120)
(KOK / "frontend" / pdf.name).write_bytes(pdf.read_bytes())
sayfa = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
print(f"PDF {sayfa} sayfa: {pdf}")
