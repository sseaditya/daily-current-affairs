#!/usr/bin/env python3
"""Generate today's formatted AffairsCloud PDF using India time."""
import argparse
from datetime import datetime, date
from zoneinfo import ZoneInfo
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen
from lxml import html
import tempfile
MONTHS = ('january february march april may june july august september october november december').split()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date',type=date.fromisoformat,help='Override date, YYYY-MM-DD')
    parser.add_argument('--output-dir',default=str(Path(__file__).parent/'daily-pdfs'))
    parser.add_argument('--dry-run',action='store_true',help='Show the URL without downloading')
    args=parser.parse_args()
    day=args.date or datetime.now(ZoneInfo('Asia/Kolkata')).date()
    slug=f'current-affairs-{day.day}-{MONTHS[day.month-1]}-{day.year}'
    url=f'https://affairscloud.com/{slug}/'
    print(url,flush=True)
    if args.dry_run:return
    with urlopen(Request(url,headers={'User-Agent':'ArticleToPDF/1.0'}),timeout=45) as response:
        data=response.read()
    tree=html.fromstring(data)
    title=' '.join(' '.join(tree.xpath('//h1//text()')).split()).lower()
    expected=f'current affairs {day.day} {MONTHS[day.month-1]} {day.year}'
    if title != expected:
        raise RuntimeError(f'Expected article for {day}; received a different page. No PDF generated.')
    with tempfile.TemporaryDirectory() as temp:
        source=Path(temp)/'article.html';source.write_bytes(data)
        subprocess.run([sys.executable,str(Path(__file__).with_name('article_to_pdf.py')),url,'--html',str(source),'--output-dir',args.output_dir],check=True)
    print('PDF ready:',Path(args.output_dir)/(slug+'.pdf'))
if __name__=='__main__':main()
