"""Create one demo project on a disposable localhost Label Studio server."""
import getpass
import json
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request

base = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'baseline'))
import checks

def replay(api):
    if not __debug__:
        sys.exit("Enable assertions")
    image = base/'private/148.jpg'
    digest = checks.sha(image.read_bytes())
    if digest != '54c3a8026f2741dbf477247e0be198dc00d96a07090814059237ece772a8e466':
        sys.exit('Study photo checksum mismatch')
    p = checks.source_functions(base.parents[1],'meta')
    root = base/'runs/live'
    root.mkdir(exist_ok=True,parents=True)
    run = Path(tempfile.mkdtemp(dir=root))
    src = run/'source'
    src.mkdir()
    shutil.copyfile(image,src/'148.jpg')
    p.IMAGES_DIR = str(src)
    p.ANNOT_READY_DIR = str(run/'annot_ready')
    p.STATE_PATH = run/'state.json'
    p.GLOBAL_TAGS_NESTED = p.build_nested_taxonomy(sorted([
        'Demonstration/Scene/Outdoor','Demonstration/Subject/People',
        'Demonstration/Subject/Clothing']))
    config = '<View><Image name="image" value="$image"/><Taxonomy name="tags" toName="image" value="$tagsNested" showFullPath="true"/></View>'
    pid = api('/api/projects',dict(title='DE4DS metadata revisions',label_config=config))['id']
    print('Project',pid,'storage path',p.ANNOT_READY_DIR)
    def tasks():
        data=api(f'/api/tasks?project={pid}&page_size=100')
        return data if isinstance(data,list) else data['tasks']
    def build(path,**kwargs):
        relative=Path(path).resolve().relative_to(root).as_posix()
        return {'data':{'image':'http://127.0.0.1:8098/data/local-files/?d='+relative}}
    p.build_task_from_local_image=build
    p.get_existing_hashes=lambda *args: {t['data']['sha256'] for t in tasks()}
    p.import_tasks=lambda batch,project_id: api(f'/api/projects/{pid}/import',batch)
    keys=set()
    for i,n in enumerate([1,2,3,3],1):
        xmp=base/f'results/label_studio/revision-{n}.xmp'
        if i<4:
            shutil.copyfile(xmp,src/'148.jpg.xmp')
        keys.add(checks.revision(image.read_bytes(),xmp.read_bytes())[2])
        p.run_once()
        rows=tasks()
        (run/f'pass{i}.json').write_text(json.dumps(rows,indent=2))
        assert len(rows)==n and {t['data']['sha256'] for t in rows}==keys
        assert all(t['data']['image_sha256']==digest for t in rows)
        print('Pass',i,'tasks',len(rows))

if __name__=='__main__':
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):
            return None
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    headers={'Content-Type':'application/json'}
    def request(path,payload=None):
        body=None if payload is None else json.dumps(payload).encode()
        req=urllib.request.Request('http://127.0.0.1:8098'+path,body,headers)
        with client.open(req,timeout=30) as res:
            return json.load(res)
    access=request('/api/token/refresh',{'refresh':getpass.getpass('Local personal access token: ')})['access']
    headers['Authorization']='Bearer '+access
    replay(request)
