import json
import unittest

from rpclat import probe


def fake_transport(url, payload, timeout=5.0):
    request = json.loads(payload)
    return json.dumps(
        {"jsonrpc": "2.0", "id": request["id"], "result": "0x1337b1"}
    ).encode("utf-8")


class BuildRequestTest(unittest.TestCase):
    def test_default_payload(self):
        payload = json.loads(probe.build_request())
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["method"], "eth_blockNumber")
        self.assertEqual(payload["params"], [])
        self.assertEqual(payload["id"], 1)

    def test_custom_method(self):
        payload = json.loads(probe.build_request(method="eth_chainId", request_id=7))
        self.assertEqual(payload["method"], "eth_chainId")
        self.assertEqual(payload["id"], 7)


class ParseResponseTest(unittest.TestCase):
    def test_hex_result(self):
        block, error = probe.parse_response(b'{"result": "0x10"}')
        self.assertEqual(block, 16)
        self.assertIsNone(error)

    def test_error_object(self):
        block, error = probe.parse_response(b'{"error": {"message": "rate limited"}}')
        self.assertIsNone(block)
        self.assertEqual(error, "rate limited")

    def test_bad_json(self):
        block, error = probe.parse_response(b"not json")
        self.assertIsNone(block)
        self.assertTrue(error.startswith("bad json"))


class MeasureTest(unittest.TestCase):
    def test_successful_sample(self):
        sample = probe.measure("http://127.0.0.1:8545", transport=fake_transport)
        self.assertTrue(sample.ok)
        self.assertEqual(sample.block, 0x1337B1)
        self.assertGreaterEqual(sample.latency_ms, 0.0)

    def test_transport_failure(self):
        def broken(url, payload, timeout=5.0):
            raise OSError("connection refused")

        sample = probe.measure("http://127.0.0.1:8545", transport=broken)
        self.assertFalse(sample.ok)
        self.assertIn("connection refused", sample.error)


class SummarizeTest(unittest.TestCase):
    def test_percentile_bounds(self):
        self.assertIsNone(probe.percentile([], 0.5))
        self.assertEqual(probe.percentile([3.0], 0.95), 3.0)
        self.assertEqual(probe.percentile([1.0, 2.0, 3.0], 0.5), 2.0)

    def test_groups_by_endpoint(self):
        samples = [
            probe.Sample("a", True, 10.0, 5),
            probe.Sample("a", True, 20.0, 6),
            probe.Sample("b", False, 30.0, None, "timeout"),
        ]
        rows = probe.summarize(samples)
        self.assertEqual(rows[0]["endpoint"], "a")
        self.assertEqual(rows[0]["ok"], 2)
        self.assertEqual(rows[0]["block"], 6)
        self.assertEqual(rows[1]["errors"], ["timeout"])
