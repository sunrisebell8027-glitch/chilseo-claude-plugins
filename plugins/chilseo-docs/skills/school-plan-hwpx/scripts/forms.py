"""칠서초 수업(지도) 일지·출석부 양식을 계획서 붙임으로 넣는다.

양식 원본은 2026. 코딩교육 인증제 운영 계획(결재본)의 붙임 2(지도일지)·붙임 3(출석부)이다.
`templates/forms/chilseo_log_attendance.hwpx`에 두 쪽만 담아 두었다(빈 양식, 개인정보 없음).
표 선·칸 크기·글꼴·확인(지도교사·부장·교감) 칸은 그대로 두고, 운영 날짜에 맞춰
날짜 칸(출석부 열·지도일지 묶음)만 늘이거나 줄인다.

협의회비를 쓰는 계획의 협의록·참석자 명부 양식은 칠서초 선생님이 한글에서 고친 워크숍 계획서
(2026-12-15)의 붙임 2·3이다. `templates/forms/chilseo_minutes_roster.hwpx`에 두 쪽만 담아 두었다.
표 선·칸·글꼴은 그대로 두고 협의회명·일시·장소·안건 칸과 명부 칸 수만 바꾼다.
입력에 없는 장소·안건은 짐작해 채우지 않고 `[확인 필요]`로 둔다(2026-12-15 선생님).

계획 JSON 블록:
  {"kind": "form", "form": "log", "label": "[붙임1] 영어캠프 지도일지",
   "title": "2026학년도 겨울방학 영어캠프 지도일지", "periods": 4,
   "days": [{"date": "1/11", "teacher": "", "target": "", "time": "", "contents": ["", ...]}, ...]}
  {"kind": "form", "form": "attendance", "label": "[붙임2] 영어캠프 출석부",
   "title": "2026학년도 겨울방학 영어캠프 출석부", "dates": ["1/11", ...], "rows": 20}
  {"kind": "form", "form": "minutes", "label": "[붙임 2] 협의록",
   "title": "2026. ○○ 협의회\n협의록", "name": "2026. ○○ 협의회", "date": "2026. 12. 23.(수) 15:00~",
   "place": "꿈끼자람실", "agenda": ["안건 하나", "안건 둘"]}
  {"kind": "form", "form": "roster", "label": "[붙임 3] 참석자 명부",
   "title": "2026. ○○ 협의회\n협의회 명부", "name": "…", "date": "…", "place": "…", "seats": 40}
"""
from __future__ import annotations
import copy, math, re
from pathlib import Path
from lxml import etree as E

from import_fragment import NS, q

FORMS_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_log_attendance.hwpx'
MEETING_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_minutes_roster.hwpx'
FORMS = {
    # form: (견본 파일, 견본 첫 문단, 다음 문단, 견본 제목 줄(두 줄 제목은 None), 견본 붙임 줄)
    'log': (FORMS_FILE, '[붙임2]', '[붙임3]', '2026학년도 코딩교육 지도일지', '[붙임2] 코딩교육 지도일지'),
    'attendance': (FORMS_FILE, '[붙임3]', None, '2026학년도 코딩교육 출석부', '[붙임3] 코딩교육 출석부'),
    'minutes': (MEETING_FILE, '[붙임 2]', '[붙임 3]', None, '[붙임 2] 협의록'),
    'roster': (MEETING_FILE, '[붙임 3]', None, None, '[붙임 3] 참석자 명부'),
}
NAMES = {'지도일지': 'log', '수업일지': 'log', '수업 일지': 'log',
         '출석부': 'attendance',
         '협의록': 'minutes', '참석자 명부': 'roster', '참석자명부': 'roster', '명부': 'roster',
         '협의회 명부': 'roster'}
MEETING_KEYS = ('minutes', 'roster')
CHECK = '[확인 필요]'   # 입력에 없는 값 — 짐작해 채우지 않는다
MAX_LOG_ROWS = 24      # A4 한 쪽에 드는 지도일지 줄(견본은 20줄)
MAX_ATT_ROWS = 25      # 출석부 학생 줄
MAX_DATES = 10
MAX_AGENDA = 10        # 협의 안건 줄
MIN_SEATS, MAX_SEATS = 4, 80   # 명부 칸(두 줄로 나란히, 40칸이 한 쪽)


def form_key(name):
    key = NAMES.get(name, name)
    if key not in FORMS:
        raise ValueError('form은 "log"(지도일지)·"attendance"(출석부)·"minutes"(협의록)·"roster"(참석자 명부) 가운데 하나로 적어 주세요')
    return key


def validate(block):
    key = form_key(block.get('form'))
    for k in ('label', 'title'):
        if not isinstance(block.get(k), str) or not block[k].strip():
            raise ValueError(f'form 블록에 {k}을(를) 적어 주세요. 예: "[붙임1] 영어캠프 출석부"')
    if key in MEETING_KEYS:
        if len(block['title'].split('\n')) > 2:
            raise ValueError('협의록·명부 제목(title)은 두 줄까지 적어 주세요. 줄은 \\n으로 나눠요')
        for k in ('name', 'date'):
            if not isinstance(block.get(k), str) or not block[k].strip():
                raise ValueError(f'{"협의록" if key == "minutes" else "참석자 명부"} form에 '
                                 f'{"협의회명(name)" if k == "name" else "일시(date)"}을 적어 주세요')
        if not isinstance(block.get('place', ''), str):
            raise ValueError(f'장소(place)는 글자로 적어 주세요. 정해지지 않았으면 빼요({CHECK}로 나와요)')
        if key == 'minutes':
            agenda = block.get('agenda', [])
            if not isinstance(agenda, list) or not all(isinstance(a, str) for a in agenda):
                raise ValueError('협의 안건(agenda)은 글자 목록으로 적어 주세요. 예: ["설문 결과 확인", "2027 반영 사항"]')
            if len(agenda) > MAX_AGENDA:
                raise ValueError(f'협의 안건은 {MAX_AGENDA}개까지 적어 주세요')
        else:
            seats = block.get('seats', 40)
            if type(seats) is not int or not MIN_SEATS <= seats <= MAX_SEATS:
                raise ValueError(f'명부 칸 수(seats)는 {MIN_SEATS}~{MAX_SEATS} 사이 정수로 적어 주세요(40칸이 한 쪽)')
    elif key == 'attendance':
        dates = block.get('dates')
        if not isinstance(dates, list) or not dates or not all(isinstance(d, str) and d.strip() for d in dates):
            raise ValueError('출석부 form에 운영 날짜 목록(dates)을 적어 주세요. 예: ["1/11", "1/12"]')
        if len(dates) > MAX_DATES:
            raise ValueError(f'출석부 날짜는 {MAX_DATES}일까지 한 쪽에 들어가요')
        rows = block.get('rows', 20)
        if type(rows) is not int or not 1 <= rows <= MAX_ATT_ROWS:
            raise ValueError(f'출석부 rows(학생 줄 수)는 1~{MAX_ATT_ROWS} 사이 정수로 적어 주세요')
    else:
        days = block.get('days')
        if not isinstance(days, list) or not days or not all(isinstance(d, dict) and isinstance(d.get('date'), str) and d['date'].strip() for d in days):
            raise ValueError('지도일지 form에 days를 적어 주세요. 예: [{"date": "1/11"}, {"date": "1/12"}]')
        periods = block.get('periods', 4)
        if type(periods) is not int or not 1 <= periods <= 8:
            raise ValueError('지도일지 periods(하루 차시 수)는 1~8 사이 정수로 적어 주세요')
        if len(days) * periods > MAX_LOG_ROWS:
            raise ValueError(f'지도일지 줄이 {len(days) * periods}개라 한 쪽을 넘어요(최대 {MAX_LOG_ROWS}줄). 차시를 묶거나 두 블록으로 나눠 주세요')
        for d in days:
            if not isinstance(d.get('contents', []), list) or len(d.get('contents', [])) > periods:
                raise ValueError(f'{d["date"]}의 contents는 차시 수({periods}) 이하의 목록으로 적어 주세요')
            for k in ('teacher', 'target', 'time', 'note'):
                if k in d and not isinstance(d[k], str):
                    raise ValueError(f'{d["date"]}의 {k}는 글자로 적어 주세요')
    return key


# ---- 칸 도우미 ----
def _addr(tc):
    return tc.find('hp:cellAddr', NS)


def _span(tc):
    return tc.find('hp:cellSpan', NS)


def _sz(tc):
    return tc.find('hp:cellSz', NS)


def set_text(tc, text):
    """칸의 첫 문단 글을 바꾼다(글자 모양은 칸의 첫 run 그대로)."""
    p = tc.find('hp:subList/hp:p', NS)
    for extra in tc.findall('hp:subList/hp:p', NS)[1:]:
        extra.getparent().remove(extra)
    set_para(p, text)


def set_lines(tc, lines):
    """칸을 여러 문단으로 채운다. 칸의 첫 문단 모양을 줄마다 복제한다."""
    ps = tc.findall('hp:subList/hp:p', NS)
    sub = ps[0].getparent()
    for p in ps:
        sub.remove(p)
    for line in lines or ['']:
        p = copy.deepcopy(ps[0])
        set_para(p, line)
        sub.append(p)


def set_para(p, text):
    """문단 글을 바꾼다(글자 모양은 첫 run 그대로)."""
    for ls in p.findall('hp:linesegarray', NS):
        p.remove(ls)
    runs = p.findall('hp:run', NS)
    if not runs:
        run = E.SubElement(p, q('hp:run')); run.set('charPrIDRef', '0'); runs = [run]
    for r in runs[1:]:
        p.remove(r)
    run = runs[0]
    for child in list(run):
        if E.QName(child).localname == 't':
            run.remove(child)
    if text:
        t = E.SubElement(run, q('hp:t')); t.text = text


def _main_table(paras, word):
    for p in paras:
        for t in p.iter(q('hp:tbl')):
            if word in ''.join(t.itertext()).replace(' ', ''):
                return t
    raise ValueError(f'양식에서 {word} 표를 찾지 못했어요')


def _resize_table(tbl):
    rows = tbl.findall('hp:tr', NS)
    tbl.set('rowCnt', str(len(rows)))
    cols = 0
    for tc in rows[0].findall('hp:tc', NS):
        cols += int(_span(tc).get('colSpan'))
    tbl.set('colCnt', str(cols))
    # 표 높이 = 각 줄 높이(줄을 차지하기 시작하는 rowSpan 1 칸 기준) 합
    height = 0
    for tr in rows:
        hs = [int(_sz(tc).get('height')) for tc in tr.findall('hp:tc', NS) if _span(tc).get('rowSpan') == '1']
        height += max(hs) if hs else 0
    tbl.find('hp:sz', NS).set('height', str(height))


def fill_log(paras, block):
    tbl = _main_table(paras, '지도내용')
    rows = tbl.findall('hp:tr', NS)
    first, other = rows[1], rows[2]
    unit = int(_sz(other.findall('hp:tc', NS)[0]).get('height'))
    for tr in rows[1:]:
        tbl.remove(tr)
    periods = block.get('periods', 4)
    seq = 0
    for di, day in enumerate(block['days']):
        contents = list(day.get('contents') or [])
        for k in range(periods):
            tr = copy.deepcopy(first if k == 0 else other)
            r = 1 + di * periods + k
            seq += 1
            for tc in tr.findall('hp:tc', NS):
                col = int(_addr(tc).get('colAddr'))
                _addr(tc).set('rowAddr', str(r))
                if _span(tc).get('rowSpan') != '1':
                    _span(tc).set('rowSpan', str(periods)); _sz(tc).set('height', str(unit * periods))
                value = {0: str(seq), 1: day['date'], 2: day.get('target', ''), 3: contents[k] if k < len(contents) else '',
                         4: day.get('time', ''), 5: day.get('teacher', ''), 6: day.get('note', '')}.get(col, '')
                set_text(tc, value)
            tbl.append(tr)
    _resize_table(tbl)
    return {'form': 'log', 'days': [d['date'] for d in block['days']], 'periods': periods, 'rows': seq}


def fill_attendance(paras, block):
    tbl = _main_table(paras, '출석확인란')
    rows = tbl.findall('hp:tr', NS)
    head, dates_row, sample = rows[0], rows[1], rows[2]
    dates = block['dates']; n = len(dates)
    date_cells = dates_row.findall('hp:tc', NS)
    total = sum(int(_sz(tc).get('width')) for tc in date_cells)
    first_col = int(_addr(date_cells[0]).get('colAddr'))
    widths = [total // n] * n; widths[-1] += total - sum(widths)

    def rebuild(tr, template, texts, r):
        """tr의 날짜 칸을 n개로 다시 짓고 뒤 칸(비고)의 열 번호를 옮긴다."""
        cells = tr.findall('hp:tc', NS)
        before = [tc for tc in cells if int(_addr(tc).get('colAddr')) < first_col]
        after = [tc for tc in cells if int(_addr(tc).get('colAddr')) >= first_col + len(date_cells)]
        for tc in cells:
            tr.remove(tc)
        for tc in before:
            tr.append(tc)
        for i in range(n):
            tc = copy.deepcopy(template)
            _addr(tc).set('colAddr', str(first_col + i)); _addr(tc).set('rowAddr', str(r))
            _sz(tc).set('width', str(widths[i]))
            set_text(tc, texts[i])
            tr.append(tc)
        for j, tc in enumerate(after):
            _addr(tc).set('colAddr', str(first_col + n + j))
            tr.append(tc)

    # 머리 줄: '출석 확인란'이 날짜 수만큼 걸치고, 비고는 뒤로
    for tc in head.findall('hp:tc', NS):
        col = int(_addr(tc).get('colAddr'))
        if col == first_col:
            _span(tc).set('colSpan', str(n))
        elif col > first_col:
            _addr(tc).set('colAddr', str(first_col + n + (col - first_col - len(date_cells))))
    rebuild(dates_row, date_cells[0], dates, 1)
    # 학생 줄
    cell_tpl = next(tc for tc in sample.findall('hp:tc', NS) if int(_addr(tc).get('colAddr')) == first_col)
    for tr in rows[2:]:
        tbl.remove(tr)
    count = block.get('rows', 20)
    for i in range(count):
        tr = copy.deepcopy(sample)
        r = 2 + i
        for tc in tr.findall('hp:tc', NS):
            _addr(tc).set('rowAddr', str(r))
            if _addr(tc).get('colAddr') == '0':
                set_text(tc, str(i + 1))
        rebuild(tr, cell_tpl, [''] * n, r)
        tbl.append(tr)
    _resize_table(tbl)
    return {'form': 'attendance', 'dates': dates, 'rows': count}


# ---- 협의록·참석자 명부 ----
def _title_paras(paras):
    """표 앞 글 문단 가운데 붙임 줄·가나다 줄이 아닌 글 줄(견본은 가운데 굵은 제목 두 줄)."""
    out = []
    for p in paras[1:]:
        if p.find('.//hp:tbl', NS) is not None:
            break
        t = ''.join(p.itertext()).strip()
        if t and not re.match(r'[가-하]\.\s', t):
            out.append(p)
    return out


def _set_title(paras, title):
    lines = [x.strip() for x in title.split('\n')]
    tps = _title_paras(paras)
    if len(tps) != 2:
        raise ValueError('협의록·명부 견본에서 제목 두 줄을 찾지 못했어요')
    set_para(tps[0], lines[0])
    if len(lines) == 2:
        set_para(tps[1], lines[1])
    else:
        paras.remove(tps[1])


def given(block, key):
    """입력에 적힌 값(앞뒤 빈칸 뺌). 없거나 비었으면 None — 다른 칸에서 짐작해 오지 않는다."""
    v = block.get(key)
    return v.strip() if isinstance(v, str) and v.strip() else None


def agenda_lines(agenda):
    """안건 앞에 1. 2. 번호를 단다(이미 번호가 있으면 그대로)."""
    return [a.strip() if re.match(r'\d+\.\s', a.strip()) else f'{i}. {a.strip()}'
            for i, a in enumerate(agenda, 1) if a.strip()]


def fill_minutes(paras, block):
    """협의록: 제목·협의회명·일시·장소·참석 인원(명부 붙임 번호)·협의 안건 칸을 채운다.
    협의 내용·결정 사항·향후 계획·기록자·학교장 칸은 회의 뒤에 손으로 쓰는 자리라 그대로 둔다."""
    _set_title(paras, block['title'])
    tbl = _main_table(paras, '협의회명')
    no = block.get('_roster_no')
    agenda = agenda_lines(block.get('agenda', []))
    place = given(block, 'place')
    to_check = [k for k, v in (('장소', place), ('협의 안건', agenda)) if not v]
    for tr in tbl.findall('hp:tr', NS):
        tcs = tr.findall('hp:tc', NS)
        if len(tcs) < 2:
            continue
        head = ''.join(tcs[0].itertext()).replace(' ', '')
        body = tcs[1]
        if head == '협의회명':
            set_text(body, block['name'])
        elif head == '일시':
            set_text(body, block['date'])
        elif head == '장소':
            set_text(body, place or CHECK)
        elif head == '참석인원':
            set_text(body, f'명(붙임 {no} 참석자 명부 참고)' if no else '명(참석자 명부 참고)')
        elif head == '협의안건':
            set_lines(body, agenda or [CHECK])
            # 견본 칸은 네 줄 높이. 줄이 늘면 칸도 키운다(한 줄 ≈ 1600).
            if len(agenda) > 4:
                extra = (len(agenda) - 4) * 1600
                for tc in tcs:
                    _sz(tc).set('height', str(int(_sz(tc).get('height')) + extra))
    _resize_table(tbl)
    return {'form': 'minutes', 'name': block['name'], 'agenda': len(agenda), 'roster_no': no, 'to_check': to_check}


def fill_roster(paras, block):
    """참석자 명부: 제목·가나다 줄을 채우고 칸 수(seats)에 맞춰 줄을 늘이거나 줄인다.
    칸은 연번·부서(직위)·성명·서명을 두 벌 나란히 둔다(왼쪽 1~n, 오른쪽 n+1~)."""
    _set_title(paras, block['title'])
    place = given(block, 'place')
    lines = {'가.': f"가. 협의회명: {block['name']}", '나.': f"나. 일시: {block['date']}",
             '다.': f"다. 장소: {place or CHECK}"}
    for p in paras:
        if p.find('.//hp:tbl', NS) is not None:
            break
        t = ''.join(p.itertext()).strip()
        if t[:2] in lines:
            set_para(p, lines[t[:2]])
    tbl = _main_table(paras, '부서(직위)')
    rows = tbl.findall('hp:tr', NS)
    first, mid, last = rows[1], rows[2], rows[-1]
    seats = block.get('seats', 40)
    n = math.ceil(seats / 2)
    for tr in rows[1:]:
        tbl.remove(tr)
    half = len(first.findall('hp:tc', NS)) // 2
    for i in range(n):
        tr = copy.deepcopy(first if i == 0 else last if i == n - 1 else mid)
        for tc in tr.findall('hp:tc', NS):
            col = int(_addr(tc).get('colAddr'))
            _addr(tc).set('rowAddr', str(1 + i))
            if col in (0, half):
                no = i + 1 + (n if col == half else 0)
                set_text(tc, str(no) if no <= seats else '')
            else:
                set_text(tc, '')
        tbl.append(tr)
    _resize_table(tbl)
    return {'form': 'roster', 'name': block['name'], 'seats': seats, 'rows': n,
            'to_check': [] if place else ['장소']}


FILL = {'log': fill_log, 'attendance': fill_attendance, 'minutes': fill_minutes, 'roster': fill_roster}


def bring_form(importer, block):
    """양식 쪽을 옮기고 붙임 줄·제목·칸을 채운 문단 목록과 요약을 돌려준다."""
    key = form_key(block['form'])
    path, start, end, title, label = FORMS[key]
    replace = [[label, block['label']]] + ([[title, block['title']]] if title else [])
    paras, summary = importer.bring({'_path': path, 'from': start, 'to': end, 'replace': replace})
    info = FILL[key](paras, block)
    summary.update(info)
    summary['text'] = [''.join(p.itertext()).strip() for p in paras if ''.join(p.itertext()).strip()]
    return paras, summary
