"""Measure opaque content bounds on captured game windows. Does not modify the images."""
import argparse
from PIL import Image
from r40paths import RUNS, digest, emit, name

def bounds(file):
    with Image.open(file) as raw:
        img=raw.convert('RGB')
        w,h=img.size
        point=img.load()
        body=range(h//14,3*h//5,max(1,h//100))
        rows=range(h//14,13*h//14,max(1,h//80))
        def scan(cols,sample):
            for x in cols:
                n=0
                for y in sample:
                    if max(point[x,y])>14:
                        n+=1
                        if n>=4:
                            return x
            return -1
        def pair(sample):
            left=scan(range(w),sample)
            right=w-1-scan(range(w-1,-1,-1),sample)
            return [left,right]
        inner=pair(body)
        overall=pair(rows)
        target=max(0,round((w-h*4/3)/2))
        return {'size':[w,h],'expected_padding':target,'top_bounds':inner,'frame_bounds':overall,
                'top_asymmetry':abs(inner[0]-inner[1]),'frame_asymmetry':abs(overall[0]-overall[1]),
                'sha256':digest(file)}

def measure(tags):
    summary={}
    for tag in sorted(tags):
        root=RUNS/name(tag)
        assert root.resolve(strict=True)==root and (root/'terminal.json').exists()
        for file in sorted(root.glob('*.jpg')):
            row=bounds(file)
            summary[tag+'/'+file.name]=row
            if max(row['top_asymmetry'],row['frame_asymmetry'])>20:
                print(tag,file.name,row['size'],row['top_bounds'],row['frame_bounds'])
    print('Measured',len(summary))
    return summary

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('report')
    cli.add_argument('tags',nargs='+')
    args=cli.parse_args()
    emit(RUNS/(name(args.report)+'-framing.json'),measure(args.tags))

