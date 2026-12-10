import re, zlib, sys, os
def streams(data):
    for m in re.finditer(rb'(\d+) (\d+) obj(.*?)endobj', data, re.S):
        body = m.group(3)
        s = re.search(rb'stream\r?\n(.*?)\r?\nendstream', body, re.S)
        if not s: continue
        raw = s.group(1)
        d = body[:s.start()]
        if b'FlateDecode' in d:
            try: raw = zlib.decompress(raw)
            except Exception:
                try: raw = zlib.decompressobj().decompress(raw)
                except Exception: continue
        yield int(m.group(1)), d, raw
def cmap(raw):
    mp = {}
    for blk in re.findall(rb'beginbfchar(.*?)endbfchar', raw, re.S):
        for a,b in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', blk):
            try: mp[int(a,16)] = bytes.fromhex(b.decode()).decode('utf-16-be')
            except Exception: pass
    for blk in re.findall(rb'beginbfrange(.*?)endbfrange', raw, re.S):
        for a,b,c in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', blk):
            try:
                s,e,u = int(a,16), int(b,16), int(c,16)
                for i in range(s, e+1): mp[i] = chr(u+i-s)
            except Exception: pass
    return mp
def run(path):
    data = open(path,'rb').read()
    maps = []
    contents = []
    for n,d,raw in streams(data):
        if b'beginbfchar' in raw or b'beginbfrange' in raw: maps.append(cmap(raw))
        elif b'BT' in raw and (b'Tj' in raw or b'TJ' in raw): contents.append(raw)
    allmap = {}
    for m in maps: allmap.update(m)
    out = []
    for c in contents:
        line = []
        for tok in re.finditer(rb'\[(.*?)\]\s*TJ|<([0-9A-Fa-f]+)>\s*Tj|\((.*?)(?<!\\)\)\s*Tj|(T\*|Td|TD|ET)', c, re.S):
            if tok.group(4): out.append(''.join(line)); line=[]; continue
            if tok.group(1) is not None:
                for h in re.findall(rb'<([0-9A-Fa-f]+)>|\((.*?)(?<!\\)\)', tok.group(1)):
                    if h[0]:
                        hx = h[0].decode()
                        for i in range(0,len(hx),4): line.append(allmap.get(int(hx[i:i+4],16), '?'))
                    else: line.append(h[1].decode('latin-1'))
            elif tok.group(2):
                hx = tok.group(2).decode()
                for i in range(0,len(hx),4): line.append(allmap.get(int(hx[i:i+4],16), '?'))
            elif tok.group(3) is not None: line.append(tok.group(3).decode('latin-1'))
        out.append(''.join(line))
    return '\n'.join(l for l in out if l.strip())

src_dir = sys.argv[1]
dst_dir = sys.argv[2]
os.makedirs(dst_dir, exist_ok=True)
count = 0
for fn in sorted(os.listdir(src_dir)):
    if not fn.endswith('.pdf'): continue
    txt = run(os.path.join(src_dir, fn))
    out_fn = fn[:-4] + '.txt'
    with open(os.path.join(dst_dir, out_fn), 'w', encoding='utf-8') as f:
        f.write(txt)
    count += 1
    print(f'{fn}: {len(txt)} chars')
print(f'TOTAL: {count} ficheros procesados')
