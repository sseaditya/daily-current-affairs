"""Read-only Gmail Sent checks. Fail closed if the check is unavailable."""
import imaplib
import re
import hashlib

def message_id(sender, recipient, article_date):
    key = f'{sender.lower()}|{recipient.lower()}|{article_date}'
    return '<current-affairs-' + hashlib.sha256(key.encode()).hexdigest() + '@daily-current-affairs.local>'

def already_sent(sender, password, recipient, filename):
    if not re.fullmatch(r'[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+', recipient):
        raise ValueError('RECIPIENT_EMAIL must contain one email address')
    if not re.fullmatch(r'current-affairs-[a-z0-9-]+\.pdf', filename):
        raise ValueError('Unexpected PDF filename')
    with imaplib.IMAP4_SSL('imap.gmail.com', 993, timeout=60) as mailbox:
        mailbox.login(sender, password)
        status, folders = mailbox.list()
        if status != 'OK':
            raise RuntimeError('Cannot list Gmail folders; refusing to send')
        sent = None
        for folder in folders or []:
            if not isinstance(folder, bytes):
                continue
            match = re.match(rb'\((.*?)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', folder)
            if match and b'\\Sent' in match.group(1).split():
                sent = match.group(2).decode('ascii')
                break
        if sent is None:
            raise RuntimeError('Gmail Sent folder is unavailable; refusing to send')
        status, _ = mailbox.select(sent, readonly=True)
        if status != 'OK':
            raise RuntimeError('Cannot open Gmail Sent; refusing to send')
        query = f'to:{recipient} has:attachment filename:{filename}'
        status, data = mailbox.uid('SEARCH', None, 'X-GM-RAW', '"' + query + '"')
        if status != 'OK' or not data or data[0] is None:
            raise RuntimeError('Cannot verify prior delivery; refusing to send')
        return bool(data[0].strip())
