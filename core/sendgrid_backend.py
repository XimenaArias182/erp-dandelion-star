import base64
import json
import os
import ssl
import urllib.error
import urllib.request
from email.utils import parseaddr
from django.core.mail.backends.base import BaseEmailBackend


def _get_ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


class SendGridAPIBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        api_key = os.environ.get('SENDGRID_API_KEY', '').strip()
        if not api_key:
            print("[SENDGRID] ERROR: Falta la variable SENDGRID_API_KEY en Render.")
            return 0

        ssl_ctx = _get_ssl_context()
        sent_count = 0
        for message in email_messages:
            try:
                from_name, from_addr = parseaddr(
                    message.from_email or os.environ.get('DEFAULT_FROM_EMAIL', '')
                )
                from_obj = {'email': from_addr}
                if from_name:
                    from_obj['name'] = from_name

                personalization = {'to': [{'email': addr} for addr in message.to]}
                if getattr(message, 'cc', None):
                    personalization['cc'] = [{'email': addr} for addr in message.cc]
                if getattr(message, 'bcc', None):
                    personalization['bcc'] = [{'email': addr} for addr in message.bcc]

                content = [{'type': 'text/plain', 'value': message.body or ' '}]
                for alt_content, alt_mimetype in getattr(message, 'alternatives', []):
                    if alt_mimetype == 'text/html':
                        content.append({'type': 'text/html', 'value': alt_content})

                payload = {
                    'personalizations': [personalization],
                    'from': from_obj,
                    'subject': message.subject or '(Sin asunto)',
                    'content': content,
                }

                attachments_payload = []
                for attachment in getattr(message, 'attachments', []):
                    if isinstance(attachment, tuple) and len(attachment) >= 2:
                        filename, file_content = attachment[0], attachment[1]
                        mimetype = attachment[2] if len(attachment) > 2 else 'application/pdf'
                        file_bytes = file_content.encode('utf-8') if isinstance(file_content, str) else file_content
                        if file_bytes:
                            attachments_payload.append({
                                'content': base64.b64encode(file_bytes).decode('ascii'),
                                'filename': filename,
                                'type': mimetype or 'application/pdf',
                                'disposition': 'inline' if (mimetype == 'application/pdf' or filename.lower().endswith('.pdf')) else 'attachment',
                            })
                    elif hasattr(attachment, 'get_payload'):
                        raw_bytes = attachment.get_payload(decode=True)
                        filename = attachment.get_filename() or 'archivo'
                        mimetype = attachment.get_content_type()
                        cid = (attachment.get('Content-ID') or '').strip('<>')
                        item_obj = {
                            'content': base64.b64encode(raw_bytes).decode('ascii'),
                            'filename': filename,
                            'type': mimetype,
                            'disposition': 'inline' if cid else 'attachment',
                        }
                        if cid:
                            item_obj['content_id'] = cid
                        attachments_payload.append(item_obj)

                if attachments_payload:
                    payload['attachments'] = attachments_payload

                if getattr(message, 'reply_to', None):
                    _, r_addr = parseaddr(message.reply_to[0])
                    if r_addr:
                        payload['reply_to'] = {'email': r_addr}

                req = urllib.request.Request(
                    'https://api.sendgrid.com/v3/mail/send',
                    data=json.dumps(payload).encode('utf-8'),
                    headers={
                        'Authorization': f'Bearer {api_key}',
                        'Content-Type': 'application/json',
                    },
                    method='POST',
                )
                with urllib.request.urlopen(req, timeout=15, context=ssl_ctx) as resp:
                    print(f"[SENDGRID] OK ({resp.status}) enviado a {message.to} desde {from_addr}")
                    sent_count += 1
            except urllib.error.HTTPError as e:
                err_body = e.read().decode('utf-8', errors='replace')
                print(f"[SENDGRID] HTTP ERROR {e.code} (from={from_addr}): {err_body}")
                if not self.fail_silently:
                    raise
            except Exception as e:
                print(f"[SENDGRID] ERROR: {e}")
                if not self.fail_silently:
                    raise
        return sent_count
