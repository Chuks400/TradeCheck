"""Run a private, offline-ready, local browser interface for TradeCheck Lab.
Usage: python app.py --open  (then visit http://127.0.0.1:8765)
"""
from __future__ import annotations

import argparse
import base64
import binascii
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import json
import mimetypes
import os
import threading
import webbrowser

from engine import MAX_FILE_BYTES, extract_pdf_text
from extended_review import SYNTHETIC_EXTRAS
from llm_review import DEFAULT_MODEL, review_with_local_llm
from qwen3_vl_ocr import DEFAULT_VISION_MODEL, SUPPORTED_VISION_MODELS
from make_samples import CASES
from multi_line_samples import INVOICE as MULTILINE_INVOICE, PACKING as MULTILINE_PACKING, INVOICE_ERROR as MULTILINE_INVOICE_ERROR, PACKING_ERROR as MULTILINE_PACKING_ERROR

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
SAMPLES = ROOT / 'samples'

class Handler(BaseHTTPRequestHandler):
    server_version = 'TradeCheckLocal/0.3'
    def do_GET(self):
        pathname = self.path.split('?')[0]
        if pathname == '/api/samples':
            return self.json_response(200, [{k: v for k, v in c.items() if k not in ('changes_invoice','changes_packing')} for c in CASES])
        if pathname == '/api/health':
            return self.json_response(200, {'ok': True, 'name': 'TradeCheck Lab', 'version': '0.3.0'})
        if pathname == '/api/ollama/status':
            try:
                from urllib.request import build_opener, ProxyHandler
                with build_opener(ProxyHandler({})).open('http://127.0.0.1:11434/api/tags', timeout=3) as response:
                    tags = json.loads(response.read(500_000).decode('utf-8'))
                names = [item.get('name', '') for item in tags.get('models', []) if isinstance(item, dict)]
                vision_model = DEFAULT_VISION_MODEL
                installed = vision_model in names
                return self.json_response(200, {'available': True, 'vision_model': vision_model,
                                                'vision_model_installed': installed,
                                                'models': names})
            except Exception:
                return self.json_response(200, {'available': False, 'vision_model': DEFAULT_VISION_MODEL,
                                                'vision_model_installed': False, 'models': []})
        if pathname == '/api/gemini/status':
            configured = bool(os.getenv('GEMINI_API_KEY', '').strip())
            key_error = False
            if not configured:
                try:
                    from gemini_key_store import load_api_key
                    configured = bool(load_api_key())
                except Exception:
                    key_error = True
            return self.json_response(200, {
                'configured': configured,
                'model': os.getenv('GEMINI_OCR_MODEL', 'gemini-3.8-flash'),
                'key_store_error': key_error,
            })
        assets = {'/': 'index.html', '/index.html': 'index.html', '/style.css': 'style.css', '/app.js': 'app.js', '/gemini-toggle.css': 'gemini-toggle.css'}
        if pathname not in assets:
            return self.send_error(404, 'Not found')
        path = WEB / assets[pathname]
        content = path.read_bytes()
        mime = mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
        self.send_response(200)
        self.send_header('Content-Type', mime + ('; charset=utf-8' if mime.startswith('text/') or mime == 'application/javascript' else ''))
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        if self.path != '/api/review':
            return self.send_error(404)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length <= 0 or length > 4 * MAX_FILE_BYTES * 2 + 20_000:
                raise ValueError('Request is empty or too large.')
            if 'application/json' not in self.headers.get('Content-Type', ''):
                raise ValueError('Expected JSON request.')
            data = json.loads(self.rfile.read(length))
            mode = data.get('mode')
            use_llm = data.get('use_llm') is True
            use_gemini_ocr = data.get('use_gemini_ocr') is True
            use_local_vision = data.get('use_local_vision') is True
            vision_model = data.get('vision_model') or DEFAULT_VISION_MODEL
            if use_local_vision and (not isinstance(vision_model, str) or vision_model not in SUPPORTED_VISION_MODELS):
                raise ValueError('Choose a supported local Qwen3-VL model.')
            model = data.get('llm_model') or DEFAULT_MODEL
            if (use_gemini_ocr or use_local_vision) and mode != 'upload':
                raise ValueError('PDF vision OCR is only available for uploaded PDF documents.')
            if mode == 'sample':
                case = data.get('sample')
                if case not in [c['id'] for c in CASES]:
                    raise ValueError('Unknown sample. Pick one of the listed samples.')
                if case == 'multi_line_textile':
                    invoice_text = MULTILINE_INVOICE
                    packing_text = MULTILINE_PACKING
                elif case == 'multi_line_textile_error':
                    invoice_text = MULTILINE_INVOICE_ERROR
                    packing_text = MULTILINE_PACKING_ERROR
                else:
                    invoice = (SAMPLES / f'{case}_invoice.pdf').read_bytes()
                    packing = (SAMPLES / f'{case}_packing.pdf').read_bytes()
                    invoice_text = extract_pdf_text(invoice)
                    packing_text = extract_pdf_text(packing)
                extra_case = data.get('extra_case') or ''
                if extra_case not in ('', *SYNTHETIC_EXTRAS):
                    raise ValueError('Unknown optional draft-document scenario.')
                result = review_with_local_llm(
                    invoice_text, packing_text,
                    SYNTHETIC_EXTRAS.get(extra_case, {}),
                    {'source': 'SYNTHETIC SAMPLE', 'case': case, 'extra_case': extra_case},
                    use_llm=use_llm, model=model,
                )
            elif mode == 'text':
                invoice = data.get('invoice_text', '')
                packing = data.get('packing_text', '')
                extras = {kind: data.get(f'{kind}_text', '') for kind in ('bol', 'coo', 'decl')
                          if str(data.get(f'{kind}_text', '')).strip()}
                if any(not isinstance(t, str) or len(t) > 150_000 for t in [invoice, packing, *extras.values()]):
                    raise ValueError('Text is too long or invalid.')
                result = review_with_local_llm(invoice, packing, extras, {'source': 'USER-PASTED TEXT'}, use_llm=use_llm, model=model)
            elif mode == 'upload':
                def decode(name):
                    encoded = data.get(name, '')
                    if not isinstance(encoded, str) or len(encoded) > MAX_FILE_BYTES * 2:
                        raise ValueError('A PDF file is missing or too large.')
                    try:
                        return base64.b64decode(encoded, validate=True)
                    except (binascii.Error, ValueError):
                        raise ValueError('Invalid PDF data.')
                invoice_pdf, packing_pdf = decode('invoice_base64'), decode('packing_base64')
                extras = {kind: decode(f'{kind}_base64') for kind in ('bol', 'coo', 'decl')
                          if data.get(f'{kind}_base64')}
                pdfs = {'invoice': invoice_pdf, 'packing': packing_pdf, **extras}
                from pdf_review import extract_bundle, apply_coverage
                extracted, ocr_status, coverage_issues = extract_bundle(
                    pdfs, use_gemini_ocr, use_local_vision=use_local_vision,
                    local_vision_model=vision_model
                )
                result = review_with_local_llm(
                    extracted['invoice'], extracted['packing'],
                    {kind: extracted[kind] for kind in extras},
                    {'source': 'USER-UPLOADED PDFS (IN-MEMORY)',
                     'invoice_name': str(data.get('invoice_name', 'invoice.pdf'))[:100],
                     'packing_name': str(data.get('packing_name', 'packing.pdf'))[:100],
                     'optional_docs': list(extras),
                     'gemini_ocr': ocr_status},
                    use_llm=use_llm, model=model,
                )
                result = apply_coverage(result, ocr_status, coverage_issues)

            else:
                raise ValueError('Choose sample, upload, or text review.')
            self.json_response(200, result)
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as e:
            self.json_response(400, {'error': str(e)})
        except Exception:
            self.json_response(500, {'error': 'Document review failed. Please check the file or input format.'})

    def json_response(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Avoid logging user document data. HTTP paths and status codes only.
        print('[local] ' + fmt % args)


def main():
    parser = argparse.ArgumentParser(description='Local-first trade-document review prototype.')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true', help='Open browser automatically')
    args = parser.parse_args()
    pdf_cases = [case for case in CASES if case['id'] not in ('multi_line_textile', 'multi_line_textile_error')]
    if not all((SAMPLES / f"{case['id']}_invoice.pdf").exists() for case in pdf_cases):
        from make_samples import generate
        generate()
    address = ('127.0.0.1', args.port)
    server = ThreadingHTTPServer(address, Handler)
    print(f'\nTradeCheck Lab running at http://127.0.0.1:{args.port}\nPress Ctrl+C to stop. Local OCR stays on this computer; only explicit Gemini OCR uses the cloud.\n')
    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(f'http://127.0.0.1:{args.port}')).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
