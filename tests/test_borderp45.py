import sys
import os
import json
import unittest
from unittest import mock
from urllib.parse import quote

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "BorderP45")))

class TestBorderP45(unittest.TestCase):
    def setUp(self):
        from app import app
        self.client = app.test_client()

    def test_index_route(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'BorderP45 Portal', res.data)
        self.assertIn(b'TON Transfer', res.data)
        self.assertIn(b'Jetton Transfer', res.data)
        self.assertIn(b'tonconnect-ui.min.js', res.data)
        self.assertIn(b'id="ton-connect"', res.data)
        self.assertIn(b'role="tablist"', res.data)
        self.assertIn(b'role="tab"', res.data)
        self.assertIn(b'role="tabpanel"', res.data)
        self.assertIn(b'aria-live="polite"', res.data)
        self.assertIn(b'tabindex="0"', res.data)
        self.assertIn(b'tabindex="-1"', res.data)
        self.assertIn(b'ArrowRight', res.data)
        self.assertIn(b'id="walletAddress"', res.data)
        self.assertIn(b'id="copyAddressBtn"', res.data)
        self.assertIn(b'aria-label="Copy wallet address"', res.data)
        self.assertIn(b'id="tonMaxBtn"', res.data)
        self.assertIn(b'aria-label="Use maximum TON balance"', res.data)
        self.assertIn(b'fillMaxTonAmount()', res.data)

    def test_static_and_manifest_routes(self):
        res_sw = self.client.get('/sw.js')
        self.assertEqual(res_sw.status_code, 200)
        self.assertIn('javascript', res_sw.content_type)

        res_manifest = self.client.get('/manifest.json')
        self.assertEqual(res_manifest.status_code, 200)
        self.assertIn('json', res_manifest.content_type)

        res_tonconnect_manifest = self.client.get('/tonconnect-manifest.json')
        self.assertEqual(res_tonconnect_manifest.status_code, 200)
        self.assertIn('json', res_tonconnect_manifest.content_type)
        data = json.loads(res_tonconnect_manifest.data)
        self.assertEqual(data.get('name'), 'BorderP45 TON Wallet')
        # The wallet reads the manifest cross-origin and matches it to the serving origin.
        self.assertEqual(res_tonconnect_manifest.headers.get('Access-Control-Allow-Origin'), '*')
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('PUBLIC_URL', None)
            data = json.loads(self.client.get('/tonconnect-manifest.json').data)
        self.assertEqual(data.get('url'), 'http://localhost')
        self.assertEqual(data.get('iconUrl'), 'http://localhost/icon-180.png')
        with mock.patch.dict(os.environ, {'PUBLIC_URL': 'https://wallet.example.com/'}):
            data = json.loads(self.client.get('/tonconnect-manifest.json').data)
        self.assertEqual(data.get('url'), 'https://wallet.example.com')
        self.assertEqual(data.get('iconUrl'), 'https://wallet.example.com/icon-180.png')
        res_icon = self.client.get('/icon-180.png')
        self.assertEqual(res_icon.status_code, 200)
        self.assertEqual(res_icon.content_type, 'image/png')
        res_icon.close()

    def test_transfer_routes(self):
        res_ton = self.client.post('/api/transfer/ton', json={
            'recipient': 'EQD123',
            'amount': '10.5',
            'comment': 'Test TON transfer'
        })
        self.assertEqual(res_ton.status_code, 200)
        data_ton = json.loads(res_ton.data)
        self.assertTrue(data_ton['success'])
        self.assertEqual(data_ton['recipient'], 'EQD123')

        res_jetton = self.client.post('/api/transfer/jetton', json={
            'jetton_master': 'EQB456',
            'recipient': 'EQD123',
            'amount': '100',
            'comment': 'Test Jetton transfer'
        })
        self.assertEqual(res_jetton.status_code, 200)
        data_jetton = json.loads(res_jetton.data)
        self.assertTrue(data_jetton['success'])
        self.assertEqual(data_jetton['jetton_master'], 'EQB456')

    def test_tonconnect_parse_and_connect_routes(self):
        test_endpoint_url = (
            "https://connect.gramwallet.io/?v=2&id=fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11"
            "&trace_id=01a0ca5f-f49a-73b4-b0e9-d5cfeed14928"
            "&r=%7B%22manifestUrl%22%3A%22https%3A%2F%2Ftonviewer.com%2Ftc-manifest.json%22%2C%22items%22%3A%5B%7B%22name%22%3A%22ton_addr%22%7D%2C%7B%22name%22%3A%22ton_proof%22%2C%22payload%22%3A%220d21184fedec258206e26530bd09fc347b1279f83b12e87ccbbeab6ab1286e12%22%7D%5D%7D"
            "&ret=https%3A%2F%2Ftonviewer.com%2Ftransaction%2Ff177ef98dad79d87295f17cd8e7816ab6ef715355a7e22c7477baf701b9017a6"
        )

        res_parse = self.client.post('/api/tonconnect/parse', json={'url': test_endpoint_url})
        self.assertEqual(res_parse.status_code, 200)
        data_parse = json.loads(res_parse.data)
        self.assertTrue(data_parse['success'])
        self.assertEqual(data_parse['parsed']['version'], '2')
        self.assertEqual(data_parse['parsed']['id'], 'fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11')
        self.assertEqual(data_parse['parsed']['trace_id'], '01a0ca5f-f49a-73b4-b0e9-d5cfeed14928')
        self.assertEqual(data_parse['parsed']['manifest_url'], 'https://tonviewer.com/tc-manifest.json')
        self.assertEqual(len(data_parse['parsed']['items']), 2)
        self.assertEqual(data_parse['parsed']['items'][0]['name'], 'ton_addr')
        self.assertEqual(data_parse['parsed']['items'][1]['name'], 'ton_proof')

        res_parse_get = self.client.get(f'/api/tonconnect/parse?url={quote(test_endpoint_url, safe="")}')
        self.assertEqual(res_parse_get.status_code, 200)
        data_parse_get = json.loads(res_parse_get.data)
        self.assertTrue(data_parse_get['success'])
        self.assertEqual(data_parse_get['parsed']['version'], '2')
        self.assertEqual(data_parse_get['parsed']['id'], 'fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11')
        self.assertEqual(data_parse_get['parsed']['trace_id'], '01a0ca5f-f49a-73b4-b0e9-d5cfeed14928')
        self.assertEqual(data_parse_get['parsed']['manifest_url'], 'https://tonviewer.com/tc-manifest.json')
        self.assertEqual(len(data_parse_get['parsed']['items']), 2)

        view_url = "https://go.gramwallet.io/view/?ton=UQBVHkPhkJvxjq2bDun3-ju0cQNOpHYxVkWCwYAyClohC9Bn"
        res_view = self.client.post('/api/tonconnect/parse', json={'url': view_url})
        self.assertEqual(res_view.status_code, 200)
        data_view = json.loads(res_view.data)
        self.assertTrue(data_view['success'])
        self.assertEqual(data_view['parsed']['ton_address'], 'UQBVHkPhkJvxjq2bDun3-ju0cQNOpHYxVkWCwYAyClohC9Bn')

        res_connect = self.client.post('/api/tonconnect/connect', json={
            'id': 'fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11',
            'manifest_url': 'https://tonviewer.com/tc-manifest.json'
        })
        self.assertEqual(res_connect.status_code, 200)
        data_connect = json.loads(res_connect.data)
        self.assertTrue(data_connect['success'])
        self.assertEqual(data_connect['client_id'], 'fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11')
        self.assertIn('session_id', data_connect)

    def test_ton_api_endpoints(self):
        test_addr = 'EQD000000000000000000000000000000000000000000000'

        # Force the local fallback path: a TONAPI_KEY in the environment would
        # trigger live tonapi.io calls, which this test must not depend on.
        with mock.patch.dict(os.environ, {}, clear=False), \
                mock.patch('app.urllib.request.urlopen', side_effect=OSError('offline')):
            os.environ.pop('TONAPI_KEY', None)

            # Test account endpoint
            res_acc = self.client.get(f'/api/ton/account/{test_addr}')
            self.assertEqual(res_acc.status_code, 200)
            data_acc = json.loads(res_acc.data)
            self.assertTrue(data_acc['success'])
            self.assertEqual(data_acc['address'], test_addr)
            self.assertIn('balance', data_acc)
            # Demo data must be flagged so the page never shows it as a real balance.
            self.assertTrue(data_acc['simulated'])

            # Test transactions endpoint
            res_tx = self.client.get(f'/api/ton/transactions/{test_addr}')
            self.assertEqual(res_tx.status_code, 200)
            data_tx = json.loads(res_tx.data)
            self.assertTrue(data_tx['success'])
            self.assertEqual(data_tx['address'], test_addr)
            self.assertIsInstance(data_tx['transactions'], list)
            self.assertTrue(data_tx['simulated'])

    def test_live_account_is_not_flagged_simulated(self):
        class FakeResp:
            def __init__(self, payload):
                self._payload = payload
            def read(self):
                return json.dumps(self._payload).encode()
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        with mock.patch('app.urllib.request.urlopen', return_value=FakeResp({'balance': 2500000000, 'status': 'active'})):
            res = self.client.get('/api/ton/account/EQD000')
        data = json.loads(res.data)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(data['balance'], '2.5000')
        self.assertNotIn('simulated', data)

    def test_jetton_wallet_lookup(self):
        class FakeResp:
            def read(self):
                return json.dumps({
                    'balance': '1500000',
                    'wallet_address': {'address': '0:abc'},
                    'jetton': {'decimals': 6, 'symbol': 'USDT'}
                }).encode()
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        with mock.patch('app.urllib.request.urlopen', return_value=FakeResp()) as urlopen:
            res = self.client.get('/api/ton/jetton/EQMASTER/0:owner')
        data = json.loads(res.data)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(data['wallet_address'], '0:abc')
        self.assertEqual(data['decimals'], 6)
        self.assertEqual(data['symbol'], 'USDT')
        self.assertEqual(data['balance'], '1500000')
        requested = urlopen.call_args[0][0].full_url
        self.assertIn('/accounts/0%3Aowner/jettons/EQMASTER', requested)

    def test_jetton_wallet_lookup_rejects_missing_decimals(self):
        class FakeResp:
            def read(self):
                return json.dumps({
                    'balance': '1500000',
                    'wallet_address': {'address': '0:abc'},
                    'jetton': {'symbol': 'USDT'}
                }).encode()
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        with mock.patch('app.urllib.request.urlopen', return_value=FakeResp()):
            res = self.client.get('/api/ton/jetton/EQMASTER/0:owner')
        self.assertEqual(res.status_code, 502)
        self.assertFalse(json.loads(res.data)['success'])

    def test_jetton_wallet_lookup_errors(self):
        import urllib.error
        err404 = urllib.error.HTTPError('u', 404, 'nf', {}, None)
        with mock.patch('app.urllib.request.urlopen', side_effect=err404):
            res = self.client.get('/api/ton/jetton/EQMASTER/0:owner')
        self.assertEqual(res.status_code, 404)
        self.assertFalse(json.loads(res.data)['success'])

        with mock.patch('app.urllib.request.urlopen', side_effect=OSError('offline')):
            res = self.client.get('/api/ton/jetton/EQMASTER/0:owner')
        self.assertEqual(res.status_code, 502)

    def test_index_loads_payload_helpers_and_signs_in_wallet(self):
        res = self.client.get('/')
        self.assertIn(b'/ton-payloads.js', res.data)
        self.assertIn(b'tonConnectUI.sendTransaction', res.data)
        # Transfers are signed by the wallet, not posted to the simulated endpoints.
        self.assertNotIn(b"fetch('/api/transfer/", res.data)
        res_js = self.client.get('/ton-payloads.js')
        self.assertEqual(res_js.status_code, 200)
        res_js.close()

    def test_tonconnect_parse_route(self):
        tc_url = "https://connect.gramwallet.io/?v=2&id=fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11&trace_id=01a0ca5f-f49a-73b4-b0e9-d5cfeed14928&r=%7B%22manifestUrl%22%3A%22https%3A%2F%2Ftonviewer.com%2Ftc-manifest.json%22%2C%22items%22%3A%5B%7B%22name%22%3A%22ton_addr%22%7D%2C%7B%22name%22%3A%22ton_proof%22%2C%22payload%22%3A%220d21184fedec258206e26530bd09fc347b1279f83b12e87ccbbeab6ab1286e12%22%7D%5D%7D&ret=https%3A%2F%2Ftonviewer.com%2Ftransaction%2Ff177ef98dad79d87295f17cd8e7816ab6ef715355a7e22c7477baf701b9017a6"

        res = self.client.post('/api/tonconnect/parse', json={'url': tc_url})
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertEqual(data['v'], '2')
        self.assertEqual(data['id'], 'fd97f7f6ad60461e4885761d2cdc430d130c6c19854af1e8771685d0675e1f11')
        self.assertEqual(data['manifestUrl'], 'https://tonviewer.com/tc-manifest.json')
        self.assertEqual(len(data['items']), 2)

    def test_tonconnect_connect_route(self):
        res = self.client.post('/api/tonconnect/connect', json={
            'id': 'test_connect_id',
            'address': 'EQD12345',
            'ret': 'https://tonviewer.com/return',
            'proof_payload': '0d21184fedec258206e26530bd09fc347b1279f83b12e87ccbbeab6ab1286e12'
        })
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertEqual(data['response']['event'], 'connect')
        self.assertEqual(data['response']['id'], 'test_connect_id')

if __name__ == '__main__':
    unittest.main()
