"""CPU checks independent of blind references, run via document runtime."""
from pathlib import Path
import sys,unittest,tempfile
sys.path.insert(0,str(Path.cwd()))
from v22.core import *
from v22.workflow import book
from v22.score import summary
class TestTables(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(number('3,331.00'),'3331')
        self.assertTrue(correct('-0.001',dict(answer='−0.0010')))
        self.assertTrue(correct('9.09%',dict(answer='9.09')))
        for v in ['','3,33','(1)','1万元','0.0909','9.09或9','横线',None]:
            self.assertFalse(correct(v,dict(answer='9.09')))
        self.assertFalse(correct('0',dict(answer='空')))
        self.assertFalse(correct('空',dict(answer='0')))
        self.assertFalse(correct('3.331',dict(answer='3331')))
    def test_inputs(self):
        for name in ('input.json','extra_input.json'):
            for r in read(D/'dev'/name):self.assertEqual(set(r),{'image','q'})
        for r in read(D/'retry1/used.json'):
            self.assertTrue(r['image'].startswith(('train/','../v21/train/ready/')))
    def test_score(self):
        rows=[dict(base_ok=True,base_check_ok=False,v21_ok=False,v21_check_ok=True,v22_ok=True,v22_check_ok=False)]
        score=summary(rows)
        self.assertEqual(score['v22']['spoiled'],1)
        self.assertEqual(score['v21']['fixed'],1)
        self.assertEqual(score['gain_pp'],100)
    def test_workbook(self):
        j=read(D/'dev/jobs.json')[0]
        source=read(D/'dev/pages.json')[j['doc']]
        for vals in [['0','-1.5','2,670'],['无','空','9.09%']]:
            tr=dict(arm='test',unit='万元',page=6,values=[dict(raw=v,again='=1',review=True) for v in vals])
            with tempfile.TemporaryDirectory(dir=D) as tmp:
                r=book(Path(tmp)/'test.xlsx',j,source,tr)
                self.assertEqual(r['delta'],'1.5' if vals[0]=='0' else None)
                self.assertEqual(r['source'],source['url']+'#page=6')
                self.assertEqual(r['rows'],j['rows'])
                self.assertEqual(r['column'],j['col'])
                self.assertEqual(r['review'],[True]*3)
                self.assertTrue(r['formula'].startswith('=IF('))
if __name__=='__main__':unittest.main()
