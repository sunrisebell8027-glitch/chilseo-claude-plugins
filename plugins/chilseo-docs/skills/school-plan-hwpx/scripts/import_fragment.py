"""견본 한글 문서(.hwpx)의 붙임을 서식 그대로 옮겨 온다.

출석부·설문지·가정통신문·신청서처럼 학교가 해마다 쓰는 붙임은 양식(표 모양, 칸 크기,
글꼴, 그림)이 바뀌면 선생님이 다시 손봐야 한다. 그래서 새로 그리지 않고 견본 문단을
그대로 복사한다. 복사한 문단이 가리키는 글자 모양·문단 모양·테두리·탭·번호·글꼴·그림은
새 문서 머리글에 새 번호로 덧붙이고, 문단 안의 참조를 그 번호로 바꾼다.

내용은 `replace`(바꿀 글 → 새 글)와 `clear`(표 칸 비우기)로만 고친다. 바꿀 글을 찾지
못하면 멈춘다 — 고친 줄 알았는데 옛 날짜가 남는 일을 막는다.
"""
from __future__ import annotations
import copy, re, zipfile
from pathlib import Path
from lxml import etree as E

NS = {k: f'http://www.hancom.co.kr/hwpml/2011/{v}' for k, v in
      [('hp', 'paragraph'), ('hh', 'head'), ('hc', 'core')]}
NS['opf'] = 'http://www.idpf.org/2007/opf/'


def q(k):
    a, b = k.split(':')
    return '{' + NS[a] + '}' + b


# 머리글 목록: (refList 아래 목록, 항목, 개수 속성)
LISTS = {
    'charPr': ('charProperties', 'charPr'),
    'paraPr': ('paraProperties', 'paraPr'),
    'borderFill': ('borderFills', 'borderFill'),
    'tabPr': ('tabProperties', 'tabPr'),
    'numbering': ('numberings', 'numbering'),
    'bullet': ('bullets', 'bullet'),
}
# 붙임으로 옮기면 안 되는 구역 설정(쪽 크기·단·머리말·쪽 번호)
SECTION_CTRLS = ('colPr', 'header', 'footer', 'pageNum', 'pageHiding', 'newNum')


def para_text(p):
    return ''.join(p.itertext()).strip()


def _range(spec, size):
    """'2-' · '2-5' · '3' · [2, 3] → 0부터 센 번호 목록 (1부터 센 입력)."""
    if spec is None:
        return list(range(size))
    if isinstance(spec, int):
        spec = str(spec)
    if isinstance(spec, list):
        return [int(x) - 1 for x in spec]
    out = []
    for part in str(spec).split(','):
        part = part.strip()
        m = re.fullmatch(r'(\d+)?\s*-\s*(\d+)?', part)
        if m:
            a = int(m[1] or 1); b = int(m[2] or size)
            out += list(range(a - 1, min(b, size)))
        elif part.isdigit():
            out.append(int(part) - 1)
        else:
            raise ValueError(f'clear의 범위를 알 수 없어요: {spec}')
    return out


class Fragment:
    """한 견본 문서. 같은 견본을 여러 번 써도 머리글 항목은 한 번만 덧붙인다."""

    def __init__(self, path: Path):
        self.path = Path(path)
        with zipfile.ZipFile(self.path) as z:
            self.parts = {i.filename: z.read(i.filename) for i in z.infolist()}
        self.head = E.fromstring(self.parts['Contents/header.xml'])
        names = sorted((n for n in self.parts if re.fullmatch(r'Contents/section\d+\.xml', n)),
                       key=lambda n: int(re.search(r'\d+', n.rsplit('/', 1)[1])[0]))
        # 구역을 넘어 차례대로 본 맨 위 문단들
        self.paras = [p for n in names for p in E.fromstring(self.parts[n])]
        self.maps = {}

    def select(self, start=None, end=None):
        """start로 시작하는 문단부터 end로 시작하는 문단 앞까지(end가 없으면 끝까지).
        start가 없으면 문서 처음부터(가정통신문 한 장을 통째로 옮길 때)."""
        texts = [para_text(p) for p in self.paras]
        hits = [0] if not start else [i for i, t in enumerate(texts) if t.startswith(start)]
        if not self.paras:
            raise ValueError(f'견본에 옮길 문단이 없어요: {self.path.name}')
        if not hits:
            raise ValueError(f'견본에서 "{start}"로 시작하는 문단을 찾지 못했어요: {self.path.name}')
        if len(hits) > 1:
            raise ValueError(f'견본에 "{start}"로 시작하는 문단이 {len(hits)}개예요. 더 길게 적어 주세요')
        a = hits[0]
        b = len(texts)
        if end:
            later = [i for i, t in enumerate(texts) if i > a and t.startswith(end)]
            if not later:
                raise ValueError(f'견본에서 "{start}" 뒤에 "{end}"로 시작하는 문단을 찾지 못했어요')
            b = later[0]
        out = [copy.deepcopy(p) for p in self.paras[a:b]]
        # 끝의 빈 문단은 뺀다(쪽을 넘기는 빈 줄)
        while out and not para_text(out[-1]) and not out[-1].findall('.//hp:tbl', NS) \
                and not out[-1].findall('.//hp:pic', NS):
            out.pop()
        return out


class Importer:
    """견본 문단을 새 문서(head·parts·manifest)로 옮긴다."""

    def __init__(self, head, parts, manifest, new_id):
        self.head, self.parts, self.manifest, self.new_id = head, parts, manifest, new_id
        self.reflist = head.find('hh:refList', NS)
        self.sources = {}

    def source(self, path):
        key = str(Path(path).resolve())
        if key not in self.sources:
            self.sources[key] = Fragment(path)
        return self.sources[key]

    # ---- 머리글 ----
    def _target_list(self, kind):
        lname, _ = LISTS[kind]
        el = self.reflist.find(f'hh:{lname}', NS)
        if el is None:
            el = E.SubElement(self.reflist, q('hh:' + lname), itemCnt='0')
        return el

    def _font(self, src, lang, fid):
        """견본 글꼴 id → 새 문서 같은 언어 글꼴 id(이름이 같으면 그대로 쓴다)."""
        key = ('font', lang, fid)
        if key in src.maps:
            return src.maps[key]
        sff = src.head.find(f".//hh:fontface[@lang='{lang}']", NS)
        sfont = sff.find(f"hh:font[@id='{fid}']", NS) if sff is not None else None
        tff = self.head.find(f".//hh:fontface[@lang='{lang}']", NS)
        if sfont is None or tff is None:
            src.maps[key] = fid if tff is not None and tff.find(f"hh:font[@id='{fid}']", NS) is not None else '0'
            return src.maps[key]
        fonts = tff.findall('hh:font', NS)
        hit = next((f for f in fonts if f.get('face') == sfont.get('face')), None)
        if hit is None:
            hit = copy.deepcopy(sfont)
            hit.set('id', str(len(fonts)))
            tff.append(hit)
            tff.set('fontCnt', str(len(fonts) + 1))
        src.maps[key] = hit.get('id')
        return src.maps[key]

    def ref(self, src, kind, sid):
        """견본 머리글 항목 하나를 새 문서에 덧붙이고 새 id를 돌려준다."""
        if sid is None:
            return None
        key = (kind, sid)
        if key in src.maps:
            return src.maps[key]
        lname, iname = LISTS[kind]
        sel = src.head.find(f'.//hh:{lname}/hh:{iname}[@id="{sid}"]', NS)
        if sel is None:
            # 견본에 없는 번호 — 새 문서의 같은 번호가 있으면 그대로, 없으면 0
            tl = self._target_list(kind)
            src.maps[key] = sid if tl.find(f'hh:{iname}[@id="{sid}"]', NS) is not None else '0'
            return src.maps[key]
        el = copy.deepcopy(sel)
        tl = self._target_list(kind)
        floor = 0 if kind in ('numbering', 'bullet') else -1   # 번호·글머리표 id는 1부터
        nid = str(max([int(x.get('id')) for x in tl.findall(f'hh:{iname}', NS)] + [floor]) + 1)
        src.maps[key] = nid  # 먼저 적어 둬야 서로 가리키는 항목에서 돌지 않는다
        el.set('id', nid)
        if kind == 'charPr':
            if el.get('borderFillIDRef'):
                el.set('borderFillIDRef', self.ref(src, 'borderFill', el.get('borderFillIDRef')))
            fr = el.find('hh:fontRef', NS)
            if fr is not None:
                for lang_attr, fid in list(fr.attrib.items()):
                    fr.set(lang_attr, self._font(src, lang_attr.upper(), fid))
        elif kind == 'paraPr':
            if el.get('tabPrIDRef'):
                el.set('tabPrIDRef', self.ref(src, 'tabPr', el.get('tabPrIDRef')))
            for h in el.iter(q('hh:heading')):
                t = h.get('type', 'NONE')
                if t in ('NUMBER', 'OUTLINE') and h.get('idRef') not in (None, '0'):
                    h.set('idRef', self.ref(src, 'numbering', h.get('idRef')))
                elif t == 'BULLET' and h.get('idRef') not in (None, '0'):
                    h.set('idRef', self.ref(src, 'bullet', h.get('idRef')))
            for b in el.iter(q('hh:border')):
                if b.get('borderFillIDRef'):
                    b.set('borderFillIDRef', self.ref(src, 'borderFill', b.get('borderFillIDRef')))
        for img in el.iter():
            if img.get('binaryItemIDRef'):
                img.set('binaryItemIDRef', self.binary(src, img.get('binaryItemIDRef')))
        tl.append(el)
        tl.set('itemCnt', str(len(tl.findall(f'hh:{iname}', NS))))
        return nid

    def binary(self, src, item_id):
        """견본 그림(BinData)을 새 이름으로 덧붙인다."""
        key = ('bin', item_id)
        if key in src.maps:
            return src.maps[key]
        sman = E.fromstring(src.parts['Contents/content.hpf'])
        sitem = next((i for i in sman.iter(q('opf:item')) if i.get('id') == item_id), None)
        if sitem is None or sitem.get('href') not in src.parts:
            src.maps[key] = item_id
            return item_id
        ext = Path(sitem.get('href')).suffix
        used = {i.get('id') for i in self.manifest.iter(q('opf:item'))}
        n = 1
        while f'image{n}' in used or f'BinData/image{n}{ext}' in self.parts:
            n += 1
        nid, href = f'image{n}', f'BinData/image{n}{ext}'
        self.parts[href] = src.parts[sitem.get('href')]
        item = copy.deepcopy(sitem)
        item.set('id', nid)
        item.set('href', href)
        ref = next(iter(self.manifest.iter(q('opf:item'))))
        ref.getparent().append(item)
        src.maps[key] = nid
        return nid

    # ---- 본문 ----
    def bring(self, block):
        """copy 블록 하나 → 새 문서에 넣을 문단 목록과 검토용 요약."""
        src = self.source(block['_path'])
        paras = src.select(block.get('from'), block.get('to'))
        for p in paras:
            self._strip_section(p)
        idmap = {}
        for p in paras:
            for el in p.iter():
                tag = E.QName(el).localname if isinstance(el.tag, str) else ''
                if el.get('paraPrIDRef') is not None:
                    el.set('paraPrIDRef', self.ref(src, 'paraPr', el.get('paraPrIDRef')))
                if el.get('charPrIDRef') is not None:
                    el.set('charPrIDRef', self.ref(src, 'charPr', el.get('charPrIDRef')))
                if el.get('borderFillIDRef') is not None:
                    el.set('borderFillIDRef', self.ref(src, 'borderFill', el.get('borderFillIDRef')))
                if el.get('binaryItemIDRef') is not None:
                    el.set('binaryItemIDRef', self.binary(src, el.get('binaryItemIDRef')))
                if el.get('styleIDRef') is not None:
                    el.set('styleIDRef', '0')  # 모양은 글자·문단 모양이 정한다
                if tag != 'p' and el.get('id') is not None and tag not in ('font',):
                    old = el.get('id'); new = self.new_id(); idmap[old] = new; el.set('id', new)
                if el.get('instid') is not None:
                    el.set('instid', self.new_id())
            for el in p.iter():
                if el.get('beginIDRef') in idmap:
                    el.set('beginIDRef', idmap[el.get('beginIDRef')])
        replaced = self.replace(paras, block.get('replace') or [], strict=block.get('_strict', True))
        cleared = self.clear(paras, block.get('clear') or [])
        text = [para_text(p) for p in paras]
        return paras, {'from': block.get('from'), 'to': block.get('to'), 'source': src.path.name,
                       'paragraphs': len(paras), 'replaced': replaced, 'cleared_cells': cleared,
                       'text': [t for t in text if t]}

    @staticmethod
    def _strip_section(p):
        for sp in p.findall('.//hp:secPr', NS):
            sp.getparent().remove(sp)
        for ctrl in p.findall('.//hp:ctrl', NS):
            if any(ctrl.find(f'hp:{c}', NS) is not None for c in SECTION_CTRLS):
                ctrl.getparent().remove(ctrl)
        # 비어 버린 run은 지운다
        for run in p.findall('hp:run', NS):
            if len(run) == 0 and not (run.text or '').strip():
                p.remove(run)

    @staticmethod
    def _segments(p):
        """문단 하나에서 바꿀 수 있는 글 조각: (요소, 'text'|'tail')."""
        segs = []
        for run in p.findall('hp:run', NS):
            for t in run.findall('hp:t', NS):
                segs.append((t, 'text'))
                for child in t:
                    segs.append((child, 'tail'))
        return segs

    def replace(self, paras, pairs, strict=True):
        counts = []
        allp = [x for p in paras for x in p.iter(q('hp:p'))]
        for pair in pairs:
            if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(s, str) for s in pair)) or not pair[0]:
                raise ValueError('replace는 ["바꿀 글", "새 글"] 쌍의 목록으로 적어 주세요')
            old, new = pair
            n = 0
            for p in allp:
                n += self._replace_in(p, old, new)
            if n == 0 and strict:
                raise ValueError(f'견본 붙임에서 바꿀 글 "{old}"을(를) 찾지 못했어요. 견본의 글자를 그대로 적어 주세요')
            counts.append({'old': old, 'new': new, 'count': n})
        return counts

    def _replace_in(self, p, old, new):
        segs = self._segments(p)
        get = lambda s: (getattr(s[0], s[1]) or '')
        joined = ''.join(get(s) for s in segs)
        if old not in joined:
            return 0
        count = 0
        while True:
            joined = ''.join(get(s) for s in segs)
            pos = joined.find(old)
            if pos < 0:
                return count
            count += 1
            # 조각마다 시작 위치를 구해, 바꿀 글이 걸친 조각을 고친다
            starts, acc = [], 0
            for s in segs:
                starts.append(acc); acc += len(get(s))
            end = pos + len(old)
            first = True
            for s, st in zip(segs, starts):
                val = get(s); en = st + len(val)
                if en <= pos or st >= end:
                    continue
                a = max(pos, st) - st; b = min(end, en) - st
                setattr(s[0], s[1], val[:a] + (new if first else '') + val[b:])
                first = False
            if new and old in new:
                # 새 글이 옛 글을 품으면(예: "8." → "8. 1.") 끝없이 돌지 않게 한 번만
                return count

    def clear(self, paras, specs):
        """표 칸 글을 비운다. table은 붙임 안에서 몇 번째 표인지(1부터)."""
        tables = [t for p in paras for t in p.iter(q('hp:tbl'))]
        n = 0
        for spec in specs:
            ti = spec.get('table')
            if not isinstance(ti, int) or not 1 <= ti <= len(tables):
                raise ValueError(f'clear의 table 번호를 확인해 주세요(붙임 안 표 {len(tables)}개)')
            t = tables[ti - 1]
            nrows, ncols = int(t.get('rowCnt')), int(t.get('colCnt'))
            rows, cols = set(_range(spec.get('rows'), nrows)), set(_range(spec.get('cols'), ncols))
            for tc in t.iter(q('hp:tc')):
                if tc.getparent().getparent() is not t:
                    continue
                addr = tc.find('hp:cellAddr', NS)
                r, c = int(addr.get('rowAddr')), int(addr.get('colAddr'))
                if r in rows and c in cols:
                    for tt in tc.iter(q('hp:t')):
                        tt.text = ''
                        for child in tt:
                            child.tail = ''
                    n += 1
        return n
