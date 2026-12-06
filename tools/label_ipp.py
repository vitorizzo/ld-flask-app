"""Direct IPP Print-Job transport (RFC 8010/8011), without a local CUPS client."""
import struct
from urllib.parse import quote, urlsplit

import requests


class LabelPrinterError(Exception):
    pass


def _attribute(tag, name, value):
    name = name.encode('ascii')
    value = value.encode('utf-8') if isinstance(value, str) else value
    return bytes([tag]) + struct.pack('>H', len(name)) + name + struct.pack('>H', len(value)) + value


def _job_response(body):
    if len(body) < 9 or body[:2] not in (b'\x01\x00', b'\x01\x01', b'\x02\x00'):
        raise ValueError('Risposta IPP non valida')
    status, request_id = struct.unpack('>HI', body[2:8])
    if request_id != 1:
        raise ValueError('Identificativo risposta IPP non valido')
    attributes = {}
    offset = 8
    name = ''
    while offset < len(body):
        tag = body[offset]
        offset += 1
        if tag == 3:
            return status, attributes
        if tag < 16:
            name = ''
            continue
        size = struct.unpack_from('>H', body, offset)[0]
        offset += 2
        if offset + size + 2 > len(body):
            raise ValueError('Attributo IPP incompleto')
        if size:
            name = body[offset:offset + size].decode('utf-8', errors='replace')
        offset += size
        size = struct.unpack_from('>H', body, offset)[0]
        offset += 2
        if offset + size > len(body):
            raise ValueError('Valore IPP incompleto')
        value = body[offset:offset + size]
        offset += size
        if name in ('job-id', 'job-state') and tag in (0x21, 0x23) and size == 4:
            attributes[name] = struct.unpack('>i', value)[0]
        elif name == 'job-state-reasons':
            attributes.setdefault(name, []).append(value.decode('utf-8', errors='replace'))
        elif name in ('status-message', 'job-state-message'):
            attributes[name] = value.decode('utf-8', errors='replace')[:240]
    raise ValueError('Risposta IPP senza terminatore')


def _printer_endpoint(host, queue):
    if not host or not queue:
        raise LabelPrinterError('Stampante etichette non configurata sul server.')
    parsed = urlsplit(str(host) if '://' in str(host) else f'http://{host}')
    if parsed.scheme not in ('http', 'https', 'ipp', 'ipps') or not parsed.hostname or parsed.username or parsed.password:
        raise LabelPrinterError('Indirizzo stampante etichette non valido.')
    secure = parsed.scheme in ('https', 'ipps')
    # A CUPS destination name is not an absolute IPP resource: "print" maps
    # to /printers/print. Preserve explicit resources such as /ipp/print.
    authority = parsed.netloc
    resource = str(queue).strip()
    if not resource:
        raise LabelPrinterError('Coda stampante etichette non configurata.')
    if '/' not in resource:
        resource = 'printers/' + resource
    path = '/' + quote(resource.strip('/'), safe='/')
    uri = f'{"ipps" if secure else "ipp"}://{authority}{path}'
    url = f'{"https" if secure else "http"}://{authority}{path}'
    return url, uri


def send_label_png(image, host, queue, copies, title):
    url, uri = _printer_endpoint(host, queue)
    payload = struct.pack('>BBHI', 1, 1, 2, 1) + b'\x01'
    payload += _attribute(0x47, 'attributes-charset', 'utf-8')
    payload += _attribute(0x48, 'attributes-natural-language', 'it')
    payload += _attribute(0x45, 'printer-uri', uri)
    payload += _attribute(0x42, 'requesting-user-name', 'LDApp')
    payload += _attribute(0x42, 'job-name', title)
    payload += _attribute(0x49, 'document-format', 'image/png')
    payload += b'\x02' + _attribute(0x21, 'copies', struct.pack('>i', copies))
    payload += _attribute(0x44, 'print-scaling', 'none')
    payload += _attribute(0x44, 'print-color-mode', 'color')
    payload += _attribute(0x32, 'printer-resolution', struct.pack('>iiB', 320, 320, 3))
    payload += b'\x03' + image
    try:
        # Never retry Print-Job automatically: a lost response may follow acceptance.
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(url, data=payload, headers={'Content-Type': 'application/ipp'},
                                    timeout=(5, 20), allow_redirects=False)
    except requests.RequestException as exc:
        raise LabelPrinterError('Esito della stampa non verificato: collegamento IPP interrotto. '
                                'Controlla la stampante prima di riprovare.') from exc
    if response.status_code != 200:
        raise LabelPrinterError(f'Esito della stampa non verificato: risposta HTTP {response.status_code}. '
                                'Controlla la stampante prima di riprovare.')
    try:
        status, attributes = _job_response(response.content)
    except (ValueError, struct.error) as exc:
        raise LabelPrinterError('Esito della stampa non verificato: risposta IPP non valida. '
                                'Controlla la stampante prima di riprovare.') from exc
    if status >= 0x0100:
        detail = attributes.get('status-message') or f'errore IPP 0x{status:04x}'
        raise LabelPrinterError(f'La stampante ha rifiutato il lavoro: {detail}')
    if attributes.get('job-state') in (7, 8):
        raise LabelPrinterError('Lavoro annullato o interrotto dalla stampante.')
    job = attributes.get('job-id')
    return f'IPP job {job}' if job is not None else 'Lavoro accettato via IPP'


def get_label_job(host, queue, job_id):
    """Query an existing job; never submit or retry a print from status polling."""
    url, uri = _printer_endpoint(host, queue)
    payload = struct.pack('>BBHI', 1, 1, 9, 1) + b'\x01'
    payload += _attribute(0x47, 'attributes-charset', 'utf-8')
    payload += _attribute(0x48, 'attributes-natural-language', 'it')
    payload += _attribute(0x45, 'printer-uri', uri)
    payload += _attribute(0x21, 'job-id', struct.pack('>i', job_id))
    payload += _attribute(0x44, 'requested-attributes', 'job-state')
    payload += _attribute(0x44, '', 'job-state-reasons')
    payload += _attribute(0x44, '', 'job-state-message') + b'\x03'
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(url, data=payload, headers={'Content-Type': 'application/ipp'},
                                    timeout=(3, 5), allow_redirects=False)
        if response.status_code != 200:
            raise ValueError(f'HTTP {response.status_code}')
        status, attributes = _job_response(response.content)
        if status >= 0x0100 or 'job-state' not in attributes:
            raise ValueError(attributes.get('status-message') or f'IPP 0x{status:04x}')
        return attributes
    except (requests.RequestException, ValueError, struct.error) as exc:
        raise LabelPrinterError('Esito non verificato: impossibile leggere lo stato del lavoro. '
                                'Controlla la stampante; il lavoro non viene reinviato.') from exc
