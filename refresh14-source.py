import gc, os, json
from urllib.request import urlopen
from itertools import combinations
count = int.bit_count
bits = [1 << (9 * i + 4) // 8 for i in range(32)]
board = sum(bits)
home = 15
crown = home << 32
jumps = {}
for i, b in enumerate(bits):
    rays = [(h, t) for h, t in ((b << 4, b << 8), (b << 5, b << 10), (b >> 4, b >> 8), (b >> 5, b >> 10)) if h & board and t & board]
    for s in range(3):
        jumps[b, s] = [(h, t) for h, t in rays if s == 2 or (t < b) == s]

def jump(u, v, k, b, s, far, out):
    start = len(out)
    for over, to in jumps[b, 2 if k & b else s]:
        if v & over and (not (u | v) & to):
            a = u ^ b ^ to
            c = k & ~(b | over)
            if not k & b and to & far:
                out.append((v ^ over, a, c | to))
            else:
                jump(a, v ^ over, c | (to if b & k else 0), to, s, far, out)
    if start == len(out):
        out.append((v, u, k))

def moves(u, v, k, s, quiet=True):
    e = board ^ (u | v)
    f = u & k if s else u
    h = u if s else u & k
    active = f & ((v & e >> 4) >> 4 | (v & e >> 5) >> 5) | h & ((v & e << 4) << 4 | (v & e << 5) << 5)
    out = []
    far = home if s else crown
    if active:
        while active:
            b = active & -active
            active ^= b
            jump(u, v, k, b, s, far, out)
        return (out, True)
    if quiet < 1:
        mobile = e & (f << 4 | f << 5 | h >> 4 | h >> 5)
        e &= far
        f &= ~k
        h &= ~k
        if quiet < 0 or not e & (f << 4 | f << 5 | h >> 4 | h >> 5):
            return (out, mobile)
    for dest, d in ((f << 4, 4), (f << 5, 5), (h >> 4, -4), (h >> 5, -5)):
        dest &= e
        while dest:
            to = dest & -dest
            dest ^= to
            b = to >> d if d > 0 else to << -d
            out.append((v, u ^ b ^ to, k & ~b | (to if b & k or to & far else 0)))
    return (out, False)

def decode(text):
    cells, side, q = text.split()
    b, w, k = [sum((b for b, c in zip(bits, cells) if c in group)) for group in ('bB', 'wW', 'BW')]
    s = side == 'w'
    return ((w, b, k) if s else (b, w, k), s, int(q))

def apply(pos, s, move):
    u, v, k = pos
    path = [(ord(x) - 97 + 9 * (int(y) - 1)) // 2 for x, y in zip(move[::2], move[1::2])]
    a, b = (1 << path[0], 1 << path[-1])
    taken = sum((1 << (i + j) // 2 for i, j in zip(path, path[1:]) if abs(i - j) > 5))
    return (v & ~taken, u ^ a ^ b, k & ~(a | taken) | (b if k & a or b & (home if s else crown) else 0))

def build_endings():
    global db
    db = {}
    for n in (2, 3):
        todo = []
        for sq in combinations(bits, n):
            sets = [0]
            for b in sq:
                sets += [x | b for x in sets]
            for u in sets[1:-1]:
                v = sets[-1] ^ u
                for k in sets:
                    for s in (0, 1):
                        if (u & (home if s else crown) | v & (crown if s else home)) & ~k:
                            continue
                        key = (u, v, k, s)
                        ch, t = moves(*key)
                        children = [(*c, 1 - s) for c in ch]
                        if t or not ch:
                            z = min((db.get(c, 0) if c[0] else -100 for c in children), default=100)
                            if z:
                                db[key] = 100 if z < 0 else -100
                        else:
                            todo.append((key, children))
        for i in range(1, 40):
            update = {}
            for a, cs in todo:
                if a in db:
                    continue
                x = min((db.get(c, 0) for c in cs))
                if x:
                    update[a] = 100 - i if x < 0 else i - 100
            if not update:
                break
            db.update(update)
    gc.disable()

def probe(u, v, k, s, q):
    z = db.get((u, v, k, s), 0)
    return z if abs(z) > 60 + q else 0
from functools import lru_cache
from math import sumprod

def pack(values):
    return sum((x << 8 * j for j, x in enumerate(values)))

def setup():
    global weights, offset, mask, high, gain, width, biases
    width = 12
    high = 8 * width + 8
    mask = (1 << high - 8) - 1
    w, pst, bias, gain, biases = ['PNMQSPPLOPTOSSRVRPSOLRRQWQNSPSNIRMROUSKTNOGPQNSHPONQQPPKPQSOSRMSPPQOPMSNSRNSNQPISQSQRQMSOQONNOSNQRPQRPPMPPRPQQNQQRPKPQTMPQLPPSRGPQTPQQNQPRPIMQRRQSOOQRPKOQTNRQLOPSPHLQTNRRMRNSRHNQSROTPROVQJPLTNRSOPQQOMOOTMQRKQRROMKQTOQRLQNORJOPTNOVLQJPUJOPTQSRJMSOMOLKTOPTJOQOPKMMVNQTJRMPUMOQTPOWNQNSRLOKTMVRNITRLPPLTNQOIQROONMOTPQSJRPQTNNOVNQWKSVRYMMSTKOQLSRLOORNURRPPTMPQQOKQOTRNSOQOOMQQNTQMONNLNKORNRQOQNPPNRPSPQPOSNNQQNSRMQRNRNQNOPRRLQQOSTONKLPTNPQORKRSPOIQRSSQUNQSSKSRPSPNQNQLRQSRKSSNRQPQNQRSOQPMRPQQQPSSPQQNQPQQQQRSPRRMSPUPTPQTLSSOSRTPOTNSOQPMQPORPNPTQQPLRSRPROQTPQPLQQTRSQOTORSMQNKQROPSQQPJPROPPPOUQPPJPRRPRNQURQPLQPSRQONUPPQNSPVQRPKTPONJOTOONNOSRPOJOUPNQNRURPPLPRURQPOUQOQMQPSUPPNUONNHQTNNQNNUQOPJNPPPQPPURORMQRRSQONUONSMPVQWOLLUMLKNOMLPPQJLORGQOSNUMPOHLNMMOPMPORQHNKPQURLPPPPILMMQOPQOKPMLONPRMNNPJQPHMPORNOPPMRQILMNPRONNRQPMOOKRQMPOLOMLUNPSOOTOMPNLPPOPKONPNOPJPOOQNNNPPPQNNNPRPPUQOOMORPORNLPPQMPNOPORNLPPRQSONPQSQOQNPPQOQQPRPRPRQQONTQORQORPROLORPNQQOMQPSNOPOQPQNOPRLOOPTNRQRQSRSMNSRNPORMQMPJNROOPQPMOTQNOPPQQQOOPQSQOPUPTPSPWMUNNUQMQNOLRUSKNROOOOPLPSQKNRGPMSQNNRSUOQORRPRSJQROHOQLRSPPRNQOHMMMQOPPRNRTGLQQROPOSQOSKJNOQQSNNPPQHONLRNROQOOLHNNPRNNNPOSSILNPSPQQPQPQKMRNRPPORORPIOPLSMOMNOMNINNOQNPOOPRQJNNQQMQPONOTILJNOMRQQPQOJOMOQLPONOPNINLQPMONPQOQIPNOQOPNMPQPJLKPOOOMTNPNLSLNPNMNPNSMLQLOPLNNOOPLLPNOOMPMLQOPLOMOPNNLQOQOLRKOPLNONOOKLQNPPNOMOPQLMNOOPPQMNQRKMMOMPOOMPPPPLRONPMMLOQNLLQLOONNKOPPHMOLONQRLNOQMMNQMOOPKNRGPLPONPNMKPRPJMONPNQPJNPRLMOINNUONPPQTNM', 'RPOW`ggc`^el[[YaXVMOSHT\\XQYXQQRR\\ZNQeYSU`SPVbSRNeZVRbOQSZOJI``WQfYPPl^UKdQH?l`R<paUEwfU>saT>c`G3jWG7pomsskfepjiQU6OOOSfQIVXONPOOUReRVPTQTV[PTOQNQTdO[\\lSacbQRTgPWKWRebQIYVXFLHBJTHUPZVWS]WV7PCM0UNXV^__V[XX2QCJ\x1eOGOZZS_UTPVTVHJ\x1fTHL@MJIKOJOMMGF\x1e', 'UY]SQRQWUWNW', ['USJYLSKOLO;O', 'VSGVKVJNMW@L', 'VXHRKXIJSU@J', 'RWJRKXJJSSMT'], [0, 6, 6, 6]]
    lut = lambda s: [ord(c) - 80 for c in s]
    w = lut(w)
    bias = lut(bias)
    pst = lut(pst)
    global banks
    gain = [lut(c) for c in gain]
    dif = lut('POSNQPPQPOOPQNSNPPQQPPOPNNQPPOOPRPOPONPOPOOPQPPPORNQPPOOPQQPOQNQOPOOPQRPQROQQQQPOPPPQQOPPQQPNOPP')
    banks = [gain] + [[[v + dif[(r * 4 + p) * width + j] for j, v in enumerate(row)] for p, row in enumerate(gain)] for r in range(2)]
    weights = [{0: 0} for _ in range(4)]
    offset = pack((128 + x for x in bias))
    for i in range(60):
        stratum = i >= 28
        j = i - 28 * stratum
        value = sum((110 + 70 * stratum + pst[i * 4 + t] << 12 * t for t in range(4)))
        a, b = [(1 << high - 8) + pack(w[k * width:(k + 1) * width]) for k in (i, 60 + i)]
        weights[2 * stratum][bits[j]] = weights[2 * stratum + 1][bits[31 - j]] = ((value << high) + b << high) + a

@lru_cache(32000)
def subtotal(m, kind):
    if not m:
        return 0
    b = m & -m
    return weights[kind][b] + subtotal(m ^ b, kind)
act = bytes((min(31, max(0, i - 128)) ** 2 // 4 for i in range(256)))

@lru_cache(70000)
def leaf(u, v, k, s):
    n = count(u | v)
    phase = (n > 6) + (n > 11) + (n > 17)
    a = subtotal(u & ~k, s) + subtotal(u & k, s + 2)
    b = subtotal(v & ~k, 1 - s) + subtotal(v & k, 3 - s)
    shift = high * 2 + 12 * phase
    ax = (a + (b >> high) + offset & mask).to_bytes(width, 'little').translate(act)
    bx = (b + (a >> high) + offset & mask).to_bytes(width, 'little').translate(act)
    return (a >> shift & 4095) - (b >> shift & 4095) + biases[phase] + (sumprod(ax, gain[phase]) - sumprod(bx, gain[phase])) // 8

def reset(g):
    global gain
    gain = banks[1 + int(g['opponent_rating'] != 1586) if g['handicap'] else 0]
    leaf.cache_clear()
    global history, tt, used, DRAW, root_side, seen
    tt = {}
    history = {}
    used = 0
    seen = {}
    DRAW = (-60 if g['opponent_rating'] == 1586 else 77) if g['handicap'] else -35

def search(pos, s, q, d, a, b, p):
    global nodes
    nodes += 1
    if nodes > limit:
        raise OverflowError
    u, v, k = pos
    if q >= 40:
        return DRAW if s == root_side else -DRAW
    if not u:
        return p - 28000
    left = remaining - p
    if p and count(u | v) <= 3 and (left >= 120):
        x = probe(u, v, k, s, q)
        return (21000 - p) * ((x > 0) - (x < 0)) + x if x else DRAW if s == root_side else -DRAW
    key = (pos, s)
    hit = tt.get(key)
    pref = None
    if hit:
        dep, val, flag, pref, clock = hit
        if p and dep >= d >= 0 and (q == clock or max(q, clock) + max(d, 0) < 15) and (not flag or (flag > 0 and val >= b) or (flag < 0 and val <= a)):
            return val
    elif p and d >= 5:
        d -= 1
    ch, t = moves(u, v, k, s, 1 if d > 0 or left <= 0 else d)
    if not ch:
        return leaf(u, v, k, s) * min(24, 44 - q) // 24 if t else p - 28000
    if left <= 0:
        return DRAW if s == root_side else -DRAW
    first = a
    best = -32000
    if not t and (d == 0 or (p and d <= 4 and (a + 1 == b) and (count(u | v) > 6))):
        z = leaf(u, v, k, s) * min(24, 44 - q) // 24
        if d == 0:
            best = z
            a = max(a, z)
        if z >= b + 70 * d:
            return z
    hm = history.get(~p)
    ks = count(k & u)
    if len(ch) > 1:
        ch.sort(key=lambda z: (z == pref, -count(z[0]) - count(z[0] & k), count(z[1] & z[2]) > ks, u ^ z[1] == hm, history.get(u ^ z[1], 0)), reverse=True)
    nd = (d if t else -1) if d <= 0 else d - int(len(ch) > 1 or p >= 18)
    nq = 0 if t else q + 1
    for i, c in enumerate(ch):
        m = u ^ c[1]
        if i:
            cut = int(d >= 3 and i >= 2 and (not t) and (c != pref) and (m != hm) and (count(c[1] & c[2]) == ks))
            x = -search(c, 1 - s, nq, nd - cut, -a - 1, -a, p + 1)
        if not i or (x > a and (cut or x < b)):
            x = -search(c, 1 - s, nq, nd, -b, -a, p + 1)
        if not p and 0 < x < 300:
            x -= min(16, 4 * seen.get(c, 0))
        if x > best:
            best, pref = (x, c)
        if x > a:
            a = x
            if a >= b:
                if not t:
                    history[~p] = m
                    history[m] = history.get(m, 0) + d * d
                break
    if d > 0:
        tt[key] = (d, best, (best >= b) - (best <= first), pref, q)
    return best

def choose(g):
    global nodes, limit, remaining, root_side, used
    pos, s, q = decode(g['position'])
    root_side = s
    opts = {apply(pos, s, m): m for m in reversed(g['legal_moves'])}
    best = next(iter(opts))
    if len(opts) == 1:
        return opts[best]
    remaining = 400 - g['plies']
    n = count(pos[0] | pos[1])
    nodes = 0
    limit = 15200 * (4 if n > 7 else 3)
    if used > 780000:
        limit = max(4800, limit // 3)
    if len(tt) > 58000:
        tt.clear()
    stable = 0
    for d in range(1, 40):
        try:
            v = search(pos, s, q, d, -32000, 32000, 0)
        except OverflowError:
            break
        c = tt[pos, s][3]
        stable = stable + 1 if c == best else 0
        best = c
        if abs(v) > 19000 or nodes * 2 > limit or (stable >= 4 and d >= 9 and (nodes * 5 > limit)):
            break
    used += nodes
    seen[best] = seen.get(best, 0) + 1
    return opts[best]

def play():
    setup()
    build_endings()

    def post(path, body):
        return json.load(urlopen(os.environ['MAKEFUN_ENV_URL'].rstrip('/') + path, json.dumps(body).encode()))
    while (g := post('/game', {}))['status'] != 'done':
        reset(g)
        while g['status'] == 'your_move':
            g = post('/move', {'game': g['game'], 'move': choose(g)})
if __name__ == '__main__':
    play()