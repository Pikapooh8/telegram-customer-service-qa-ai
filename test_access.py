import unittest
from access import valid_key,visible_groups,parse_ids
class AccessTests(unittest.TestCase):
    def test_key(self):
        k="x"*40
        self.assertTrue(valid_key(k,k))
        self.assertFalse(valid_key("bad",k))
        self.assertFalse(valid_key("", ""))
        self.assertFalse(valid_key("short","short"))
    def test_scope(self):
        self.assertEqual(visible_groups([1,2,3],[1,2],[2,3]),[2])
        self.assertEqual(visible_groups([1],[1],[]),[])
        self.assertEqual(parse_ids("-100, -200"),{-100,-200})
