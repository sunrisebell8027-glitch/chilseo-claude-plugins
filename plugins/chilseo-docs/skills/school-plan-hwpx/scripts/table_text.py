#!/usr/bin/env python3
"""결과 보고 본문에서 표로 쓸 것과 글로 쓸 것을 가려 알려 준다. 막지 않고 알리기만 한다.

기준(2026-12-26 칠서초 선생님 확인)
- 본문은 '가. 나. 다.' 항목 글이 기본이다. 표는 견줄 것이 많을 때만 쓰고, 항목 둘 이상 바로 아래에 둔다.
- 같은 종류가 네 줄 이상이고 견줄 칸이 둘 이상이면 표, 견줄 칸이 하나면 여섯 줄부터 표.
- 숫자를 가로와 세로로 견주는 자료, 요일·날짜·학년을 가로로 견주는 자료, 산출식과 합계를 맞춰 보는 돈은 표.
- 고칠 점은 몇 가지든 글. "고칠 점. 내년에는 …하기로 함(맡을 사람: ○○)."
넷·여섯·30자는 우리가 정한 값이지 규정이 아니다. 계획서에는 쓰지 않는다.

  python table_text.py 결과보고.json
"""
from __future__ import annotations
import json, re, sys

# 제목이 결과 보고인가. '○○ 결과 보고'이거나 '○○ 운영 결과'로 끝나는 제목. '… 결과 활용 계획'은 계획서다.
RESULT_TITLE = re.compile(r'(?:결과|실적)\s?보고(?!회)|(?:결과|실적)\s?(?:및|분석|정리|·)[가-힣\s]{0,10}보고서?$|(?:운영|정산)\s?보고서?$|결과$')
PLAN_TITLE = re.compile(r'계획서?$')


def is_result(data):
    title = re.sub(r'\s+', ' ', str(data.get('title') or '')).strip()
    title = re.sub(r'(?:\s*[(\[][^()\[\]]*[)\]]|[\s.])+$', '', title)       # 끝에 붙은 '(안)', '(1학기)'
    return bool(RESULT_TITLE.search(title)) and not PLAN_TITLE.search(title)


# ---------- 표가 맞나 ----------
UNIT = '원|천원|만원|명|인|점|회|번|권|장|개|시간|분|차시|%|건|대|팀|가족|가정|학급|곳|종|식|세트|상자|가지|마리|쪽|편'
NUM = re.compile(rf'^(?:약\s*)?-?\d[\d,]*(?:\.\d+)?\s*({UNIT})?(?:\s*\(\s*\d[\d,]*(?:\.\d+)?\s*(?:{UNIT})?\s*\))?$')
TOTAL = re.compile(r'^\s*(합계|총계|소계|계|평균|전체)\s*$')
MONEY = re.compile(r'금액|(예산|집행|사용|소요|지출|정산)(예정)?액|쓴돈|\((?:천|만)?원\)|^(?:비용|지출|집행|경비|예산|소요예산)$')
DAYS = re.compile(r'^\d+일차$|^(첫|둘|셋|넷|다섯)째날$|^\d{1,2}[./]\d{1,2}|^\d{1,2}월\d{1,2}일$')      # 이틀만 견줘도 일정표다
GRID = re.compile(r'^[월화수목금토일](요일)?$|^\d{1,2}[./]\d{1,2}|^\d([·~,-]\d)?학년|^\d+(반|교시|월)$')
# 왼쪽 칸이 이런 말이면 한 행사의 사실을 늘어놓은 표라 위아래로 견줄 것이 없다
FIELD = re.compile(r'^(운영|행사|활동|교육|체험|참여|참가|소요|관련|추진)?'
                   r'(일시|일자|날짜|기간|시간|날짜와시간|장소|대상|참여|참가|인원|예산|경비|지도|강사|인솔|담당|주제|내용|방법|근거|목적|이동|안전|준비물|부서|평가)$'
                   r'|^(행사|활동|프로그램|사업)명$')
SERIAL = re.compile(r'(순|순번|순서|연번|번호)$')
WHEN = re.compile(r'날짜|일시|일자|시기|기간')
TROUBLE = re.compile(r'고칠|(개선|보완)(할|점|사항|이?필요)|아쉬|문제점|어려(운|웠던)점|힘든점')
REMEDY = re.compile(r'할일|맡을|담당|조치|방안|대책|^(다음|내년|앞으로|향후)|^계획$|(개선|보완|다음|향후)계획$')
LONG = 30       # 한 칸에 이보다 긴 글이 많으면 칸이 좁다
FULL, ONE = 4, 6        # 견줄 칸이 둘 이상일 때, 하나일 때 표로 쓰는 줄 수


def _final(ch):
    return (ord(ch) - 0xAC00) % 28 if '가' <= ch <= '힣' else -1


def sentence(text):
    """칸의 글이 문장인가: '~함, ~음'이나 '~했다'로 끝나는 네 낱말 이상."""
    text = text.rstrip('. ')
    words = text.split()
    if len(words) < 4:
        return False
    if re.search(r'[가-힣]다$', text):
        return _final(text[-2]) == 20 and text[-2] != '있'
    if re.search(r'(담임|프로그램|모임|게임|그림|마음|이름|사람|선생님|점심|시스템|팀|책임)$', text) and words[-2][-1] not in '을를':
        return False        # ㅁ으로 끝나는 이름씨
    return _final(text[-1]) in (16, 10)


def advise(rows, group=False):
    """(표가 맞나, 까닭)"""
    rows = [[re.sub(r'\s+', ' ', '' if x is None else str(x)).strip() for x in r] for r in rows or [] if isinstance(r, (list, tuple))]
    head = rows[0] if rows else []
    width = len(head)
    body = [(r + [''] * width)[:width] for r in rows[1:] if any(r)]
    key = [h.replace(' ', '') for h in head]
    lead = lambda r: next((x for x in r if x), '').replace(' ', '')
    items = [r for r in body if not TOTAL.match(lead(r))]
    total, n = len(items) < len(body), len(items)
    if not n or not width:
        return False, '머리행 아래에 적은 줄이 없어요'
    if key[:2] == ['시간', '학급']:
        return True, '학급 시간표예요'
    if any(MONEY.search(h) for h in key):
        if n >= 2 or total:
            return True, '돈은 산출식과 합계를 맞춰 보니 표가 맞아요'
        return False, '산출 내역이 하나라 문장 하나로 적어요. 예산을 검산하려면 합계 줄을 넣어 표로 둬요'
    if width > 2 and not group and SERIAL.match(key[0]) and all(re.fullmatch(r'\d{0,3}\.?', r[0]) for r in items):
        head, key, items = head[1:], key[1:], [r[1:] for r in items]
    labels, first = [r[0] for r in items], 2 if group else 1

    cols = []       # 줄마다 달라서 견줄 만한 칸
    for c in range(first, len(head)):
        v = [r[c] for r in items]
        if n > 1 and len(set(v)) == 1:
            continue        # 모두 같은 값은 글로 한 번만
        if sum(not x or x == '-' for x in v) * 2 > (n - 1 if key[c].startswith('비고') else n):
            continue        # 반 넘게 빈 칸. 비고는 반만 비어도 뺀다
        cols.append(c)
    unit = {c: {NUM.match(r[c]).group(1) for r in items if r[c] and r[c] != '-'} - {None}
            for c in cols if not WHEN.match(key[c]) and all(NUM.match(r[c]) for r in items if r[c] and r[c] != '-')}
    nums = [c for c in unit if len(unit[c]) < 2 or len(unit) > 2]
    mixed = [c for c in unit if c not in nums]      # 위아래 단위가 다른 칸이 둘뿐이면 견줄 숫자가 아니다
    if n >= 2 and len(nums) >= 2 and n * len(nums) >= 6:
        return True, '숫자를 가로와 세로로 견주는 자료라 표가 맞아요'
    across = [h for h in key[first:] if h and not re.match(r'비고|합?계$', h)]
    across = [re.sub(r'\([^()]*\)', '', h) for h in across]        # '1일차(월)', '8월 2일(월)'
    if n >= 2 and (len(across) >= 3 and all(GRID.match(h) or DAYS.match(h) for h in across) or len(across) == 2 and n >= 3 and all(DAYS.match(h) for h in across)):
        return True, '요일·날짜·학년을 가로로 견주는 자료라 표가 맞아요'

    pair = len(head) == 2 and key[0] in ('구분', '항목', '내용') and key[1] in ('내용', '세부내용', '세부사항')
    facts = sum(bool(FIELD.match(x.replace(' ', ''))) for x in labels) * 2 >= n and not re.match(r'업무|역할|할일|영역|문항', key[0])
    if pair or facts:
        return False, f"왼쪽 칸이 '{'·'.join(labels[:3])}'처럼 서로 다른 종류라 위아래로 견줄 것이 없어요. '가. 일시: …'처럼 적어요"
    trouble = [i for i, h in enumerate(key) if TROUBLE.search(h)]
    if re.match(r'위치|장소|시설|고친곳|곳$', key[0]) and any(re.search(r'(개선|조치|보수|정비|고친|처리)(한)?(내용|결과|것|점)$', h) for h in key):
        trouble = []        # 시설을 이미 고친 내용이지 내년에 고칠 점이 아니다
    words = {c for c in range(len(head)) if not all(NUM.match(r[c]) for r in items if r[c])}       # 글을 적은 칸
    if any(i != j for i in trouble for j, h in enumerate(key) if REMEDY.search(h)) or any(i in words and words - {i} for i in trouble):
        return False, '고칠 점은 몇 가지든 글로 적어요. "가. 고칠 점. 내년에는 …하기로 함(맡을 사람: ○○)."'

    talk = [c for c in cols if sum(sentence(r[c]) for r in items) * 2 > n]
    wide = [c for c in cols if c not in talk and len({r[c] for r in items if len(r[c]) > LONG}) * 3 > n]
    rest = [c for c in cols if c not in talk + wide and not key[c].startswith('비고')]
    if not cols:
        if group and n >= ONE:
            return True, '묶음마다 이름을 늘어놓은 자료라 표가 맞아요'
        return False, '이름 말고는 견줄 칸이 없어요. 이름을 이어 적고 같은 값은 한 번만 써요'
    if (talk or wide) and not (n >= FULL and len(rest) >= 2):
        if talk:
            return False, f"'{head[talk[0]]}' 칸이 문장이에요. 줄마다 '가. 이름: …함.'으로 적어요"
        if n > 1 or len(wide) > 1:
            return False, f"'{head[wide[0]]}' 칸의 글이 {LONG}자를 넘어 칸이 좁아요. 줄마다 '가. 이름: …'으로 풀어 적어요"
    if len(cols) == 1 and cols[0] in nums and n <= 8 and re.match(r'(학년|반|학급|학년군)$', key[0]):
        return False, (f"{head[0]}마다 숫자가 하나뿐이에요. "
                       f"'{head[cols[0]]}: 모두 ○○({labels[0]} {items[0][cols[0]]}, …)'처럼 한 줄로 이어 적어요")
    kinds = len([c for c in cols if c not in talk + wide] or cols) - len(mixed) + bool(mixed)
    need = FULL if kinds >= 2 else ONE
    if n >= need:
        extra = f". 다만 '{head[(talk + wide)[0]]}' 칸은 짧게 줄이거나 표 위 글로 빼요" if talk or wide else ''
        return True, f'{n}줄을 {kinds}가지로 견주는 자료라 표가 맞아요{extra}'
    if n == 1:
        return False, '한 줄뿐이라 문장 하나로 적어요'
    return False, f'{n}줄뿐이라 줄마다 글로 적어요. {need}줄부터 표가 나아요'


# ---------- 표의 자리 ----------
HEAD_NO = re.compile(r'^\s*(?:\d+\.|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ])\s*')
ITEM = re.compile(r'^\s*([가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허])\.\s*\S')
SUB = re.compile(r'^\s*(?:\d{1,2}\)|\(\d{1,2}\)|[가-하]\)|\([가-하]\)|[①-⑳]|[-·•▪○◦❍]\s)')
SKIP = re.compile(r'^\s*(?:$|※|\*|[\[(<〈【]\s*(?:단위|기준|표\s*\d)|표\s*\d+\s*[.:])')        # 빈 줄, ※, (단위: 명), <표 1> …
ANNEX = re.compile(r'^\s*[\[<(【]?\s*붙임(?![가-힣])')        # '붙임쪽지에 …'는 본문이다
ANNEX_PAGE = re.compile(r'\s*[\[<(【]\s*붙임\s*\d*\s*[\]>)】]|\s*붙임\s*\d+(?:\s*:|\s+(?!\.)|\s*$)')
JOSA = r'(?![가-힣])|(?=와|의|를|에|로|는|가|만|도|대로|처럼)'        # 표시·표지·표준·표어를 거른다
POINT = re.compile(rf'(?<![가-힣])(?:(?:아래|다음|위|이어지는|하단|상단)(?:의)?\s*표(?:\s*\d+)?(?:{JOSA})'
                   r'|[<\[〈]\s*표\s*\d+\s*[>\]〉]|표\s*\d*(?=\s*(?:참조|참고|(?<=\d)와\s*같)))')
HERE = re.compile(r'(?<![가-힣])(?:아래|다음)(?=[와과]\s*같)')
FILLER = re.compile(r'[와과]\s*같(?:음|다|이)|를?\s*(?:참조|참고|확인)(?:함|하기|바람)?'
                    r'|(?:에|로)\s*(?:적음|있음|정리함|나타냄|제시함|대신함)|(?:나누어\s*)?(?:운영|진행|실시|추진|시행)(?:함|했음|하였음)')


def pointer(text, pattern=POINT):
    """값 없이 표만 가리키는 줄인가. 괄호 안에서 가리키거나 값에 숫자나 다른 말이 있으면 아니다."""
    line = re.sub(r'\([^()]*\)', '', re.sub(r'^\s*(?:[가-하]\.|\d+\)|\(\d+\))', '', text))
    value = re.split(r'(?<!\d):|:(?!\d)', line, maxsplit=1)[-1]
    m = pattern.search(value)
    if not m:
        return False
    rest = FILLER.sub('', value[:m.start()] + ' ' + value[m.end():]).strip(' .,·')
    return not rest or (len(rest) <= 20 and not re.search(r'\d', rest) and rest[-1] in '은는이가을를')


def bare(text):
    """'나. 활동별 참여 인원'처럼 표 이름만 적은 항목인가(쌍점·숫자·서술 끝맺음이 없는 20자 안쪽)."""
    v = re.sub(r'^\s*[가-하]\.\s*', '', text).strip(' .')
    return 0 < len(v) <= 20 and not re.search(r'[:\d]', v) and _final(v[-1]) not in (10, 16) and v[-1] != '다'


def blocks(doc):
    """본문 블록만 (종류, 글, 블록). 첫 붙임 쪽부터는 본문이 아니다. 모양이 틀린 입력은 건너뛴다(막는 일은 build.py 몫)."""
    for page in (doc.get('pages') if isinstance(doc, dict) else doc) or []:
        page = [b for b in ([page] if isinstance(page, dict) else page if isinstance(page, list) else []) if isinstance(b, dict)]
        if page and (page[0].get('kind') in ('copy', 'form') or page[0].get('variant') or ANNEX_PAGE.match(str(page[0].get('text') or ''))):
            return
        for b in page:
            kind, text = b.get('kind') or ('table' if 'rows' in b else 'text'), str(b.get('text') or '')
            for line in text.split('\n') if kind == 'text' else [text]:
                yield kind, line, b


def flow(doc):
    """본문 표의 자리: 가. 나. 다. 항목이 둘 이상 나온 바로 아래. 표를 가리키기만 하는 줄은 쓰지 않는다. [(절, 까닭)]"""
    todo, out = list(blocks(doc)), []
    head = section = previous = ''
    count, top, bad, annex, last = 0, False, False, False, '제목'
    is_table = lambda k, x: k == 'table'
    is_item = lambda k, x: k == 'text' and bool(ITEM.match(x))

    def later(i, want):
        """같은 절(소제목) 안 뒤쪽에 want가 나오나."""
        for k, x, _ in todo[i + 1:]:
            if k in ('heading', 'subheading', 'copy', 'form') or k == 'text' and ANNEX.match(x):
                return False
            if want(k, x):
                return True
            if want is is_table and k == 'text' and SUB.match(x):
                return False
        return False

    for i, (kind, text, block) in enumerate(todo):
        if annex and kind != 'heading':
            continue        # 붙임 목록부터 다음 절까지는 본문이 아니다
        if kind in ('heading', 'subheading'):
            head = HEAD_NO.sub('', text) if kind == 'heading' else head
            section = head if kind == 'heading' or not head else f'{head} › {text}'
            count, top, bad, annex, last = 0, False, False, False, '제목'
        elif kind in ('copy', 'form') or kind == 'text' and ANNEX.match(text):
            annex = True
        elif kind == 'text':
            if SKIP.match(text):
                continue
            m = ITEM.match(text)
            if m:
                count = 1 if m[1] == '가' or not top else count + 1
                top, last, previous = True, '항목', text
            elif SUB.match(text):       # 가. 아래 1)은 세지 않고, 소제목 바로 아래 1) 2)는 항목으로 센다
                count += not top
                last, previous = '항목', ''
            else:
                last = '글'
            if pointer(text) or pointer(text, HERE) and later(i, is_table):
                out.append((section, '표를 가리키기만 하는 줄이에요. 날짜·장소·사람 수 같은 값을 적어요: ' + text.strip()))
        elif kind == 'table':
            try:
                keep = advise(block['rows'], block.get('group', False))[0]
            except Exception:
                keep = True
            why = ''
            if not keep:
                pass        # 글로 풀 표에는 '표 위에 항목을 적으라'고 하지 않는다. 까닭은 advise가 알린다
            elif last == '제목':
                why = ('표가 항목보다 먼저 나와요. 가. 나. 항목을 표 위로 올려요' if later(i, is_item) else
                       '제목 바로 아래에 표만 있어요. 표에서 읽을 점을 가. 나. 항목으로 먼저 적어요')
            elif last == '글':
                why = '번호 없는 문장 아래에 표가 있어요. 가. 나. 항목으로 나누어 적어요'
            elif last == '항목' and count < 2:
                why = ("표가 '가.'와 '나.' 사이에 있어요. '나.'까지 적고 그 아래에 표를 둬요" if later(i, is_item) else
                       "항목이 '가.' 하나뿐이에요. 하나를 더 적거나 표를 글로 풀어요")
            elif last == '항목' and previous and bare(previous):
                why = '표 바로 위 항목이 표 이름뿐이에요. 표에서 읽을 값이나 점을 적어요: ' + previous.strip()
            elif last == '표' and not bad:
                why = '표가 이어서 나와요. 둘째 표에서 읽을 점을 다음 항목으로 적고 그 아래에 둬요'
            if why:
                out.append((section, why))
            bad, last = bool(why), '표'
    return out


def tables(doc):
    """본문 표마다 (절, 표 블록)."""
    section = ''
    for kind, text, block in blocks(doc):
        if kind == 'heading':
            section = HEAD_NO.sub('', text)
        elif kind == 'table' and isinstance(block.get('rows'), list) and block['rows'] and all(isinstance(r, list) for r in block['rows']):
            yield section, block


def notices(doc):
    """고쳐 볼 곳만 한 줄씩. 없으면 빈 목록."""
    out = [f'[{s}] {why}' for s, why in flow(doc)]
    for s, b in tables(doc):
        ok, why = advise(b['rows'], b.get('group', False))
        if not ok:
            out.append(f"[{s}] '{' | '.join(str(h) for h in b['rows'][0])}' 표는 글이 나아요. {why}")
        elif '다만' in why:
            out.append(f"[{s}] {why}")
    return out


def main():
    for name in sys.argv[1:]:
        with open(name, encoding='utf-8-sig') as f:
            data = json.load(f)
        print('\n'.join(notices(data)) or '표와 글이 기준에 맞아요')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
