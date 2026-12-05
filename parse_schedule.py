import pdfplumber, re, json
DAYS={'Пн':0,'Вт':1,'Ср':2,'Чт':3,'Пт':4}
def cl(c): return re.sub(r'\s+',' ',(c or '').replace('\n',' ')).strip()
def hname(c):
    m=re.match(r'(\d{1,2}[а-яё])\s*\(([^)]*)\)\s*(.*)',cl(c))
    return (m.group(1)+(' '+m.group(3) if m.group(3) else ''), m.group(2).strip()) if m else None
def block(pdf,pi):
    """returns (header[(col,name,cab)], rows[list of cells], spill[list of str]) for main+cont tables"""
    rows=[];spill=[];hdr=None
    for k,p in enumerate((pdf.pages[pi],pdf.pages[pi+1])):
        tb=p.find_tables()[0]; data=tb.extract()
        for i,(r,row) in enumerate(zip(data,tb.rows)):
            r=[cl(c) for c in r]
            if k==0 and i==0:
                hdr=[(c,)+hname(x) for c,x in enumerate(r) if hname(x)]; continue
            y0,y1=row.bbox[1],row.bbox[3]
            ws=[w for w in p.extract_words() if 0<=w['x0']<34.5 and y0-1<=(w['top']+w['bottom'])/2<=y1+1]
            lines={}
            for w in sorted(ws,key=lambda w:w['x0']): lines.setdefault(round(w['top']),[]).append(w['text'])
            spill.append(' '.join(''.join(v) for k,v in sorted(lines.items()))); rows.append(r)
    return hdr,rows,spill
def parse_full(path):
    out={}
    with pdfplumber.open(path) as pdf:
        blocks=[block(pdf,i) for i in (0,2,4,6)]
        lab=[(r[0],r[1]) for r in blocks[0][1]]   # (Пн0, time)
        for bi,(hdr,rows,spill) in enumerate(blocks):
            nxt_spill=blocks[bi+1][2] if bi+1<len(blocks) else None
            for ci,(col,name,cab) in enumerate(hdr):
                e=out.setdefault(name,{'cab':cab,'d':{}})
                for ri,r in enumerate(rows):
                    m=re.fullmatch(r'(Пн|Вт|Ср|Чт|Пт)(\d)',lab[ri][0]); d=str(DAYS[m.group(1)]); n=int(m.group(2))
                    s=r[col] if col<len(r) else ''
                    rm=r[col+1] if col+1<len(r) and ci+1<len(hdr) or (col+1<len(r) and ci+1==len(hdr) and bi in (2,3,0) and col+1<len(r)) else ''
                    if ci+1==len(hdr) and nxt_spill is not None and bi in (1,2): rm=nxt_spill[ri]
                    if ci+1==len(hdr) and bi==3: rm=r[col+1] if col+1<len(r) else ''
                    e['d'].setdefault(d,{})[n]=[lab[ri][1],s,rm]
    return out

def parse_day(path):
    out={}; cur=None; day=None
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            for t in p.extract_tables():
                for r in t:
                    r=[(c or '').replace('\n',' ').strip() for c in r]
                    if r[0].startswith('Расписание на'): day=r[0]
                    if len(r)<12: continue
                    if re.fullmatch(r'\d{1,2}',r[0]) and re.search(r'\d\d:\d\d',r[1]):
                        if not cur: continue
                        for k,name in enumerate(cur):
                            if not name: continue
                            s,rm=r[2+2*k],r[3+2*k]
                            s=re.sub(r'\s+',' ',s); rm=re.sub(r'\s+',' ',rm)
                            out[name]['l'].append([int(r[0]),r[1],s,rm])
                    elif r[0]=='' and r[1]=='' and any(re.match(r'\d{1,2}[а-яё]',c) for c in r[2:]):
                        cur=[]
                        for k in range(5):
                            c=r[2+2*k]
                            if c:
                                name=re.sub(r'\(.*','',c).strip()+(' '+re.sub(r'.*\)','',c).strip() if re.search(r'\)\s*\S',c) else '')
                                m=re.match(r'(\d{1,2}[а-яё])\s*\(([^)]*)\)\s*(\S*)',c)
                                name=m.group(1)+(' '+m.group(3) if m.group(3) else '') if m else name
                                cab=m.group(2).strip() if m else ''
                                cur.append(name); out.setdefault(name,{'cab':cab,'l':[]})
                            else: cur.append(None)
    return day,out
