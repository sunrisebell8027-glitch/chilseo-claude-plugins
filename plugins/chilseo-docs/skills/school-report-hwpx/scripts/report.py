#!/usr/bin/env python3
"""작년 결재본(HWPX) 서식 그대로 올해 결과보고 한글 파일을 만든다.

  python report.py outline 작년.hwpx                         쪽 짜임(덩이 번호)을 보여 준다
  python report.py shape 작년.hwpx --plan 모양.json -o 틀.hwpx   덩이·표 줄을 빼거나 복사한다(필요할 때만)
  python report.py read 작년.hwpx -o 보고.json                 칸마다 작년 글을 뽑아 채울 표를 만든다
  python report.py build 보고.json -o 결과/올해.hwpx            검사하고, 통과하면 한글 파일과 견줌표를 만든다

작년 파일은 고치지 않는다. 해마다 바뀌는 칸을 하나라도 정하지 않으면 만들지 않는다.
"""
from __future__ import annotations
import argparse, collections, copy, datetime, difflib, hashlib, html, json, re, subprocess, sys, zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import gate  # noqa: E402  계획서 스킬의 검사를 그대로 복사해 둔다(같은지 tests에서 본다)
from fixed_forms import fixed_form  # noqa: E402  이것도 계획서 스킬과 같은 파일이다
from lxml import etree as E  # noqa: E402

NS = {'hp': 'http://www.hancom.co.kr/hwpml/2011/paragraph'}
HP = '{%s}' % NS['hp']
OBJECTS = {HP + k for k in ('tbl', 'pic', 'rect', 'container', 'ellipse', 'line', 'equation', 'chart', 'ole', 'textart')}
DOS = ('fill', 'keep', 'blank', 'drop')      # drop(옮기지 않음)은 학교 양식으로 만들 때만
MARKS = re.compile(r'[√✓✔○●◯◎OVv]')
LEAD = re.compile(r'\s*([^\w\s(\[「『“"\']|\d+[.)]|[가-하][.)]|\(\d+\))?')
PRIVATE = {'휴대전화 번호': re.compile(r'(?<!\d)01[016789][-. ]?\d{3,4}[-. ]?\d{4}(?!\d)'),
           '주민등록번호': re.compile(r'(?<!\d)\d{6}-[1-4]\d{6}(?!\d)')}
TEMPLATE = SCRIPTS.parent / 'assets' / 'review.html'


# ---------- 한글 파일 읽고 쓰기 ----------
NOT_HWPX = '한글(HWPX) 파일이 아니에요. HWP 파일은 한글에서 HWPX로 저장해 주세요'


class Doc:
    def __init__(self, path):
        self.path = Path(path)
        if self.path.is_file() and not zipfile.is_zipfile(self.path):
            raise ValueError(NOT_HWPX)
        with zipfile.ZipFile(self.path) as z:
            self.infos = z.infolist()
            self.data = {i.filename: z.read(i.filename) for i in self.infos}
        names = [n for n in self.data if re.fullmatch(r'Contents/section\d+\.xml', n)]
        if not names:
            raise ValueError(NOT_HWPX)
        self.names = sorted(names, key=lambda n: int(re.search(r'\d+', n)[0]))
        self.roots = {n: E.fromstring(self.data[n]) for n in self.names}

    def blocks(self):
        return [p for n in self.names for p in self.roots[n].findall('hp:p', NS)]

    def pictures(self):
        return [n for n in self.data if n.startswith('BinData/') and not n.endswith('/')]

    def save(self, target):
        target = Path(target)
        if target.resolve() == self.path.resolve():
            raise ValueError('작년 파일을 덮어쓰지 않아요. 다른 이름으로 저장해 주세요')
        for n, r in self.roots.items():
            self.data[n] = E.tostring(r, xml_declaration=True, encoding='UTF-8', standalone=True)
        if 'Preview/PrvText.txt' in self.data:  # 작년 글이 미리보기에 남지 않게 새로 쓴다
            text = '\n'.join(filter(None, (line_text(p) for r in self.roots.values() for p in r.iter(HP + 'p'))))
            self.data['Preview/PrvText.txt'] = text[:2000].encode('utf-8')
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, 'w') as z:
            for i in self.infos:  # mimetype을 맨 앞에, 원래 압축 방식 그대로
                zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
                zi.compress_type, zi.external_attr = i.compress_type, i.external_attr
                z.writestr(zi, self.data[i.filename])


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def node_text(t):
    out = t.text or ''
    for c in t:
        tag = E.QName(c).localname
        out += {'lineBreak': '\n', 'tab': '\t', 'fwSpace': ' ', 'nbSpace': ' '}.get(tag, ''.join(c.itertext())) + (c.tail or '')
    return out


def text_runs(p):
    return [r for r in p.findall('hp:run', NS) if r.find('hp:t', NS) is not None]


def run_text(r):
    return ''.join(node_text(t) for t in r.findall('hp:t', NS))


def line_text(p):
    return ''.join(run_text(r) for r in text_runs(p))


def has_object(p):
    return any(c.tag in OBJECTS for r in p.findall('hp:run', NS) for c in r)


def write_run(r, text):
    ts = r.findall('hp:t', NS)
    for extra in ts[1:]:
        r.remove(extra)
    t = ts[0]
    for c in list(t):
        t.remove(c)
    t.text, last = '', None
    for part in re.split(r'(\n|\t)', text):
        if part in ('\n', '\t'):
            last = E.SubElement(t, HP + ('lineBreak' if part == '\n' else 'tab')); last.tail = ''
        elif last is None:
            t.text += part
        else:
            last.tail += part


def set_line(p, text):
    """문단 글을 바꾼다. 그대로인 글자는 제 글자 모양(색·굵기)을 지키고, 바뀐 글자는 그 자리의 모양을 따른다."""
    old = line_text(p)
    if old == text:
        return
    runs = text_runs(p)
    if not runs:
        r = p.find('hp:run', NS)
        if r is None:
            raise ValueError('글자를 넣을 수 없는 문단이에요')
        E.SubElement(r, HP + 't'); runs = [r]
    owner = [i for i, r in enumerate(runs) for _ in run_text(r)]
    if len(set(owner)) <= 1:
        k = owner[0] if owner else 0
        new = [k] * len(text)
    else:
        sm = difflib.SequenceMatcher(None, old, text, autojunk=False)
        if sm.ratio() < .6:  # 글이 많이 바뀌었으면 앞뒤 같은 곳만 지키고 가운데는 한 모양으로
            a = next((i for i, (x, y) in enumerate(zip(old, text)) if x != y), min(len(old), len(text)))
            b = 0
            while b < min(len(old), len(text)) - a and old[-1 - b] == text[-1 - b]: b += 1
            ops = [('equal', 0, a, 0, a), ('replace', a, len(old) - b, a, len(text) - b),
                   ('equal', len(old) - b, len(old), len(text) - b, len(text))]
        else:
            ops = sm.get_opcodes()
        new = []
        for op, i1, i2, j1, j2 in ops:
            if op == 'equal':
                new += owner[i1:i2]
            elif j2 > j1:
                mid = owner[i1:i2]
                k = collections.Counter(mid).most_common(1)[0][0] if mid else (new[-1] if new else owner[0])
                new += [k] * (j2 - j1)
    for i, r in enumerate(runs):
        write_run(r, ''.join(c for c, k in zip(text, new) if k == i))
    stale(p)


def stale(p):
    """한글이 줄 나눔을 다시 계산하도록 저장된 줄 정보를 지운다."""
    for ls in p.findall('hp:linesegarray', NS):
        p.remove(ls)


# ---------- 칸 ----------
class Cell:
    """글을 바꿀 수 있는 한 자리: 표 칸·글상자 하나, 또는 본문 문단 하나."""
    def __init__(self, paras, where, block, body):
        self.paras, self.where, self.block, self.body = paras, where, block, body
        self.lines = [line_text(p) for p in paras]


def span(tc):
    a, s = tc.find('hp:cellAddr', NS), tc.find('hp:cellSpan', NS)
    r, c = int(a.get('rowAddr')), int(a.get('colAddr'))
    return r, r + int(s.get('rowSpan')), c, c + int(s.get('colSpan'))


def tc_text(tc):
    return ' '.join(' '.join(line_text(p) for p in tc.findall('hp:subList/hp:p', NS)).split())


def label(tc, table):
    """칸을 알아볼 이름: 왼쪽과 위에서 가장 가까운 짧은 이름표."""
    r1, r2, c1, c2 = span(tc)
    near = {'왼쪽': None, '위': None}
    for o in table.findall('hp:tr/hp:tc', NS):
        s = tc_text(o)
        if o is tc or not s or len(s) > 18 or re.search(r'\d', s) or MARKS.fullmatch(s): continue
        a1, a2, b1, b2 = span(o)
        if a1 <= r1 < a2 and b2 <= c1 and (near['왼쪽'] is None or b2 > near['왼쪽'][0]): near['왼쪽'] = (b2, s)
        if b1 <= c1 < b2 and a2 <= r1 and (near['위'] is None or a2 > near['위'][0]): near['위'] = (a2, s)
    return ' › '.join(dict.fromkeys(v[1] for v in near.values() if v))


def cells_of(doc):
    out, tables = [], 0
    names = {}
    for b, top in enumerate(doc.blocks()):
        for t in top.iter(HP + 'tbl'):
            tables += 1; names[t] = tables
        if line_text(top).strip():
            out.append(Cell([top], '본문', b, True))
        for sub in top.iter(HP + 'subList'):
            ps = [p for p in sub.findall('hp:p', NS) if not has_object(p)]
            if not ps:
                continue
            tc = sub.getparent()
            if tc.tag == HP + 'tc':
                a = tc.find('hp:cellAddr', NS)
                t = next(x for x in tc.iterancestors(HP + 'tbl'))
                where = f"표 {names[t]} · {int(a.get('rowAddr')) + 1}줄 {int(a.get('colAddr')) + 1}칸"
                if name := label(tc, t): where = f'{name} ({where})'
            else:
                where = '글상자'
            out.append(Cell(ps, where, b, False))
    return out


def yearly(cell):
    """해마다 바뀔 만한 칸인가: 숫자가 있거나, 문장이거나, 평가 표시(√·○)인 칸."""
    s = ' '.join(cell.lines).strip()
    return bool(s) and (bool(re.search(r'\d', s)) or len(s) >= 25 or len([x for x in cell.lines if x.strip()]) > 2 or bool(MARKS.fullmatch(s)))


def fill(cell, lines):
    """줄 수가 달라도 된다. 새 줄은 같은 머리 기호를 쓰던 작년 줄의 모양을 따른다."""
    if lines == cell.lines:
        return
    for outer in cell.paras[0].iterancestors(HP + 'p'): stale(outer)  # 표 높이가 달라지므로 표를 담은 문단도
    old, lead = cell.paras, lambda s: re.sub(r'\d+|[가-하](?=[.)])', '1', (LEAD.match(s)[1] or ''))
    if len(lines) == len(old):
        for p, s in zip(old, lines):
            set_line(p, s)
        return
    leads, new, used = [lead(s) for s in cell.lines], [], set()
    for i, s in enumerate(lines):
        same = [k for k, l in enumerate(leads) if l == lead(s) and bool(cell.lines[k].strip()) == bool(s.strip())]
        k = min(same, key=lambda k: abs(k - i)) if same else min(i, len(old) - 1)
        q = copy.deepcopy(old[k])
        if k in used or cell.body and i:  # 같은 줄을 두 번 쓰면 그림·쪽 나눔은 한 번만
            for r in q.findall('hp:run', NS):
                for c in list(r):
                    if c.tag != HP + 't': r.remove(c)
            q.set('pageBreak', '0')
        used.add(k); set_line(q, s); stale(q); new.append(q)
    at = old[0]
    for q in new:
        at.addprevious(q)
    for p in old:
        p.getparent().remove(p)


# ---------- 양식 기준 ----------
# 칠서초 학교 양식으로 만든 보고서 두 가지가 모두 통과하고, 읽기 답답한 실제 보고서가 걸리도록 재어서 정한 값이다.
SMALL, TIGHT, LONG = 10, 130, 250  # 포인트, 줄 간격 %, 한 칸 글자 수
LIMIT = {'small': 10, 'tight': 10, 'long': 25, 'fonts': 3, 'stuck': 3}


def form_check(doc):
    """양식이 읽기 좋은지 잰다. [(통과, 이름, 잰 값과 기준)]"""
    head = E.fromstring(doc.data['Contents/header.xml'])
    find = lambda tag: head.iter('{*}' + tag)
    chars = {c.get('id'): (int(c.get('height') or 1000) / 100, next((f.get('hangul') for f in c.iterfind('{*}fontRef')), '?')) for c in find('charPr')}
    space = {}
    for p in find('paraPr'):
        v = next(p.iter('{*}lineSpacing'), None)
        space[p.get('id')] = int(v.get('value')) if v is not None and v.get('type') == 'PERCENT' else TIGHT
    total = small = tight = 0; fonts = collections.Counter()
    for root in doc.roots.values():
        for p in root.iter(HP + 'p'):
            for q in text_runs(p):
                n = len(re.sub(r'\s', '', run_text(q)))
                size, face = chars.get(q.get('charPrIDRef'), (SMALL, '?'))
                total += n; fonts[face] += n
                small += n * (size < SMALL); tight += n * (space.get(p.get('paraPrIDRef'), TIGHT) < TIGHT)
    pc = lambda n: round(n * 100 / max(total, 1))
    tables = [t for root in doc.roots.values() for t in root.iter(HP + 'tbl')]
    sizes = [len(tc_text(c).replace(' ', '')) for t in tables for c in t.findall('hp:tr/hp:tc', NS)]
    long = [n for n in sizes if n >= LONG]
    stuck = sum(t.get('pageBreak') == 'NONE' and any(len(tc_text(c)) >= 40 for c in t.findall('hp:tr/hp:tc', NS)) for t in tables)
    faces = sum(n * 100 >= total * 5 for n in fonts.values())
    return [
        (pc(small) <= LIMIT['small'], '글자 크기', f"{SMALL}포인트보다 작은 글자 {pc(small)}% (기준 {LIMIT['small']}% 이하)"),
        (pc(tight) <= LIMIT['tight'], '줄 간격', f"{TIGHT}%보다 좁은 글 {pc(tight)}% (기준 {LIMIT['tight']}% 이하)"),
        (pc(sum(long)) <= LIMIT['long'], '한 칸에 몰린 글', f"{LONG}자 넘는 칸 {len(long)}개에 글의 {pc(sum(long))}%, 가장 긴 칸 {max(sizes, default=0):,}자 (기준 {LIMIT['long']}% 이하)"),
        (faces <= LIMIT['fonts'], '섞인 글꼴', f"{faces}가지 (기준 {LIMIT['fonts']}가지 이하)"),
        (stuck < LIMIT['stuck'], '쪽을 넘지 못하는 표', f"글이 든 표 {stuck}개 (기준 {LIMIT['stuck'] - 1}개 이하)"),
    ]


# ---------- 짜임 바꾸기 ----------
def top_table(block, name):
    t = next(block.iter(HP + 'tbl'), None)
    if t is None:
        raise ValueError(f'{name}에는 표가 없어요')
    return t


def shape(doc, plan):
    if not isinstance(plan, list) or not plan:
        raise ValueError('모양.json은 [{"op": "copy", "block": 49}] 같은 목록으로 적어 주세요')
    blocks = doc.blocks()
    resolved = []
    for step in plan:
        b = step.get('block')
        if step.get('op') not in ('drop', 'copy', 'rows', 'flow') or type(b) is not int or not 0 <= b < len(blocks):
            raise ValueError(f'모양을 확인해 주세요: {json.dumps(step, ensure_ascii=False)}')
        resolved.append((step, blocks[b]))
    ids = [int(e.get('id')) for r in doc.roots.values() for e in r.iter() if e.tag in OBJECTS and (e.get('id') or '').isdigit()]
    nid = max(ids, default=0) + 1
    copies = {}
    for step, p in resolved:
        name = f"덩이 {step['block']}"
        if step['op'] == 'copy':
            new = copy.deepcopy(p)
            for e in new.iter():
                if e.tag in OBJECTS and e.get('id'):
                    e.set('id', str(nid)); nid += 1
            new.set('pageBreak', '0')
            (p.addprevious if step.get('at', 'before') == 'before' else p.addnext)(new)
            copies.setdefault(step['block'], []).append(new)
        elif step['op'] == 'drop':
            if p.find('.//hp:secPr', NS) is not None:
                raise ValueError(f'{name}에는 쪽 설정이 들어 있어 뺄 수 없어요')
            p.getparent().remove(p)
        elif step['op'] == 'rows':
            set_rows(top_table(p, name), step, name)
    for step, p in resolved:  # 표가 다음 쪽으로 이어지게. 복사본까지 함께 바꾸도록 맨 끝에서 한다
        if step['op'] == 'flow':
            for q in [p, *copies.get(step['block'], [])]:
                top_table(q, f"덩이 {step['block']}").set('pageBreak', 'TABLE'); q.set('pageBreak', '0')
    for p in doc.blocks(): stale(p)


def set_rows(t, step, name):
    """줄 하나(row, 1부터)를 count줄로 늘린다. 0이면 뺀다. 위아래로 합친 칸에 걸친 줄은 건드리지 않는다."""
    rows, k, n = t.findall('hp:tr', NS), step.get('row'), step.get('count')
    if type(k) is not int or not 1 <= k <= len(rows) or type(n) is not int or not 0 <= n <= 60:
        raise ValueError(f'{name}: row(몇째 줄)와 count(몇 줄로)를 확인해 주세요')
    row = rows[k - 1]
    for r, tr in enumerate(rows):
        for tc in tr.findall('hp:tc', NS):
            span = int(tc.find('hp:cellSpan', NS).get('rowSpan'))
            if span > 1 and r <= k - 1 < r + span:
                raise ValueError(f'{name}: {k}째 줄은 위아래로 합친 칸이 있어 줄 수를 바꿀 수 없어요. 한글에서 고친 파일을 주세요')
    for _ in range(n - 1):
        row.addnext(copy.deepcopy(row))
    if n == 0:
        if len(rows) == 1: raise ValueError(f'{name}: 표의 마지막 한 줄은 뺄 수 없어요')
        t.remove(row)
    addr = 0
    for r, tr in enumerate(t.findall('hp:tr', NS)):
        for tc in tr.findall('hp:tc', NS):
            tc.find('hp:cellAddr', NS).set('rowAddr', str(r))
        addr = r + 1
    t.set('rowCnt', str(addr))
    size, high = t.find('hp:sz', NS), max((int(c.find('hp:cellSz', NS).get('height')) for c in row.findall('hp:tc', NS)), default=0)
    if size is not None:
        size.set('height', str(max(1, int(size.get('height')) + high * (n - 1))))


def outline(doc):
    rows, count = [], 0
    for b, p in enumerate(doc.blocks()):
        ts = list(p.iter(HP + 'tbl'))
        text = line_text(p).strip()
        if ts:
            first = next((s for q in ts[0].iter(HP + 'p') if (s := line_text(q).strip())), '')
            rows.append(f"덩이 {b}: 표 {count + 1} ({ts[0].get('rowCnt')}줄 {ts[0].get('colCnt')}칸) {first[:40]}")
            count += len(ts)
        elif text:
            rows.append(f'덩이 {b}: {text[:60]}')
    return rows


# ---------- 채울 표 만들기 ----------
def read(doc, base):
    cells = cells_of(doc)
    years = collections.Counter(re.findall(r'(?<!\d)20\d\d(?!\d)', ' '.join(s for c in cells for s in c.lines)))
    last = int(years.most_common(1)[0][0]) if years else None
    try:
        source = str(doc.path.resolve().relative_to(Path(base).resolve()))
    except ValueError:
        source = str(doc.path.resolve())
    out = {'source': source, 'sha': digest(doc.path), 'title': '', 'last_year': last, 'year': last + 1 if last else None,
           'keep_form': '', 'compare': [], 'groups': [], 'pictures': [{'name': n, 'do': '', 'why': ''} for n in doc.pictures()], 'cells': []}
    for i, c in enumerate(cells, 1):
        if not any(s.strip() for s in c.lines) and c.body:
            continue
        row = {'id': f'c{i:03d}', 'where': c.where, 'last': c.lines}
        if yearly(c):
            row.update(do='', now=[], why='')
        out['cells'].append(row)
    return out


# ---------- 검사하고 만들기 ----------
def expand(groups):
    out = {}
    for g in groups or []:
        for part in str(g.get('cells', '')).split(','):
            m = re.fullmatch(r'\s*c(\d+)(?:\s*-\s*c(\d+))?\s*', part)
            if not m: raise ValueError(f"groups의 cells는 \"c010-c036\"처럼 적어 주세요: {g.get('cells')}")
            for k in range(int(m[1]), int(m[2] or m[1]) + 1):
                out[f'c{k:03d}'] = g
    return out


def decide(data, cells, new_form=False):
    """칸마다 무엇을 할지 정한다. (칸, 정한 일, 새 줄, 까닭) 목록과 고칠 것 목록을 돌려준다."""
    rows, bad, groups = [], [], expand(data.get('groups'))
    known = {}
    for c in data.get('cells') or []:
        if c.get('id') in known: bad.append(f"{c['id']}: 같은 칸이 두 번 있어요")
        known[c.get('id')] = c
    for g in set(groups) | set(known):
        if not re.fullmatch(r'c\d{3,}', str(g)) or not 1 <= int(g[1:]) <= len(cells): bad.append(f'{g}: 작년 파일에 없는 칸이에요')
    last = data.get('last_year')
    for i, cell in enumerate(cells, 1):
        cid = f'c{i:03d}'
        row = known.get(cid, {})
        own = row if row.get('do') else groups.get(cid, row)
        do, why = own.get('do') or '', str(own.get('why') or '').strip()
        at = f'{cid} ({cell.where}) “{" ".join(cell.lines).strip()[:24]}”'
        if row and row.get('last') is not None and row['last'] != cell.lines:
            bad.append(f'{at}: 작년 글이 파일과 달라요. last는 고치지 말고 now에 적어 주세요')
        need = yearly(cell)
        if not do:
            if need: bad.append(f'{at}: 올해 어떻게 할지 정하지 않았어요(fill·keep·blank{"·drop" if new_form else ""})')
            rows.append((cid, cell, 'same', cell.lines, '')); continue
        if do not in DOS:
            bad.append(f'{at}: do는 fill, keep, blank{", drop" if new_form else ""} 가운데 하나예요'); continue
        if do == 'drop':
            if not new_form: bad.append(f'{at}: drop(옮기지 않음)은 학교 양식(school)으로 만들 때만 써요. 작년 양식에서는 모양.json으로 덩이를 빼 주세요')
            if not why: bad.append(f'{at}: 옮기지 않는 까닭(why)을 적어 주세요')
            rows.append((cid, cell, 'drop', [''], why)); continue
        if do == 'keep':
            if need and not why: bad.append(f'{at}: 작년 그대로 두는 까닭(why)을 적어 주세요')
            rows.append((cid, cell, 'keep', cell.lines, why)); continue
        if do == 'blank':
            if not why: bad.append(f'{at}: 무엇을 확인해야 하는지(why)를 적어 주세요')
            now = own.get('now') or []
            if now and not (isinstance(now, list) and all(isinstance(s, str) for s in now)): bad.append(f'{at}: now는 줄 목록이에요'); now = []
            for name, pat in PRIVATE.items():
                if pat.search('\n'.join(now)): bad.append(f'{at}: {name}로 보이는 글이 있어요')
            rows.append((cid, cell, 'blank', now or [''], why)); continue
        now = own.get('now')
        if isinstance(now, str): now = [now]
        if not isinstance(now, list) or not now or not all(isinstance(s, str) for s in now) or not any(s.strip() for s in now):
            bad.append(f'{at}: now에 올해 글을 줄마다 적어 주세요'); continue
        if not why: bad.append(f'{at}: 어디에서 온 내용인지(why)를 적어 주세요')
        text = '\n'.join(now)
        if last and re.search(rf'(?<!\d){last}(?!\d)', text) and not own.get('year_ok'):
            bad.append(f'{at}: 새 글에 작년({last})이 남아 있어요. 맞는 글이면 year_ok에 까닭을 적어 주세요')
        for name, pat in PRIVATE.items():
            if pat.search(text): bad.append(f'{at}: {name}로 보이는 글이 있어요')
        rows.append((cid, cell, 'fill', now, why))
    return rows, bad


def has_value(text, value, unit):
    """글에 그 값이 있는가. 단위가 바로 뒤에 오거나, 숫자만 적은 칸(단위는 표 머리에)이거나, '4.5(5점 만점)'·'102 / 5'처럼 적은 것."""
    tail = re.compile(rf'\s*(?:{re.escape(unit)}|[(/]|$)' if unit else '', re.M)
    return any(float(m[0].replace(',', '')) == value and tail.match(text, m.end()) for m in NUM.finditer(text))


def only_number(comp, text):
    """막지는 않고 알린다: 본문에 단위와 함께 나오지 않는 올해 값. 날짜나 표의 숫자와 우연히 같을 수 있다. 1000이 넘으면 우연히 같기 어렵다."""
    return [f'견줄 값 ‘{c["name"]}’의 올해 값 {c["now"]}{c["unit"]}이(가) 본문에 단위와 함께 적혀 있지 않아요. 날짜나 표의 다른 숫자와 우연히 같은 것이 아닌지 확인해 주세요'
            for c in comp if c['unit'] and abs(c['b']) < 1000
            and not any(float(m[0].replace(',', '')) == abs(c['b']) and text[m.end():].lstrip(' ').startswith(c['unit']) for m in NUM.finditer(text))]


def compare_rows(data, text, bad):
    out = []
    for c in data.get('compare') or []:
        name, a, b = c.get('name'), c.get('last'), c.get('now')
        if not name or any(type(x) not in (int, float) for x in (a, b)):
            bad.append(f'견줄 값(compare)은 name과 숫자 last·now로 적어 주세요: {name}'); continue
        digits = max(len(str(x).partition('.')[2]) for x in (a, b))
        show = lambda x: f'{x:,.{digits}f}'
        plain = lambda x: {show(x), show(x).replace(',', ''), str(x)}
        if text is not None and not has_value(text, b, c.get('unit') or ''):  # 날짜 같은 다른 숫자와 우연히 맞지 않게 단위까지 본다
            bad.append(f'견줄 값 ‘{name}’의 올해 값 {show(b)}{c.get("unit", "")}이(가) 보고서 글에 없어요. 값이나 글을 확인해 주세요')
        diff = round(b - a, digits)
        out.append({'name': name, 'last': show(a), 'now': show(b), 'is': numbers(' '.join(plain(b))), 'unit': c.get('unit') or '', 'a': a, 'b': b,
                    'diff': '같아요' if diff == 0 else f"{show(abs(diff))}{'%p' if c.get('unit') == '%' else c.get('unit', '')} {'늘었어요' if diff > 0 else '줄었어요'}"})
    return out


def compare_last(comp, source):
    """막지는 않고 알린다: 작년 파일에 없는 작년 값."""
    old = {float(n) for c in cells_of(Doc(source)) for s in c.lines for n in numbers(s)}
    return [f'견줄 값 ‘{c["name"]}’의 작년 값 {c["last"]}{c["unit"]}이(가) 작년 파일에 없어요. 맞는지 확인해 주세요' for c in comp if c['a'] not in old]


def last_checks(data, rows, doc):
    """막지는 않고 알린다: 연도 없이 적은 날짜의 요일, 작년 글에 있던 연락처, 작년 주소로 열리는 링크."""
    out, year = [], data.get('year')
    for cid, cell, do, now, _ in rows:
        for m in re.finditer(r'(?<![\d.])(?<!\d\. )(\d{1,2})\.\s*(\d{1,2})\.\s*\(([월화수목금토일])\)', '\n'.join(now)):
            try:  # 1·2월은 다음 해일 수 있다
                days = {'월화수목금토일'[datetime.date(y, int(m[1]), int(m[2])).weekday()] for y in ([year, year + 1] if int(m[1]) < 3 else [year])}
            except (ValueError, TypeError): continue
            if m[3] not in days: out.append(f"{cid} ({cell.where}): {m[0]}은 {year}년에 {'·'.join(sorted(days))}요일이에요. 작년 날짜가 남았는지 확인해 주세요")
        if do in ('keep', 'same'):
            out += [f'{cid} ({cell.where}): {name}로 보이는 글이 작년 그대로 남아요. 그대로 둘지 확인해 주세요' for name, pat in PRIVATE.items() if pat.search('\n'.join(now))]
    n = sum(e.get('type') == 'HYPERLINK' for r in doc.roots.values() for e in r.iter(HP + 'fieldBegin'))
    if n: out.append(f'링크 {n}개는 글자만 바뀌고 작년 주소로 열려요. 한글에서 주소를 바꿔 주세요')
    return out


# 빈칸 표시. '예약 전에 요일 확인 필요' 같은 보통 문장은 표시가 아니다
ASK = re.compile(r'\[[^\[\]\n]{0,30}확인 필요|\(\s*확인 필요|(?:^|:)[ \t]*확인 필요[ \t.]*$', re.M)
NUM = re.compile(r'\d[\d,]*(?:\.\d+)?')
key = lambda n: n if n == '00' else float(n)     # 4.50은 4.5, 09는 9. 다만 '09:00'의 00은 값 0이 아니다
numbers = lambda s: {n.replace(',', '').rstrip('.') for n in NUM.findall(s)}
# 옮긴 내용인지 볼 때 쓰는 낱말 앞머리와 숫자. 연도와 한 자리 숫자는 어디에나 있어서 뺀다
marks = lambda s: {w[:3] for w in re.findall(r'[가-힣]{2,}', s)} | {n for n in numbers(s) if len(n) > 1 and not re.fullmatch(r'20\d\d', n)}


def which(title):
    name = fixed_form(title)
    if name:
        return [f'정해진 양식이 있는 사업이에요({name}). 모양을 바꾸거나 학교 양식으로 만들지 않아요', '1. 올해 공문에 붙은 서식을 먼저 찾아요',
                '2. 올해 서식이 없으면 작년 파일의 양식을 그대로 써요(build)', '3. 둘 다 없으면 만들지 않고 선생님께 서식을 여쭤요']
    return ['정해진 양식이 있다고 확인한 사업이 아니에요. 정해진 양식이 있는지 선생님께 한 번 여쭤요',
            '1. 있다고 하시면 그 서식이나 작년 양식을 그대로 써요(build)', '2. 없고 작년 파일이 있으면 check로 재서 기준에 맞으면 작년 양식(build), 못 미치면 학교 양식(school)으로 만들어요',
            '3. 작년 파일도 없으면 학교 양식으로 새로 만들어요(examples의 틀)']


# 붙임 번호와 부수는 지어낸 숫자가 아니다: '붙임  1. 활동 사진 1부.', '[붙임 2] 활동 사진', '가. ' 앞의 '1. '
LIST_NO = re.compile(r'^\s*(?:[\[<(【]\s*붙임\s*\d*\s*[\]>)】]\s*|(?:붙임(?:\s*\d{1,2}(?=\s|:))?\s*:?\s*)?(?:\(?\d{1,2}[.)]\s|[①-⑳])?\s*)|\s\d{1,2}부\.?(?=\s|$)')


def school(data, plan, target, base):
    """작년 양식을 쓰지 않고 학교 양식으로 만든다. 보고.json에서 정한 값만 새 보고서에 들어가게 한다."""
    source = (Path(base) / data['source']).resolve()
    if digest(source) != data.get('sha'): raise ValueError('작년 파일이 표를 만들 때와 달라요. read를 다시 해 주세요')
    builder = next((p for p in (Path(__file__).resolve().parents[2] / 'school-plan-hwpx/scripts/build.py',) if p.is_file()), None)
    if builder is None: raise ValueError('학교 양식은 school-plan-hwpx 스킬이 함께 있어야 만들 수 있어요')
    target = Path(target)
    if target.suffix != '.hwpx': raise ValueError('결과 파일 이름은 .hwpx로 끝나야 해요')
    doc = Doc(source); rows, bad = decide(data, cells_of(doc), new_form=True)
    decided = '\n'.join('\n'.join(now) for _, _, do, now, _ in rows if do not in ('blank', 'drop'))     # 옮기지 않기로 한 칸의 작년 숫자는 근거가 아니다
    comp = compare_rows(data, None, bad)     # 올해 값이 있는지는 다 만든 보고서에서 본다
    if not data.get('title'): bad.append('title에 올해 보고서 제목을 적어 주세요')
    titles = [data.get('title'), json.loads(Path(plan).read_text(encoding='utf-8')).get('title'), source.stem]
    named, allowed = next(filter(None, map(fixed_form, titles)), None), str(data.get('school_form_ok') or '').strip()
    if last := str(data.get('last_year') or ''):
        if last in numbers(str(titles[1] or '')) and last not in numbers(str(titles[0] or '')):
            bad.append(f'학교양식.json의 title에 작년({last})이 남아 있어요: {titles[1]}')
    if named and not allowed:
        bad.append(f'정해진 양식이 있는 사업이에요({named}). 올해 공문의 서식이나 작년 양식(build)으로 만들어 주세요. '
                   '선생님이 학교 양식을 원하시면 school_form_ok에 그 말을 적어 주세요')
    if bad: return {'ok': False, 'bad': bad}
    tmp = target.with_name(target.stem + '.검사중.hwpx')
    try:
        run = subprocess.run([sys.executable, str(builder), str(plan), '-o', str(tmp)] + (['--school-form-ok', allowed] if allowed else []), capture_output=True, text=True, encoding='utf-8')
        if run.returncode: return {'ok': False, 'bad': [s for s in (run.stderr or run.stdout).splitlines() if s.strip()]}
        made = [(c.block, s) for c in cells_of(Doc(tmp)) for s in c.lines if s.strip()]
        lines = [s for _, s in made]
        annexes = [c for c in json.loads(tmp.with_suffix('.validation.json').read_text(encoding='utf-8'))['copied'] if str(c.get('form')).startswith('result_')]
        bad += [f'“{c["label"]}”: 값이 어느 자료에서 왔는지 그 붙임 블록에 "_why"로 적어 주세요' for c in annexes if c['given'] and not str(c.get('why') or '').strip()]
        last_year = str(data.get('last_year') or '')
        known = numbers(decided) | numbers(data['title']) | {n for c in comp for n in numbers(c['diff'])}
        extra = {n for k, v in (data.get('new_numbers') or {}).items() if str(v).strip() for n in numbers(str(k))}     # '718,000원'처럼 단위를 붙여 적어도 된다
        known = {key(n) for n in known | extra}     # 4.5와 4.50, 9:00과 09:00은 같은 값이다. compare에만 적은 값은 근거가 아니다
        near = collections.defaultdict(str)
        for at, s in made: near[at] += s + '\n'
        past = re.compile(rf'작년|지난해|전년|(?<!\d){last_year}(?!\d)' if last_year else '작년|지난해|전년')
        floats = {key(n) for n in numbers('\n'.join(lines))}
        for c in comp:
            if float(c['now'].replace(',', '')) not in floats:
                bad.append(f'견줄 값 ‘{c["name"]}’의 올해 값 {c["now"]}{c["unit"]}이(가) 새 보고서에 없어요. 학교양식.json에 작년 값을 적지 않았는지 확인해 주세요')
        for at, s in made:
            # 결과 붙임(만족도, 정산, 사진)의 숫자는 하나씩 묻지 않고 붙임마다 적은 근거(_why)로 본다. 작년 연도는 여기서도 본다
            annex = next((c for c in annexes if c['at'][0] <= at < c['at'][1]), None)
            # 작년 값은 올해 값과 나란히 적거나 '작년'이라고 밝힌 자리에서만 쓴다
            then = {c['a'] for c in comp if past.search(near[at]) or c['is'] & numbers(near[at])}
            left = set() if annex else {n for n in numbers(LIST_NO.sub('', s)) if key(n) not in known | then}
            if annex and last_year in numbers(s) and not str(annex.get('year_ok') or '').strip():
                bad.append(f'“{s.strip()[:40]}”: 새 글에 작년({last_year})이 남아 있어요. 맞는 글이면 그 붙임 블록의 _year_ok에 까닭을 적어 주세요')
            if left: bad.append(f'“{s.strip()[:40]}”: {", ".join(sorted(left))}은(는) 보고.json에 없는 숫자예요. 근거가 있으면 new_numbers에 까닭을 적어 주세요')
            for name, pat in PRIVATE.items():
                if pat.search(s): bad.append(f'“{s.strip()[:20]}”: {name}로 보이는 글이 있어요')
        asks = sum(do == 'blank' for _, _, do, _, _ in rows)
        if asks and not any(ASK.search(s) for s in lines): bad.append(f'비워 둔 칸이 {asks}개인데 새 보고서에 [확인 필요] 표시가 없어요')
        if bad: return {'ok': False, 'bad': bad}
        tmp.replace(target)
    finally:
        for f in (tmp, tmp.with_suffix('.validation.json'), tmp.with_suffix('.txt')): f.unlink(missing_ok=True)
    have, own = marks('\n'.join(lines)), {c.get('id') for c in data.get('cells') or [] if c.get('do')}
    lost = [f'{cid} ({cell.where})' for cid, cell, do, now, _ in rows if (do == 'fill' or do == 'keep' and (yearly(cell) or cid in own)) and (v := marks('\n'.join(now))) and len(v & have) < len(v) * .3]
    asked = [s.strip() for s in lines if ASK.search(s)]
    warn = [f'새 보고서에 [확인 필요]로 둔 곳 {len(ASK.findall(chr(10).join(asked)))}곳: {" / ".join(s[:40] for s in asked[:6])}'] if asked else []
    warn += [f'“{s.strip()[:40]}”: 작년({last_year})이 들어 있어요. 맞는 글인지 확인해 주세요' for at, s in made
             if last_year and last_year in numbers(s) and not any(c['at'][0] <= at < c['at'][1] for c in annexes)]
    said = rf'(?:작년|지난해|전년|(?<!\d){last_year}년?)[^\d\n]{{0,12}}' if last_year else r'(?:작년|지난해|전년)[^\d\n]{0,12}'
    label = said.replace(')[^', r')(?!\s*(?:보다|과|와|처럼|대비|만큼))[^', 1)     # '작년보다 높은 4.5점'의 4.5는 올해 값이다
    ours = numbers(re.sub(label + NUM.pattern, ' ', decided)) | numbers(data['title']) | extra | {n for c in comp for n in numbers(c['diff'])} | {last_year}
    theirs = {float(n) for n in numbers(decided)} - {float(n) for n in ours if n}     # 보고.json에 '작년 4.4점'으로만 적힌 숫자
    warn += [f'“{s.strip()[:40]}”: {", ".join(sorted(v))}은(는) 보고.json에 작년 값으로 적은 숫자예요. 올해 값으로 쓴 것이 아닌지 확인해 주세요' for at, s in made
             if not past.search(near[at]) and not any(c['at'][0] <= at < c['at'][1] for c in annexes) and (v := {n for n in numbers(LIST_NO.sub('', s)) if float(n) in theirs})]
    for at, t in near.items():     # 올해 값 없이 작년 값만 적은 글. '작년 4.4점'처럼 밝힌 값은 뺀다
        if any(c['at'][0] <= at < c['at'][1] for c in annexes): continue
        rest = re.sub(said + NUM.pattern, '작년 값', t)
        warn += [f'“{" ".join(t.split())[:40]}”: ‘{c["name"]}’의 작년 값과 같은 {c["last"]}{c["unit"]}이(가) 있어요. 올해 값은 {c["now"]}{c["unit"]}이에요. 맞는 글인지 확인해 주세요'
                 for c in comp if c['a'] != c['b'] and has_value(rest, c['a'], c['unit']) and not has_value(t, c['b'], c['unit'])]
    warn += compare_last(comp, source) + only_number(comp, '\n'.join(s for at, s in made if not any(c['at'][0] <= at < c['at'][1] for c in annexes)))
    warn += [f'{cid} ({cell.where}): 보고.json의 올해 글에 요일이 맞지 않는 날짜가 있어요. 견줌표에 그대로 나와요({found.detail})'
             for cid, cell, do, now, _ in rows if do == 'fill' and not (found := gate.check_weekday(now, [])).ok]
    warn += [f'새 보고서에 옮기지 않은 칸 {len(lost)}개: {", ".join(lost[:12])}'] if lost else []
    warn += [f'양식 기준 {n}: {why}' for ok, n, why in form_check(Doc(target)) if not ok]
    told = json.loads(run.stdout.strip().splitlines()[-1])
    warn += [f'표와 글 {x}' for x in told.get('table_or_text', [])] + told.get('to_check', []) + told.get('check_in_report', [])
    warn += [f"붙임 추천 {x['name']}({x['key']}): {x['why']}" for x in told.get('recommended_annexes', [])]
    result = {'ok': True, 'file': str(target), 'rows': rows, 'compare': comp, 'warn': warn, 'new_form': True, 'asked': asked}
    target.with_suffix('.견줌표.html').write_text(review(data, result), encoding='utf-8')
    return result


def build(data, target, base):
    source = (Path(base) / data['source']).resolve()
    if digest(source) != data.get('sha'):
        raise ValueError('작년 파일이 표를 만들 때와 달라요. read를 다시 해 주세요')
    target = Path(target)
    if target.suffix != '.hwpx':
        raise ValueError('결과 파일 이름은 .hwpx로 끝나야 해요')
    doc = Doc(source)
    rows, bad = decide(data, cells_of(doc))
    low = [f'{n}: {why}' for ok, n, why in form_check(doc) if not ok]
    if low and not fixed_form(data.get('title')) and not str(data.get('keep_form') or '').strip():
        bad.append('작년 양식이 기준에 못 미쳐요. 학교 양식(school)으로 만들거나, 꼭 이 양식이어야 하면 keep_form에 까닭을 적어 주세요. ' + ' / '.join(low))
    pictures = {p.get('name'): p for p in data.get('pictures') or []}
    for n in doc.pictures():
        p = pictures.get(n, {})
        if p.get('do') == 'keep' and str(p.get('why') or '').strip():
            continue
        if p.get('do') == 'replace' and p.get('file'):
            f = Path(base) / p['file']
            if not f.is_file(): bad.append(f'{n}: 바꿀 그림을 찾지 못했어요. {f}')
            elif f.suffix.lower() != Path(n).suffix.lower(): bad.append(f'{n}: 같은 형식({Path(n).suffix}) 그림으로 바꿔 주세요')
            else: doc.data[n] = f.read_bytes()
            continue
        bad.append(f'{n}: 작년 그림이에요. 그대로 쓰면 keep과 까닭을, 바꾸려면 replace와 file을 적어 주세요')
    text = '\n'.join('\n'.join(now) for _, _, _, now, _ in rows)
    comp = compare_rows(data, text, bad)
    if not data.get('title'): bad.append('title에 올해 보고서 제목을 적어 주세요')
    if bad:
        return {'ok': False, 'bad': bad}
    for _, cell, do, now, _ in rows:
        if do in ('fill', 'blank'): fill(cell, now)
    for p in doc.blocks(): stale(p)  # 앞 표가 길어지면 뒤 문단의 저장된 자리도 틀린다
    tmp = target.with_name(target.stem + '.검사중.hwpx')
    doc.save(tmp)
    try:
        before = {(f.check, f.detail) for f in gate.run(source)[0] if not f.ok}
        found, blocked = gate.run(tmp)
        new = [f for f in blocked if (f.check, f.detail) not in before]
        if new:
            return {'ok': False, 'bad': [f'한글 파일 검사 {f.check}: {f.detail}' for f in new]}
        again = [c.lines for c in cells_of(Doc(tmp)) if any(s.strip() for s in c.lines)]
        want = [s for _, _, _, now, _ in rows for s in now if s.strip()]
        if [s for c in again for s in c if s.strip()] != want:
            return {'ok': False, 'bad': ['저장한 글이 표에 적은 글과 달라요. 만든 사람에게 알려 주세요']}
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    result = {'ok': True, 'file': str(target), 'rows': rows, 'compare': comp, 'asked': [s.strip() for _, _, do, now, _ in rows if do != 'blank' for s in now if ASK.search(s)],
              'warn': [f'{f.check}: {f.detail}' for f in found if not f.ok] + compare_last(comp, source) + only_number(comp, text) + last_checks(data, rows, doc)
                      + [f'양식 기준 {n}: {why}' for ok, n, why in form_check(Doc(target)) if not ok]}
    target.with_suffix('.견줌표.html').write_text(review(data, result), encoding='utf-8')
    return result


# ---------- 견줌표 ----------
def marked(old, new):
    """달라진 낱말만 표시한다. 많이 달라졌으면 통째로 새 글로 본다."""
    old, new = (re.findall(r'\s+|[^\s]+', s) for s in (old, new))  # 낱말째로 견준다
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    if not old or sm.ratio() < .5: return html.escape(''.join(new))
    return ''.join(html.escape(''.join(new[c:d])) if op == 'equal' else f"<mark>{html.escape(''.join(new[c:d]))}</mark>"
                   for op, _, _, c, d in sm.get_opcodes() if d > c)


def lines_html(lines, old=None):
    pairs = zip(lines, (old if old and len(old) == len(lines) else [''] * len(lines)))
    return ''.join(f'<p>{marked(o, s) if old else html.escape(s)}</p>' for s, o in pairs if s.strip()) or '<p class="none">비어 있어요</p>'


def review(data, result):
    parts = {'fill': [], 'keep': [], 'blank': [], 'drop': []}
    same = [(cid, cell) for cid, cell, do, _, _ in result['rows'] if do == 'same' and ''.join(cell.lines).strip()]
    for cid, cell, do, now, why in result['rows']:
        if do not in parts or do == 'keep' and not ''.join(cell.lines).strip(): continue
        head = f'<h3>{html.escape(cell.where)} <span>{cid}</span></h3>'
        if do == 'fill':
            body = (f'<div class="pair"><div><b>작년</b>{lines_html(cell.lines)}</div>'
                    f'<div class="now"><b>올해</b>{lines_html(now, cell.lines)}</div></div><p class="why">근거: {html.escape(why)}</p>')
            parts[do].append(f'<li>{head}{body}</li>')
        elif do == 'blank':
            parts[do].append(f'<li>{head}<p class="ask">{html.escape(why)}</p><p class="why">작년: {html.escape(" ".join(cell.lines).strip()[:120]) or "비어 있음"}</p></li>')
        else:
            parts[do].append((why, cell))
    def by_why(cells):
        kept = collections.OrderedDict()
        for why, cell in cells: kept.setdefault(why, []).append(' '.join(cell.lines).strip())
        return ''.join(f'<li><h3>{html.escape(w)} <span>{len(v)}칸</span></h3><p class="why">{html.escape(" / ".join(x[:40] for x in v[:4]))}{" …" if len(v) > 4 else ""}</p></li>'
                       for w, v in kept.items())
    keep, drop = by_why(parts['keep']), by_why(parts['drop'])
    drop = f'<section id="drop"><details open><summary>옮기지 않기로 한 칸 {len(parts["drop"])}</summary><ul>{drop}</ul></details></section>' if drop else ''
    comp = ''.join(f'<tr><th scope="row">{html.escape(c["name"])}</th><td>{c["last"]}{html.escape(c["unit"])}</td><td>{c["now"]}{html.escape(c["unit"])}</td><td>{html.escape(c["diff"])}</td></tr>'
                   for c in result['compare'])
    comp = f'<section id="compare"><h2>작년 값과 견주기</h2><div class="scroll"><table><thead><tr><th scope="col">무엇</th><th scope="col">작년</th><th scope="col">올해</th><th scope="col">달라진 만큼</th></tr></thead><tbody>{comp}</tbody></table></div></section>' if comp else ''
    parts['blank'] += [f'<li><p class="ask">{html.escape(s[:120])}</p><p class="why">[확인 필요]로 둔 곳이에요.</p></li>' for s in result.get('asked', [])]
    # 학교 양식에서는 비워 둔 칸이 새 보고서의 [확인 필요]로 이미 나오므로 두 번 세지 않는다
    n = len(ASK.findall('\n'.join(result.get('asked', [])))) + (0 if result.get('new_form') else sum(x[2] == 'blank' for x in result['rows']))
    slots = {'TITLE': html.escape(data['title']), 'BLANK_COUNT': str(n), 'FILL_COUNT': str(len(parts['fill'])), 'KEEP_COUNT': str(len(parts['keep'])),
             'LEAD': f'한글 파일에서 {n}곳을 비워 두었어요. 아래에서 확인해 주세요.' if n else '비워 둔 칸 없이 모두 채웠어요.',
             'BLANKS': ''.join(parts['blank']) or '<li><p class="none">확인할 빈칸이 없어요.</p></li>', 'COMPARE': comp,
             'FILLS': ''.join(parts['fill']) or '<li><p class="none">바꾼 칸이 없어요.</p></li>', 'SAME_COUNT': str(len(same)),
             'SAMES': ''.join(f'<li><p>{html.escape(" ".join(c.lines).strip()[:80])} <span>{cid}</span></p></li>' for cid, c in same) or '<li><p class="none">남은 글이 없어요.</p></li>',
             'KEEP_NAME': '작년과 같다고 정한 칸' if result.get('new_form') else '작년 그대로 둔 칸', 'DROPS': drop,
             'KEEPS': keep or '<li><p class="none">그대로 둔 칸이 없어요.</p></li>'}
    return re.sub(r'__([A-Z_]+)__', lambda m: slots[m[1]], TEMPLATE.read_text(encoding='utf-8'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('which').add_argument('title')
    for name in ('check', 'outline', 'shape', 'read', 'build', 'school'):
        s = sub.add_parser(name); s.add_argument('input', type=Path)
        if name == 'school': s.add_argument('plan', type=Path)
        if name not in ('check', 'outline'): s.add_argument('-o', '--output', type=Path, required=True)
        if name == 'shape': s.add_argument('--plan', type=Path, required=True)
    a = ap.parse_args()
    try:
        if a.cmd == 'which':
            print('\n'.join(which(a.title)))
        elif a.cmd == 'check':
            found = form_check(Doc(a.input))
            for ok, n, why in found: print(f"[{'통과' if ok else '미달'}] {n}: {why}")
            top = [s for c in cells_of(Doc(a.input))[:8] for s in c.lines if re.search('결과|보고', s)]
            known = next(filter(None, map(fixed_form, [a.input.stem] + top)), None)     # 파일 이름이나 문서 제목
            print(f'정해진 양식이 있는 사업이에요({known}). 기준에 못 미쳐도 모양을 바꾸지 않아요' if known else
                  '작년 양식을 써도 돼요' if all(f[0] for f in found) else '기준에 못 미쳐요. 정해진 양식이 있는 사업이 아니면 학교 양식으로 만들어요')
        elif a.cmd == 'outline':
            print('\n'.join(outline(Doc(a.input))))
        elif a.cmd == 'shape':
            doc = Doc(a.input); shape(doc, json.loads(a.plan.read_text(encoding='utf-8'))); doc.save(a.output); print(a.output)
        elif a.cmd == 'read':
            if a.output.exists(): raise ValueError(f'{a.output}이(가) 이미 있어요. 적은 내용이 지워지지 않게 다른 이름으로 저장해 주세요')
            data = read(Doc(a.input), a.output.resolve().parent)
            a.output.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
            print(f"{a.output}\n칸 {len(data['cells'])}개 가운데 올해 정할 칸 {sum('do' in c for c in data['cells'])}개, 작년 그림 {len(data['pictures'])}개")
        else:
            data, base = json.loads(a.input.read_text(encoding='utf-8')), a.input.resolve().parent
            r = school(data, a.plan, a.output, base) if a.cmd == 'school' else build(data, a.output, base)
            if not r['ok']:
                print(f"고칠 곳이 {len(r['bad'])}개 있어서 만들지 않았어요.", file=sys.stderr)
                for b in r['bad']: print(f'  - {b}', file=sys.stderr)
                return 1
            count = collections.Counter(x[2] for x in r['rows'] if x[2] != 'keep' or ''.join(x[3]).strip())
            for w in r['warn']: print(f'[확인] {w}')
            new_form = r.get('new_form')
            print(f"올해 글로 바꾼 칸 {count['fill']}개, {'작년과 같다고 정한 칸' if new_form else '작년 그대로 둔 칸'} {count['keep']}개, 비워 둔 칸 {count['blank']}개"
                  + (f", 옮기지 않기로 한 칸 {count['drop']}개" if count['drop'] else ''))
            print(f"{'묻지 않은 작년의 짧은 글' if new_form else '묻지 않고 작년 그대로 둔 짧은 글'} {sum(x[2] == 'same' and bool(''.join(x[3]).strip()) for x in r['rows'])}개. 활동 이름이나 담당자처럼 바뀐 것이 없는지 견줌표에서 훑어보세요")
            for cid, cell, do, _, why in r['rows']:
                if do == 'blank': print(f'  빈칸 {cid} ({cell.where}): {why}')
            print(r['file']); print(a.output.with_suffix('.견줌표.html'))
    except FileNotFoundError as e:
        print(f'파일을 찾지 못했어요: {e.filename}. 이름과 폴더를 확인해 주세요', file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f'JSON 파일의 {e.lineno}줄을 읽지 못했어요. 쉼표나 따옴표가 빠졌거나 더 있는지 확인해 주세요', file=sys.stderr)
        return 2
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as e:
        print(f'만들지 못했어요: {e}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
