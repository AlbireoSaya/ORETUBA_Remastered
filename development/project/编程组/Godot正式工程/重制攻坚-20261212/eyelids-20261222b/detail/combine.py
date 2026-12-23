"""Separate the two producers' insertions before the soft outline limit."""
from edge import EDGE,edge_rows,balanced,ALLOW,LIMIT,ATLAS,NIB,BRIDGE,RETURN,insert
from points import publish

CHECK=' if(!high_tip && (y<min(top-1.82*w,meet-w) || y>max(low+2.3*w,meet+w))) {return source;}'

def combined():
    edits=edge_rows()
    guard=next(e for e in edits if e['before']==LIMIT)
    guard['before']=CHECK
    guard['after']=ALLOW.strip('\n')+'\n'+CHECK
    return edits

if __name__=='__main__':
    publish('r07',combined(),balanced(EDGE))
