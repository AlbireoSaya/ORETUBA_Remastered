"""Read-only validation of replay identities, route coverage and Godot return receipts."""
from pathlib import Path
import hashlib
import json
import struct
import sys
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'Galgame.md').is_file())
T = ROOT / '临时/翼重制攻坚-20261212'
PROJECT = T / 'D4/pack/r05/project'
SOURCE = ROOT / '工程/我们没有翅膀/解包/SCRIPT'
DATA = Path('E:/Wingless-20261213-HF2/formal_data')
EXEC = DATA / '执行稿/r07'
OUT = T / 'E5/catalog'
CODE = HERE.parent / 'project/formal/gallery_catalog.gd'
CODA = 's03_24.sob'


def load(path):
    return json.loads(path.read_text('utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def words(binary, at, n=1):
    return struct.unpack_from('<' + 'I' * n, binary, at)


def sob(name):
    data = (SOURCE / name).read_bytes()
    assert data[:4] == b'SOB0'
    return data[16 + words(data, 4)[0]:]


def check():
    gallery = sob('gallery.sob')
    script = PROJECT / 'formal/ot_gallery_replay_table.gd'
    table = json.loads(script.read_text('utf-8').split('const TABLE := ')[1])
    assert len(table) == 14
    catalog = DATA / 'gallery-catalog/index.json'
    rating = load(DATA / 'age-rating-r01.json')
    old = load(catalog)
    assert sha(catalog) == rating['gallery_catalog_sha256'] and sha(catalog) in CODE.read_text('utf-8')
    assert len(old['recalls']) == 26 and rating['all_ages_recall_entries'] == []
    assert set(rating['recall_entries']) == {r['id'] for r in old['recalls']}
    assert 'OT:' + CODA not in rating['scenes']
    entries = {r['scene']: r for r in load(EXEC / 'manifest.json')['scenes'] if r['source'] == 'OT'}
    prefix = {item['scene']: item for item in load(DATA / 'replay-prefix-plan.candidate.json')['rows']}
    assert len(prefix) == 4
    checked = []
    for i, slot in enumerate(table):
        name = slot['scene']
        gate = [slot['page'],slot['index'],slot['H699_action']]
        assert gate == [i//12, i%12, 19 + i%12] and slot['admitted']
        assert slot['target'].lower() + '.sob' == name
        start = slot['source_string_pc']
        assert gallery[start:].split(b'\0',1)[0].decode('ascii') == slot['target']
        assert words(gallery,slot['name_write_pc'],2) == (31, 25626392+start)
        assert words(gallery,slot['G_flag_read_pc'],2) == (32, (25300416 if slot['G_flag'] < 512 else 25302472) + slot['G_flag']*128)
        op, address = words(gallery,slot['object_registration_call']-8,2)
        assert op == 8
        original_image = gallery[address-25626392:].split(b'\0',1)[0].decode('ascii')
        assert sha(SOURCE / name) == slot['child_source_sha256']
        child = sob(name)
        for pc, expected in slot['entry']['initial_native_slice'] + slot['return']['source_slice']:
            assert list(words(child, pc, len(expected))) == expected
        assert words(child, slot['return']['ret_pc'])[0] == 1
        scene = EXEC / entries[name]['file']
        assert sha(scene) == entries[name]['sha256'] == slot['scene_sha256']
        row = load(scene)
        assert row['entry'] == slot['entry']['baseline_entry']
        ids = [step['id'] for step in row['steps']]
        assert ids.index(slot['entry']['first_line']) < ids.index(slot['return']['last_line']) < ids.index(slot['return']['terminal_step'])
        if slot['entry']['mode']=='source_replay_prefix_candidate':
            assert prefix[name]['source_sha256'] == slot['child_source_sha256']
        if name != CODA:
            card = old['recalls'][i]
            assert card['scene'] == name and card['title_gate'] == gate and card['gates'] == [['ot_flags',slot['G_flag']]]
            assert card['start'] == slot['entry']['entry_pc'] and card['return_site'] == slot['return']['ret_pc'] and card['first_line'] == slot['entry']['first_line']
            image = card['image']
        else:
            assert i == 13 and original_image == 'BG70' and slot['G_flag'] == 681
            donor, = [r for r in old['pictures'] if r['kind']=='background' and r['label']==original_image and 'OT:'+CODA in r['visits']]
            assert donor['id'] in rating['all_ages_gallery_entries']
            image = donor['image']
            variants = row['steps'][ids.index(slot['return']['terminal_step'])]['args']['variants']
            normal, replay = variants
            assert normal['when'] == {'global':892,'op':'eq','value':0} and normal['writes'] == [{'index':681,'slot':0,'offset':5728,'value':1}]
            assert replay['when'] == {'global':892,'op':'ne','value':0} and replay['writes']==[] and replay['ret']==5724 and replay['parent']['offset']==1364
        assert sha(DATA / image['file']) == image['sha256']
        checked.append(dict(scene=name, gate=gate, flag=slot['G_flag'], entry=slot['entry']['entry_pc'], ret=slot['return']['ret_pc'], first=slot['entry']['first_line'], last=slot['return']['last_line'], source_sha256=slot['child_source_sha256'], product_image=image['sha256'], original_image=original_image))
    title = load(DATA / 'manuscript-r01/chapters.json')['scenes']['OT'][CODA]['title']
    assert title == '幕间～奈落往事～'
    files = [SOURCE / 'gallery.sob', script, catalog, DATA / 'age-rating-r01.json', CODE, HERE / 'verify.gd']
    return {'files':{f.name:sha(f) for f in files},'title':title,'old_recall_count':26,'new_recall_count':27,'verified':checked}


def attest(result, folder):
    test = OUT / 'light' / folder
    runs = load(test / 'inputs.json')
    assert runs['project']['formal/gallery_catalog.gd'].lower() == sha(CODE)
    stream = (test / 'test.log').read_text('utf-8')
    assert 'ERROR:' not in stream and 'CHECK FAILED' not in stream
    summary, = [json.loads(line[8:]) for line in stream.splitlines() if line.startswith('CATALOG ')]
    assert not summary['failures'] and all(summary['checks'].values()) and len(summary['play'])==14
    for i, item in enumerate(result['verified']):
        case = summary['play'][item['scene']]
        assert case['first']==item['first'] and case['last']==item['last'] and case['slot']==item['gate']
        assert case['receipt']['status']=='ended' and case['receipt']['args']['ret_pc']==item['ret'] and case['receipt']['args']['parent_resume']==1364
        assert case['profile_equal'] and case['page']==(2 if i==13 else i//9) and case['picked']=='recall:OT:'+item['scene']
        item['lines']=case['lines']
    warnings = Counter()
    for line in stream.splitlines():
        if line.startswith('WARNING: 正式演出取件 '):
            event=json.loads(line[line.index('{'):])
            warnings[event['reason']]+=1
    result['headless']={'folder':folder, 'log_sha256':sha(test / 'test.log'), 'checks':len(summary['checks']), 'lines':sum(c['lines'] for c in summary['play'].values()), 'playback_warnings':dict(warnings)}


if __name__=='__main__':
    data=check()
    if len(sys.argv)==2:
        attest(data,sys.argv[1])
    print('Verified',len(data['verified']),'slots',data.get('headless',{}))
    path=OUT / ('validated-'+sys.argv[1]+'.json' if len(sys.argv)==2 else 'source-r01.json')
    if path.exists():
        assert load(path)==data, "Existing evidence and current inputs differ"
    else:
        with path.open('x',encoding='utf-8') as f:
            json.dump(data,f,indent=2,ensure_ascii=False)
