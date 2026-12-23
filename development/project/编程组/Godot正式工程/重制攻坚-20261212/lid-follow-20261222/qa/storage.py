"""Report the task-owned file footprint without visiting media junctions or the player's profile."""
from pathlib import Path
from collections import Counter
import os,stat,shutil
T=Path('E:/Wingless-LidFollow-20261222')
P=Path(__file__).resolve().parents[1]
def inventory(root,seen):
    logical=entries=unique_bytes=files=links=0
    stack=[root]
    while stack:
        folder=stack.pop()
        if folder.resolve(strict=True)!=folder or folder.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise RuntimeError(str(folder))
        for p in folder.iterdir():
            st=p.lstat()
            if st.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                links+=1
            elif stat.S_ISDIR(st.st_mode):
                stack.append(p)
            elif stat.S_ISREG(st.st_mode):
                key=(st.st_dev,st.st_ino)
                logical+=st.st_size;entries+=1
                if key not in seen:
                    seen.add(key);unique_bytes+=st.st_size;files+=1
    return dict(bytes=unique_bytes,files=files,entries=entries,logical=logical,links=links)
if __name__=='__main__':
    seen=set()
    print('existing runtime and reference only')
    for root in (T/'qa/runtime',T/'release/rev00'):
        print(root,inventory(root,seen))
    print('additional data (one count per volume and file identity, allocation rounding excluded)')
    for root in (T/'release',T/'qa',P/'qa',P/'release'):
        print(root.drive,root.name,inventory(root,seen))
    print('free',T.drive,shutil.disk_usage(T).free,P.drive,shutil.disk_usage(P).free)
