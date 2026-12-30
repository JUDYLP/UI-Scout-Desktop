"""Only after first-run scoring. These matches do not establish the cause of an error."""
from collections import Counter
import csv
from v23.common import O,D,read,save,sha,number,require
from v22.score import csv_out

def diagnose():
    folder=O/'first'
    integrity=read(folder/'integrity.json')
    require(sha(folder/'metrics.json')==integrity['hashes']['metrics.json'],'unverified results')
    require(sha(D/'first/seal.json')==integrity['hashes']['seal.json'],'different run')
    with (folder/'answers.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    stats=read(folder/'metrics.json')
    wrong=[];summary={}
    for group,dense in [('public',False),('dense',True)]:
        subset=[r for r in rows if (r['kind']=='dense')==dense]
        differences=Counter()
        for r in subset:
            a=number(r['v23_first'])
            expected=number(r['answer'])
            if expected==a:continue
            if a is None:tag='invalid'
            elif a=='空':tag='number_read_as_blank'
            elif expected=='空':tag='blank_read_as_number'
            else:
                matches=[x for x in subset if x['image']==r['image'] and number(x['answer'])==a]
                row=any(x['row']==r['row'] for x in matches)
                col=any(x['col']==r['col'] for x in matches)
                if row and col:tag='both_axes_match'
                elif row:tag='same_row_match'
                elif col:tag='same_column_match'
                elif matches:tag='other_cell_match'
                else:tag='no_labeled_match'
            differences[tag]+=1
            wrong.append(dict(doc=r['doc'],page=r['page'],row=r['row'],col=r['col'],answer=r['answer'],
                              first=r['v23_first'],match=tag,review=r['v23_same_value'],
                              higher_resolution=r['v23_high_direct'],higher_review=r['v23_high_check_value']))
        require(sum(differences.values())==stats[group]['v23']['same']['errors'],'count drift')
        zoom=Counter()
        for r in subset:
            a=r['v23_high_direct_ok']=='True';b=r['v23_high_check_ok']=='True'
            zoom['both_correct' if a and b else 'direct_only' if a else 'review_only' if b else 'both_wrong']+=1
        summary[group]=dict(first_error_patterns=differences,high_direct_vs_high_check=zoom)
    save(folder/'diagnostics.json',summary)
    csv_out(folder/'error-details.csv',wrong)
    print(summary)
if __name__=='__main__':diagnose()
