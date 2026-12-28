"""Reproduce the study using only the Python standard library. See README.md."""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import math
import os
import shutil
import struct
import sys
import types
import zlib
import glob
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Dict, Any, List, Optional
from revision import revision, rectangle, stage


HERE = Path(__file__).resolve().parent
IN = HERE / 'inputs'
PIN = 'a42fc91ea69c48021941a6434586518a5bf3486c'
MODULES = {
    'meta': ('src/main.py',
             '9b78c3a3103e2d2d3c4f052a6e57f9ec5951e68a8226163158fcce70e831a27c'),
    'yolo': ('yolo_pipeline 2/src/main.py',
             'daf0d545c2bba1f5da9d3031a810eefe5f4e3ea9a7e2c98d47bbae2f874d12eb'),
}
CASES = {
    'unchanged':    (0, 0, 'no call'),
    'renamed_copy': (0, 0, 'no call'),
    'tag_edit':     (1, 1, 'match'),
    'whitespace':   (1, 1, 'match'),
    'replacement':  (1, 1, 'mismatch'),
    'no_xmp':       (0, 1, 'match'),
    'bad_xml':      (0, 1, 'match'),
    'empty_tags':   (0, 1, 'match'),
    'diagrams':     (1, 1, 'mismatch'),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def png(colour):
    """Deterministic two-by-two RGB test input, with two identical scanlines."""
    def part(t, data):
        return (struct.pack('>I', len(data)) + t + data
                + struct.pack('>I', zlib.crc32(t + data)))
    header = struct.pack('>IIBBBBB', 2, 2, 8, 2, 0, 0, 0)
    pixels = (b'\0' + bytes(colour) * 2) * 2
    return (b'\x89PNG\r\n\x1a\n' + part(b'IHDR', header)
            + part(b'IDAT', zlib.compress(pixels, 0)) + part(b'IEND', b''))


def xmp(tag='Test/First'):
    li = f'<rdf:li>{tag}</rdf:li>' if tag else ''
    return ('<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
            'xmlns:digiKam="http://www.digikam.org/ns/1.0/">'
            '<rdf:Description><digiKam:TagsList><rdf:Seq>'
            + li + '</rdf:Seq></digiKam:TagsList></rdf:Description></rdf:RDF>').encode()


def write_csv(out, name, rows):
    with (out / name).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def source_functions(repo, route, checked=False, overwrite=False):
    """Load verified function definitions only. No imports, settings or network code run."""
    file, expected = MODULES[route]
    src = (repo / file).read_bytes().replace(b'\r\n', b'\n')
    if sha(src) != expected:
        raise ValueError(f'Unexpected revision of {file}. Use commit {PIN}.')
    tree = ast.parse(src)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    if checked or overwrite:
        # The target interval is the filename-based copy at lines 478 to 480.
        # Keep the predictor and admission code unchanged.
        y = next(n for n in functions if n.name == 'run_yolo_on_new_images')
        blocks = [n.body for n in ast.walk(y) if isinstance(n, ast.For)
                  and any(x.lineno == 478 for x in n.body)]
        assert len(blocks) == 1
        body = blocks[0]
        k = next(i for i, n in enumerate(body) if n.lineno == 478)
        assert body[k+1].lineno == 479 and body[k+1].end_lineno == 480
        if checked:
            assert not overwrite
            statement = 'dst_path = str(stage(image_path, Path(YOLO_EXPORT_DIR), image_sha))'
            body[k:k+2] = ast.parse(statement).body
        else:
            # Keep the original filename and copy on every admitted revision.
            condition = body[k+1]
            assert isinstance(condition, ast.If) and not condition.orelse
            body[k+1:k+2] = condition.body
    mod = types.ModuleType(route)
    mod.MERGED2_PATH = None  # The unused mount validator has a default argument.
    for name in ('Dict','Any','List','Optional','Path','ET','glob','hashlib','json',
                 'os','shutil','stage'):
        setattr(mod, name, globals()[name])
    defs = ast.Module(body=functions, type_ignores=[])
    exec(compile(defs, file, 'exec'), vars(mod))
    # Carry over literal, non-network configuration only.
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
            key = n.targets[0].id
            if key in {'IMAGE_EXTS','IMPORT_BATCH_SIZE','PRED_BATCH_SIZE','YOLO_BATCH_SIZE',
                       'FROM_NAME_BBOX','FROM_NAME_TAXONOMY','TO_NAME','ANNOTATOR_ID'}:
                setattr(mod, key, ast.literal_eval(n.value))
    mod.log = lambda *a, **k: None
    return mod


def bind(m, d, root, src, checked):
    """Replace network and ML calls with task records and a byte-reading probe."""
    meta_tasks, det_tasks, calls = [], [], []
    m.IMAGES_DIR = d.IMAGES_DIR = str(src)
    m.STATE_PATH = root / 'meta.json'
    m.ANNOT_READY_DIR = str(root / 'metadata')
    m.get_existing_hashes = lambda *a: {t['data']['sha256'] for t in meta_tasks}
    m.build_task_from_local_image = lambda p, **kw: {'data': {'image': Path(p).name}}
    m.import_tasks = lambda batch, project_id: meta_tasks.extend(batch)
    d.YOLO_EXPORT_DIR = str(root / 'yolo_images')
    d.YOLO_PREDS_DIR = str(root / 'preds')
    d.YOLO_STATE_PATH = root / 'yolo.json'
    d.YOLO_MODEL_PATH = 'probe'
    d.get_tasks_by_filename = lambda: {t['data']['filename']: dict(t['data'], id=i)
                                      for i,t in enumerate(det_tasks,1)}
    d.import_tasks_to_ls = lambda batch: det_tasks.extend(batch)
    d.push_predictions = lambda *a: None

    def predict(source, **options):
        assert options == {'conf': 0.25, 'save': False, 'verbose': False}
        calls.append((Path(source).name, sha(Path(source).read_bytes())))
        return []

    d.YOLO = lambda unused: SimpleNamespace(predict=predict)
    if checked:
        # The task URL must resolve to the very same object. Leave the logical
        # filename untouched for identity comparison with the unmodified run.
        original = d.build_task_payload

        def build(**kw):
            task = original(**kw)
            data = task['data']
            suffix = Path(data['filename']).suffix.lower()
            name = data['image_sha256'] + suffix
            data['image'] = '/data/local-files/?d=yolo_images/' + name
            assert calls[-1][0] == name
            return task
        d.build_task_payload = build

    def run():
        for route in (m,d):
            tags = route.collect_all_tags_from_dataset()
            route.GLOBAL_TAGS_NESTED = route.build_nested_taxonomy(tags)
        m.run_once()
        d.run_yolo_on_new_images()

    return run, meta_tasks, det_tasks, calls


def sidecar(p):
    return p.with_name(p.name + '.xmp')


def selected(task):
    return [r['value']['taxonomy'] for r in task['annotations'][0]['result']
            if r['type'] == 'taxonomy']


def check_task(task, p):
    b = sidecar(p)
    expected = revision(p.read_bytes(), b.read_bytes() if b.exists() else None)
    data = task['data']
    assert expected == tuple(data[k] for k in ('image_sha256','xmp_sha256','sha256'))
    assert data['filename'] == p.name
    return expected


def trial(repo, case, root, checked, overwrite=False):
    m = source_functions(repo, 'meta')
    if overwrite:
        assert not checked and case in ('replacement', 'diagrams')
    d = source_functions(repo, 'yolo', checked, overwrite)
    src = root / 'source'
    src.mkdir()
    run, mt, dt, calls = bind(m, d, root, src, checked)
    first, second = png((255, 0, 0)), png((0, 0, 255))
    if case == 'diagrams':
        first, second = ((IN / f'diagram{n}.png').read_bytes() for n in (1, 2))
    p = src / ('workflow.png' if case == 'diagrams' else 'sample.png')
    p.write_bytes(first)
    sidecar(p).write_bytes(xmp())
    run()
    assert len(mt) == len(dt) == len(calls) == 1
    assert check_task(mt[0],p) == check_task(dt[0],p)
    assert selected(mt[0]) == selected(dt[0]) == [[['Test','First']]]
    assert calls[0][1] == sha(first)
    current = p
    if case == 'renamed_copy':
        alias = src / 'z-copy.png'
        alias.write_bytes(first)
        sidecar(alias).write_bytes(xmp())
    elif case == 'tag_edit':
        sidecar(p).write_bytes(xmp('Test/Second'))
    elif case == 'whitespace':
        sidecar(p).write_bytes(xmp().replace(b'><',b'>\n<'))
    elif case in ('replacement','diagrams'):
        p.write_bytes(second)
    elif case in ('no_xmp','bad_xml','empty_tags'):
        current = src / 'new.png'
        current.write_bytes(second)
        if case == 'bad_xml':
            sidecar(current).write_bytes(b'<root>')
        if case == 'empty_tags':
            sidecar(current).write_bytes(xmp(''))
    run()
    nm, nd, status = CASES[case]
    assert len(mt)-1 == nm and len(dt)-1 == nd and len(calls)-1 == nd
    if case == 'renamed_copy':
        for s in (m.STATE_PATH,d.YOLO_STATE_PATH):
            state = json.loads(s.read_text())
            assert state[alias.name]['combined_sha'] == state[p.name]['combined_sha']
    if nm:
        assert check_task(mt[-1], current) == check_task(dt[-1], current)
        assert sha((Path(m.ANNOT_READY_DIR) / current.name).read_bytes()) == sha(current.read_bytes())
        assert selected(mt[-1]) == selected(dt[-1])
        assert selected(mt[-1]) == [[['Test','Second' if case=='tag_edit' else 'First']]]
    if nd:
        image_hash, xmp_hash, key = check_task(dt[-1], current)
        assert key != dt[0]['data']['sha256']
        assert bool(selected(dt[-1])) == bool(nm)
        if case == 'no_xmp':
            assert not xmp_hash
        else:
            assert xmp_hash
        actual = calls[-1][1]
        assert calls[-1][0] == dt[-1]['data']['image'].split('/')[-1]
        observed = 'match' if actual == image_hash else 'mismatch'
        if observed == 'mismatch':
            assert actual == sha(first)
    else:
        observed, image_hash, actual, key = 'no call','','',''
    assert observed == ('match' if (checked or overwrite) and nd else status)
    def resolve(task):
        prefix = '/data/local-files/?d=yolo_images/'
        url = task['data']['image']
        assert url.startswith(prefix)
        name = url[len(prefix):]
        assert name == Path(name).name
        return sha((Path(d.YOLO_EXPORT_DIR) / name).read_bytes())
    old_target = resolve(dt[0])
    new_target = resolve(dt[-1]) if nd else ''
    assert old_target == sha(second if overwrite else first)
    assert new_target == actual
    files = len(list(Path(d.YOLO_EXPORT_DIR).glob('*.png')))
    if case in ('replacement','diagrams'):
        assert (dt[0]['data']['image'] != dt[1]['data']['image']) == checked
        assert files == (2 if checked else 1)
    if case in ('tag_edit','whitespace'):
        assert files == 1 and old_target == new_target
    variant = 'verified' if checked else ('overwrite' if overwrite else 'original')
    return dict(case=case, variant=variant,
                metadata_tasks=len(mt)-1,detector_tasks=len(dt)-1,
                predictor_calls=len(calls)-1,comparison=observed,first_image=sha(first),
                new_task_image=image_hash,prediction_input=actual,new_pair_key=key,
                first_task_target_after_pass2=old_target,second_task_target=new_target,
                staged_images=files)


def guards(root):
    """A changed source and a damaged cache must both stop the call."""
    src = root / 'fixture.png'
    first, second = png((0,0,0)), png((255,255,255))
    want = sha(first)
    dst = root / (want + '.png')
    src.write_bytes(second)
    for reason in ('changed_before_copy','corrupt_existing_copy'):
        try:
            stage(src, root, want)
        except ValueError as exc:
            assert 'revision mismatch' in str(exc)
        else:
            raise AssertionError(reason)
        if reason == 'changed_before_copy':
            assert not dst.exists()
            src.write_bytes(first)
            assert stage(src,root,want) == dst
            dst.write_bytes(second)
    assert dst.read_bytes() == second
