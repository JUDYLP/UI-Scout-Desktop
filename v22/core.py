from v21.common import ROOT,read,save,sha,now,require,norm
D=ROOT/'training/v22'
O=ROOT/'office-tests/v22'
PARENT=ROOT/'office-tests/v21/adapter'
def ask(row,col):
    return f'查表。行名路径「{row}」，列名路径「{col}」。先找合并表头再对齐行列。只输出该格数字，保留小数和负号，不要千位逗号、百分号或解释。空白或横线输出空。'
def check(q,guess):
    return q+f' 上次初读为「{guess}」。请独立看图复核，特别检查相邻行和同名子列，确认或纠正，只输出最终值。'
def number(s):
    if str(s).strip()=='空':return '空'
    return norm(s)
def correct(pred,row):return number(pred)==number(row['answer']) is not None
