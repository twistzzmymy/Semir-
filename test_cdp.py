import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from chrome_manager import ChromeManager
class Lifecycle(unittest.TestCase):
 def setUp(self):
  self.b=SimpleNamespace(context=object(),pw=Mock(),pages={'qn':1},assigned={1},watching=True,hint={'qn':'old'},diag=SimpleNamespace(active=False))
  self.c=ChromeManager(self.b)
 def test_stop_preserves_browser(self):
  pw=self.b.pw; conn=Mock();self.c.connection=conn;self.c.wanted=True
  self.c.stop();pw.stop.assert_called_once();conn.close.assert_not_called();self.assertFalse(self.c.wanted);self.assertIsNone(self.b.context);self.assertEqual(self.b.pages,{})
 def test_stale_event(self):
  self.c.generation=2;self.c.closed(1);self.assertIsNotNone(self.b.context)
 def test_diagnostic_preserved(self):
  self.b.diag.active=True;self.b.diag.events=[1];self.c.closed();self.assertFalse(self.b.diag.active);self.assertEqual(self.b.diag.events,[1])
 def test_retry_limit(self):
  self.c.wanted=True;self.b.context=None;self.c.start=Mock(side_effect=ValueError());self.c.retries=3;self.c.recover();self.c.start.assert_not_called()
 def test_reconnect(self):
  self.c.start=Mock();self.c.reconnect();self.c.start.assert_called_once();self.assertEqual(self.c.retries,0)
if __name__=='__main__':unittest.main()
