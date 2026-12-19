"""Local mock reporting backend with a CSV download client."""
import argparse
import csv
import io
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import build_opener, ProxyHandler

from reconcile import ROOT, SCHEMA, check, read, write, utc


def export(batch, campaign, cutoff, missing='', target=ROOT/'runs'/'exports'):
    check(batch in ('batch_01', 'batch_02'), 'Unknown snapshot')
    source = ROOT/'data/sample'/batch
    manifest = read(source/'batch_manifest.csv')
    check(campaign == read(source/'enrolments.csv')[0]['campaign_id'], 'Campaign mismatch')
    check(all(utc(x['cutoff_at']) == utc(cutoff) for x in manifest), 'Cutoff mismatch')
    dest = target/batch
    dest.mkdir(exist_ok=True, parents=True)
    query = urlencode(dict(campaign=campaign, cutoff=cutoff))

    class Reports(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            name = url.path[1:]
            if name not in SCHEMA or name == missing or parse_qs(url.query) != parse_qs(query):
                self.send_error(404)
                return
            data = (source/name).read_bytes()
            self.send_response(200)
            self.send_header('Content-Type','text/csv')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(('127.0.0.1',0),Reports) as server:
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        client = build_opener(ProxyHandler({}))
        try:
            for row in manifest:
                name = row['source_name']
                check(name in SCHEMA, 'Unexpected file')
                path = dest/name
                path.unlink(missing_ok=True)
                try:
                    url = f'http://127.0.0.1:{server.server_port}/{name}?{query}'
                    with client.open(url,timeout=5) as response:
                        data = response.read()
                    rows = list(csv.reader(io.StringIO(data.decode('utf-8-sig'))))
                    check(rows and rows[0]==SCHEMA[name].split() and len(rows)-1==int(row['row_count']),
                          'Download mismatch')
                    path.write_bytes(data)
                except (OSError, ValueError, csv.Error):
                    row.update(export_status='failed',row_count=0)
            write(dest/'batch_manifest.csv','batch_id cutoff_at source_name export_status row_count',manifest)
            ready = all(x['export_status']=='success' for x in manifest)
            (dest/'STATE').write_text('ready' if ready else 'incomplete')
            check(ready, f'Paused. Check {dest}/batch_manifest.csv')
        finally:
            server.shutdown()
            thread.join()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('batch')
    parser.add_argument('campaign')
    parser.add_argument('cutoff')
    parser.add_argument('--missing', choices=list(SCHEMA), default='')
    export(**vars(parser.parse_args()))
