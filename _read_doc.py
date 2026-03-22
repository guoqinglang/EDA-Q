# -*- coding: utf-8 -*-
import os, glob
from docx import Document

# Find the docx file
doc_dir = r'C:\Users\Huawei\Desktop\GJ-QEDA'
files = glob.glob(os.path.join(doc_dir, '*.docx'))
if not files:
    print("No docx files found")
    exit(1)

doc_path = files[0]
print(f"Reading: {doc_path}")

doc = Document(doc_path)
text_lines = []
for para in doc.paragraphs:
    text_lines.append(para.text)

# Also extract tables
for table in doc.tables:
    for row in table.rows:
        cells = [cell.text.strip() for cell in row.cells]
        text_lines.append(' | '.join(cells))
    text_lines.append('')

full_text = '\n'.join(text_lines)
out_path = r'E:\work\EDA-Q-main\doc_content.txt'
with open(out_path, 'w', encoding='utf-8') as f:
    f.write(full_text)
print(f'Extracted {len(text_lines)} paragraphs, {len(full_text)} chars -> {out_path}')
