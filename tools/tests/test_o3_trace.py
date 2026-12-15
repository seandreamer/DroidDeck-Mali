import unittest

from tools.o3_trace import frame_window, presentations


class TraceTest(unittest.TestCase):
    def test_skip_pending_and_refresh_period(self):
        data = "8333333\n1 0 2\n2 9223372036854775807 3\n3 45 4"
        self.assertEqual(list(presentations(data)), [45])

    def test_overlapping_history(self):
        last, values = frame_window([1, 25000001, 125000001], 1)
        self.assertEqual(values, [2, 100, 100, 1, 0])
        self.assertEqual(frame_window([], last)[0], last)
        self.assertEqual(frame_window([25000001, last, last + 25000000], last)[1],
                         [1, 25, 25, 0, 0])

    def test_missing_history_is_not_a_stall(self):
        self.assertEqual(frame_window([125000001, 150000001], 1)[1],
                         [1, 25, 25, 0, 1])
