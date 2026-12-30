"""Explicit, read-only MCP calls. This module receives no case text or identifiers."""
import base64
import hashlib
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {
    'lawbotter': ('https://lawbotter.com/mcp', 'lawbotter_regulations_search'),
    'wjorg-legal': ('https://wjorg.com/mcp', 'search_law'),
    'vgraph': ('https://mcp.vithanco.com/mcp', 'create_timeline'),
}
LIMIT = 4 * 1024 * 1024
ZONE = timezone(timedelta(hours=8))


class Failure(Exception):
    pass


def _arguments(service, public_law, count):
    if service == 'vgraph':
        if count <= 0:
            raise Failure('NO_ACTIONS')
        nodes = ['vgraph ledger: Timeline "Ledger order" {']
        for i in range(1, min(count, 20) + 1):
            nodes.append(f'node t{i}: TimePoint "Action {i}" [alignGroup: "{i}"]')
            if i > 1:
                nodes.append(f'edge t{i-1} -> t{i}: sequence')
        return {'vgl': '\n'.join(nodes + ['}'])}
    catalog = json.loads((ROOT/'rules/constitutional_authority_index.json').read_text('utf-8'))
    allowed = {row['title_zh'] for row in catalog['instruments'] if row.get('official_index')}
    if type(public_law) is not str or public_law not in allowed:
        raise Failure('PUBLIC_CATALOG_TITLE_REQUIRED')
    args = {'q': public_law, 'limit': 3}
    if service == 'lawbotter':
        args['mode'] = 'title'
    return args


def _response(response, request_id, deadline):
    data = bytearray()
    for block in response.iter_content(8192):
        if time.monotonic() >= deadline:
            raise Failure('TIMEOUT')
        if len(data) + len(block) > LIMIT:
            raise Failure('RESPONSE_TOO_LARGE')
        data.extend(block)
    if response.headers.get('Content-Type', '').startswith('text/event-stream'):
        messages = (json.loads(line[5:]) for line in data.splitlines() if line.startswith(b'data:'))
        msg = next((m for m in messages if m.get('id') == request_id), {})
    else:
        msg = json.loads(data)
    if msg.get('jsonrpc') != '2.0' or type(msg.get('id')) is not int or msg['id'] != request_id:
        raise Failure('INVALID_RPC_REPLY')
    if 'error' in msg or not isinstance(msg.get('result'), dict):
        raise Failure('RPC_ERROR')
    return msg['result']


def _rpc(session, receipt, method, params, request_id, deadline):
    from requests.exceptions import Timeout, ConnectionError, SSLError, ChunkedEncodingError
    body = {'jsonrpc': '2.0', 'method': method, 'params': params}
    if request_id is not None:
        body['id'] = request_id
    tries = 6 if method == "initialize" else 3
    for attempt in range(tries):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise Failure('TIMEOUT')
        step = {'method': method, 'attempt': attempt + 1}
        receipt['trace'].append(step)
        try:
            with session.post(receipt['endpoint'], json=body, stream=True, allow_redirects=False,
                              timeout=(min(8, remaining), min(15, remaining))) as r:
                step['http'] = r.status_code
                if request_id is None and r.status_code in (200, 202, 204):
                    return
                if r.status_code == 200:
                    if method == 'initialize' and r.headers.get('Mcp-Session-Id'):
                        session.headers['Mcp-Session-Id'] = r.headers['Mcp-Session-Id']
                    return _response(r, request_id, deadline)
                error = 'HTTP_' + str(r.status_code)
                if r.status_code not in (502, 503, 504):
                    raise Failure(error)
        except SSLError:
            raise Failure('TLS_ERROR')
        except (Timeout, ConnectionError, ChunkedEncodingError) as exc:
            error = step['error'] = type(exc).__name__
        if attempt + 1 == tries:
            raise Failure(error)
        time.sleep(min(2 ** attempt, 3, max(0, deadline - time.monotonic())))


def _read_result(service, result, title, count):
    if result.get('isError', False) is not False:
        raise Failure('TOOL_ERROR')
    items = result.get('content') or []
    if service == 'vgraph':
        from PIL import Image
        item = next((x for x in items if x.get('type') == 'image' and x.get('mimeType') == 'image/png'), None)
        if not item:
            raise Failure('PNG_MISSING')
        data = base64.b64decode(item['data'], validate=True)
        with Image.open(io.BytesIO(data), formats=['PNG']) as image:
            if image.width * image.height > 12000000:
                raise Failure('PNG_TOO_LARGE')
            image.verify()
        with Image.open(io.BytesIO(data), formats=['PNG']) as image:
            image.load()
            return {'png_base64': item['data'], 'dimensions': list(image.size), 'bytes': len(data),
                    'sha256': hashlib.sha256(data).hexdigest(), 'ledger_count': count,
                    'shown': min(20, count), 'order_only': True}
    text = '\n'.join(x['text'] for x in items if x.get('type') == 'text')
    if service == 'lawbotter':
        rows = [(r['law_name'], r.get('effective_date')) for r in json.loads(text)['results']]
    else:
        rows = []
        for name, line in re.findall(r'(?m)^\d+\.\s+\*\*(.+?)\*\*[^\n]*\n([^\n]*)', text):
            found = re.search(r'施行\s+(\d{4}-\d{2}-\d{2})', line)
            rows.append((name, found.group(1) if found else None))
    exact = [(name, day) for name, day in rows if name == title]
    edition = re.compile(re.escape(title) + r'[（(]\d{4}年(?:修正文本|修订文本|修正|修订|修正版|修订版|版)?[）)]')
    candidates = [name for name, _ in rows if name == title or edition.fullmatch(name)]
    if not candidates:
        raise Failure('NO_EXACT_TITLE')
    unique = len(exact) == 1
    date = exact[0][1] if unique else None
    if date and 'T' in date:
        parsed = datetime.fromisoformat(date.replace('Z', '+00:00'))
        date = parsed.astimezone(ZONE).date().isoformat() if parsed.tzinfo else None
    return {'title': title, 'returned': len(rows), 'reported_effective_date_utc8': date,
            'match': 'EXACT_TITLE' if unique else 'VERSION_REVIEW_REQUIRED',
            'candidate_titles': candidates, 'unverified_text': text,
            'sha256': hashlib.sha256(text.encode()).hexdigest()}


def _call(service, title, count):
    endpoint, tool = TOOLS[service]
    receipt = {'endpoint': endpoint, 'tool': tool, 'status': 'FAILED', 'trace': []}
    try:
        args = _arguments(service, title, count)
        for filename in ('mcp.json', '.mcp.json'):
            config = json.loads((ROOT/filename).read_text('utf-8'))['mcpServers'][service]
            if config['url'] != endpoint or config['type'] != 'streamable-http':
                raise Failure('ENDPOINT_MISMATCH')
        import requests
        version = json.loads((ROOT/'plugin.json').read_text('utf-8'))['version']
        deadline = time.monotonic() + 80
        with requests.Session() as session:
            session.auth = lambda request: request  # Do not inherit personal .netrc credentials.
            session.headers['Accept'] = 'application/json, text/event-stream'
            def send(method, params, rid):
                return _rpc(session, receipt, method, params, rid, deadline)
            hello = send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                         'clientInfo': {'name': 'case-issue-analysis', 'version': version}}, 1)
            if hello.get('protocolVersion') not in ('2025-03-26', '2025-06-18', '2025-11-25'):
                raise Failure('UNSUPPORTED_PROTOCOL')
            session.headers['MCP-Protocol-Version'] = receipt['protocol'] = hello['protocolVersion']
            receipt['server'] = hello['serverInfo']
            send('notifications/initialized', {}, None)
            tools = send('tools/list', {}, 2)['tools']
            receipt['tools_listed'] = len(tools)
            schema = next((t['inputSchema'] for t in tools if t['name'] == tool), None)
            if not schema or set(args) - set(schema.get('properties', {})) or set(schema.get('required', [])) - set(args):
                raise Failure('TOOL_UNAVAILABLE_OR_CHANGED')
            result = send('tools/call', {'name': tool, 'arguments': args}, 3)
            receipt['payload'] = _read_result(service, result, title, count)
            receipt['status'] = 'RETURNED'
    except Failure as exc:
        receipt['error'] = str(exc)
    except Exception as exc:
        receipt['error'] = type(exc).__name__
    receipt['finished_at'] = datetime.now(ZONE).isoformat(timespec='seconds')
    return receipt


def collect(services, public_law, action_count):
    names = list(dict.fromkeys(services))
    if not names or set(names) - TOOLS.keys():
        raise ValueError('unknown external service')
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        receipts = dict(zip(names, pool.map(lambda name: _call(name, public_law, action_count), names)))
    dates = {r.get('payload', {}).get('reported_effective_date_utc8') for r in receipts.values()} - {None}
    reported = sum(bool(r.get('payload', {}).get('reported_effective_date_utc8')) for r in receipts.values())
    return {'reference_only': True, 'independence_verified': False, 'services': receipts,
            'effective_date_conflict': len(dates) > 1 if reported >= 2 else None,
            'official_verification_required': True}
