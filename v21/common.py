from pathlib import Path
import json,hashlib,time,random,re,sys,os,math,datetime
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'training/v21'
OUT=ROOT/'office-tests/v21'
PUBLIC=P/'public'
def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,obj):
 p=Path(p);p.parent.mkdir(exist_ok=True,parents=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(x,s):
 if not x:raise ValueError(s)
def norm(raw):
 s=str(raw).strip().replace('−','-').replace('，',',').replace('％','%').strip('%').strip()
 if not re.fullmatch(r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[+-]?\.\d+',s):return None
 x=Decimal(s.replace(',',''));return str(x.normalize()) if abs(x)<1 else format(x.normalize(),'f')
def prompt(row,col):
 return f'读取截图中数字表格的第{row}行第{col}列。行从上到下、列从左到右，均从1开始。只输出该格的数字，保留小数点和负号，不要千位逗号、百分号或解释。'
def tasktext(row,col):return f'读取第{row}行左右相邻的第{col}列和第{col+1}列，计算右侧减去左侧的差。'

