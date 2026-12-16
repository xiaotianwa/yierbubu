from pathlib import Path
import sys, subprocess, re, html
from pypdf import PdfReader
import markdown
work=Path('work').resolve()
work.mkdir(exist_ok=True)
docs=Path('docs').resolve()
source=(docs/'DESIGN-BLUEPRINT-YIER-BUBU.md').read_text(encoding='utf8')
parts=re.split(r'^## (\d\d)　(.+)$',source,flags=re.M)
assert len(parts)==22
css="""
@page{margin:0;size:A4}
* {box-sizing:border-box}
body{margin:0;font-family:'Microsoft YaHei','Segoe UI',sans-serif;color:#293931;background:white;font-size:10.35pt;line-height:1.64}
article{width:210mm;height:296.7mm;padding:15mm 16mm 16mm;break-after:page;position:relative}
article:last-child{break-after:auto}
header,footer{display:flex;align-items:center;justify-content:space-between;font-size:9pt;letter-spacing:.6pt;color:#54685d}
header{padding-bottom:3mm;border-bottom:.45mm solid #286755;font-weight:bold}
footer{position:absolute;bottom:10mm;left:16mm;right:16mm;border-top:1px solid #d7dfdb;padding-top:2.3mm;font-size:8.5pt}
h1{font-size:21pt;font-weight:700;letter-spacing:.2pt;margin:5mm 0 4mm;line-height:1.34;color:#183b32}
h1 span{font-family:'Segoe UI';font-size:17pt;display:inline-block;margin-right:4mm;color:#bb6642}
h2{font-size:12.5pt;color:#22634d;margin:5mm 0 1.6mm}
p{margin:1.7mm 0 2.4mm;text-align:justify}
strong{color:#195847}
ol,ul{padding-left:1.45em;margin:1.5mm 0 2.6mm}
li{margin-bottom:1.25mm}
li::marker{font-weight:bold;color:#9c5233}
table{border-collapse:collapse;width:100%;text-align:left;font-size:9.65pt;line-height:1.52;margin:3mm 0 3.5mm}
td,th{padding:1.85mm 2.3mm;border-bottom:.22mm solid #dce5df}
th{background:#285f51;color:white;font-weight:600;font-size:9.7pt}
tr:nth-child(even) td{background:#f1f7f4}
td:first-child{font-weight:600;width:24%;color:#194c3f}
article.p01 h1{font-size:24pt;margin-top:8mm}
article.p01 p:first-child,article.p04 p:first-child,article.p06 p:first-child{background:#fff3e9;border-left:1.2mm solid #bf694b;padding:3mm 4mm;margin-bottom:5mm}
.p01 h2,.p05 h2{margin-top:6mm}
.p01 li,.p05 li{margin-bottom:2.8mm}
.p01 table td,.p02 table td,.p05 table td{padding-top:2.7mm;padding-bottom:2.7mm}
.p04 p strong{color:#904e32}
.p04 h2{margin-top:6mm}
.p04 h2+p+p{background:#f1f7f4;padding:2mm 3mm;font-size:9.7pt}
.p03 table,.p07 table{font-size:9.2pt;line-height:1.43}
.p03 td,.p07 td{padding:1.38mm 2mm}
.p03 td:first-child{width:28%}
.p03 th:nth-child(2){min-width:12mm}
.p03 h2{margin-top:3mm}
.p03 p,.p07 li{font-size:9.9pt}
.p06 td:nth-child(2){width:17%}
.p07 td:first-child{width:20%}
.p07 td:nth-child(2){width:36%}
.p07 td{padding-top:2.25mm;padding-bottom:2.25mm}
body{font-size:11.25pt}
table{font-size:10.35pt}
.p01{font-size:12.2pt}
.p01 table{font-size:11pt}
.p03 table,.p07 table{font-size:10pt}
.p03 p,.p07 li,.p04 h2+p+p{font-size:10.55pt}
.p03 td{padding-top:1.8mm;padding-bottom:1.8mm}
.p05 li{margin-bottom:3.35mm}
"""
pages=['<meta charset="utf-8"><title>一二与布布 · 桌宠设计书</title><style>'+css+'</style>']
for n in range(1,len(parts),3):
    num,title,body=parts[n:n+3]
    content=markdown.markdown(body,extensions=['tables']).replace('<h3>','<h2>').replace('</h3>','</h2>')
    pages.append(f'<article class="p{num}"><header><span>一二与布布　 /　 桌宠设计书</span><span>WINDOWS　 ·　 第 2 版</span></header><h1><span>{num}</span>{title}</h1><main>{content}</main><footer><span>2026.12.16　　 单熊陪伴　 ·　 限时双熊彩蛋</span><span>{num}　/　07</span></footer></article>')
src=work/'design.html'
src.write_text(''.join(pages),encoding='utf8')
pdf=docs/'一二与布布-桌宠设计书-v2.pdf'
chrome=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
cmd=[chrome,'--headless','--disable-gpu','--disable-extensions','--no-pdf-header-footer','--no-first-run','--disable-background-networking','--user-data-dir='+str(work/'designprint'),'--print-to-pdf='+str(pdf),src.as_uri()]
p=subprocess.run(cmd,capture_output=True,timeout=28,creationflags=subprocess.CREATE_NO_WINDOW)
if not pdf.exists():print(p.stderr[-450:]);sys.exit(1)
reader=PdfReader(pdf)
print('pages',len(reader.pages))
for page in reader.pages:
    chunks=[]
    def chunk(txt,cm,tm,fd,sz):
        if txt.strip():chunks.append((round(tm[5]*cm[3]+cm[5],1),txt.strip()))
    data=page.extract_text(visitor_text=chunk)
    print('chars',len(data),'near bottom',[(v,ascii(s[-16:])) for v,s in sorted(chunks)[:3]])
