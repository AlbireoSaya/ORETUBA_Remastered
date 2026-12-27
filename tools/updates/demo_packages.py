"""Create two tiny signed sample packages. The one-time signing key never leaves memory."""
import argparse
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import update_bundle as bundle


def create(folder):
    folder.mkdir(mode=0o700, parents=True)
    signing = Ed25519PrivateKey.generate()
    public = folder / 'demo-public.pem'
    public.write_bytes(signing.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
    with tempfile.TemporaryDirectory() as temp:
        for build in (1, 2):
            source = Path(temp) / str(build)
            text = source / 'formal_data/text'
            text.mkdir(parents=True)
            (text / 'welcome.txt').write_text(f'演示数据版本 {build}\n', encoding='utf-8')
            (text / 'common.txt').write_bytes(b'An unchanged sample file.\n')
            delta = (Path(temp) / '1', 1) if build == 2 else (None, None)
            bundle.pack(source, folder / f'Wingless-demo-{build}.zip', signing, 'all', build, *delta)
    return public


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='new demo directory')
    print('Demo packages created. Public key:', create(parser.parse_args().folder))
