"""Small synthetic transaction, scope and validation negatives. Never mutate a game root."""
from pathlib import Path
import contextlib,io,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gallery as g
from gallery import pub, h, f, EXE, PACK, DOC, OUT, require, facts, verify_links
def refuses(job):
    try:job()
    except (ValueError,AssertionError,OSError):return
    raise RuntimeError('negative not rejected')
def trial(root):
    game=root/'host'; src=root/'source'; game.mkdir(); src.mkdir()
    assert game!=g.GAME and game.is_relative_to(OUT) and root.resolve()==root
    for key in (PACK,DOC,EXE,'other'):
        f.emit(game/key,('original'+key).encode())
    for key in (PACK,DOC):
        f.emit(src/key,('updated'+key).encode())
    def observe(folder,exe=None):
        return {k.name:(exe if k.name==EXE and exe else facts(k)) for k in folder.iterdir()}
    before=observe(game)
    after=before|observe(src)
    def switch(label,current,target,folder,stop=''):
        tx=root/label
        tx.mkdir()
        def interrupt(key):
            if key==stop:raise ValueError('synthetic failure')
        with pub.locked(game/EXE,before[EXE]) as exe:
            refuses(lambda:pub.exclusive_or_absent(game/EXE,before[EXE]))
            pub.transition(game,current,target,{k:folder/k for k in (PACK,DOC)},[DOC,PACK],tx,exe,inspect=observe,inject=interrupt)
    for i,key in enumerate((DOC,PACK)):
        label='fault'+str(i)
        refuses(lambda:switch(label,before,after,src,key))
        require((root/label/'reverted.json').is_file() and observe(game)==before,'incomplete reversal')
    switch('install',before,after,src)
    require(observe(game)==after,'wrong trial install')
    switch('rollback',after,before,root/'install/prior')
    require(observe(game)==before,'rollback drift')
    pub.assert_state(before|{DOC:after[DOC]},before,after,'recover')
    refuses(lambda:pub.assert_state(before|{EXE:{}},before,after,'recover'))
def main():
    prior,old=h.source()
    for keys in (set(),g.HOTFILES|{'bad.gd'},g.HOTFILES|{g.LINKS},g.UI|g.MAPPING):
        refuses(lambda:g.scope('preview01',keys,old))
    refuses(lambda:g.scope('gallery01',g.HOTFILES|g.UI,old))
    spec,replacements,guide=g.create('preview01',[],[],old)
    blob=g.pk.encode(prior,old|replacements)
    checked=g.validate(prior,old,blob,g.pk.parse(blob),spec)
    require(checked['pck']=='8d7a44ba82367cedacd5f68d5e8ee611d1518475e98e8428c7f588206611a891' and checked['unchanged']==779,'hotfix replay')
    refuses(lambda:g.validate(prior,old,blob,old|replacements|{'project.binary':b'changed'},spec))
    refuses(lambda:verify_links(old,old|{g.LINKS:b'{}'}))
    with tempfile.TemporaryDirectory(prefix='test-',dir=OUT) as path:
        trial(Path(path))
    print('OK hotfix byte replay, off-scope and partial module rejection, exclusive lock, failures after each of two writes, install and rollback on toy files, mixed-version guards')
if __name__=='__main__':main()
