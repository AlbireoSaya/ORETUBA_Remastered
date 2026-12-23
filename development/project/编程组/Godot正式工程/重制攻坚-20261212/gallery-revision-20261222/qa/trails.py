"""Only these all-ages, chapter-selected public paths can be run with in-game fast-forward."""
from win_e import checked,APP,read,need
def trail(chosen):
    if chosen==[1111,1134]:
        spec=dict(index=2,start='p03_01a.sob',scene='p03_01d.sob',pace=14364,shake=True,limit=240000,
                  sites={'14848':'p03_01d.sob:14756','17056':'p03_01d.sob:16908'},exits=[16376,18420])
        location='stage-work/p02-p04-next/'
        program='8eee08ecebb7e794fd3bd6aefb7fe032d2bed15ec48daa400b66f8133babff94'
        script='5403d264a4b0995ca14004a3dc72b3f4e4597d9a57e6d62627f1a3f37e3aebb9'
    elif chosen==[652]:
        checked(APP/'prelude-source/integration/full-pack/scenes/03_03a.sob.json','94de9a14481b4db8338c3b98206a89084964ce651761bd76f8afa8bce8fb0a31')
        spec=dict(index=4,start='03_01a.sob',scene='03_03b.sob',pace=0,shake=False,limit=360000,
                  sites={'232':'03_03b.sob:104','1124':'03_03b.sob:1028'},exits=[448,2156])
        location='art-work/chapter03-stage-next/'
        program='04eccb0aa1a902edef728f3ec2bc503665455e461f9efc89335ad500b686608d'
        script='1563cb8dfe58656a6b875e931b8335e8eafe97ac59854babfeb38ce51af41241'
    elif chosen==[1134]:
        spec=dict(index=5,start='p04_01a.sob',scene='p04_01c.sob',pace=10688,shake=False,limit=240000,
                  sites={'11184':'p04_01c.sob:11092'},exits=[11604])
        location='stage-work/p04-trans69-next/'
        program='ec1b033354beb6dac4be81f695d1103b389b702b083f4e7f812a930b7f4ce08a'
        script='bd3cd72bf660bde40cd5ca3d8586e990e5ea89cc1884a799e728623099b574dc'
    else:raise ValueError(chosen)
    root=APP/'prelude-source'
    checked(APP/'formal_data/prelude-chapters/chapter-tail-routes-r01.json','d2be0fc8e596c503dedb550582b4ca579d5be5649ef672bccb4244b6ccb6e0b7')
    checked(root/'integration/full-pack/scenes'/(spec['scene']+'.json'),script)
    data=read(checked(root/location/(spec['scene'][:-4]+'-stage-program.json'),program))
    need(data['scene']==spec['scene'],'stage scene')
    return spec|dict(hash=data['source_sha256'],program=program,script=script)
