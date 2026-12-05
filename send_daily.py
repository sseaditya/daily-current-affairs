#!/usr/bin/env python3
"""Generate today's PDF and send via Gmail SMTP; no AI calls."""
import os, sys, ssl, smtplib, subprocess, argparse
from datetime import datetime, timedelta
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from email.message import EmailMessage
from email.utils import make_msgid
from pypdf import PdfReader

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--dry-run',action='store_true');args=ap.parse_args()
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date() - timedelta(days=1)
    base=Path(__file__).resolve().parent;out=base/'daily-pdfs'
    subprocess.run([sys.executable,str(base/'daily_current_affairs.py'),'--date',today.isoformat(),'--output-dir',str(out)],check=True)
    month='january february march april may june july august september october november december'.split()[today.month-1]
    pdf=out/f'current-affairs-{today.day}-{month}-{today.year}.pdf'
    if not PdfReader(pdf).pages: raise RuntimeError('Empty PDF')
    msg=EmailMessage();msg['Subject']=f'preeyuu ka current affairs for {today.day} {month.title()} {today.year}'
    msg['From']=os.environ.get('GMAIL_USER','');msg['To']=os.environ.get('RECIPIENT_EMAIL','');msg['Message-ID']=make_msgid()
    url=f'https://affairscloud.com/current-affairs-{today.day}-{month}-{today.year}/'
    msg.set_content(f'hi meri jaan, this your aduus daily newsletter.\n\nlove you bohot jyadaa\n\nSource: {url}')
    msg.add_attachment(pdf.read_bytes(),maintype='application',subtype='pdf',filename=pdf.name)
    if args.dry_run:
        print(f'Dry run: PDF and email prepared; not sent. {len(PdfReader(pdf).pages)} pages.');return
    if not msg['From'] or not msg['To'] or not os.environ.get('GMAIL_APP_PASSWORD'): raise RuntimeError('Configure GMAIL_USER, GMAIL_APP_PASSWORD and RECIPIENT_EMAIL secrets')
    # Do not automatically retry a send: a timeout may occur after delivery.
    with smtplib.SMTP_SSL('smtp.gmail.com',465,context=ssl.create_default_context(),timeout=60) as smtp:
        smtp.login(os.environ['GMAIL_USER'],os.environ['GMAIL_APP_PASSWORD'])
        smtp.send_message(msg)
    print('Gmail accepted the email for delivery.')
if __name__=='__main__':main()
