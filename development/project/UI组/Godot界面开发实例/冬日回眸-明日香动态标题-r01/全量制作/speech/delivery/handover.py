"""Transactional activation inside the approved installation root, with the PCK as commit point."""
import hashlib
import json
import os
import stat
import sys
import uuid
from pathlib import Path

if sys.flags.optimize:
    raise RuntimeError("Activation requires Python assertions")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(data):
    return (json.dumps(data,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode('utf8')

def observed(file):
    assert file.resolve()==file and not file.is_symlink(),file
    if not os.path.lexists(file):
        return None
    item=file.stat()
    assert stat.S_ISREG(item.st_mode) and item.st_nlink==1,file
    with file.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def publish_new(data,file):
    assert file.resolve()==file and not os.path.lexists(file),file
    with file.open('xb') as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    assert observed(file)==digest(data)

def identity(file):
    st=file.stat()
    assert st.st_ino
    return [st.st_dev,st.st_ino]

def rename_new(src,dst):
    # Windows rename rejects pre-existing targets, including foreign evidence.
    assert os.name=='nt' and not os.path.lexists(dst),dst
    os.rename(src,dst)

def replace_checked(src,dst,prior):
    assert observed(dst)==prior,dst
    if prior is None:
        rename_new(src,dst)
    else:
        os.replace(src,dst)

def apply_update(root,description,edits,pack,package,before,after,preflight,ready,finish,failpoint=lambda _:None):
    """Resume the signed update after an interruption. Each edit is (target,old bytes or None,new bytes)."""
    assert root.resolve()==root and root.parent.is_dir()
    assert before!=after and len(set(p for p,_,_ in edits))==len(edits)
    assert all(p.resolve()==p and p.parent.is_dir() and p not in (pack,package) for p,_,_ in edits)
    assert all(x.resolve()==x for x in (pack,package))
    assert len({os.path.splitdrive(str(p))[0] for p in [root,pack,package]+[x[0] for x in edits]})==1
    rows=[dict(target=str(p),prior=None if old is None else digest(old),new=digest(new)) for p,old,new in edits]
    assert all(v['prior']!=v['new'] for v in rows)
    plan=dict(description=description,edits=rows,package=str(package),pack=str(pack),before=before,after=after)
    def check(applied):
        for i,(dest,_,_) in enumerate(edits):
            assert observed(dest)==rows[i]['new' if applied else 'prior'],dest
        assert observed(pack)==(after if applied else before)
        assert observed(package)==(None if applied else after)
    def reconcile(journal):
        assert journal.resolve()==journal and observed(journal)
        state=json.loads(journal.read_bytes())
        assert state['plan']==plan and len(state['identities'])==len(edits)
        if observed(pack)==after:
            check(True)
            assert identity(pack)==state['pack_identity']
            assert [identity(p) for p,_,_ in edits]==state['identities']
            finish()
            return True
        assert observed(pack)==before and observed(package)==after
        assert identity(package)==state['pack_identity']
        # Walk the live bytes. No dependency on an in-memory list of completed moves.
        for i in reversed(range(len(edits))):
            dest=edits[i][0]
            current=observed(dest)
            prior=rows[i]['prior']
            if current==prior:
                continue
            assert current==rows[i]['new'] and identity(dest)==state['identities'][i],dest
            if prior is None:
                rename_new(dest,journal.parent/f'withdrawn-{i}')
            else:
                rollback=journal.parent/f'old-{i}'
                assert observed(rollback)==prior
                replace_checked(rollback,dest,current)
        check(False)
        rename_new(journal,journal.parent/'recovered.json')
        return False

    pending=list(root.glob('*/ready.json'))
    assert len(pending)<=1
    if pending and reconcile(pending[0]):
        return 'already-active'
    check(False)
    preflight()
    path=root/uuid.uuid4().hex
    path.mkdir(parents=True)
    new=[]
    for i,(dest,old,data) in enumerate(edits):
        stage=path/f'new-{i}'
        publish_new(data,stage)
        new.append(stage)
        if old is not None:
            publish_new(old,path/f'old-{i}')
    ids=[identity(file) for file in new]
    pack_id=identity(package)
    publish_new(encode(dict(plan=plan,identities=ids,pack_identity=pack_id)),path/'preparing.json')
    check(False)
    journal=path/'ready.json'
    rename_new(path/'preparing.json',journal)
    try:
        for i,(dest,_,_) in enumerate(edits):
            src=new[i]
            assert observed(src)==rows[i]['new'] and identity(src)==ids[i]
            replace_checked(src,dest,rows[i]['prior'])
            failpoint(i)
        # The receipt and freeze file are already in place before the final rename.
        for i,(dest,_,_) in enumerate(edits):
            assert observed(dest)==rows[i]['new'] and identity(dest)==ids[i]
        assert observed(package)==after and observed(pack)==before
        ready()
        failpoint('validated')
        assert observed(package)==after and identity(package)==pack_id
        replace_checked(package,pack,before)
        failpoint('package')
        check(True)
        assert identity(pack)==pack_id
        finish()
    except BaseException:
        reconcile(journal)
        raise
    return 'activated'

