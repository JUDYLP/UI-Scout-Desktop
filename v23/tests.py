import unittest
from .score import *

class TestReview(unittest.TestCase):
    def test_format(self):
        self.assertEqual(number('−1，205.00％'),'-1205')
        for bad in ('12,34','约10','','None','留','改','查'):
            self.assertIsNone(number(bad))
        self.assertNotEqual(number('空'),number('0'))

    def test_keep(self):
        self.assertEqual(decision('留','0.0'),('keep','0.0'))
        self.assertEqual(decision('留','不详'),('invalid',None))
        self.assertEqual(decision('空','空'),('keep','空'))
        self.assertEqual(decision('10.0','10')[0],'keep')

    def test_change(self):
        self.assertEqual(decision('改空','2'),('change','空'))
        self.assertEqual(decision('改-1.2','空'),('change','-1.2'))
        self.assertEqual(decision('查','1'),('review',None))
        self.assertEqual(decision('保留原答案','1'),('invalid',None))

    def test_prompt(self):
        q=revise(ask('南区/合计','去年/支出'),'987.65')
        for text in ('南区/合计','去年/支出','987.65','改','留','查'):self.assertIn(text,q)
        self.assertNotIn('只输出该格数字',q)

    def test_fix_spoil(self):
        rows=[]
        for first,same in [('4','改1'),('1','改0'),('3','留'),('2','查'),('1','?')]:
            x=record(dict(answer='1'),dict(first=first,same=same,high_direct='1',high_check='留'))
            rows.append({a+'_'+k:v for a in ARMS for k,v in x.items()})
        r=summary(rows)['v23']
        self.assertEqual(r['first'],2)
        self.assertEqual(r['same'],dict(value_changes=2,changed_errors=1,wrong_kept=1,wrong_to_wrong=0,correct=1,fixed=1,errors=3,spoiled=2,fix_rate=1/3,net=-1,changes=2,invalid=1,review=1))
        self.assertEqual(r['high_direct']['fixed'],3)
        self.assertEqual(r['high_check']['correct'],2)

    def test_blind_scope(self):
        from .lock import check_scope
        docs=[f'd{i}' for i in range(8)]
        key={};jobs=[];cards={};gold=[]
        for doc in docs:
            items=[dict(kind='digital',doc=doc,page=1,col='父/子',unit='元',
                        title='明细',year='2025',row=str(i),answer='1,234.00') for i in range(15)]
            gold.extend(items)
            key[doc]=items[:3]
            jobs.append(dict(doc=doc,title='明细',version='2025',col='父/子',rows=['0','1','2']))
            cards[doc]=dict(pages=[{}])
        jobs.append(dict(negative=True))
        gold.extend(dict(kind='dense') for _ in range(80))
        check_scope(gold,jobs,key,cards,docs)
        with self.assertRaises(ValueError):check_scope(gold[:-1],jobs,key,cards,docs)
        with self.assertRaises(ValueError):check_scope(gold[1:],jobs,key,cards,docs)
        key['d0'][1]['unit']='万元'
        with self.assertRaises(ValueError):check_scope(gold,jobs,key,cards,docs)

    def test_threshold(self):
        r=dict(public=dict(n=10,v23=dict(first=9,same=dict(fixed=2,errors=5))),
               dense=dict(n=20,v23=dict(first=17)),complex=dict(n=2001,v23=dict(first=1700)),
               regression=dict(v23=117),office=dict(v23=dict(passed=7,tasks=8,escaped=0,accepted=0,review=24,cells=24)))
        flags=gates(r)
        self.assertIsNone(flags['escaped'])
        self.assertTrue(flags['repair'] and flags['office'] and flags['dense'])
        self.assertFalse(flags['complex'] or flags['review'])
        self.assertIsNone(summary([])['v23']['same']['fix_rate'])

if __name__=='__main__':unittest.main()
