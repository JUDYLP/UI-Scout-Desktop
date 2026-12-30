from v21.common import ROOT,read,save,sha,require,now
from v22.core import ask,number,correct
D=ROOT/'training/v23'
O=ROOT/'office-tests/v23'
PARENT=ROOT/'office-tests/v22/adapter'
SEED=230913
def revise(q,guess):
    return (q.split('先找')[0]+f'初读「{guess}」。独立核对原图行列和数字。'
            '正确只答留，错误答改和正确数字，空白答改空。无法确定答查。')
def review_prompt():
    from v22.core import check
    return check if read(O/'adapter/run.json').get('review')=='numeric' else revise

def unit(row,col):
    return f'看表头与行名。项目「{row}」列「{col}」的计量单位是什么？保留倍率，只抄单位，未标注答未知。'
def decision(raw,guess):
    s=raw.strip()
    if s=='留' and number(guess) is not None:return 'keep',guess
    if s.startswith('改') and number(s[1:]) is not None:return 'change',s[1:].strip()
    if number(s) is not None:return ('keep' if number(s)==number(guess) else 'change'),s
    return ('review' if s=='查' else 'invalid'),None
