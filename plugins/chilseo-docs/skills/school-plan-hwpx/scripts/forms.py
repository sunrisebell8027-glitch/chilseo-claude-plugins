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

학교 밖 활동(현장체험학습·수학여행) 붙임은 두 갈래다.
- `templates/forms/chilseo_offcampus.hwpx`: 칠서초가 쓰던 서식의 항목을 2026학년도 현장체험학습 운영 매뉴얼(경상남도교육청,
  2026. 5. 수정)과 한 줄씩 대조해 고치고, 표를 학교 표 모양으로 새로 그린 빈 양식 아홉 가지.
- `templates/forms/chilseo_offcampus_official.hwpx`: 모양이 정해진 도교육청 서식 두 가지(자체점검표 = 매뉴얼 서식 7,
  사안보고서 = 부록 11). 예시 값만 비웠고 표·글꼴·차례는 원본 그대로다. 학교 표 모양으로 바꾸지 않는다.
두 파일 모두 이름·연락처·날짜·업체 이름이 없다. 당일이나 활동 뒤에 손으로 쓰는 종이라 빈칸은 빈칸으로 둔다.
  {"kind": "form", "form": "depart", "label": "[붙임 3] 숙박형 현장체험학습 출발일 안전 점검표",
   "fields": {"체험 기간": "…", "출발 일시": "…", "출발 장소": "…", "목적지": "…", "학반": "…", "학생 수": "…", "차량 수": "…"}}
  {"kind": "form", "form": "activity", "label": "[붙임 4] 활동별 안전 점검표", "activities": ["음식", "전시·공연"]}
  {"kind": "form", "form": "selfcheck", "label": "[붙임 1] 현장체험학습 자체점검표"}

동아리활동(예술동아리)·외부 강사 모집·공연 붙임은 `templates/forms/chilseo_club.hwpx`에 아홉 가지가 있다. 작년 서식의
어긋난 배점과 다른 사업 이름을 바로잡아 학교 표 모양으로 새로 그린 빈 양식이다(2026-12-26 선생님 확인).
  {"kind": "form", "form": "club_year", "label": "[붙임 3] 동아리활동 연간 지도 계획", "year": 2027, "periods": 2, "hours": 44,
   "fields": {"부서명": "…", "대상 학반": "…", "장소": "…", "요일과 교시": "…", "준비물": "…"},
   "lessons": [{"date": "2027-04-21", "topic": "…", "content": "…"}, …]}      요일·차시·합계는 날짜로 계산한다
  {"kind": "form", "form": "club_roll", "label": "[붙임 2] 동아리활동 출석부", "year": 2027, "semester": 1,
   "dates": ["4/21", …], "rows": 24, "fields": {"부서명": "…"}}
  {"kind": "form", "form": "hire_basis", "label": "[붙임 1] 외부 강사 심사 기준표", "times": 2}

결과 보고 붙임은 `templates/forms/chilseo_result.hwpx`에 네 가지가 있다(2026-12-26 선생님 확인). 값을 주면 평균·합계·남은 돈·
1명당 돌려준 금액을 여기서 계산하고, 작성 안내 줄을 뺀다. 값을 주지 않으면 빈 양식이다.
  {"kind": "form", "form": "result_poll", "label": "[붙임 1] 만족도 조사 결과표", "fields": {"조사 이름": "…", "조사 대상": "참가 학생"},
   "dates": ["2027-05-14", "2027-05-21"], "target": 96, "replied": 96, "counts": [[86, 10, 0, 0, 0], …]}
  {"kind": "form", "form": "result_money", "label": "[붙임 2] 현장체험학습 경비 정산 내역", "fields": {"체험학습 이름": "…"},
   "dates": ["2027-05-13"], "students": 96, "settled": "2027-05-20", "refunded": "2027-05-27",
   "income": [{"name": "보호자 부담금", "formula": "15,000원 × 96명", "amount": 1440000}, …],
   "spend": [{"name": "식사", "formula": "6,000원 × 96명", "parents": 576000, "school": 0}, …]}
  {"kind": "form", "form": "result_photos", "label": "[붙임 3] 활동 사진", "captions": ["곤충 관찰(5. 13.)", …]}
  {"kind": "form", "form": "result_before", "label": "[붙임] 개선 전후 사진", "fields": {"사업 이름": "…"},
   "dates": ["2027-07-26", "2027-08-06"], "places": ["시약장", "조명"]}
"""
from __future__ import annotations
import copy, datetime, math, re
from fractions import Fraction
from pathlib import Path
from lxml import etree as E

from import_fragment import NS, q

FORMS_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_log_attendance.hwpx'
MEETING_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_minutes_roster.hwpx'
OFFCAMPUS_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_offcampus.hwpx'
OFFICIAL_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_offcampus_official.hwpx'
CLUB_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_club.hwpx'
RESULT_FILE = Path(__file__).resolve().parent.parent / 'templates/forms/chilseo_result.hwpx'
# 학교 밖 활동 붙임(틀 파일에 이 차례로 들어 있다): form → 기본 이름
SCHOOL_MADE = {
    'visit': '사전답사 결과표 및 점검표',
    'depart': '숙박형 현장체험학습 출발일 안전 점검표',
    'bus': '교통안전 점검표',
    'driver': '운전자 음주 여부 확인 절차 및 안전운전 서약서',
    'activity': '활동별 안전 점검표',
    'contacts': '비상연락망, 인솔자 및 요보호 학생 명단',
    'absent': '현장체험학습 불참 학생 지도 계획',
    'poll_stay': '숙박형 현장체험학습 만족도 설문',
    'poll_day': '1일형 현장체험학습 만족도 설문',
}
OFFICIAL = {'selfcheck': '현장체험학습 자체점검표', 'incident': '현장체험학습 사안보고서'}   # 모양이 정해진 도교육청 서식
OFFCAMPUS = {**SCHOOL_MADE, **OFFICIAL}
# 동아리활동·외부 강사 모집·공연 붙임(틀 파일에 이 차례로 들어 있다)
CLUB = {
    'club_year': '동아리활동 연간 지도 계획',
    'club_choice': '동아리 부서 희망·배정표',
    'club_roll': '동아리활동 출석부',
    'club_poll': '동아리활동 만족도 설문지',
    'hire_basis': '외부 강사 심사 기준표',
    'hire_paper': '외부 강사 서류 심사표',
    'hire_talk': '외부 강사 면접 심사표',
    'hire_total': '외부 강사 심사 집계표',
    'stage': '공연 안전 점검표',
}
# 결과 보고 붙임(틀 파일에 이 차례로 들어 있다)
RESULT = {
    'result_poll': '만족도 조사 결과표',
    'result_money': '현장체험학습 경비 정산 내역',
    'result_photos': '활동 사진',
    'result_before': '개선 전후 사진',
}
BLANKS = {**OFFCAMPUS, **CLUB, **RESULT}     # 제목(title)을 따로 받지 않는 빈 양식
FORMS = {
    # form: (견본 파일, 견본 첫 문단, 다음 문단, 견본 제목 줄(두 줄 제목은 None), 견본 붙임 줄)
    'log': (FORMS_FILE, '[붙임2]', '[붙임3]', '2026학년도 코딩교육 지도일지', '[붙임2] 코딩교육 지도일지'),
    'attendance': (FORMS_FILE, '[붙임3]', None, '2026학년도 코딩교육 출석부', '[붙임3] 코딩교육 출석부'),
    'minutes': (MEETING_FILE, '[붙임 2]', '[붙임 3]', None, '[붙임 2] 협의록'),
    'roster': (MEETING_FILE, '[붙임 3]', None, None, '[붙임 3] 참석자 명부'),
}
for _file, _group in ((OFFCAMPUS_FILE, SCHOOL_MADE), (OFFICIAL_FILE, OFFICIAL), (CLUB_FILE, CLUB), (RESULT_FILE, RESULT)):
    for _i, (_k, _n) in enumerate(_group.items(), 1):
        FORMS[_k] = (_file, f'[붙임 {_i:02d}]', f'[붙임 {_i + 1:02d}]' if _i < len(_group) else None,
                     None, f'[붙임 {_i:02d}] {_n}')
NAMES = {'지도일지': 'log', '수업일지': 'log', '수업 일지': 'log',
         '출석부': 'attendance',
         '협의록': 'minutes', '참석자 명부': 'roster', '참석자명부': 'roster', '명부': 'roster',
         '협의회 명부': 'roster',
         '사전답사': 'visit', '사전답사 점검표': 'visit', '사전답사 결과표': 'visit',
         '출발일 점검표': 'depart', '출발일 안전 점검표': 'depart', '출발일 안전점검표': 'depart',
         '안전운전 서약서': 'driver', '운전자 음주 확인': 'driver', '활동별 안전 체크리스트': 'activity',
         '비상연락망': 'contacts', '인솔자 명단': 'contacts', '요보호 학생 명단': 'contacts',
         '불참 학생 지도 계획': 'absent', '불참자 지도 계획': 'absent', '불참자 명단': 'absent',
         '자체점검표': 'selfcheck', '사안보고서': 'incident',
         '동아리 연간 지도 계획': 'club_year', '연간 지도 계획': 'club_year', '동아리 출석부': 'club_roll',
         '부서 희망·배정표': 'club_choice', '동아리 만족도 설문지': 'club_poll', '심사 기준표': 'hire_basis',
         '서류 심사표': 'hire_paper', '면접 심사표': 'hire_talk', '심사 집계표': 'hire_total',
         '만족도 결과표': 'result_poll', '정산 내역': 'result_money', '경비 정산 내역': 'result_money', '전후 사진': 'result_before'}
NAMES.update({n: k for k, n in BLANKS.items()})
# 활동별 안전 점검표 묶음: 고르는 이름 → 틀의 소제목에 든 말(틀 차례대로). 버스 이동은 교통안전 점검표(bus)를 따로 쓴다
ACTIVITIES = {'음식': '음식', '숙소': '숙소', '화재': '화재예방', '수상': '수상활동', '갯벌': '갯벌활동',
              '산행': '산행활동', '캠핑': '캠핑', '전시·공연': '전시및공연', '겨울': '겨울철'}
DEPART_FIELDS = {'체험 기간': (0, 3), '출발 일시': (1, 1), '출발 장소': (1, 3), '목적지': (2, 1), '학반': (2, 3),
                 '학생 수': (3, 1), '차량 수': (3, 3)}
# 값을 적을 수 있는 칸: form → (표를 찾는 말, {칸 이름: (줄, 열)})
FIELDS = {
    'depart': ('출발장소', DEPART_FIELDS),
    'club_year': ('부서명', {'부서명': (0, 1), '대상 학반': (0, 3), '지도 교사': (1, 1), '지도 강사': (1, 3),
                            '장소': (2, 1), '요일과 교시': (2, 3), '준비물': (3, 1)}),
    'club_choice': ('담임교사', {'학반': (0, 1), '담임 교사': (0, 3)}),
    'club_roll': ('부서명', {'부서명': (0, 1), '지도 교사': (1, 1), '지도 강사': (1, 3)}),
    'hire_total': ('모집인원', {'모집 인원': (0, 3)}),
    'stage': ('공연이름', {'공연 이름': (0, 1), '공연 일자': (0, 3), '장소': (1, 1), '주최·주관': (1, 3),
                          '인솔 교사': (2, 1), '보조인력': (2, 3), '참가 학생': (3, 1), '차량': (3, 3)}),
    'result_poll': ('조사이름', {'조사 이름': (0, 1), '조사 대상': (1, 1)}),
    'result_money': ('체험학습이름', {'체험학습 이름': (0, 1)}),
    'result_before': ('사업이름', {'사업 이름': (0, 1)}),
}
# form마다 더 적을 수 있는 것
OPTIONS = {'activity': {'activities'}, 'club_year': {'year', 'periods', 'hours', 'lessons'},
           'club_choice': {'year', 'rows'}, 'club_roll': {'year', 'semester', 'dates', 'rows'}, 'hire_basis': {'times'},
           'result_poll': {'dates', 'target', 'replied', 'stay', 'areas', 'counts', 'average_only'},
           'result_money': {'dates', 'students', 'settled', 'refunded', 'income', 'spend', 'refund_each'},
           'result_photos': {'captions'}, 'result_before': {'dates', 'places'}}
MEETING_KEYS = ('minutes', 'roster')
CHECK = '[확인 필요]'   # 입력에 없는 값 — 짐작해 채우지 않는다
MAX_LOG_ROWS = 24      # A4 한 쪽에 드는 지도일지 줄(견본은 20줄)
FULL_LOG_ROWS = 22     # 견본 줄 높이 그대로 한 쪽에 드는 줄. 더 많으면 줄 높이를 줄인다
MAX_ATT_ROWS = 25      # 출석부 학생 줄
MAX_DATES = 10
MAX_AGENDA = 10        # 협의 안건 줄
MAX_LESSONS = 40       # 연간 지도 계획 줄(한 쪽에 다 들어가지 않으면 머리 줄을 되풀이해 다음 쪽으로)
MAX_CLUB_DATES, MAX_CLUB_ROWS, MAX_CHOICE_ROWS = 13, 24, 28
MIN_SEATS, MAX_SEATS = 4, 80   # 명부 칸(두 줄로 나란히, 40칸이 한 쪽)


def form_key(name):
    key = NAMES.get(name, name)
    if key not in FORMS:
        raise ValueError('form은 "log"(지도일지)·"attendance"(출석부)·"minutes"(협의록)·"roster"(참석자 명부) 가운데 하나로 적어 주세요. '
                         f'빈 양식 붙임은 {"·".join(f"{k}({n})" for k, n in BLANKS.items())}이에요')
    return key


def form_name(key):
    return BLANKS.get(key) or {'log': '지도일지', 'attendance': '출석부', 'minutes': '협의록', 'roster': '참석자 명부'}.get(key, key)


def validate(block):
    key = form_key(block.get('form'))
    for k in ('label',) if key in BLANKS else ('label', 'title'):
        if not isinstance(block.get(k), str) or not block[k].strip():
            raise ValueError(f'form 블록에 {k}을(를) 적어 주세요. 예: "[붙임1] 영어캠프 출석부"')
    if key in BLANKS:
        validate_blank(key, block)
    elif key in MEETING_KEYS:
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
            if not isinstance(d.get('contents', []), list) or len(d.get('contents', [])) > periods or \
                    not all(isinstance(c, str) for c in d.get('contents', [])):
                raise ValueError(f'{d["date"]}의 contents는 글자로 적은 지도 내용 목록으로, 차시 수({periods}) 이하로 적어 주세요')
            for k in ('teacher', 'target', 'time', 'note'):
                if k in d and not isinstance(d[k], str):
                    raise ValueError(f'{d["date"]}의 {k}는 글자로 적어 주세요')
    return key


def validate_blank(key, block):
    acts = block.get('activities')
    if key == 'activity':
        if not isinstance(acts, list) or not acts or any(a not in ACTIVITIES for a in acts):
            raise ValueError(f'활동별 안전 점검표에는 이번 활동에 맞는 묶음(activities)을 골라 적어 주세요: {", ".join(ACTIVITIES)}')
    elif acts is not None:
        raise ValueError('activities는 활동별 안전 점검표(form: activity)에만 적어요')
    fields, can = block.get('fields', {}), FIELDS.get(key, ('', {}))[1]
    if not isinstance(fields, dict) or any(k not in can or not isinstance(v, str) for k, v in fields.items()):
        raise ValueError(f'{BLANKS[key]}의 fields에는 글자로 적어요. 적을 수 있는 칸: {", ".join(can)}' if can else
                         f'{BLANKS[key]}에는 fields를 적을 칸이 없어요')
    known = {'kind', 'form', 'label', 'fields', 'variant', 'activities'} | OPTIONS.get(key, set())
    extra = [k for k in block if k not in known and not k.startswith('_')]
    if key in {**CLUB, **RESULT} and extra:
        raise ValueError(f'{BLANKS[key]}에 쓸 수 없는 항목이에요: {", ".join(extra)}. '
                         f'적을 수 있는 것: {", ".join(sorted(OPTIONS.get(key, set()) | ({"fields"} if can else set()))) or "label"}')

    def number(name, low, high, what):
        v = block.get(name)
        if v is not None and (type(v) is not int or not low <= v <= high):
            raise ValueError(f'{BLANKS[key]}의 {name}({what})은 {low}~{high} 사이 정수로 적어 주세요')
    number('year', 2020, 2099, '학년도')
    number('semester', 1, 2, '학기')
    number('times', 1, 9, '면접할 배수')
    number('periods', 1, 8, '하루 차시 수')
    number('hours', 1, 200, '교육과정 동아리 시수')
    number('rows', 2, MAX_CLUB_ROWS if key == 'club_roll' else MAX_CHOICE_ROWS, '학생 줄 수')
    if key == 'club_roll' and block.get('dates') is not None:
        dates = block['dates']
        if not isinstance(dates, list) or not dates or any(not isinstance(d, str) or not month_day(d) for d in dates):
            raise ValueError('동아리활동 출석부의 dates는 활동 날짜 목록으로 적어 주세요. 예: ["4/21", "4/28"]')
        if len(dates) > MAX_CLUB_DATES:
            raise ValueError(f'동아리활동 출석부 날짜는 {MAX_CLUB_DATES}일까지 한 쪽에 들어가요. 학기마다 한 장씩 나누고, 한 학기가 {MAX_CLUB_DATES}일을 넘으면 두 장으로 나눠 이어서 넣어 주세요')
    if key == 'club_year' and block.get('lessons') is not None:
        lesson_rows(block)
    if key in RESULT:
        RESULT_CHECK[key](block)


def month_day(text):
    """'4/21'·'2027-04-21' → (4, 21). 달력에 없는 날이면 None."""
    m = re.fullmatch(r'(?:(\d{4})-)?(\d{1,2})[-/](\d{1,2})', text.strip())
    try:
        return m and (lambda d: (d.month, d.day))(datetime.date(int(m[1] or 2028), int(m[2]), int(m[3])))
    except ValueError:
        return None


def school_year(block, rows):
    """적은 학년도. 없으면 첫 활동 날짜의 학년도(1·2월은 앞 해)로 본다."""
    first = rows[0][0]
    return block.get('year') or first.year - (first.month < 3)


def lesson_rows(block):
    """연간 지도 계획의 줄: 날짜순으로 놓고 요일과 차시를 계산한다. 교육과정 시수(hours)와 다르면 멈춘다."""
    lessons = block['lessons']
    if not isinstance(lessons, list) or not 2 <= len(lessons) <= MAX_LESSONS or not all(isinstance(x, dict) for x in lessons):
        raise ValueError(f'lessons는 활동 날마다 한 줄씩, 2~{MAX_LESSONS}줄 목록으로 적어 주세요. 예: [{{"date": "2027-04-21", "topic": "…", "content": "…"}}]')
    out = []
    for x in lessons:
        try:
            day = datetime.date.fromisoformat(x.get('date', ''))
        except (TypeError, ValueError):
            raise ValueError(f'lessons의 date는 "2027-04-21"처럼 연도까지 적어 주세요. 요일을 계산해요: {x.get("date")!r}') from None
        n = x.get('periods', block.get('periods'))
        if n is None:
            raise ValueError('하루 몇 차시인지 periods에 적어 주세요. 적지 않으면 차시와 합계를 셀 수 없어요. 예: "periods": 2')
        if type(n) is not int or not 1 <= n <= 8:
            raise ValueError(f'{day}의 periods(그날 차시 수)는 1~8 사이 정수로 적어 주세요')
        bad = [k for k in x if k not in ('date', 'periods', 'topic', 'content', 'change')]
        if bad or any(not isinstance(x.get(k, ''), str) for k in ('topic', 'content', 'change')):
            raise ValueError(f'{day} 줄에는 date·periods·topic(주제)·content(활동 내용)·change(바뀐 점)만 적을 수 있어요')
        out.append((day, n, x.get('topic', ''), x.get('content', ''), x.get('change', '')))
    out.sort(key=lambda r: r[0])
    twice = sorted({str(a[0]) for a, b in zip(out, out[1:]) if a[0] == b[0]})
    if twice:
        raise ValueError(f'lessons에 같은 날짜가 두 번 있어요: {", ".join(twice)}')
    year = school_year(block, out)
    off = [str(r[0]) for r in out if year and not datetime.date(year, 3, 1) <= r[0] < datetime.date(year + 1, 3, 1)]
    if off:
        raise ValueError(f'{year}학년도가 아닌 날짜가 있어요: {", ".join(off)}')
    total = sum(r[1] for r in out)
    if block.get('hours') not in (None, total):
        raise ValueError(f'활동 날짜로 센 {total}차시와 교육과정 동아리 시수 {block["hours"]}차시가 달라요. 날짜나 시수를 확인해 주세요')
    return out


# ---- 칸 도우미 ----
def _addr(tc):
    return tc.find('hp:cellAddr', NS)


def _span(tc):
    return tc.find('hp:cellSpan', NS)


def _sz(tc):
    return tc.find('hp:cellSz', NS)


def set_text(tc, text):
    """칸의 첫 문단 글을 바꾼다(글자 모양은 칸의 첫 run 그대로). 글에 \\n이 있으면 줄마다 문단을 둔다."""
    if '\n' in text:
        return set_lines(tc, text.split('\n'))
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


def _fit_time(tbl, times):
    """'5~6교시'·'14:00~15:30'이 한 줄에 들어가게 시간 칸을 넓히고 그만큼 지도 내용 칸을 줄인다."""
    cells = [tc for tr in tbl.findall('hp:tr', NS) for tc in tr.findall('hp:tc', NS)]
    now = next(tc for tc in cells if _addr(tc).get('colAddr') == '4')
    more = max((_wide(line) for t in times for line in t.split('\n')), default=0) + 120 - _room(now)
    if 0 < more <= 3600:
        for tc in cells:
            sign = {'3': -1, '4': 1}.get(_addr(tc).get('colAddr'), 0)
            _sz(tc).set('width', str(int(_sz(tc).get('width')) + sign * more))


def _fit_log(tbl, periods, unit, room):
    """줄 높이를 글에 맞춘다. 다 넣어도 한 쪽에 들어가면 남는 높이를 견본 줄 높이까지 나눠 준다."""
    rows = tbl.findall('hp:tr', NS)[1:]
    need = []
    for i in range(0, len(rows), periods):
        day = rows[i:i + periods]
        hs = [max(_lines(tc) for tc in tr.findall('hp:tc', NS) if _span(tc).get('rowSpan') == '1') * 1300 + 280 for tr in day]
        tall = max((_lines(tc) * 1300 + 280 for tc in day[0].findall('hp:tc', NS) if _span(tc).get('rowSpan') != '1'), default=0)
        short = max(0, tall - sum(hs))
        need += [h + -(-short // periods) for h in hs]
    if sum(need) > room:
        raise ValueError('지도일지가 한 쪽을 넘어요. 날짜를 두 블록으로 나누거나 지도 내용·시간을 줄여 주세요')
    low, high = 0, unit                                  # 줄 높이를 모두 같게 두되, 글이 많은 줄만 더 높게
    while low < high:
        mid = (low + high + 1) // 2
        low, high = (mid, high) if sum(max(mid, h) for h in need) <= room else (low, mid - 1)
    heights = [max(low, h) for h in need]
    for i, tr in enumerate(rows):
        for tc in tr.findall('hp:tc', NS):
            _sz(tc).set('height', str(sum(heights[i:i + int(_span(tc).get('rowSpan'))])))


def fill_log(paras, block):
    tbl = _main_table(paras, '지도내용')
    _fit_time(tbl, [day.get('time', '') for day in block['days']])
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
                    _span(tc).set('rowSpan', str(periods))
                value = {0: str(seq), 1: day['date'], 2: day.get('target', ''), 3: contents[k] if k < len(contents) else '',
                         4: day.get('time', ''), 5: day.get('teacher', ''), 6: day.get('note', '')}.get(col, '')
                set_text(tc, value)
            tbl.append(tr)
    _fit_log(tbl, periods, unit, unit * FULL_LOG_ROWS)       # 견본 줄 높이로 22줄이 한 쪽에 꼭 든다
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


# ---- 학교 밖 활동 ----
MAX_GROW = 1700     # 칸에 적은 글이 길어져 늘어도 한 쪽에 남는 높이
PAGE_BODY = 70000   # 한 쪽에 들어가는 높이(머리말·꼬리말·여백을 뺀 74,267에서 붙임 줄과 줄 사이 여유를 뺀 값)


def _height(p):
    hs = [int(o.find('hp:sz', NS).get('height')) for r in p.findall('hp:run', NS) for o in r
          if o.find('hp:sz', NS) is not None]
    return max(hs, default=2600)     # 글 문단은 소제목(12pt, 위아래 띄움) 한 줄 높이로 넉넉히 잡는다


def fill_activity(paras, block):
    """고른 활동 묶음만 남기고 번호를 다시 매긴 뒤, 한 쪽에 들어가는 만큼 이어 붙인다."""
    want = set(block['activities'])
    heading = lambda p: None if p.find('.//hp:tbl', NS) is not None else re.match(r'\d+\.\s*(.+)', ''.join(p.itertext()).strip())
    first = next(i for i, p in enumerate(paras) if heading(p))
    groups = []
    for p in paras[first:]:
        m = heading(p)
        if m:
            text = m.group(1).replace(' ', '')
            groups.append((next(a for a, w in ACTIVITIES.items() if text.startswith(w)), m.group(1), []))
        groups[-1][2].append(p)
    del paras[first:]
    used, kept = sum(_height(p) for p in paras), [g for g in groups if g[0] in want]
    for i, (name, title, ps) in enumerate(kept):
        set_para(ps[0], f'{i + 1}. {title}')
        h = sum(_height(p) for p in ps)
        new_page = i > 0 and used + h > PAGE_BODY
        for p in ps:
            p.set('pageBreak', '0')
        if new_page:
            ps[0].set('pageBreak', '1')
        used = h if new_page else used + h
        paras.extend(ps)
    return {'form': 'activity', 'activities': [g[0] for g in kept]}


def _cells(tbl):
    return {(int(_addr(tc).get('rowAddr')), int(_addr(tc).get('colAddr'))): tc
            for tr in tbl.findall('hp:tr', NS) for tc in tr.findall('hp:tc', NS)}


def fill_fields(paras, block):
    """fields에 적힌 칸만 채운다. 적지 않은 칸은 손으로 쓰게 비워 둔다."""
    key = form_key(block['form'])
    word, where = FIELDS[key]
    fields = {k: v.strip() for k, v in (block.get('fields') or {}).items() if v.strip()}
    if fields:
        tbl = _main_table(paras, word)
        cells = _cells(tbl)
        for k, v in fields.items():
            set_text(cells[where[k]], v)
        grown = _grow_rows(tbl, {where[k][0] for k in fields})
        if grown > MAX_GROW:
            raise ValueError(f'{BLANKS[key]}의 칸 글이 길어서 한 쪽을 넘을 수 있어요. fields의 글을 줄여 주세요')
    return {'form': key, 'fields': fields}


# ---- 동아리활동·강사 모집·공연 ----
def _set_year(paras, block):
    """가운데 제목의 '20    학년도'에 학년도를 넣는다."""
    if block.get('year'):
        p = next(p for p in paras if re.match(r'20\s+학년도', ''.join(p.itertext()).strip()))
        set_para(p, re.sub(r'20\s+학년도', f'{block["year"]}학년도', ''.join(p.itertext()).strip()))


def _set_rows(tbl, first, count, foot=0, squeeze=True):
    """머리 줄 뒤(first번째부터)의 줄을 count개로 맞춘다. 맨 아래 foot줄은 그대로 뒤에 둔다. 채울 줄 목록을 돌려준다.
    견본보다 줄이 많으면 표 높이가 그대로이게 줄 높이를 줄인다(한 쪽을 넘지 않게). squeeze가 False면 줄 높이를 지킨다."""
    rows = tbl.findall('hp:tr', NS)
    body, tail = rows[first:len(rows) - foot], rows[len(rows) - foot:]
    for tr in rows[first:]:
        tbl.remove(tr)
    new = [copy.deepcopy(body[0] if i == 0 else body[-1] if i == count - 1 else body[1]) for i in range(count)]
    if count > len(body) and squeeze:
        for tr in new:
            _row_height(tr, int(_sz(tr.find('hp:tc', NS)).get('height')) * len(body) // count)
    for r, tr in enumerate(new + tail, first):
        for tc in tr.findall('hp:tc', NS):
            _addr(tc).set('rowAddr', str(r))
        tbl.append(tr)
    _resize_table(tbl)
    return new


def _grow_rows(tbl, rows):
    """글이 여러 줄이 된 줄의 높이를 늘린다. 늘어난 높이를 돌려준다."""
    before = int(tbl.find('hp:sz', NS).get('height'))
    for r, tr in enumerate(tbl.findall('hp:tr', NS)):
        cells = [tc for tc in tr.findall('hp:tc', NS) if _span(tc).get('rowSpan') == '1']
        if r in rows and cells:
            _row_height(tr, max(int(_sz(cells[0]).get('height')), max(_lines(tc) for tc in cells) * 1300 + 282))
    _resize_table(tbl)
    return int(tbl.find('hp:sz', NS).get('height')) - before


def _row_height(tr, h):
    for tc in tr.findall('hp:tc', NS):
        _sz(tc).set('height', str(h))


def _room(tc):
    """칸에서 글이 들어가는 너비(칸 너비에서 양옆 여백을 뺀 값)."""
    m = tc.find('hp:cellMargin', NS)
    if tc.get('hasMargin') != '1':
        m = next(tc.iterancestors(q('hp:tbl'))).find('hp:inMargin', NS)
    return int(_sz(tc).get('width')) - int(m.get('left')) - int(m.get('right'))


def _wide(text):
    """글 한 줄의 너비 어림(10pt 한컴산뜻돋움. 잰 폭보다 조금씩 넉넉하게 잡는다)."""
    return sum(960 if ord(c) > 0x2E80 else 500 if c == ' ' else 320 if c in '.,' else 460 if c in '()' else 590 for c in text)


def _lines(tc):
    """칸 글이 몇 줄이 될지 어림한다. 문단마다 낱말 단위로 줄을 바꾼다."""
    width, total = _room(tc), 0
    for p in tc.findall('hp:subList/hp:p', NS):
        used, n = 0, 1
        for word in ''.join(p.itertext()).split():
            w = _wide(word)
            if used and used + 500 + w > width:
                n, used = n + 1, w
            else:
                used += w + (500 if used else 0)
            while used > width:
                n, used = n + 1, used - width
        total += n
    return max(1, total)


def _paginate(paras, tbl, cap, next_cap):
    """줄 높이를 글에 맞추고, 한 쪽(cap)에 들어가지 않으면 머리 줄을 되풀이한 표로 나눠 다음 쪽에 둔다.
    표가 글자처럼 놓여 있어서 한글이 쪽 경계에서 스스로 나누지 못한다. 나눈 쪽 수를 돌려준다."""
    head, *rows = tbl.findall('hp:tr', NS)
    base = int(_sz(head.find('hp:tc', NS)).get('height'))
    need = [max(_lines(tc) for tc in tr.findall('hp:tc', NS)[2:]) * 1300 + 282 for tr in rows]     # 날짜·차시 칸은 늘 한 줄
    room = cap - base
    heights = [max(base, h) for h in need]
    if sum(heights) > room and sum(need) <= room:
        heights = [h + min((room - sum(need)) // len(need), max(0, base - h)) for h in need]
    # 나뉘면 첫 쪽에는 합계 표가 없어 그만큼 더 들어간다. 그만큼 더해서 한 쪽에 다 들어가 버리는 양이면 더하지 않는다
    spare = 5500 if sum(heights) > room + 5500 else 0
    parts, used = [[]], 0
    for tr, h in zip(rows, heights):
        _row_height(tr, h)
        if parts[-1] and used + h > (room + spare if len(parts) == 1 else next_cap - base):
            parts.append([])
            used = 0
        parts[-1].append(tr)
        used += h
    home = next(p for p in paras if any(t is tbl for t in p.iter(q('hp:tbl'))))
    edge = {i: [tc.get('borderFillIDRef') for tc in rows[i].findall('hp:tc', NS)] for i in (0, -1)}
    at = paras.index(home) + 1
    for k, part in enumerate(parts[1:], 1):
        for tr in part:
            tbl.remove(tr)
        p = copy.deepcopy(home)
        p.set('pageBreak', '1')
        t = next(p.iter(q('hp:tbl')))
        t.set('id', str(int(t.get('id')) + 7000 + k))
        for tr in t.findall('hp:tr', NS)[1:]:
            t.remove(tr)
        for i, tr in enumerate(part, 1):
            for tc in tr.findall('hp:tc', NS):
                _addr(tc).set('rowAddr', str(i))
            t.append(tr)
        _resize_table(t)
        paras.insert(at, p)
        at += 1
    for part in parts:      # 나뉜 표마다 첫 줄과 맨 아래 줄의 선을 견본 표와 같게
        for i, refs in edge.items():
            for tc, ref in zip(part[i].findall('hp:tc', NS), refs):
                tc.set('borderFillIDRef', ref)
    _resize_table(tbl)
    return len(parts)


def fill_club_year(paras, block):
    info = fill_fields(paras, block)
    rows = lesson_rows(block) if block.get('lessons') else []
    _set_year(paras, {**block, 'year': school_year(block, rows) if rows else block.get('year')})
    foot = _cells(_main_table(paras, '교육과정시수'))
    if block.get('hours'):
        set_text(foot[0, 3], f'동아리활동 {block["hours"]}차시')
    if not rows:
        return info
    done = 0
    tbl = _main_table(paras, '활동내용')
    cap = int(tbl.find('hp:sz', NS).get('height'))       # 견본(22줄)이 한 쪽에 꼭 들어가는 높이
    for tr, (day, n, topic, content, change) in zip(_set_rows(tbl, 1, len(rows)), rows):
        span = str(done + 1) if n == 1 else f'{done + 1}~{done + n}'
        done += n
        for tc, v in zip(tr.findall('hp:tc', NS), (f'{day.month}월 {day.day}일({"월화수목금토일"[day.weekday()]})', span, topic, content, change)):
            set_text(tc, v)
    sheets = _paginate(paras, tbl, cap, PAGE_BODY - 8000)
    set_text(foot[0, 1], f'{len(rows)}일, {done}차시')
    weekend = [f'{d.month}월 {d.day}일은 {"토" if d.weekday() == 5 else "일"}요일이에요' for d, *_ in rows if d.weekday() > 4]
    return {**info, 'days': len(rows), 'periods': done, 'sheets': sheets, 'to_check': weekend}


def _number_rows(new):
    for i, tr in enumerate(new, 1):
        set_text(tr.find('hp:tc', NS), str(i))


def fill_club_choice(paras, block):
    info = fill_fields(paras, block)
    _set_year(paras, block)
    if block.get('rows'):
        _number_rows(_set_rows(_main_table(paras, '1지망'), 1, block['rows']))
    return {**info, 'rows': block.get('rows', 24)}


def fill_club_roll(paras, block):
    info = fill_fields(paras, block)
    if block.get('year') or block.get('semester'):
        cell = _cells(_main_table(paras, '부서명'))[0, 3]
        set_text(cell, f'{block.get("year") or "20      "}학년도  {block.get("semester") or "    "}학기')
    tbl = _main_table(paras, '결석학생수')
    if block.get('rows'):
        _number_rows(_set_rows(tbl, 2, block['rows'], foot=2))
    dates = [month_day(d) for d in block.get('dates') or []]
    cells = _cells(tbl)
    for i, (m, d) in enumerate(dates):
        set_text(cells[0, 3 + i], str(m))
        set_text(cells[1, 3 + i], str(d))
    return {**info, 'dates': block.get('dates') or [], 'rows': block.get('rows', MAX_CLUB_ROWS)}


def fill_hire_basis(paras, block):
    if block.get('times'):
        cell = next(tc for tc in _cells(_main_table(paras, '다음순위')).values() if '배수를' in ''.join(tc.itertext()))
        set_text(cell, re.sub(r'\(\s*\)배수', f'{block["times"]}배수', ''.join(cell.itertext())))
    return {'form': 'hire_basis', 'times': block.get('times')}


# ---- 결과 보고 ----
# 만족도 문항은 현장체험학습 운영 매뉴얼 서식 10의 네 영역이다. 틀에는 1일형 문항이 들어 있고, 숙박형은 첫 영역이 숙소다.
STAY_AREA = {'name': '숙소', 'questions': ['이불과 화장실의 청결', '한 방을 쓴 인원', '방의 온도', '안전하게 지낼 수 있었는지', '이 숙소를 추천하고 싶은지']}
SCORES = (5, 4, 3, 2, 1)
FEW = 10                # 응답한 사람이 이보다 적으면 문항별 응답 수로 누가 어떻게 답했는지 짐작할 수 있다
MAX_POLL = 11000        # 만족도 문항 표가 견본(20문항)보다 이만큼 길어져도 한 쪽에 든다
MM = 7200 / 25.4


def half_up(x, digits=0):
    """반올림(0.5는 올림). 분수로 계산해 4.25가 4.2로 내려가지 않게 한다."""
    n = math.floor(Fraction(x) * 10 ** digits + Fraction(1, 2))
    return f'{n // 10 ** digits:,}' + (f'.{n % 10 ** digits:0{digits}d}' if digits else '')


def _iso(block, name, what):
    v = block.get(name)
    if v is None:
        return None
    try:
        return datetime.date.fromisoformat(v)
    except (TypeError, ValueError):
        raise ValueError(f'{what}({name}): "2027-05-20"처럼 적어 주세요. 요일을 계산해요: {v!r}') from None


def _iso_list(block, what, most=None):
    v = block.get('dates')
    if v is None:
        return []
    if not isinstance(v, list) or not v or most and len(v) > most or not all(isinstance(d, str) for d in v):
        raise ValueError(f'{what}(dates): ["2027-05-13", "2027-05-20"]처럼 목록으로 적어 주세요' + (f'({most}개까지: 첫날과 마지막 날)' if most else ''))
    days = [_iso({'dates': d}, 'dates', what) for d in v]
    if days != sorted(set(days)):
        raise ValueError(f'{what}(dates): 이른 날부터 한 번씩만 적어 주세요')
    return days


def day_text(day, before=None):
    """'2027. 5. 13.(목)'. 앞 날짜와 해가 같으면 해를 뺀다."""
    return ('' if before and before.year == day.year else f'{day.year}. ') + f'{day.month}. {day.day}.({"월화수목금토일"[day.weekday()]})'


def span_text(days):
    return day_text(days[0]) + (f'~{day_text(days[-1], days[0])}' if len(days) > 1 else '')


def days_text(days):
    """이어진 날은 '첫날~마지막 날', 떨어진 날은 쉼표로."""
    if len(days) > 1 and all((b - a).days == 1 for a, b in zip(days, days[1:])):
        return span_text(days)
    return ', '.join(day_text(d, days[i - 1] if i else None) for i, d in enumerate(days))


def _set_days(tbl, at, text):
    """날짜 칸. 한 줄에 들어가지 않으면 같은 달은 '~22.(금)'으로 줄이고, 그래도 길면 날짜와 날짜 사이에서 줄을 바꾼다."""
    tc = _cells(tbl)[at]
    set_text(tc, text)
    if _lines(tc) > 1:
        text = re.sub(r'(?<!\d)(\d{1,2}\. )(\d{1,2}\.\(.\)~)\1', r'\1\2', text)
        set_text(tc, text)
    if _lines(tc) > 1:
        lines = ['']
        for one in re.findall(r'[^~,]+(?:~|,\s?)?', text):
            if lines[-1] and _wide((lines[-1] + one).strip()) > _room(tc):
                lines.append('')
            lines[-1] += one
        set_text(tc, '\n'.join(x.strip() for x in lines))
    _grow_rows(tbl, {at[0]})


def _count(block, name, what, low=1, high=9999):
    v = block.get(name)
    if v is not None and (type(v) is not int or not low <= v <= high):
        raise ValueError(f'{what}({name}): {low}~{high:,} 사이 정수로 적어 주세요')
    return v


def _names(block, name, what, most, length):
    v = block.get(name)
    if v is not None and (not isinstance(v, list) or not 1 <= len(v) <= most or any(not isinstance(x, str) or not x.strip() or len(x) > length for x in v)):
        raise ValueError(f'{what}({name}): {length}자 안쪽 글자 목록으로 {most}개까지 적어 주세요')
    return [x.strip() for x in v or []]


def poll_areas(block):
    """설문 영역과 문항. 적지 않으면 틀의 문항(숙박형이면 첫 영역만 숙소로 바꾼다)."""
    if block.get('areas'):
        return block['areas']
    base = [{'name': n, 'questions': q} for n, q in DAY_AREAS]
    return [STAY_AREA] + base[1:] if block.get('stay') else base


DAY_AREAS = [('안전', ['떠나기 전 안전교육', '안전 준비(대피로 안내 등)', '체험한 곳의 청결', '안전하게 체험할 수 있었는지', '이곳을 추천하고 싶은지']),
             ('프로그램', ['재미와 배울 점', '공부에 도움이 되었는지', '학생 의견 반영', '알맞은 모둠 인원과 충분한 체험', '체험 강사의 말씨와 친절']),
             ('교통', ['운전기사의 친절', '안전 운전', '차량의 청결과 온도', '안전벨트', '교통수단 만족도']),
             ('식사', ['식사의 양', '식당의 청결', '맛과 위생', '식당 직원의 친절', '식당을 추천하고 싶은지'])]


def check_poll(block):
    _iso_list(block, '조사 기간', 2)
    target, replied = _count(block, 'target', '조사 대상 수'), _count(block, 'replied', '응답한 사람 수')
    if target and replied and replied > target:
        raise ValueError(f'응답한 사람({replied}명)이 조사 대상({target}명)보다 많아요')
    for name in ('stay', 'average_only'):
        if not isinstance(block.get(name, False), bool):
            raise ValueError(f'만족도 조사 결과표의 {name}는 true 또는 false로 적어 주세요')
    areas = block.get('areas')
    if areas is not None:
        if block.get('stay'):
            raise ValueError('stay는 매뉴얼 문항을 쓸 때만 적어요. areas에 적은 문항이 그대로 들어가요')
        ok = isinstance(areas, list) and 1 <= len(areas) <= 6 and all(
            isinstance(a, dict) and set(a) == {'name', 'questions'} and isinstance(a['name'], str) and 0 < len(a['name'].strip()) <= 8 and isinstance(a['questions'], list)
            and a['questions'] and all(isinstance(x, str) and x.strip() for x in a['questions']) for a in areas)
        if not ok:
            raise ValueError('areas는 영역마다 이름(8자 안쪽)과 문항 목록으로, 여섯 영역까지 적어 주세요. 예: [{"name": "프로그램", "questions": ["재미있었나요?"]}]')
    counts = block.get('counts')
    if counts is None:
        if block.get('average_only'):
            raise ValueError('average_only는 응답 수(counts)와 함께 적어요. 평균을 계산한 뒤 응답 수를 빼요')
        return
    total = sum(len(a['questions']) for a in poll_areas(block))
    if not isinstance(counts, list) or any(not isinstance(c, list) or len(c) != 5 or any(type(n) is not int or n < 0 for n in c) for c in counts):
        raise ValueError('counts는 문항마다 [5점, 4점, 3점, 2점, 1점] 응답 수를 적은 목록이에요. 예: [[86, 10, 0, 0, 0], …]')
    if len(counts) != total:
        raise ValueError(f'문항은 {total}개인데 응답 수(counts)는 {len(counts)}줄이에요')
    if replied is None:
        raise ValueError('응답한 사람 수(replied)를 적어 주세요')
    over = [i for i, c in enumerate(counts, 1) if sum(c) > replied]
    if over:
        raise ValueError(f'{over[0]}번 문항의 응답 수 합({sum(counts[over[0] - 1])}명)이 응답한 사람({replied}명)보다 많아요')


def mean(counts):
    n = sum(counts)
    return Fraction(sum(s * k for s, k in zip(SCORES, counts)), n) if n else None


def poll_means(block):
    """(문항 평균, 영역 평균, 전체 평균). 영역과 전체는 응답을 모두 더해 계산한다(답하지 않은 칸이 있어도 맞는다)."""
    counts, at, by_area = block['counts'], 0, []
    for a in poll_areas(block):
        part = counts[at:at + len(a['questions'])]
        by_area.append(mean([sum(x) for x in zip(*part)]))
        at += len(part)
    return [mean(c) for c in counts], by_area, mean([sum(x) for x in zip(*counts)])


def _ask_empty(cells, gaps):
    """값을 적은 붙임에서 빠진 칸에 [확인 필요]를 적고, 알릴 말을 돌려준다. gaps: (칸, 이름, 값이 있나, 적을 글)"""
    empty = [(at, name, text) for at, name, given, text in gaps if not given]
    for at, _, text in empty:
        set_text(cells[at], text)
    return [f'{", ".join(name for _, name, _ in empty)}{"이" if (ord(empty[-1][1][-1]) - 0xAC00) % 28 else "가"} 비어 있어요. 자료를 확인해 적어 주세요'] if empty else []


def _drop_notes(paras, *starts):
    paras[:] = [p for p in paras if not ''.join(p.itertext()).strip().startswith(starts)]


def _style_like(tc, other):
    tc.set('borderFillIDRef', other.get('borderFillIDRef'))


def fill_result_poll(paras, block):
    info = fill_fields(paras, block)
    cells = _cells(_main_table(paras, '조사이름'))
    days, target, replied, counts = _iso_list(block, '조사 기간', 2), block.get('target'), block.get('replied'), block.get('counts')
    if days:
        _set_days(_main_table(paras, '조사이름'), (0, 3), span_text(days))
    if target:
        set_text(cells[1, 1], f'{info["fields"].get("조사 대상", "")} {target}명'.strip())
    if replied:
        share = half_up(Fraction(100 * replied, target), 1).removesuffix('.0') if target else None
        set_text(cells[1, 3], f'{replied}명' + (f', {share}%' if share else ''))
    warn = [] if counts else ['문항별 응답 수가 비어 있어요. 설문 결과를 확인해 적어 주세요']
    if not counts and not block.get('areas') and not block.get('stay'):
        return {**info, 'questions': 20, 'to_check': warn}
    areas, only = poll_areas(block), bool(block.get('average_only'))
    each, by_area, whole = poll_means(block) if counts else ([], [], None)
    show = lambda x: '-' if x is None else half_up(x, 1)
    tbl, avg = _main_table(paras, '영역문항5점'), _main_table(paras, '만점)100점환산')
    grown = _poll_rows(tbl, avg, areas, counts, [show(x) for x in each], only)
    if grown > MAX_POLL:
        raise ValueError('만족도 문항이 많거나 길어서 한 쪽을 넘어요. 문항을 줄여 적거나 영역을 나누어 붙임을 두 개로 넣어 주세요')
    _poll_average(avg, [a['name'].strip() for a in areas], [show(x) for x in by_area], show(whole), show(whole and whole * 20), bool(counts))
    if only:
        set_para(next(p for p in paras if ''.join(p.itertext()).startswith('1. 문항별')), '1. 문항별 평균')
    if counts:
        who = info['fields'].get('조사 대상', '')
        warn += _ask_empty(cells, [((0, 1), '조사 이름', info['fields'].get('조사 이름'), CHECK), ((0, 3), '조사 날짜', days, CHECK),
                                   ((1, 1), '조사 대상 수', target, f'{who} {CHECK}'.strip())])
        _drop_notes(paras, '※ 응답자가 적어')
        if replied < FEW and not only:
            warn.append(f'응답한 사람이 {replied}명이라 문항별 응답 수를 보면 누가 어떻게 답했는지 짐작할 수 있어요. "average_only": true를 적으면 응답 수를 빼고 평균만 남겨요')
    return {**info, 'questions': sum(len(a['questions']) for a in areas), 'average': show(whole) if counts else None, 'to_check': warn}


def _poll_rows(tbl, avg, areas, counts, each, only):
    """문항 표를 영역과 문항에 맞춰 다시 짠다. 늘어난 높이를 돌려준다."""
    rows = tbl.findall('hp:tr', NS)
    before = int(tbl.find('hp:sz', NS).get('height'))
    area_cell = lambda tr: tr if _addr(tr[0]).get('colAddr') == '0' else None
    leads = [tr for tr in rows[1:] if area_cell(tr) is not None]
    lead, middle, last, edge = rows[1], rows[2], rows[-1], avg.findall('hp:tr', NS)[1].findall('hp:tc', NS)
    for tr in rows[1:]:
        tbl.remove(tr)
    total, no = sum(len(a['questions']) for a in areas), 0
    for area in areas:
        n = len(area['questions'])
        for j, question in enumerate(area['questions']):
            tr = copy.deepcopy(lead if no == 0 else last if no == total - 1 else middle)
            if area_cell(tr) is not None:
                tr.remove(tr[0])
            if total == 1:      # 문항이 하나면 위아래 바깥 선이 한 줄에 모인다
                for tc in tr:
                    _style_like(tc, edge[-1] if tc is tr[-1] else edge[1])
            if j == 0:
                top, bottom = no == 0, no + n == total
                cell = copy.deepcopy((leads[0] if top else leads[-1] if bottom else leads[1])[0])
                if top and bottom:
                    _style_like(cell, edge[0])
                _span(cell).set('rowSpan', str(n))
                set_text(cell, area['name'].strip())
                tr.insert(0, cell)
            values = [f'{no + 1}. {question.strip()}'] + ([str(x) for x in counts[no]] + [each[no]] if counts else [''] * 6)
            for tc, v in zip(tr[1:] if j == 0 else tr, values):
                set_text(tc, v)
            for tc in tr:
                _addr(tc).set('rowAddr', str(no + 1))
            tbl.append(tr)
            no += 1
    if only:
        for tr in tbl.findall('hp:tr', NS):
            cut = [tc for tc in tr if 2 <= int(_addr(tc).get('colAddr')) <= 6]
            room = sum(int(_sz(tc).get('width')) for tc in cut)
            for tc in cut:
                tr.remove(tc)
            _sz(tr[-2]).set('width', str(int(_sz(tr[-2]).get('width')) + room))
            _addr(tr[-1]).set('colAddr', '2')
    heights = []
    for tr in tbl.findall('hp:tr', NS):
        one = [tc for tc in tr if _addr(tc).get('colAddr') != '0' or not heights]
        h = max(int(_sz(one[-1]).get('height')), max(_lines(tc) for tc in one) * 1300 + 282)
        for tc in one:
            _sz(tc).set('height', str(h))
        heights.append(h)
    for tr in tbl.findall('hp:tr', NS)[1:]:
        if _addr(tr[0]).get('colAddr') == '0':
            r, n = int(_addr(tr[0]).get('rowAddr')), int(_span(tr[0]).get('rowSpan'))
            _sz(tr[0]).set('height', str(sum(heights[r:r + n])))
    _resize_table(tbl)
    tbl.find('hp:sz', NS).set('height', str(sum(heights)))
    return sum(heights) - before


def _poll_average(tbl, names, by_area, whole, hundred, filled):
    """영역별 평균 표의 칸 수를 영역 수에 맞춘다. 영역이 하나면 전체와 같으니 전체만 둔다."""
    if len(names) == 1:
        names, by_area = [], []
    width, tail = int(tbl.find('hp:sz', NS).get('width')), int(_sz(tbl.find('hp:tr/hp:tc', NS)).get('width'))
    if not names:
        tail = width // 2
    each = (width - 2 * tail) // len(names) if names else 0
    texts = [names + ['전체(5점 만점)', '100점 환산'], (by_area + [whole, hundred]) if filled else [''] * (len(names) + 2)]
    for tr, values in zip(tbl.findall('hp:tr', NS), texts):
        old = tr.findall('hp:tc', NS)
        for tc in old:
            tr.remove(tc)
        for c, v in enumerate(values):
            tc = copy.deepcopy(old[0] if c == 0 else old[-1] if c == len(values) - 1 else old[1])
            _addr(tc).set('colAddr', str(c))
            _sz(tc).set('width', str(width - each * len(names) - tail if c == len(values) - 1 else tail if c >= len(names) else each))
            set_text(tc, v)
            tr.append(tc)
    _resize_table(tbl)
    if any(_lines(tc) > 1 for tc in tbl.find('hp:tr', NS).findall('hp:tc', NS)[:len(names)]):     # 긴 영역 이름
        _grow_rows(tbl, {0})


TERMS = r'[+＋;\n]|,\s|(?<=[^\d\s]),|\s/\s'
PRICE = r'\d\s?원'      # '교원', '원고료'의 원은 값이 아니다
LABEL = r'\d[\d,\s~·ㆍ‧•∼～–-]*(?:학년|학기|인승)'      # 센 수가 아니라 이름에 든 수
PEOPLE = r'\s*(?:학생|교원|교사|교직원|인솔 ?(?:교원|교사|교직원)|보호자|학부모|남|여|남학생|여학생|\d+\s?(?:반|학년))\s?(\d[\d,]*)\s?명\s*'


def join_counts(formula):
    """곱하는 자리에 혼자 있는 괄호의 더하기와 빼기를 셈한다: '7,000원 × (학생 46명 + 교원 4명)' → '7,000원 × 50명'."""
    def one(m):
        if re.fullmatch(f'{PEOPLE}(?:(?:,|및){PEOPLE})+', m[2]):      # '(학생 46명, 교원 4명)'. '(전체 60명, 참가 58명)'은 더하지 않는다
            people = sum(int(n.replace(',', '')) for n in re.findall(r'(\d[\d,]*)\s?명', m[2]))
            return f'{m[1]} {people:,}명 '
        bits = re.split(r'([+＋]|\s[-−–]\s|(?<=[명인원])[-−–])', m[2])
        ends = [re.search(r'(\d[\d,]*)\s?(\D*)$', x) for x in bits[::2]]
        if len(bits) < 3 or not all(ends) or re.search(r'[×xX*]', m[2]):
            return m[0]
        total = sum(int(e[1].replace(',', '')) * (1 if i == 0 or bits[2 * i - 1] in '+＋' else -1) for i, e in enumerate(ends))
        return f'{m[1]} {total:,}{ends[-1][2].strip()} '
    return re.sub(r'(^|[×xX*])\s*\(([^()]*)\)\s*(?=$|[×xX*+＋,;/=\n※(])', one, formula)


def formula_value(formula):
    """'45인승 4대 × 450,000원' → 1,800,000. 곱하는 자리마다 마지막 숫자를 쓴다. 괄호 안은 설명으로 보고 뺀다.
    더하기, 쉼표, 빗금, 줄바꿈으로 이은 산출식도 된다. 헷갈리면 틀렸다고 하지 않고 None(검산하지 않음):
    곱셈이 없을 때, 만·천·%처럼 바꿔 읽는 수, '4대 45인승'이나 '96명 - 5,000원'처럼 센 수 뒤에 다른 수가 또 있을 때."""
    total, text = Fraction(0), join_counts(formula).split('=')[0]
    bare = re.sub(r'\([^()]*\)', ' ', text)
    if re.search(LABEL + r'\s*\([^()]*\d', text) or re.search(PRICE, text) and not re.search(PRICE, bare) and re.search(r'\d', bare):
        return None      # '1·2학년(31명)', '강사 1명(시간당 40,000원)'은 괄호 안이 센 수나 값이다
    while (less := re.sub(r'\([^()]*\)|\[[^\[\]]*\]', ' ', text)) != text:
        text = less
    if re.search(r'\d\s?(?:만|천|백|%)|\d\s?/\s?\d', text):
        return None
    # '45인승 × 4대', '500ml × 96개'에서 앞 것은 크기를 설명하는 수라 곱하지 않는다
    text = re.sub(r'(?<![\d,.])\d[\d,]*\s?(?:인승|인실|(?:학년|ml|mL|㎖|L|리터|kg|g|cm|mm)(?![가-힣A-Za-z]))[^×xX*\d]*[×xX*]', ' ', text)
    for part in re.split(TERMS, text):
        parts = re.split(r'[×xX*]', part)
        factors = [re.findall(r'\d[\d,]*(?:\.\d+)?', x) for x in parts]
        if len(factors) < 2 or not all(factors) or any(re.search(r'\d\s?(?:원|명|대|회|일|박|시간|개)\D*\d', x) for x in parts):
            return None
        total += math.prod(Fraction(f[-1].replace(',', '')) for f in factors)
    return int(total) if total.denominator == 1 else None


def from_parents(name):
    """보호자에게 걷은 돈의 줄인가. '교육청 지원금(보호자 부담금 지원)'과 '보호자 부담금(교육청 지원)'은 지원금이다."""
    if re.search(r'\((?![^()]*(?:제외|미포함|차감|대상 외|뺀|빼고|비지원|미지원|지원\s?(?:없|안\s|받지)))[^()]*(?:지원|보조)[^()]*\)', name):
        return False
    bare = re.sub(r'\([^()]*\)', ' ', name)
    return bool(re.search(r'(?:보호자|학부모|수익자)\s?(?:부담|납부)|참가비', bare)) and not re.search(r'지원|보조', bare)


def payers(income, students):
    """(보호자 부담금을 낸 사람 수, 적어도 돌려받은 사람 수). 산출식의 곱하는 자리마다 '○○명'을 읽는다.
    읽지 못하거나, '체험비 90명 + 식비 90명'처럼 헷갈리거나, 학년마다 낸 돈이 다르면 낸 사람 수를 None으로 둔다."""
    people, rates, sure = [], set(), True
    for x in income:
        if not from_parents(x['name']):
            continue
        text = re.sub(r'\([^()]*\)|(?<![\d,])1\s?[명인](?:\s?[당에]|(?=\s?\d[\d,]*\s?원\s?[×xX*]))', ' ',      # '1명당 15,000원'의 1명은 낸 사람 수가 아니다
                      join_counts(x.get('formula', '')).split('※')[0])
        found = 0
        for part in re.split(TERMS, text):
            n = re.findall(r'(\d[\d,]*)\s?(?:명|인(?![가-힣]))', part) or re.findall(r'원\s*[×xX*]\s*(\d[\d,]*)\s*$', part)
            if n and '원' not in part and not re.search(r'[×xX*]', part) and re.search(r'[×xX*]', text):
                sure = False        # '15,000원 × 18명, 지원 2명 제외'
            elif len(n) == 1 and int(n[0].replace(',', '')):
                people.append(int(n[0].replace(',', '')))
                value, found = formula_value(part), found + 1
                rates.add(value and Fraction(value, people[-1]))
            elif n or re.search(r'[×xX*]', part):
                sure = False
        sure = sure and found > 0
    if sure and (set(people) == {students} or sum(people) == students and len(rates) == 1 and None not in rates):
        return students, students
    return people[0] if sure and len(people) == 1 else None, min(people + [students]) if people else 1


def money(block):
    """정산 계산: 걷은 돈, 쓴 돈, 남은 돈, 1명당 돌려준 금액과 확인할 것. 수입과 지출이 없으면 None."""
    days = _iso_list(block, '체험 날짜')
    settled, refunded = _iso(block, 'settled', '정산한 날'), _iso(block, 'refunded', '돌려준 날')
    students, each = _count(block, 'students', '참가 학생 수'), _count(block, 'refund_each', '1명당 돌려준 금액', 0, 9_999_999)
    if days and settled and settled < days[-1]:
        raise ValueError('정산한 날(settled)이 체험이 끝난 날보다 빨라요')
    if settled and refunded and refunded < settled:
        raise ValueError('돌려준 날(refunded)이 정산한 날보다 빨라요')
    income, spend = block.get('income'), block.get('spend')
    if income is None and spend is None:
        return None
    for name, rows, keys, most in (('income', income, {'amount'}, 6), ('spend', spend, {'parents', 'school'}, 12)):
        if not isinstance(rows, list) or not 1 <= len(rows) <= most or not all(isinstance(x, dict) for x in rows):
            raise ValueError(f'정산 내역에는 수입(income)과 지출(spend)을 함께 적어 주세요. {name}은 {most}줄까지 적을 수 있어요')
        for x in rows:
            who = x.get('name')
            if not isinstance(who, str) or not who.strip() or set(x) - keys - {'name', 'formula'} or not isinstance(x.get('formula', ''), str):
                raise ValueError(f'{name}에는 name·formula·{"·".join(sorted(keys))}만 적을 수 있어요: {x}')
            sums = [x.get(k, 0) for k in keys]
            if any(type(v) is not int or v < 0 for v in sums):
                raise ValueError(f'{who}의 금액은 쉼표 없는 정수로 적어 주세요. 예: 1440000')
            if not sum(sums):
                raise ValueError('보호자 부담금이 0원이에요. 보호자 부담금을 걷지 않았으면 이 붙임은 넣지 않아도 돼요' if name == 'income' and from_parents(who)
                                 else f'{who}의 금액이 0원이에요. 쓰지 않은 줄은 빼 주세요')
            value = formula_value(x.get('formula', ''))
            if value not in (None, sum(sums)):
                raise ValueError(f'{who}의 산출식({x["formula"]})은 {value:,}원인데 금액은 {sum(sums):,}원이에요')
    if not students:
        raise ValueError('참가 학생 수(students)를 적어 주세요. 남은 돈을 나누어 1명당 돌려준 금액을 계산해요')
    got = sum(x['amount'] for x in income if from_parents(x['name']))
    if not got:
        grant = next((x['name'] for x in income if from_parents(re.sub(r'\([^()]*\)', '', x['name']))), None)
        if grant:
            raise ValueError(f'‘{grant}’ 줄은 괄호 안에 지원이 있어 지원금으로 읽었어요. 보호자에게 걷은 돈이면 괄호를 빼고 "보호자 부담금"으로 적어 주세요')
        raise ValueError('수입에서 보호자 부담금 줄을 찾지 못했어요. 줄 이름을 "보호자 부담금"으로 적어 주세요. 걷지 않았으면 이 붙임은 넣지 않아도 돼요')
    paid, school = sum(x.get('parents', 0) for x in spend), sum(x.get('school', 0) for x in spend)
    other = sum(x['amount'] for x in income) - got
    if paid > got:
        raise ValueError(f'보호자 부담금으로 쓴 돈({paid:,}원)이 걷은 돈({got:,}원)보다 많아요')
    if school > other:
        raise ValueError(f'학교회계·지원금으로 쓴 돈({school:,}원)이 받은 돈({other:,}원)보다 많아요')
    left, warn = got - paid, []
    for x in income:      # 이름은 보호자 부담금인데 괄호에 '지원'이 있어 걷은 금액에서 뺀 줄
        if not from_parents(x['name']) and from_parents(re.sub(r'\([^()]*\)', '', x['name'])):
            warn.append(f'‘{x["name"]}’ 줄은 지원금으로 보고 걷은 금액에 넣지 않았어요. 보호자에게 걷은 돈이면 괄호에서 지원이라는 말을 빼 주세요')
    paying, back = payers(income, students)
    parts, rates = [], {}       # 걷은 돈이 같아도 학년마다 쓴 돈이 다르면 돌려준 돈도 다르다
    for t in (t for x in spend if x.get('parents') for t in re.split(TERMS, re.sub(r'\([^()]*\)|(?<![\d,])1\s?[명인]\s?당', ' ', join_counts(x.get('formula', ''))))):
        n = [int(k.replace(',', '')) for k in re.findall(r'(\d[\d,]*)\s?명', t)]
        if len(n) == 1 and 0 < n[0] < students:
            rate = Fraction(formula_value(t) or 0, n[0])
            rates[rate] = rates.get(rate, 0) + n[0]
            parts.append(n[0])
    if paying == students and sum(parts) >= students and (0 in rates or set(rates.values()) != {students}):
        paying, back = None, min(parts)
    # back: 돌려받는 사람. 불참해서 따로 돌려받은 사람과 내지 않은 사람은 빠진다
    if not left:
        each = each or 0
    elif each is None and paying != students:
        warn.append((f'보호자 부담금을 낸 사람 수({paying}명)와 참가 학생 수({students}명)가 달라서' if paying else '보호자 부담금을 낸 사람 수를 산출식에서 하나로 읽지 못해서')
                    + ' 1명당 돌려준 금액을 계산하지 않았어요. 실제로 돌려준 금액을 확인해 주세요(refund_each)')
    elif each is None:
        each = left // students if left % students == 0 else left // students // 10 * 10
    if each is not None:
        if each * back > left:
            raise ValueError(f'1명당 {each:,}원씩 {back}명에게 돌려주면 남은 돈 {left:,}원보다 많아요')
        if paying and each * back < left:
            warn.append(f'남은 {left:,}원을 {back}명에게 {each:,}원씩 돌려주면 {left - each * back:,}원이 남아요. '
                        + ('불참 학생에게 따로 돌려준 돈이면 본문에 한 줄 적어 주세요' if paying > students else '어떻게 할지 행정실과 정해 주세요'))
    if other > school:
        warn.append(f'학교회계·지원금이 {other - school:,}원 남아요. 어떻게 처리했는지 행정실에 확인해 주세요')
    ten = datetime.timedelta(days=10)
    if settled is None:
        warn.append('정산한 날이 비어 있어요. 마친 뒤 10일 안에 정산해야 해요' + (f'({day_text(days[-1] + ten)}까지)' if days else ''))
    elif days and settled > days[-1] + ten:
        warn.append(f'마친 뒤 10일({day_text(days[-1] + ten)})이 지나 정산했어요')
    if left and refunded is None:
        warn.append('돌려준 날이 비어 있어요. 정산한 날부터 10일 안에 정산 내역을 보호자에게 알리고 남은 돈을 돌려줘요' + (f'({day_text(settled + ten)}까지)' if settled else ''))
    elif left and settled and refunded > settled + ten:
        warn.append(f'정산한 뒤 10일({day_text(settled + ten)})이 지나 돌려줬어요')
    return {'got': got, 'paid': paid, 'left': left, 'each': each, 'warn': warn, 'settled': settled, 'refunded': refunded}


def fill_result_money(paras, block):
    info, sums = fill_fields(paras, block), money(block)
    cells = _cells(_main_table(paras, '체험학습이름'))
    days, settled = _iso_list(block, '체험 날짜'), _iso(block, 'settled', '정산한 날')
    if days:
        _set_days(_main_table(paras, '체험학습이름'), (0, 3), days_text(days))
    if block.get('students'):
        set_text(cells[1, 1], f'{block["students"]}명')
    if settled or sums:
        set_text(cells[1, 3], day_text(settled) if settled else CHECK)
    asks = _ask_empty(cells, [((0, 1), '체험학습 이름', info['fields'].get('체험학습 이름'), CHECK), ((0, 3), '체험 날짜', days, CHECK)]) if sums else []
    _grow_rows(_main_table(paras, '체험학습이름'), {0, 1})
    if not sums:
        return {**info, 'to_check': ['수입과 지출이 비어 있어요. 정산 자료를 확인해 적어 주세요']}
    if days and len(days) == 2 and 2 <= (days[1] - days[0]).days <= 4:
        asks.append(f'체험 날짜를 {days_text(days)} 이틀만 적었어요. 이어진 일정이면 사이 날짜도 모두 적어 주세요')
    won = lambda n: f'{n:,}'
    for word, rows in (('구분산출내역', [(x['name'], x.get('formula', ''), won(x['amount'])) for x in block['income']]),
                       ('항목산출내역', [(x['name'], x.get('formula', ''), won(x.get('parents', 0)), won(x.get('school', 0)), won(x.get('parents', 0) + x.get('school', 0)))
                               for x in block['spend']])):
        tbl = _main_table(paras, word)
        for tr, values in zip(_set_rows(tbl, 1, len(rows), foot=1, squeeze=False), rows):
            for tc, v in zip(tr.findall('hp:tc', NS), values):
                set_text(tc, v)
        last = tbl.findall('hp:tr', NS)[-1].findall('hp:tc', NS)
        for c in range(2, len(last)):
            set_text(last[c], won(sum(int(r[c].replace(',', '')) for r in rows)))
        _grow_rows(tbl, set(range(1, len(rows) + 1)))
    rest = _cells(_main_table(paras, '걷은금액쓴금액'))
    back = day_text(sums['refunded']) if sums['refunded'] else CHECK if sums['left'] else '-'
    for c, v in enumerate((won(sums['got']), won(sums['paid']), won(sums['left']), CHECK if sums['each'] is None else won(sums['each']), back)):
        set_text(rest[1, c], v)
    if sum(_height(p) for p in paras) > PAGE_BODY:
        raise ValueError('정산 내역의 줄이 많아 한 쪽을 넘어요. 비슷한 항목을 묶어 주세요')
    _drop_notes(paras, '※ 보호자 부담금이 있으면', '※ 교육비를 지원받는')
    return {**info, 'left': sums['left'], 'each': sums['each'], 'to_check': asks + sums['warn']}


def fill_result_photos(paras, block):
    names = _names(block, 'captions', '사진 설명', 6, 40)
    if not names:
        return {'form': 'result_photos', 'photos': 6, 'to_check': ['사진과 사진 설명이 비어 있어요. 한글에서 넣어 주세요']}
    tbl = next(t for p in paras for t in p.iter(q('hp:tbl')))
    rows, lines = tbl.findall('hp:tr', NS), math.ceil(len(names) / 2)
    pictures = [rows[0]] + [copy.deepcopy(rows[2]) for _ in range(lines - 1)]
    captions = [copy.deepcopy(rows[1]) for _ in range(lines - 1)] + [rows[-1]]
    for tr in rows:
        tbl.remove(tr)
    for i, (above, below) in enumerate(zip(pictures, captions)):
        _row_height(above, round((84 if lines < 3 else 62) * MM))
        for tr, texts in ((above, ('', '')), (below, names[2 * i:2 * i + 2])):
            left, right = tr.findall('hp:tc', NS)
            set_text(left, texts[0])
            if len(names) == 2 * i + 1:     # 홀수면 마지막 사진은 두 칸을 합쳐 가운데에 크게 둔다
                _span(left).set('colSpan', '2')
                _sz(left).set('width', str(int(_sz(left).get('width')) + int(_sz(right).get('width'))))
                tr.remove(right)
            else:
                set_text(right, texts[1])
            tbl.append(tr)
    for r, tr in enumerate(tbl.findall('hp:tr', NS)):
        for tc in tr.findall('hp:tc', NS):
            _addr(tc).set('rowAddr', str(r))
    _grow_rows(tbl, set(range(1, 2 * lines, 2)))
    tbl.set('colCnt', '2')
    return {'form': 'result_photos', 'photos': len(names),
            'to_check': [f'사진 칸 {len(names)}곳이 비어 있어요. 한글에서 사진을 넣고 아래 안내 두 줄을 지워 주세요']}


def fill_result_before(paras, block):
    info, places, days = fill_fields(paras, block), _names(block, 'places', '고친 곳', 4, 12), _iso_list(block, '공사 기간', 2)
    head, many, one = [p for p in paras if p.find('.//hp:tbl', NS) is not None]        # 사업 이름 표, 여러 곳 표, 한 곳 표. 사업 이름에 '개선 전'이 들어갈 수 있어 자리로 찾는다
    cells = _cells(head.find('.//hp:tbl', NS))
    if days:
        _set_days(head.find('.//hp:tbl', NS), (0, 3), span_text(days))
    paras.remove(many if len(places) == 1 else one)
    if not places:
        return {**info, 'to_check': ['고친 곳과 사진이 비어 있어요. 고친 곳 이름(places)을 적고 한글에서 사진을 넣어 주세요']}
    asks = _ask_empty(cells, [((0, 1), '사업 이름', info['fields'].get('사업 이름'), CHECK), ((0, 3), '공사 기간', days, CHECK)])
    tbl = (one if len(places) == 1 else many).find('.//hp:tbl', NS)
    if len(places) > 1:
        for tr in _set_rows(tbl, 1, len(places), squeeze=False):
            _row_height(tr, round((43 if len(places) == 4 else 58) * MM))
        _resize_table(tbl)
    for tr, name in zip(tbl.findall('hp:tr', NS)[1:], places):
        set_text(tr.find('hp:tc', NS), name)
    _drop_notes(paras, '※ 같은 자리에서')
    return {**info, 'places': places, 'to_check': asks + [f'사진 칸 {2 * len(places)}곳이 비어 있어요. 한글에서 사진을 넣어 주세요']}


RESULT_CHECK = {'result_poll': check_poll, 'result_money': money,
                'result_photos': lambda b: _names(b, 'captions', '사진 설명', 6, 40),
                'result_before': lambda b: (_names(b, 'places', '고친 곳', 4, 12), _iso_list(b, '공사 기간', 2))}


def _as_is(key):
    return lambda paras, block: {'form': key}


FILL = {**{k: _as_is(k) for k in BLANKS}, **{k: fill_fields for k in FIELDS}, 'activity': fill_activity,
        'club_year': fill_club_year, 'club_choice': fill_club_choice, 'club_roll': fill_club_roll, 'hire_basis': fill_hire_basis,
        'result_poll': fill_result_poll, 'result_money': fill_result_money, 'result_photos': fill_result_photos, 'result_before': fill_result_before,
        'log': fill_log, 'attendance': fill_attendance, 'minutes': fill_minutes, 'roster': fill_roster}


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
