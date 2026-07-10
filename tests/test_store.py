import unittest

from rpclat import probe, store


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.connection = store.connect(":memory:")
        store.init_db(self.connection)

    def tearDown(self):
        self.connection.close()

    def test_save_and_count(self):
        run_id = store.start_run(self.connection, "2024-05-01T00:00:00+00:00")
        samples = [probe.Sample("http://127.0.0.1:8545", True, 12.5, 100)]
        self.assertEqual(store.save_samples(self.connection, run_id, samples), 1)
        self.assertEqual(len(store.latest_blocks(self.connection)), 1)

    def test_latest_blocks_keeps_highest(self):
        run_id = store.start_run(self.connection, "2024-05-01T00:00:00+00:00")
        samples = [
            probe.Sample("http://127.0.0.1:8545", True, 10.0, 100),
            probe.Sample("http://127.0.0.1:8545", True, 11.0, 105),
            probe.Sample("http://127.0.0.1:8545", False, 12.0, None, "boom"),
        ]
        store.save_samples(self.connection, run_id, samples)
        rows = store.latest_blocks(self.connection)
        self.assertEqual(rows[0]["block"], 105)
        self.assertEqual(rows[0]["samples"], 2)

    def test_endpoint_averages_sorted(self):
        run_id = store.start_run(self.connection, "2024-05-01T00:00:00+00:00")
        samples = [
            probe.Sample("slow", True, 40.0, 1),
            probe.Sample("fast", True, 5.0, 1),
        ]
        store.save_samples(self.connection, run_id, samples)
        averages = store.endpoint_averages(self.connection)
        self.assertEqual([row["endpoint"] for row in averages], ["fast", "slow"])
