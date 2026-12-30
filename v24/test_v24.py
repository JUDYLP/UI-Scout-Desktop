import unittest,tempfile,importlib.util
from .core import *
from .stats import *
from .train import verify_data,checkpoint,restore
class TestCore(unittest.TestCase):
    def test_crop(self):
        for size in [(1921,1081),(3840,2160),(1600,3000)]:
            for frac in [(0,0),(1,1),(.005,.52),(.65,.39),(.99,.1)]:
                point=[n*f for n,f in zip(size,frac)]
                b=crop_box(size,point)
                self.assertTrue(hit(point,b))
                self.assertTrue(0<=b[0]<b[2]<=size[0] and 0<=b[1]<b[3]<=size[1])
                p=project(normalize(point,b),b)
                for i in range(2):self.assertLessEqual(abs(point[i]-p[i]),size[i]/4000+1e-9)
    def test_protocol(self):
        self.assertTrue(hit([1,4],[1,2,3,4]))
        self.assertFalse(hit(None,[0,0,1,1]))
        self.assertFalse(hit([3.1,4],[1,2,3,4]))
        self.assertEqual(size32((3456,2160),1400),(1408,864))
        for s in ['[0, 1000]','(0,1000)','0，1000']:self.assertEqual(parse(s),('ok',[0,1000]))
        for s in ['[1,2,3,4]','[10, 20], [30, 40]','[0,-1]','1001,33','[42,8)']:self.assertEqual(parse(s)[0],'invalid')
        self.assertEqual(parse('missing','v3')[0],'abstain')
        self.assertEqual(parse('123,1000','v3')[0],'invalid')
        self.assertEqual(parse('tool [1, 2] and [3, 4]','owl')[1],[3,4])
    def test_routing(self):
        q=dict(id='1',screen='s',image='x',lang='en',q='x')
        g=dict(app='x',category='os',ui='text',bbox=[2,3,8,9],size=[100,200])
        a=dict(status='ok',point=[0,0],confidence=.1,ms=12,peak=80,tokens=20,views=[])
        c=dict(a,point=[2,3],ms=7,tokens=10,peak=81)
        f=evaluate(q,g,'v3','F',route(a,c),a)
        self.assertEqual((f['correct'],f['total_ms'],f['calls'],f['total_tokens'],f['total_peak']),(True,19,2,30,81))
        a['confidence']=.30
        self.assertIs(route(a,c),a)
        high=evaluate(q,g,'v3','B',c,a)
        self.assertEqual(high['calls'],1)
        bad=evaluate(q,g,'v3','E',a,c)
        keep=evaluate(q,g,'v3','A',a,a)
        other=evaluate(q,g,'v3','same',dict(a,point=[50,50]),a)
        s=summary([f,bad,keep,other])
        self.assertEqual((s['fixed'],s['broken'],s['unchanged_wrong'],s['other_wrong'],s['net']),(1,1,1,1,0))
        self.assertIsNone(summary([f])['damage'])
        self.assertEqual(quantile(range(1,21),.95),19)
    def test_no_labels(self):
        if not (D/'pro01/lock.json').exists():self.skipTest('portable source only')
        for run in ('pro01','v2','venus'):
            for q in json.loads((D/run/'questions.json').read_bytes()):
                self.assertEqual(set(q),{'id','screen','q','lang','image','rank','digest'})
                self.assertEqual(sha(D/q['image']),q['digest'])
        self.assertNotIn('gold.json\').read',Path('v24/run.py').read_text(encoding='utf8'))
    def test_train_barrier(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            root=Path(d)
            p=root/'x'
            p.write_bytes(b'abc')
            x=dict(image='x',sha256=sha(p))
            self.assertEqual(len(verify_data(root,[x],[])),1)
            with self.assertRaises(ValueError):verify_data(root,[x],[sha(p)])
            with self.assertRaises(ValueError):verify_data(root,[dict(x,image='../outside')],[])
    @unittest.skipUnless(importlib.util.find_spec('numpy'),'numpy optional on WSL')
    def test_pair(self):
        a=[dict(id=i,app=str(i//2),digest=str(i),correct=True) for i in range(8)]
        b=[dict(r,correct=False) for r in a]
        c=paired(a,b)
        self.assertEqual((c['clusters'],c['delta'],c['wins']),(4,1,8))
        with self.assertRaises(ValueError):paired(a,b[:2])
    @unittest.skipUnless(importlib.util.find_spec('torch'),'optional torch')
    def test_resume_cpu(self):
        import torch
        with tempfile.TemporaryDirectory(dir='.') as d:
            p=Path(d)/'test.pt'
            model=torch.nn.Linear(2,1)
            opt=torch.optim.AdamW(model.parameters(),lr=.01)
            scheduler=torch.optim.lr_scheduler.StepLR(opt,step_size=1)
            def step():
                opt.zero_grad()
                model(torch.randn(2,2)).sum().backward()
                opt.step()
                scheduler.step()
            step()
            checkpoint(p,model,opt,scheduler,1,'identity')
            step()
            expected=model.weight.detach().clone()
            with self.assertRaises(ValueError):restore(p,model,opt,scheduler,'wrong')
            self.assertEqual(restore(p,model,opt,scheduler,'identity'),1)
            step()
            self.assertTrue(torch.equal(model.weight,expected))
    @unittest.skipUnless(importlib.util.find_spec('peft'),'optional model stack')
    def test_resume_journal(self):
        from .run import resume
        with tempfile.TemporaryDirectory(dir='.') as d:
            p=Path(d)/'results.jsonl'
            p.write_bytes(b'{"id":1,"arm":"A","result":1}\n{"id":2')
            self.assertEqual(resume(p),{(1,'A'):1})
            self.assertTrue(p.read_bytes().endswith(b'\n'))
            self.assertEqual(len(list(p.parent.glob('*.partial-*'))),1)
if __name__=='__main__':unittest.main()
