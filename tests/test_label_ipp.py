import struct
import unittest
from unittest.mock import patch

import requests
from tools.label_ipp import LabelPrinterError, _attribute, send_label_png, get_label_job


def response(status=0, state=3):
    return (struct.pack('>BBHI', 1, 1, status, 1) + b'\x02'
            + _attribute(0x21, 'job-id', struct.pack('>i', 42))
            + _attribute(0x23, 'job-state', struct.pack('>i', state)) + b'\x03')


class LabelIPPTests(unittest.TestCase):
    def setUp(self):
        patcher = patch('tools.label_ipp.requests.Session')
        self.addCleanup(patcher.stop)
        self.session = patcher.start().return_value.__enter__.return_value
        self.post = self.session.post
        self.post.return_value.status_code = 200
        self.post.return_value.content = response()

    def send(self):
        return send_label_png(b'PNG-CONTENT', '192.168.1.125:631', 'print', 2, 'LDApp test')

    def test_direct_job_without_local_commands(self):
        self.assertEqual(self.send(), 'IPP job 42')
        self.assertFalse(self.session.trust_env)
        self.post.assert_called_once()
        args, kwargs = self.post.call_args
        self.assertEqual(args[0], 'http://192.168.1.125:631/printers/print')
        self.assertFalse(kwargs['allow_redirects'])
        payload = kwargs['data']
        self.assertEqual(payload[:9], struct.pack('>BBHI', 1, 1, 2, 1) + b'\x01')
        self.assertIn(b'ipp://192.168.1.125:631/printers/print', payload)
        self.assertIn(_attribute(0x21, 'copies', struct.pack('>i', 2)), payload)
        self.assertTrue(payload.endswith(b'\x03PNG-CONTENT'))

    def test_ipp_error_even_with_http_success(self):
        self.post.return_value.content = response(0x040B)
        with self.assertRaisesRegex(LabelPrinterError, 'rifiutato'):
            self.send()

    def test_aborted_job_is_not_success(self):
        self.post.return_value.content = response(state=8)
        with self.assertRaisesRegex(LabelPrinterError, 'interrotto'):
            self.send()

    def test_timeout_not_retried_and_not_claimed_unprinted(self):
        self.post.side_effect = requests.Timeout()
        with self.assertRaisesRegex(LabelPrinterError, 'Esito.*non verificato'):
            self.send()
        self.post.assert_called_once()

    def test_http_failure(self):
        self.post.return_value.status_code = 503
        with self.assertRaisesRegex(LabelPrinterError, 'HTTP 503'):
            self.send()

    def test_truncated_response(self):
        for body in (b'', b'<html>Error</html>', response()[:-2]):
            self.post.return_value.content = body
            with self.subTest(body=body), self.assertRaisesRegex(LabelPrinterError, 'non verificato'):
                self.send()

    def test_missing_configuration_does_not_send(self):
        with self.assertRaises(LabelPrinterError):
            send_label_png(b'png', '', '', 1, 'test')
        self.post.assert_not_called()

    def test_explicit_native_ipp_resource(self):
        for queue in ('/ipp/print', 'ipp/print', '/printers/print'):
            self.post.reset_mock()
            send_label_png(b'PNG', '192.168.1.125:631', queue, 1, 'test')
            args, kwargs = self.post.call_args
            path = '/' + queue.strip('/')
            self.assertEqual(args[0], 'http://192.168.1.125:631' + path)
            self.assertIn(('ipp://192.168.1.125:631' + path).encode(), kwargs['data'])
            self.post.assert_called_once()

    def test_queue_name_is_encoded(self):
        send_label_png(b'PNG', '192.168.1.125:631', 'Brother Label', 1, 'test')
        self.assertEqual(self.post.call_args.args[0],
                         'http://192.168.1.125:631/printers/Brother%20Label')

    def test_job_status_query_and_multiple_reasons(self):
        body = response(state=9)[:-1]
        body += _attribute(0x44, 'job-state-reasons', 'job-completed-with-errors')
        body += _attribute(0x44, '', 'compression-error') + b'\x03'
        self.post.return_value.content = body
        result = get_label_job('192.168.1.125:631', 'print', 42)
        self.assertEqual(result['job-state'], 9)
        self.assertEqual(result['job-state-reasons'], ['job-completed-with-errors', 'compression-error'])
        payload = self.post.call_args.kwargs['data']
        self.assertEqual(payload[2:4], b'\x00\x09')
        self.assertIn(_attribute(0x21, 'job-id', struct.pack('>i', 42)), payload)
        self.assertNotIn(b'PNG-CONTENT', payload)

    def test_lost_job_status_is_not_completion(self):
        self.post.return_value.content = response(status=0x0406)
        with self.assertRaisesRegex(LabelPrinterError, 'Esito non verificato'):
            get_label_job('192.168.1.125:631', 'print', 42)


if __name__ == '__main__':
    unittest.main()
