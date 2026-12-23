"""Use non-shadowing names in the cumulative fragment sent for the third run."""
import re

from occlusion import ASU08, revised, emit


def changes():
    rows = revised()
    for row in rows:
        if ASU08 in row['after']:
            row['after'] = row['after'].replace(ASU08, re.sub(r'\bt\b','along_tip',ASU08))
    return rows


if __name__ == '__main__':
    emit('r04',changes())
