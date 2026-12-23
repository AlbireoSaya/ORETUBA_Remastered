"""Exercise fail-closed trial admission using synthetic metadata only."""
import copy
from supplemental import approved,trial_entries


def main():
    key='h:fixture'
    base=dict(key=key,kind='cg',path='dummy/example.png',sha256='a'*64,
              bytes=123,width=16,height=12,review=False,preview_ok=True)
    row=dict(id='cg:fixture',file=base['path'],sha256=base['sha256'],bytes=123,size=[16,12])
    visual=dict(base,age_gate='all_ages',age_evidence={'scene':'test'},reason='fixture',evidence=['fixture'])
    signed=dict(base,trial_cg_admitted=True,trial_excluded=False)
    whitelist={key:base}
    assert approved(row,{key:visual},trial_entries({key:signed},whitelist))
    assert approved(row,{key:visual},trial_entries({key:copy.deepcopy(base)},whitelist,True))
    negative=0
    changes=[('trial_cg_admitted',False),('trial_cg_admitted',1),('trial_cg_admitted',None),
             ('trial_excluded',True),('trial_excluded',0),('trial_excluded',None),
             ('preview_ok',False),('review',True),('kind','cutin'),('path','other.png'),
             ('sha256','b'*64),('bytes',124),('width',32),('key','h:unreviewed')]
    for field,value in changes:
        candidate=dict(signed)
        if value is None:
            del candidate[field]
        else:
            candidate[field]=value
        assert not approved(row,{key:visual},{key:candidate}),(field,value)
        try:
            trial_entries({key:candidate},whitelist)
        except (AssertionError,KeyError):
            negative+=1
        else:
            raise AssertionError(('library accepted',field,value))
    for field,value in [('trial_excluded',True),('age_gate','unknown'),('age_evidence',{}),
                        ('evidence',[]),('kind','background'),('reason',''),('review',True),
                        ('key','h:unknown'),('preview_ok',1)]:
        assert not approved(row,{key:dict(visual,**{field:value})},{key:signed}),(field,value)
        negative+=1
    # An identical file at another key must not inherit the first key's approval.
    alias='h:alias'
    other=dict(signed,key=alias,trial_cg_admitted=False,trial_excluded=True)
    entries=trial_entries({key:signed,alias:other},whitelist)
    other_row=dict(row,id='cg:alias')
    assert not approved(other_row,{alias:dict(visual,key=alias)},entries)
    assert not approved(row,{key:visual},{})
    assert not approved(row,{},{key:signed})
    print('passed: 2 controls and',negative+3,'denied metadata cases')


if __name__=='__main__':
    assert __debug__
    main()

