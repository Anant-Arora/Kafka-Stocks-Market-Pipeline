import json
import unittest
from streaming.contract import route


class Contract(unittest.TestCase):
    def event(self, **changes):
        row = dict(version=1,symbol="HIST",fields=["01-12-2020","3","4","1","2","2","5"])
        return route(json.dumps({**row,**changes}).encode())

    def test_time(self):
        self.assertEqual(self.event()[2]["timestamp"],"2020-12-01T00:00:00+00:00")

    def test_dlq(self):
        for raw in (None,b"not json",b"{}",b"[]" ):
            self.assertEqual(route(raw)[0],"rejects")
        self.assertEqual(self.event(version=3)[2]["reason"],"version")
        for bad in ("NaN","-1","9","inf"):
            self.assertEqual(self.event(fields=["01-12-2020",bad,"4","1","2","2","5"])[0],"rejects")
