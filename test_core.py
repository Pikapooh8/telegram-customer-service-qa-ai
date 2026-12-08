import unittest,tempfile,time,os
import core
class TestCore(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        core.DB=os.path.join(self.tmp.name,"test.db")
        core.enable(1,True)
        self.t=int(time.time())
    def tearDown(self): self.tmp.cleanup()
    def test_optin_latency_deletion(self):
        core.record(1,1,10,self.t,None,"unknown")
        self.assertEqual(core.fetch(1),[])
        core.consent(1,10,True); core.consent(1,20,True)
        core.record(1,1,10,self.t,None,"positive")
        core.record(1,2,20,self.t+12,1,"unknown")
        core.record(1,2,20,self.t+12,1,"unknown")
        self.assertEqual(len(core.fetch(1)),2)
        self.assertEqual(core.fetch(1)[1][-1],12)
        core.consent(1,10,False)
        self.assertIsNone(core.fetch(1)[0][-1])
        core.enable(1,False)
        self.assertEqual(core.fetch(1),[])
    def test_group_isolation(self):
        core.consent(1,10,True)
        core.record(2,1,10,self.t,None,"unknown")
        self.assertEqual(core.fetch(2),[])
    def test_retention(self):
        core.consent(1,10,True)
        core.record(1,1,10,self.t-100*86400,None,"unknown")
        self.assertEqual(core.fetch(1),[])
if __name__=="__main__": unittest.main()
