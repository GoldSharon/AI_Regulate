import csv
import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile, ZIP_DEFLATED

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfgen.canvas import Canvas


ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'generated'
OUT.mkdir(exist_ok=True)
CASE = json.loads((ROOT / 'case.json').read_text())
INK, MUTED, GREEN = '#14383C', '#436167', '#11665A'
WIDTH, HEIGHT = A4


def paragraph(page, text, y, size=12, color=INK, bold=False):
    style = ParagraphStyle('body', fontName='Helvetica-Bold' if bold else 'Helvetica', fontSize=size, leading=size*1.38, textColor=HexColor(color))
    block = Paragraph(text, style)
    _, height = block.wrap(WIDTH-96, 700)
    block.drawOn(page, 48, y-height)
    return y-height-12


def paper(filename, label, title):
    page = Canvas(str(OUT / filename), pagesize=A4, invariant=True)
    page.setTitle(title)
    page.setFillColor(HexColor(GREEN)); page.rect(48, HEIGHT-54, WIDTH-96, 4, stroke=0, fill=1)
    paragraph(page, 'CLAUSEWORK LAB   /   '+label, HEIGHT-70, 10, GREEN, True)
    paragraph(page, 'SYNTHETIC TRAINING DATA   |   NOT AN OFFICIAL REGULATORY DOCUMENT', 43, 9, MUTED)
    return page, paragraph(page, title, HEIGHT-107, 25, INK, True)


for document in CASE['circulars']:
    page, cursor = paper(document['file'], 'MOCK CIRCULAR', document['title'])
    cursor = paragraph(page, document['id']+'   |   Issued '+document['issued']+'   |   Effective '+document['effective'], cursor, 11, GREEN, True)
    cursor = paragraph(page, 'Training desk: Aster Vale Payments / Payments supervision simulation. RBI is the receiving mailbox in the demo only.', cursor, 11, MUTED)
    cursor = paragraph(page, document['note'], cursor-14)
    for clause in document['clauses']:
        cursor = paragraph(page, clause['ref']+') '+clause['text'], cursor-10, 14)
    page.save()

for version in ('v1', 'v2'):
    name = 'handbook-'+version+('.pdf' if version=='v1' else '-proposed.pdf')
    page, cursor = paper(name, 'INTERNAL HANDBOOK', 'Operating handbook / '+version)
    cursor = paragraph(page, 'Approved baseline in the opening scene.' if version=='v1' else 'Proposed snapshot. Only the final rehearsal scene treats the changed wording as published.', cursor, 12, GREEN, True)
    for item in CASE['sections']:
        section_version = version if version in item else 'v1'
        cursor = paragraph(page, item['id']+' / '+section_version+' / '+item['title'], cursor-16, 13, INK, True)
        cursor = paragraph(page, item[section_version], cursor)
    page.save()

with (OUT / 'control-register.csv').open('w', newline='') as stream:
    writer = csv.DictWriter(stream, fieldnames=CASE['controls'][0].keys()); writer.writeheader(); writer.writerows(CASE['controls'])
(OUT / 'expected-findings.json').write_text(json.dumps(CASE['answer_key'], indent=2, ensure_ascii=False)+'\n')
copyfile(ROOT / 'case.json', OUT / 'case.json')
copyfile(ROOT / 'README.md', OUT / 'README.md')
(OUT / 'start-here.html').write_text((ROOT / 'walkthrough.html').read_text().replace('__FIXTURE__', json.dumps(CASE, ensure_ascii=False).replace('<','\\u003c')))
with ZipFile(ROOT / 'complaint-rule-demo.zip', 'w', ZIP_DEFLATED) as archive:
    for output in sorted(OUT.iterdir()):
        if output.is_file(): archive.write(output, output.name)
