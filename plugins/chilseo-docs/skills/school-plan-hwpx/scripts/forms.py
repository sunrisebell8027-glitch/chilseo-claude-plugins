"""칠서초 수업(지도) 일지·출석부 양식을 계획서 붙임으로 넣는다.

양식 원본은 2026. 코딩교육 인증제 운영 계획(결재본)의 붙임 2(지도일지)·붙임 3(출석부)이다.
`templates/forms/chilseo_log_attendance.hwpx`에 두 쪽만 담아 두었다(빈 양식, 개인정보 없음).
표 선·칸 크기·글꼴·확인(지도교사·부장·교감) 칸은 그대로 두고, 운영 날짜에 맞춰
날짜 칸(출석부 열·지도일지 묶음)만 늘이거나 줄인다.

계획 JSON 블록:
  {"kind": "form", "form": "log", "label": "[붙임1] 영어캠프 지도일지",
   "title": "2026학년도 겨울방학 영어캠프 지도일지", "periods": 4,
   "days": [{"date": "1/11", "teacher": "", "target": "", "time": "", "contents": ["", ...]}, ...]}
  {"kind": "form", "form": "attendance", "label": "[붙임2] 영어캠프 출석부",
   "title": "2026학년도 겨울방학 영어캠프 출석부", "dates": ["1/11", ...], "rows": 20}
"""
from __future__ import annotations
import copy
from pathlib import Path
from lxml import etree as E

from import_fragment import NS, q

FORMS_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_log_attendance.hwpx'
FORMS = {
    # form: (견본 첫 문단, 다음 문단, 견본 제목 줄, 견본 붙임 줄)
    'log': ('[붙임2]', '[붙임3]', '2026학년도 코딩교육 지도일지', '[붙임2] 코딩교육 지도일지'),
    'attendance': ('[붙임3]', None, '2026학년도 코딩교육 출석부', '[붙임3] 코딩교육 출석부'),
}
NAMES = {'지도일지': 'log', '수업일지': 'log', '수업 일지': 'log',
         '출석부': 'attendance'}
MAX_LOG_ROWS = 24      # A4 한 쪽에 드는 지도일지 줄(견본은 20줄)
MAX_ATT_ROWS = 25      # 출석부 학생 줄
MAX_DATES = 10


def form_key(name):
    key = NAMES.get(name, name)
    if key not in FORMS:
        raise ValueError('form은 "log"(지도일지)나 "attendance"(출석부)로 적어 주세요')
    return key


def validate(block):
    key = form_key(block.get('form'))
    for k in ('label', 'title'):
        if not isinstance(block.get(k), str) or not block[k].strip():
            raise ValueError(f'form 블록에 {k}을(를) 적어 주세요. 예: "[붙임1] 영어캠프 출석부"')
    if key == 'attendance':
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


def bring_form(importer, block):
    """양식 쪽을 옮기고 붙임 줄·제목·날짜 칸을 채운 문단 목록과 요약을 돌려준다."""
    key = form_key(block['form'])
    start, end, title, label = FORMS[key]
    paras, summary = importer.bring({'_path': FORMS_FILE, 'from': start, 'to': end,
                                     'replace': [[label, block['label']], [title, block['title']]]})
    info = fill_log(paras, block) if key == 'log' else fill_attendance(paras, block)
    summary.update(info)
    summary['text'] = [''.join(p.itertext()).strip() for p in paras if ''.join(p.itertext()).strip()]
    return paras, summary
