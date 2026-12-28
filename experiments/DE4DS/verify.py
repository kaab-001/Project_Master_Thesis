"""Reproduce the offline records and validate saved prediction geometry."""
import sys, csv, json, math, tempfile
from pathlib import Path
if not __debug__:
    sys.exit('Enable assertions')
base = Path(__file__).resolve().parent
sys.path.insert(0, str(base/'baseline'))
import checks

def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))

for section, n in [('baseline',8), ('revision_preservation',6)]:
    rows = read(base/'results'/section/'results.csv')
    expected = {(c,'original') for c in checks.CASES if c!='diagrams'}
    if n==6:
        expected = {(c,v) for c in ('replacement','diagrams') for v in ('original','overwrite','verified')}
    assert len(rows)==n and {(r['case'],r['variant']) for r in rows}==expected
    for row in rows:
        mode = row['variant']
        with tempfile.TemporaryDirectory() as tmp:
            result = checks.trial(base.parents[1],row['case'],Path(tmp),mode=='verified',mode=='overwrite')
        for k,v in result.items():
            assert row[k]==str(v),(row['case'],mode,k)
        if n==6:
            rev={result['first_image']:'A',result['new_task_image']:'B'}
            actual=''.join(rev[result[k]] for k in ('prediction_input','first_task_target_after_pass2','second_task_target'))
            assert actual==row['prediction_revision']+row['first_task_revision']+row['second_task_revision']
            assert actual==dict(original='AAA',overwrite='BBB',verified='BAB')[mode]
            assert str(actual=='BAB')==row['all_conditions_satisfied']
    print(section,n,'trials reproduced')
with tempfile.TemporaryDirectory() as tmp:
    checks.guards(Path(tmp))
folder=base/'results/yolo'
for suffix,count in [('',5),('_50',4)]:
    data=json.loads((folder/f'predictions{suffix}.json').read_text())
    rows=read(folder/f'detections{suffix}.csv')
    boxes=data['detections']
    assert len(boxes)==len(rows)==count
    for d,r in zip(boxes,rows):
        assert d['label']==r['label']=='person'
        for key in ('confidence','x1','y1','x2','y2'):
            assert math.isclose(d[key],float(r[key]))
        assert d['confidence'] >= (0.50 if suffix else 0.25)
        for k,a,b,size in [('x','x1','x2',data['image_width']),('y','y1','y2',data['image_height'])]:
            assert 0<=d[a]<d[b]<=size
            for prop,num in [(k,d[a]),('width' if k=='x' else 'height',d[b]-d[a])]:
                key=f'ls_{prop}_percent'
                assert math.isclose(d[key],num*100/size) and math.isclose(d[key],float(r[key]))
    if suffix:
        assert len({tuple(d['color_bgr']) for d in boxes})==4
    print(count,'saved YOLO boxes and percentage coordinates checked')
