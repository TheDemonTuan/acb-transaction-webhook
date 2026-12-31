"""Headers of the static payment pages. The API's routes, limits and headers are the edge's:
vps-deploy, platform/edge/haproxy (its test: tests/integration/edge/edge_proxy.py, "acb")."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PaymentIngressTests(unittest.TestCase):
    def test_assets_payment_pages_remove_inherited_referrer_policy(self):
        # Cloudflare _headers replaces the inherited value only with its explicit
        # removal directive; appending another value would produce a joined header.
        blocks, current = {}, None
        for line in (ROOT / 'web/public/_headers').read_text().splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            if not line.startswith(' '):
                current = line.strip()
                blocks[current] = []
            else:
                blocks[current].append(line.strip())
        for path in ('/pay', '/pay/opaque-capability'):
            headers = {}
            for pattern, entries in blocks.items():
                if pattern == path or pattern.endswith('*') and path.startswith(pattern[:-1]):
                    for entry in entries:
                        if entry.startswith('! '):
                            headers.pop(entry[2:], None)
                        else:
                            key, value = entry.split(':', 1)
                            headers[key] = headers[key] + ', ' + value.strip() if key in headers else value.strip()
            self.assertEqual(headers['Referrer-Policy'], 'no-referrer', path)
            self.assertEqual(headers['Cache-Control'], 'no-store', path)


if __name__ == '__main__':
    unittest.main()
