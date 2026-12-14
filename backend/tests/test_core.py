import unittest
from app.core.text import expand,terms,rrf,excerpt,title_match,intent
from app.ingestion.build import prepare
class CoreTests(unittest.TestCase):
    def test_alias(self): self.assertEqual(expand('High blood pressure'),'hypertension')
    def test_noise(self): self.assertFalse(terms('Which guideline?'))
    def test_rrf(self): self.assertGreater(rrf([['a','b'],['b']])['b'],rrf([['a','b'],['b']])['a'])
    def test_excerpt(self): self.assertLessEqual(len(excerpt('word '*100,'word').replace('…','').split()),24)
    def test_title(self): self.assertGreater(title_match('high blood pressure','Hypertension in Adults'),title_match('high blood pressure','Epilepsy'))
    def test_intent(self): self.assertEqual(intent('How is this diagnosed?'),'diagnosis')
    def test_prepare(self):
        doc={'sha256':'abc','title':'Synthetic test'}; pages=[{'number':1,'blocks':[{'text':'Synthetic evidence block','bbox':[1,2,3,4],'ordinal':1,'part':0,'section':'','noise':False}]}]
        first=prepare(doc,pages); self.assertEqual(first,prepare(doc,pages)); self.assertEqual(len(first[1]),1); self.assertEqual(len(first[2]),1); self.assertEqual(first[1][0]['id'],first[2][0]['page_id'])
if __name__=='__main__': unittest.main()
