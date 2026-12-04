#!/usr/bin/env python3
"""Convert public article URLs to full-text PDFs. Requires lxml and reportlab."""
import argparse
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from xml.sax.saxutils import escape
from lxml import html
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
import re
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

BLOCKS = {'p','div','section','article','li','tr','td','th','h1','h2','h3','h4','h5','blockquote','br','ul','ol'}
def extract(document, xpath):
    tree = html.fromstring(document)
    matches = tree.xpath(xpath)
    if not matches:
        raise ValueError('Article body not found. Use --xpath to select the article container; no PDF created.')
    root = matches[0]
    for el in root.xpath('.//script | .//style | .//noscript | .//iframe'):
        el.drop_tree()
    pieces=[]
    def walk(el):
        if el.tag in BLOCKS: pieces.append('\n')
        if el.text: pieces.append(el.text)
        for child in el:
            walk(child)
            if child.tail: pieces.append(child.tail)
        if el.tag in BLOCKS: pieces.append('\n')
    walk(root)
    lines=[' '.join(line.split()) for line in ''.join(pieces).splitlines()]
    lines=[line for line in lines if line]
    if len(' '.join(lines)) < 500:
        raise ValueError('Too little article text; page may be blocked or incomplete.')
    title=' '.join(tree.xpath('//h1//text()')).strip() or 'Article'
    return title, lines

def formatted_story(document, xpath, body):
    root=html.fromstring(document).xpath(xpath)[0]
    for el in root.xpath('.//script | .//style | .//noscript | .//iframe'):
        el.drop_tree()
    section=ParagraphStyle('Section',parent=body,fontName='Body-Bold',fontSize=13,leading=18,textColor=colors.HexColor('#ff0000'),backColor=colors.HexColor('#fff0ee'),borderPadding=6,spaceBefore=14,spaceAfter=10,keepWithNext=True,alignment=1)
    headline=ParagraphStyle('Headline',parent=body,fontName='Body-Bold',fontSize=12,leading=16,spaceBefore=12,spaceAfter=7,keepWithNext=True,textColor=colors.HexColor('#0000ff'))
    sub=ParagraphStyle('Subheading',parent=body,fontName='Body-Bold',fontSize=10.5,leading=15,spaceBefore=7,keepWithNext=True,textColor=colors.HexColor('#339966'))
    bullet=ParagraphStyle('Bullet',parent=body,leftIndent=14,firstLineIndent=0,bulletIndent=2)
    story=[]; runs=[]
    def flush():
        nonlocal runs
        plain=''.join(x[0] for x in runs).strip()
        if not plain: runs=[];return
        colored={x[2].lower() for x in runs if x[0].strip()}
        style=body
        if colored=={'#0000ff'}: style=headline
        elif colored=={'#339966'}: style=sub
        elif colored=={'#ff0000'} and plain.isupper(): style=section
        elif any(x[3] for x in runs): style=bullet
        markup=[]
        for text,bold,color,li in runs:
            text=escape(text)
            if bold: text='<b>'+text+'</b>'
            if color: text='<font color="'+color+'">'+text+'</font>'
            markup.append(text)
        story.append(Paragraph(''.join(markup),style,bulletText='•' if style is bullet else None))
        runs=[]
    def walk(el,bold=False,color='',li=False):
        if not isinstance(el.tag,str): return
        tag=el.tag.lower()
        if tag=='table':
            flush();rows=[]
            for tr in el.xpath('./tr | ./thead/tr | ./tbody/tr | ./tfoot/tr'):
                cells=[]
                for cell in tr.xpath('./th | ./td'):
                    cells.append(Paragraph(escape(' '.join(cell.text_content().split())),body))
                if cells: rows.append(cells)
            if rows:
                n=max(map(len,rows));rows=[r+['']*(n-len(r)) for r in rows]
                t=Table(rows,colWidths=[507/n]*n,hAlign='LEFT',repeatRows=1)
                t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.5,colors.HexColor('#cccccc')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eef2f7')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6)]))
                story.extend([t,Spacer(1,10)])
            return
        if tag in BLOCKS: flush()
        css=el.get('style','')
        bold=bold or tag in ('b','strong','h1','h2','h3','h4') or bool(re.search(r'font-weight:\s*(bold|[6-9]00)',css))
        match=re.search(r'(?:^|;)\s*color:\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b',css)
        if match: color=match.group(1)
        li=li or tag=='li'
        if el.text: runs.append((el.text,bold,color,li))
        for child in el:
            walk(child,bold,color,li)
            if child.tail: runs.append((child.tail,bold,color,li))
        if tag in BLOCKS: flush()
    walk(root);flush()
    return story

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('urls', nargs='+')
    ap.add_argument('--output-dir',default='pdfs')
    ap.add_argument('--html',type=Path,help='Use a locally saved HTML page (one URL only).')
    ap.add_argument('--font',type=Path,help='Path to a Unicode TrueType font, such as Arial or DejaVu Sans.')
    ap.add_argument('--xpath',default='//*[contains(concat(" ",normalize-space(@class)," ")," td-post-content ")]')
    args=ap.parse_args()
    if args.html and len(args.urls)!=1: ap.error('--html requires exactly one URL')
    candidates=[args.font,Path('/System/Library/Fonts/Supplemental/Arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),Path('C:/Windows/Fonts/arial.ttf')]
    font=next((p for p in candidates if p and p.is_file()),None)
    if not font: ap.error('Supply --font /path/to/unicode-font.ttf')
    pdfmetrics.registerFont(TTFont('Body',str(font)))
    bold_candidates=[font.with_name('Arial Bold.ttf'),font.with_name('DejaVuSans-Bold.ttf'),font.with_name('arialbd.ttf'),font.with_name(font.stem+'-Bold.ttf')]
    bold_font=next((p for p in bold_candidates if p.is_file()),None)
    if not bold_font: ap.error('A matching bold font is required alongside the regular font.')
    pdfmetrics.registerFont(TTFont('Body-Bold',str(bold_font)))
    pdfmetrics.registerFontFamily('Body',normal='Body',bold='Body-Bold',italic='Body',boldItalic='Body-Bold')
    body=ParagraphStyle('Body',fontName='Body',fontSize=10,leading=14,spaceAfter=6,splitLongWords=True)
    heading=ParagraphStyle('Heading',parent=body,fontName='Body-Bold',fontSize=18,leading=23,spaceAfter=12)
    out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    for url in args.urls:
        if urlparse(url).scheme not in ('http','https'): ap.error('URLs must use http or https')
        if args.html: data=args.html.read_bytes()
        else:
            with urlopen(Request(url,headers={'User-Agent':'ArticleToPDF/1.0'}),timeout=45) as response:
                data=response.read()
        title,lines=extract(data,args.xpath)
        slug=Path(urlparse(url).path.rstrip('/')).name or 'article'
        target=out/(slug+'.pdf')
        story=[Paragraph(escape(title),heading),Paragraph(escape(url),body),Spacer(1,10)]
        story += formatted_story(data,args.xpath,body)
        def footer(canvas,doc):
            canvas.setFont('Body',8);canvas.drawRightString(550,25,str(doc.page))
        SimpleDocTemplate(str(target),leftMargin=44,rightMargin=44,topMargin=40,bottomMargin=42,title=title).build(story,onFirstPage=footer,onLaterPages=footer)
        target.with_suffix('.txt').write_text(title+'\n'+url+'\n\n'+'\n\n'.join(lines),encoding='utf-8')
        print(f'{target}: {len(lines)} text blocks, {sum(len(x.split()) for x in lines)} words')
if __name__=='__main__': main()
