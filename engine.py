import gc, os, json, http.client
from urllib.parse import urlsplit

bits=[1<<(i+(i//4+1)//2) for i in range(32)]
board=sum(bits)
home=sum(bits[:4])
crown=sum(bits[-4:])
corner=sum(bits[i] for i in (3,7,24,28))
name={chr(97+2*(i%4)+i//4%2)+str(i//4+1):b for i,b in enumerate(bits)}
rev=dict(zip(bits,bits[::-1]))
near={b:sum(c for j,c in enumerate(bits) if max(abs(i//4-j//4),abs(i%4*2+i//4%2-j%4*2-j//4%2))<=3) for i,b in enumerate(bits)}
jumps={}
for b in bits:
    for s,dirs in enumerate(((4,5),(-4,-5),(4,5,-4,-5))):
        jumps[b,s]=[]
        for d in dirs:
            i=b.bit_length()-1+d
            if min(i,i+d)>=0 and board&(1<<i) and board&(1<<(i+d)):
                jumps[b,s].append((1<<i,1<<(i+d)))

def moves(u,v,k,s,quiet=True):
    empty=board^(u|v)
    front=u&k if s else u
    back=u if s else u&k
    active=front&((v&(empty>>4))>>4|(v&(empty>>5))>>5)|back&((v&(empty<<4))<<4|(v&(empty<<5))<<5)
    out=[]
    far=home if s else crown
    def jump(u,v,k,b):
        extended=False
        for over,to in jumps[b,2 if b&k else s]:
            if v&over and not (u|v)&to:
                extended=True
                a=u^b^to
                c=k&~(b|over)
                if not k&b and to&far:
                    out.append((v^over,a,c|to))
                else:
                    jump(a,v^over,c|(to if k&b else 0),to)
        if not extended:out.append((v,u,k))
    if active:
        while active:
            b=active&-active
            active^=b
            jump(u,v,k,b)
        return out,True
    if quiet:
        for dest,d in (((front<<4)&empty,4),((front<<5)&empty,5),((back>>4)&empty,-4),((back>>5)&empty,-5)):
            while dest:
                to=dest&-dest
                dest^=to
                b=to>>d if d>0 else to<<-d
                out.append((v,u^b^to,(k&~b)|(to if b&k or to&far else 0)))
    return out,False

def decode(text):
    cells,side,q=text.split()
    def mask(chars):return sum(b for b,c in zip(bits,cells) if c in chars)
    b,w,k=mask('bB'),mask('wW'),mask('BW')
    return ((b,w,k) if side=='b' else (w,b,k)),int(side=='w'),int(q)

def apply(pos,s,move):
    u,v,k=pos
    path=[name[move[i:i+2]] for i in range(0,len(move),2)]
    for a,b in zip(path,path[1:]):
        d=b.bit_length()-a.bit_length()
        if abs(d)>5:
            over=1<<(a.bit_length()-1+d//2)
            v&=~over
            k&=~over
    a,b=path[0],path[-1]
    return v,u^a^b,(k&~a)|(b if a&k or b&(home if s else crown) else 0)

man=[96,111,112,108,98,109,106,103,99,99,102,101,96,97,95,104,102,97,90,99,97,95,91,99,100,100,99,97,98,98,98,98]
king=[150,147,149,157,144,149,149,152,146,154,151,155,146,156,156,150,149,154,155,150,154,153,150,142,152,152,150,145,148,150,144,141]
def table(weights):
    values=dict(zip(bits,weights))
    halves=[]
    for start in (0,18):
        row=[0]
        for i in range(start,start+18):
            w=values.get(1<<i,0)
            row += [x+w for x in row]
        halves.append(row)
    return halves
pawn=[table(man),table(man[::-1])]
royal=[table(king),table(king[::-1])]
def evaluate(u,v,k,s,q):
    uk,tk=u&k,v&k
    um,tm=u^uk,v^tk
    def score(m,k,s):
        a,b=pawn[s]
        c,d=royal[s]
        return a[m&262143]+b[m>>18]+c[k&262143]+d[k>>18]
    value=score(um,uk,s)-score(tm,tk,1-s)
    b,w,bk,wk=(tm,um,tk,uk) if s else (um,tm,uk,tk)
    e=board^(u|v)
    free=(e>>4)|(e>>5)|(e<<4)|(e<<5)
    top=e&crown
    bottom=e&home
    up=(top>>4)|(top>>5)
    down=(bottom<<4)|(bottom<<5)
    a,f=up&e,down&e
    def diff(x,y):return x.bit_count()-y.bit_count()
    n=(u|v).bit_count()
    structure=-diff(b&((b<<4)|(b<<5)),w&((w>>4)|(w>>5)))
    structure-=26*diff(bk&free,wk&free)
    structure+=11*diff(b&((a>>4)|(a>>5)),w&((f<<4)|(f<<5)))
    structure+=23*diff(b&up,w&down)+8*diff(bk&corner,wk&corner)
    structure-=3*diff(b|bk,w|wk)*(24-n)
    value+=-structure if s else structure
    if n<=6:
        if tk==v and v.bit_count()==1:value+=(uk&near[v]).bit_count()-22*bool(v&corner)
        if uk==u and u.bit_count()==1:value-=(tk&near[u]).bit_count()-22*bool(u&corner)
    return value if q<=12 else value*(62-q)//50

db={}
def flip(m):
    a=0
    while m:
        b=m&-m
        a|=rev[b]
        m^=b
    return a
def small(u,v,k):
    return (u|v).bit_count()<=3 or (u|v)==k and u.bit_count()==v.bit_count()==2
def probe(u,v,k,s,q):
    if (u|v).bit_count()==3 and (v if s else u).bit_count()==1:
        u,v,k,s=flip(u),flip(v),flip(k),1-s
    if (u|v)==k and u.bit_count()==v.bit_count()==2:s=0
    x=db.get((u,v,k,s),0)
    return x if abs(x)>60+q else 0
def positions(n):
    for i,a in enumerate(bits):
        for b in ([0] if n==2 else bits[:i]):
            u=a|b
            for j,c in enumerate(bits):
                if u&c:continue
                if n==4:
                    for d in bits[:j]:
                        if not d&u:yield u,c|d,u|c|d,0
                else:
                    for uk in ((0,u) if not b else (0,a,b,u)):
                        if (u^uk)&crown:continue
                        for vk in (0,c):
                            if (c^vk)&home:continue
                            yield u,c,uk|vk,0
                            yield c,u,uk|vk,1
def retro(n):
    front={}
    parent={}
    degree={}
    for key in positions(n):
        u,v,k,s=key
        ch,cap=moves(*key)
        if not ch:front[key]=-100
        elif cap:
            x=max(1 if not a else -probe(a,b,c,1-s,0) for a,b,c in ch)
            if x:front[key]=100 if x>0 else -100
        else:
            degree[key]=len(ch)
            for p in ch:parent.setdefault((*p,0 if n==4 else 1-s),[]).append(key)
    db.update(front)
    for d in range(1,40):
        new={}
        for kid,val in front.items():
            for key in parent.pop(kid,()):
                if key not in degree:continue
                if val<0:new[key]=100-d
                else:
                    degree[key]-=1
                    if degree[key]:continue
                    new[key]=d-100
                del degree[key]
        if not new:break
        db.update(new)
        front=new

class Limit(Exception):pass
tt={}
history={}
seen={}
killer=[None]*128
def search(u,v,k,s,q,d,a,b,p):
    global nodes
    nodes+=1
    if nodes>budget:raise Limit
    if q>=40:return 0
    if not u:return p-29000
    if not v:return 29000-p
    left=remaining-p
    if left<=0:return 0 if moves(u,v,k,s)[0] else p-29000
    if left>=120 and small(u,v,k):
        x=probe(u,v,k,s,q)
        return x+22000-p if x>0 else x-22000+p if x<0 else 0
    key=(u,v,k,s) if left>=120 else (u,v,k,s,left)
    old=tt.get(key)
    preferred=None
    if old:
        depth,x,flag,preferred,count=old
        if depth>=d and (count==q or abs(x)<20000 and max(q,count)+d+4<35):
            if flag==0 or flag>0 and x>=b or flag<0 and x<=a:return x
    ch,cap=moves(u,v,k,s,d>0)
    if not ch:
        e=board^(u|v)
        f=u&k if s else u
        g=u if s else u&k
        if d>0 or not e&((f<<4)|(f<<5)|(g>>4)|(g>>5)):return p-29000
        return evaluate(u,v,k,s,q)
    if not cap and d<=3 and b==a+1 and (u|v).bit_count()>8:
        x=evaluate(u,v,k,s,q)
        if x>=b+65*d:return x
    if len(ch)>1:
        if cap:ch.sort(key=lambda pos:pos[0].bit_count())
        elif d>1:ch.sort(key=lambda pos:(u^pos[1]==killer[p],history.get(u^pos[1],0)),reverse=True)
        if preferred in ch:
            i=ch.index(preferred)
            ch[i],ch[0]=ch[0],ch[i]
    nd=d if len(ch)==1 and p<24 else max(0,d-1)
    nq=0 if cap else q+1
    original=a
    best=-32000
    for i,pos in enumerate(ch):
        if not i:x=-search(*pos,1-s,nq,nd,-b,-a,p+1)
        else:
            cut=1+int(i>=7 and d>=6) if i>=3 and d>=3 and not cap else 0
            x=-search(*pos,1-s,nq,max(0,nd-cut),-a-1,-a,p+1)
            if x>a and (cut or x<b):x=-search(*pos,1-s,nq,nd,-b,-a,p+1)
        if p==0 and -20<x<20000:x-=min(16,6*seen.get(pos,0))
        if x>best:best,preferred=x,pos
        if x>a:
            a=x
            if a>=b:
                if not cap:
                    move=u^pos[1]
                    killer[p]=move
                    history[move]=history.get(move,0)+d*d
                break
    if d>0 or cap:tt[key]=d,best,1 if best>=b else -1 if best<=original else 0,preferred,q
    return best

def choose(g):
    global nodes,budget,spent,remaining
    pos,s,q=decode(g['position'])
    legal=g['legal_moves']
    options={apply(pos,s,m):m for m in reversed(legal)}
    stage=g['plies']
    remaining=400-stage
    nodes=0
    budget=28000 if stage<45 else 19000 if stage<80 else 10000
    if spent>700000:budget=min(budget,7000 if spent<900000 else 2400)
    best=next(iter(options))
    if len(legal)>1:
        if remaining>=121 and small(*pos):
            def rate(child):
                count=0 if child[0]!=pos[1] else q+1
                x=-search(*child,1-s,count,0,-32000,32000,1)
                errors=0
                if not x and count<40:
                    replies,cap=moves(*child,1-s)
                    errors=100*sum(search(*z,s,0 if cap else count+1,0,-32000,32000,2)>0 for z in replies)//max(1,len(replies))
                return x,errors-12*seen.get(child,0)
            best=max(options,key=rate)
        else:
            if len(tt)>90000:tt.clear()
            key=(*pos,s) if remaining>=120 else (*pos,s,remaining)
            tt.pop(key,None)
            x=0
            for d in range(1,40):
                try:
                    center=x
                    x=search(*pos,s,q,d,x-32,x+32,0)
                    if abs(x-center)>=32:x=search(*pos,s,q,d,-32000,32000,0)
                except Limit:break
                best=tt[key][3]
                if abs(x)>20000:break
    spent+=nodes
    seen[best]=seen.get(best,0)+1
    return options[best]

def play():
    global spent
    for n in (2,3,4):retro(n)
    gc.collect()
    gc.disable()
    url=urlsplit(os.environ['MAKEFUN_ENV_URL'])
    conn=http.client.HTTPConnection(url.hostname,url.port)
    def post(path,body):
        conn.request('POST',url.path.rstrip('/')+path,json.dumps(body),{'Content-Type':'application/json'})
        r=conn.getresponse()
        data=r.read()
        if r.status!=200:raise ValueError(data)
        return json.loads(data)
    while True:
        g=post('/game',{})
        if g['status']=='done':break
        tt.clear()
        history.clear()
        seen.clear()
        spent=0
        while g['status']=='your_move':
            g=post('/move',{'game':g['game'],'move':choose(g)})
        print(g['game'],g['outcome'],g['reason'],g['clock_left_ms'],flush=True)
if __name__=='__main__':play()
