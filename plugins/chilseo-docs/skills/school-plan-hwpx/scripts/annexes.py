#!/usr/bin/env python3
"""계획 내용을 읽고 필요한 붙임을 추천하고, 고른 붙임을 계획 JSON에 넣는다.

작년 파일에 없던 붙임도 활동 성격(학교 밖·숙박·버스·외부 강사·협의회비…)을 보고 추천한다.
어떤 성격에 어떤 붙임이 따르는지는 칠서초 2026학년도 계획서들의 붙임과 경상남도교육청 2026학년도 현장체험학습 운영
매뉴얼(2026. 5. 수정)을 보고 정했다. 동아리활동·외부 강사 모집·공연은 정규 동아리만 다룬 도교육청 지침을 찾지 못해
2026 돌봄·방과후학교 운영 길라잡이와 계약제교원 운영 지침을 참고했다. 추천이라서 넣을지는 선생님이 정한다. 뺀 붙임은 계획 JSON의 annex_skip에 적어 두면
다시 권하지 않는다. 계획 본문에 빠지기 쉬운 기준(checks)도 함께 알려 준다.
제목이 결과 보고면 계획서 붙임 대신 결과 보고에 붙일 것(만족도 결과표, 정산 내역, 사진)과 마감을 알려 준다.

  python annexes.py 계획.json                 # 추천 목록(이유와 함께)
  python annexes.py 계획.json --json          # 같은 내용을 JSON으로
  python annexes.py 계획.json --add all -o 새계획.json          # 바로 넣을 수 있는 붙임을 모두 넣기
  python annexes.py 계획.json --add bus,driver -o 새계획.json   # 고른 것만 넣기
"""
from __future__ import annotations
import argparse, copy, datetime, itertools, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate  # noqa: F401  lxml이 있는 Python으로 바꾸거나 설치를 안내한다
import forms
from fixed_forms import fixed_form
from table_text import is_result

# 성격 → 계획 글에서 찾는 말. 계획 JSON의 traits로 고칠 수 있다: {"traits": {"버스": false, "숙박": true}}
TRAITS = {
    '학교 밖': r'(?:현장|교외|교내|생태|진로|직업|문화|역사|과학|농촌|안전)?\s?체험\s?학습|수학여행|수련\s?(?:활동|회)|현장\s?학습|견학|야영|소풍',
    '숙박': r'\d박\s?\d일|수학여행|야영',
    '버스': r'전세\s?버스|관광\s?버스|버스(?!킹)|차량\s?임차',
    '동아리': r'동아리',
    '강사 모집': r'강사\s?(?:\([^)]*\)\s?)?(?:공개\s?|추가\s?|신규\s?|재)*(?:모집|선정|선발|채용|위촉|임용|공고|공모|심사|초빙(?!\s?(?:연수|강연|특강|강의|수업|교육)))',
    '공연': r'공연|발표회|연주회|음악회|학예회|예술제|(?:예술|동아리)\s?축제|(?:예술|국악|음악|동아리|꿈끼)[가-힣\s]{0,4}한마당|'
            r'(?:합창|관악|국악|음악|댄스|무용|예술|동아리\s?경연)[가-힣\s]{0,6}대회',
    '외부 강사': r'외부\s?강사|강사\s?(?:초청|위촉|모집)|초청\s?강사',
    '수당': r'수당|강사료|강사비',
    '협의회비': r'협의회비',
}
# 한 해 계획처럼 여러 일을 함께 적는 문서 — 본문에 체험학습이 나와도 그 활동의 계획이 아니다
WHOLE_YEAR = (r'교육과정\s?운영\s?계획|학교\s?교육\s?계획|방학\s?(?:중\s?)?(?:운영\s?)?계획|기본\s?계획|'
              r'학교\s?안전|(?<!수영 )안전\s?교육|회의|위원회|다모임|규정|규칙|월\s?활동\s?(?:운영\s?)?계획|사업\s?계획서')
# 제목이 이러면 학교가 학생을 데리고 나가는 활동이 아니다: 가족이 하는 교외체험학습, 교직원·학부모 연수와 견학
NOT_OURS = (r'학교장\s?허가|체험\s?학습[가-힣\s]{0,6}(?:규정|규칙)|학부모\s?연수|'
            r'(?:교직원|교원|교사|학부모회)(?!.*(?:학생|학년|동행|동반|함께))\s?(?:[가-힣]+\s?){0,2}(?:견학|워크숍|연수|체험\s?학습|탐방|답사)')
# 제목으로만 알아보는 성격 — 본문에 스쳐 나오는 말로는 권하지 않는다. 뒤의 말이 제목에 있으면 그 성격이 아니다
TITLE_ONLY = {'동아리': r'(?:교사|교원|교직원|학부모회?|보호자)\s?(?:[가-힣]+\s?)?동아리|교육과정\s?운영\s?계획',
              '강사 모집': r'교육과정\s?운영\s?계획|(?:연수|강연|특강)\s?(?:외부\s?)?강사\s?초빙',
              '공연': r'관람|찾아오는|^(?!.*(?:학부모|보호자|가족|주민|어르신|이웃)[님들을를]*\s?초청).*초청|'
                      r'(?:연구|보고|독서|과학|탐구|말하기|토론|수학|사례)[가-힣\s]{0,6}발표회|'
                      r'^(?!.*(?:동아리|방과\s?후)).*(?:수업|성과)[가-힣\s]{0,6}발표회|교육과정\s?운영\s?계획'}
SCHOOL_BUS = r'(?:통학|스쿨|등하교|등교|하교)\s?(?:용\s?)?버스'    # 날마다 다니는 버스는 붙임 근거로 보지 않는다
RIDE = r'전세\s?버스|관광\s?버스|차량\s?임차|버스\s?\d|버스(?:로|를\s?(?:타|이용|빌)|\s?(?:이용|이동|편|임차))'   # 버스를 타고 나간다는 말
HALL = r'(?:회관|아트홀|아트센터|공연장|문화원|극장|콘서트홀)(?:에서|으로|까지)|' \
       r'장소\s?[:：]?\s?(?:(?!강당|체육관|본교|교내|시청각실|운동장|교실)[^.]){0,20}?(?:회관|아트홀|아트센터|공연장|문화원|극장|콘서트홀)'
CONSENT = r'(?<![활운행감공이노아작변진])동의'      # '활동의', '아동의'는 동의가 아니다
GUIDEBOOK = r'(?:방과\s?후|늘봄|돌봄)[가-힣\s]{0,12}강사[^.]{0,12}(?:뽑|모집|선발|채용|선정)'      # 길라잡이에 정해 둔 서식이 따로 있는 강사 모집
STAGE_OUT = r'(?<!전교생 )(?<!전학년 )(?<!전 학년 )(?<!학부모 )(?<!보호자 )참가|출연|출전|교외'           # 제목에 있으면 학교 밖으로 나가는 공연
VISIT_ONLY = r'사전\s?답사'        # 답사만 다녀오는 계획
IN_SCHOOL = r'(?:찾아오는|교내)\s?(?:[가-힣]+\s?){0,2}(?:체험(?:\s?학습)?|견학|야영)'   # 학교 안에서 하는 체험
OUTING = r'관람|탐방|답사|체험|졸업\s?여행|교육\s?여행|생존\s?수영'       # 버스를 타고 나가면 학교 밖 활동인 제목
ACTIVITY_WORDS = {
    '음식': r'식당|외식|뷔페|현지\s?식', '수상': r'수영|물놀이|수상\s?(?:활동|레저|스포츠|안전|체험)|래프팅|카약|요트|해수욕', '갯벌': r'갯벌',
    '산행': r'산행|등산|둘레길|숲길', '캠핑': r'캠핑|야영', '전시·공연': r'전시|공연|박물관|미술관|과학관|관람',
    '겨울': r'스키|썰매|스케이트|눈놀이'}

SCHOOL_TRIP, TRAINING = re.compile(r'수학여행'), re.compile(r'수련\s?(?:활동|회)')
# 매뉴얼이 1일형도 사전답사를 생략하지 못하게 한 활동. 전시 관람 같은 말에 걸리지 않게 활동 이름만 본다
HIGH_RISK = r'수영|물놀이|래프팅|카약|요트|해수욕|산행|등산|암벽|도예|스키|스케이트|패러글라이딩|장기\s?도보'

READY, VALUES, ELSEWHERE = '바로 넣을 수 있어요', '날짜나 안건을 알려 주시면 넣어요', '따로 준비해요'
PRIVATE = '결재 올리는 계획서에는 빈칸으로 두고, 채운 명단은 따로 보관해요.'


def _plan_text(data):
    """성격과 기준을 찾을 글. 이 도구가 본문 목록에 넣은 붙임 줄('현장체험학습 사안보고서 1부.')은 계획 내용이 아니라서 뺀다."""
    import build
    own = {id(p[i]) for p, i in listed_lines(data) if any(n in p[i]['text'] for n in forms.BLANKS.values())}
    data = {**data, 'pages': [[b for b in p if id(b) not in own] for p in data['pages']]}
    return re.sub(SCHOOL_BUS, ' ', f"{data.get('title', '')} {data.get('subject', '')} " + build.plan_text(data))


def traits(data):
    """{성격: 근거 낱말 또는 '선생님이 정함'} — 없는 성격은 빠진다."""
    given = data.get('traits', {})
    if not isinstance(given, dict) or any(k not in TRAITS or not isinstance(v, bool) for k, v in given.items()):
        raise ValueError(f'traits는 true·false로 적어 주세요. 적을 수 있는 성격: {", ".join(TRAITS)}')
    text = _plan_text(data)
    title = f"{data.get('title', '')} {data.get('subject', '')}"
    found = {}

    def outside(name, rx):
        # 제목에 있으면 그 활동의 계획이다. 본문에만 있으면 스쳐 지나가는 말일 때가 많아(출결·평가 계획 등)
        # 버스로 움직이는 계획일 때만 학교 밖으로 본다.
        if re.search(NOT_OURS, title):
            return None
        m = re.search(rx, re.sub(IN_SCHOOL, ' ', title))
        if m or re.search('|'.join((WHOLE_YEAR, IN_SCHOOL, SCHOOL_BUS)), title):
            return m
        if name == '학교 밖' and re.search(RIDE, text):
            m = re.search(OUTING + (r'|캠프' if re.search(r'\d박\s?\d일', text) else ''), title)
            if m:
                return m
        m = re.search(rx if name == '학교 밖' else r'\d박\s?\d일', re.sub(IN_SCHOOL, ' ', text))
        return m if m and (name == '숙박' or re.search(TRAITS['버스'], text)) else None
    for name, rx in TRAITS.items():
        if name in given:
            if given[name]:
                found[name] = '선생님이 정함'
            continue
        if name in TITLE_ONLY:
            own = re.sub(r'동아리(?:\s?활동)?\)?\s?교육과정', '동아리활동', title) if name == '동아리' else title
            m = None if re.search(TITLE_ONLY[name], own) else re.search(rx, title)
        else:
            m = outside(name, rx) if name in ('학교 밖', '숙박') else re.search(rx, text)
        if m:
            found[name] = m.group(0).strip()
    for flag, name in (('allowance', '수당'), ('meeting_fee', '협의회비')):
        if data.get(flag) is True:
            found.setdefault(name, '선생님이 정함')
        elif data.get(flag) is False:
            found.pop(name, None)
    if '학교 밖' not in found and not stage_out(data, found):       # 학교 안 행사의 '버스'·'숙소'는 붙임 근거로 보지 않는다
        for name in ('숙박', '버스'):
            if name not in given:
                found.pop(name, None)
    return found


def runs_club(data, tr):
    """동아리를 한 해 운영하는 계획인가. 강사를 뽑거나, 공연을 하거나, 체험학습을 가는 계획은 아니다.
    '동아리 운영 및 발표회 계획'처럼 운영을 함께 적었거나 선생님이 동아리로 정했으면 운영 계획이다."""
    if '동아리' not in tr:
        return False
    title = str(data.get('title', '')).replace('\n', ' ')
    return tr['동아리'] == '선생님이 정함' or bool(re.search(r'동아리(?:\s?활동)?\s?운영\s?(?:및|과|·|,|계획|\()', title)) or not (
        '강사 모집' in tr or re.search(TRAITS['공연'] + '|' + TRAITS['학교 밖'], title))


def stage_out(data, tr):
    """학교 밖으로 나가는 공연인가. 학교 안 발표회는 아니다."""
    if '공연' not in tr:
        return False
    text, bus = _plan_text(data), (data.get('traits') or {}).get('버스')
    return bool(bus or re.search(STAGE_OUT, str(data.get('title', ''))) or re.search(HALL, text) or (bus is None and re.search(RIDE, text)))


def activities(data, tr):
    text = _plan_text(data)
    acts = {a for a, rx in ACTIVITY_WORDS.items() if re.search(rx, text)}
    if '숙박' in tr:
        acts |= {'음식', '숙소', '화재'}
    return [a for a in forms.ACTIVITIES if a in acts]


def high_risk(data):
    m = re.search(HIGH_RISK, _plan_text(data))
    return m.group(0) if m else None


def checks(data):
    """계획에 빠지기 쉬운 기준 가운데 본문에 보이지 않는 것. 결과 보고면 결과 보고의 기준과 마감."""
    if is_result(data):
        return result_checks(data)
    return trip_checks(data) + club_checks(data)


def club_checks(data):
    """강사 모집·동아리활동·공연 계획. (낱말, 알릴 말) — 낱말이 본문에 있으면 알리지 않는다."""
    tr, text, rows = traits(data), _plan_text(data), []
    if '강사 모집' in tr:
        rows += [(r'위\s?[·‧ㆍ・]?\s?수탁|근로\s?계약', '근로계약인지 위·수탁 계약인지 행정실과 먼저 정해요. 받을 서류와 절차가 달라져요.'),
                 (r'학교운영위원회|학운위', '강사로 임용하면 뽑기 전에 학교운영위원회 심의를 꼭 거쳐요. 위·수탁 계약이면 행정실에 확인해요.'),
                 (r'반환', '지원 서류를 돌려받을 수 있는 기간(결과가 정해진 뒤 14일에서 180일 사이)을 정해 공고에 적어요.'),
                 (r'취업\s?지원', '근로계약이면 취업지원 대상자 우대와 받을 수 있는 서류를 공고 전에 행정실에 확인해요.'),
                 (r'외부\s?(?:심사)?위원', '심사위원은 내부 위원과 외부 위원을 섞고, 교장과 행정실장은 넣지 않아요(방과후학교 기준을 참고했어요).')]
    if runs_club(data, tr):
        rows += [(r'안전', '활동하기 전에 안전교육을 해요. 첫 시간과 공연 전에 언제 할지 적어요.'),
                 (r'평가', '동아리활동을 어떻게 평가하고 누가 학교생활기록부에 적을지 정해요. 특기사항은 그 동아리를 맡은 교사가 적어요.')]
    if stage_out(data, tr) and '학교 밖' not in tr:
        rows += [(r'학교운영위원회|학운위', '학교 밖 공연도 학교운영위원회 심의를 받아요.'),
                 (CONSENT, '보호자 동의를 받아요. 주최 측이 촬영하거나 공개하면 그 동의도 따로 받아요.'),
                 (r'보조\s?인력', '인솔 교사와 따로 보조인력을 1명 이상 세워요.'),
                 (r'주최|주관', '누가 주최하고 주관하는지 적어요. 교육청 행사면 그 부서 지침을 먼저 물어봐요.')]
    said = [say for rx, say in rows if not re.search(rx, text)]
    if '강사 모집' in tr and re.search(r'생년월일', text):
        said.append('동점자나 순위를 정하는 기준에 생년월일이 있으면 빼요. 나이로 가르면 차별이 될 수 있어요.')
    return said


def trip_checks(data):
    """학교 밖 활동 계획의 매뉴얼 기준."""
    tr = traits(data)
    if '학교 밖' not in tr or re.search(VISIT_ONLY + '|불참', str(data.get('title', ''))):
        return []
    text, stay, risky = _plan_text(data), '숙박' in tr, high_risk(data)
    trip, camp = SCHOOL_TRIP.search(text), TRAINING.search(text)
    rows = [(r'보조\s?인력|안전\s?요원', '보조인력을 학급당 1명 이상 또는 차량당 1명 이상 배치해요. 1일형도 같아요. 인솔 교사와 따로 세워요.'),
            (CONSENT, '보호자 동의를 받아요. ' + (
                '국내 수학여행은 100명 미만이면 70% 이상, 100명 이상이면 80% 이상이 동의해야 해요.' if trip else
                '수련활동은 70% 이상이 동의해야 해요.' if camp else '필요한 동의 비율은 학교가 정해요.')),
            (r'학교운영위원회|학운위', '학교운영위원회 심의를 받아요. ' + (
                '내용이 바뀌면 다시 심의해요.' if stay else '기관 방문이나 견학 같은 단순현지 1일형만 생략할 수 있어요.')),
            (r'보험', '여행자 보험: ' + (
                '이번 활동은 학생과 인솔자 모두 꼭 가입해요.' if risky or camp else '가입할지는 학교운영위원회 심의로 정해요.'))]
    if not stay and not risky:
        rows.append((r'답사', '사전답사: 안전대책을 세웠으면 생략할 수 있어요. 생략해도 건물 배치도(비상구)와 대피 요령은 미리 가르쳐요.'))
    if stay:
        rows.append((r'결과\s?(?:공개|등록)|누리집', '마친 뒤 20일 안에 평가 결과를 도교육청 누리집에 올려요.'))
        rows.append((r'정산', '보호자 부담금이 있으면 마친 뒤 10일 안에 정산하고, 그 뒤 10일 안에 보호자에게 공개해요.'))
    if camp:
        rows.append((r'지도사', '활동할 때 수련원 청소년지도사를 학급당 또는 팀당 1명 배치해요.'))
    return [say for rx, say in rows if not re.search(rx, text)]


# ---------- 결과 보고 ----------
FACILITY = (r'(?:환경|시설|공간|교실|화장실|급식소|급식실|조리실|도서관|강당|체육관|준비실|운동장|놀이터|창호|창문|외벽|지붕|옥상|바닥|조명|냉난방기?|보일러|배관|출입문|담장|울타리|조리기구)'
            r'(?!\s?(?:수업|문화))[가-힣\s]{0,8}(?:개선|정비|보수|조성|구축|재구조화|리모델링|교체|설치|도색|방수)|'
            r'(?<!전력)(?<!주택)(?<!도로)(?<!관광)(?<!자원)(?<!철도)공사|(?:보수|설치|교체|도색|방수)\s?사업|리모델링')
# '○○ 환경 조성 캠페인', '환경 개선 교사 연수'처럼 사람이 하는 활동은 고치는 일이 아니다
PEOPLE = r'(?:연수|캠페인|견학|체험(?:\s?(?:학습|활동))?|교육|장학|행사|주간|수업)\s?(?:운영|실시|추진|참가|참여|개최)?\s?(?:결과|실적)'
# 제목에 체험학습이 있어도 학생이 다녀온 활동의 보고가 아니다. '유적 답사'는 학생이 다녀온 것이라 '답사'만으로는 거르지 않는다
NOT_TRIP = VISIT_ONLY + (r'|불참|위원회|협의|심의|(?:현장|장소)\s?답사|(?:수학여행|체험\s?학습|수련\s?(?:활동|회))\s?답사|(?:업체|업자|장소|숙소)[가-힣\s]{0,4}선정|입찰|'
                         r'(?:찬반|희망|동의|수요)[가-힣\s]{0,6}조사|설명회|컨설팅|사전\s?(?:안전\s?)?교육')
NO_PHOTO = r'위원회|전담기구|협의|심의|상담'       # 사진을 붙이지 않는 보고
WHEN_LINE = re.compile(r'^\s*(?:[가-하]\.\s*)?(?:운영\s?|행사\s?|체험\s?|활동\s?)?(?:일시|날짜|기간|일자)\s*:')
DAY = re.compile(r'(~\s?)?(?<!\d)(?:(20\d\d)\.\s?)?(\d{1,2})\.\s?(\d{1,2})\.|(?<![\d.])(\d{1,2})\.(?!\d|\s?\d{1,2}\.)')


def last_day(data):
    """개요의 날짜 줄에서 읽은 마지막 날. 괄호 안(계획 날짜, 사전 교육)은 보지 않는다. 헷갈리면 None."""
    for page in body_pages(data):
        for b in page:
            if b.get('kind') == 'text' and WHEN_LINE.match(b['text']):
                text = re.sub(r'\s*[∼～–—-]\s*', '~', re.sub(r'\([월화수목금토일]\)', '', b['text'].split(':', 1)[1]))
                while (less := re.sub(r'\([^()]*\)', ' ', text)) != text:
                    text = less
                year, days = None, []
                for to, y, m, d, short in DAY.findall(text):
                    year = int(y) if y else year
                    try:
                        if short:       # 달 없이 날만: 10. 20.~22., 5. 13., 20. 맞지 않으면 아래에서 None
                            day = days[-1].replace(day=int(short))
                        else:
                            day = datetime.date(year, int(m), int(d))
                            if to and days and not y and day < days[-1] and days[-1].month == 12:        # 12. 30.~1. 2.
                                year += 1
                                day = day.replace(year=year)
                        if (to or short) and day < days[-1]:
                            return None
                    except (TypeError, ValueError, IndexError):
                        return None
                    days.append(day)
                return max(days, default=None)
    return None


def result_traits(data):
    """결과 보고의 성격. 사전답사, 불참 학생 지도, 위원회 보고는 체험학습을 다녀온 보고로 보지 않는다."""
    tr = traits(data)
    if re.search(NOT_TRIP, str(data.get('title', ''))) and tr.get('학교 밖') != '선생님이 정함':
        tr = {k: v for k, v in tr.items() if k not in ('학교 밖', '숙박')}
    elif '학교 밖' in tr and '숙박' not in data.get('traits', {}) and re.search(r'숙박형', str(data.get('title', ''))):
        tr['숙박'] = '숙박형'
    return tr


FEE = re.compile(r'(?:보호자|학부모|수익자)\s?부담(?:금|\s?경비)?|부담금|참가비')
NO_FEE = re.compile(r'[^\d가-힣]*(?:은|는|이|가)?[^\d가-힣]*0\s?원|[^\d.\n]*?(?:없|걷지|받지|면제|무료|발생하지|전액\s?(?:학교|교육청|도교육청|지원))')


def collected(text):
    """보호자 부담금을 걷었나. '없음', '(0원)', '전액 학교회계 지원', '교육청 지원으로 걷지 않음'은 걷지 않은 것이다. '미납 없음'은 걷은 것이다."""
    def unpaid(rest):
        m = NO_FEE.match(rest)
        return m and not re.search(r'걷[어은음]|정산|돌려|(?:미납|잔액|남은\s?(?:돈|금액)|민원)\S{0,2}\s?없', m[0])
    return any(not unpaid(text[m.end():m.end() + 28]) for m in FEE.finditer(text))


def _deadline(day, n):
    return f'({forms.day_text(day + datetime.timedelta(days=n))}까지)' if day else ''


def result_wanted(data):
    """결과 보고에 붙일 것. 계획서에 붙이는 빈 양식(체크리스트, 동의서 등)은 권하지 않는다."""
    tr, text, out = result_traits(data), _plan_text(data), []

    def add(key, why, how=READY, like='', note=''):
        out.append({'key': key, 'name': forms.RESULT[key], 'why': why, 'how': how, 'like': like, 'note': note, 'block': {}})
    if '학교 밖' in tr:
        add('result_poll', '현장체험학습은 만족도 조사 결과를 다음 해 계획에 쓰고 누리집에 공개해서', VALUES, r'만족도|설문',
            '문항마다 5점부터 1점까지 답한 사람 수를 알려 주시면 평균을 계산해 넣어요. 설문지는 붙이지 않고 학교에 보관해요.')
    elif re.search(r'만족도|설문', text) and re.search(r'문항', text):
        add('result_poll', '본문에 문항별 만족도가 나와서', VALUES, r'만족도|설문', '설문 문항과 답한 사람 수를 알려 주시면 평균을 계산해 넣어요.')
    if '학교 밖' in tr and collected(text):
        add('result_money', '보호자 부담금을 걷은 활동이라서', VALUES, r'정산',
            '걷은 돈과 쓴 돈을 알려 주시면 남은 돈과 1명당 돌려준 금액을 계산해요. 교육비를 지원받는 학생 수는 적지 않아요.')
    title = str(data.get('title', ''))
    if re.search(NO_PHOTO, title):
        pass
    elif re.search(FACILITY, title) and not re.search(PEOPLE, title):
        add('result_before', '무엇이 달라졌는지 사진으로 보이려고', like=r'전후|사진', note='고친 곳 이름을 알려 주시면 줄을 맞춰요. 공사 전 사진이 있는지 먼저 확인해요.')
    else:
        add('result_photos', '무엇을 했는지 사진으로 보이려고', like=r'사진', note='사진 설명을 알려 주시면 칸을 맞춰요. 얼굴을 알아볼 수 있는 사진은 동의를 확인한 학생만 넣어요.')
    return out


def result_checks(data):
    """결과 보고에서 놓치기 쉬운 마감과 붙임. 현장체험학습 기준은 2026학년도 운영 매뉴얼이다."""
    tr, text, day, rows = result_traits(data), _plan_text(data), last_day(data), []
    if '학교 밖' in tr:
        if '숙박' in tr or SCHOOL_TRIP.search(str(data.get('title', ''))):
            rows.append(f'마친 뒤 20일 안에{_deadline(day, 20)} 평가 결과를 도교육청 누리집 현장체험학습 공개방에 올려요. 개인정보가 들어 있지 않은지 먼저 봐요.')
        else:
            rows.append('만족도 조사 결과를 학교 누리집에 공개해요. 개인정보가 들어 있지 않은지 먼저 봐요.')
        if collected(text):
            rows.append(f'보호자 부담금은 마친 뒤 10일 안에{_deadline(day, 10)} 정산하고, 정산한 날부터 10일 안에 보호자에게 알려요.')
        if not re.search(r'만족도|설문', text):
            rows.append('만족도 조사 결과가 본문에 보이지 않아요. 기관 방문이나 견학 같은 단순현지 1일형만 생략할 수 있어요.')
        if not re.search(r'다친|부상|사고|안전', text):
            rows.append('다친 학생이 있었는지, 안전교육을 했는지 한 줄로 적어요.')
    if '협의회비' in tr:
        rows.append('협의회비를 썼으면 내용을 적은 협의록과 서명한 참석자 명부를 지출 증빙으로 챙겨요.')
    if '수당' in tr:
        rows.append('수당을 줬으면 내용을 적은 지도일지와 출석부를 지출 증빙으로 챙겨요. 학생 이름이 있으니 공개하는 문서에는 붙이지 않아요.')
    if re.search(r'고칠 점|보완|개선할|아쉬운', text) and not re.search(r'맡을 사람|담당', text):
        rows.append('고칠 점마다 내년에 할 일과 맡을 사람을 적어요.')
    return rows


def _because(tr, name):
    w = tr[name]
    if w == '선생님이 정함':
        return f'선생님이 ‘{name}’ 있음으로 정해서'
    closed = '가' <= w[-1] <= '힣' and (ord(w[-1]) - ord('가')) % 28
    return f"계획에 ‘{w}’{'이라고' if closed else '라고'} 적혀 있어서"


def wanted(data):
    """성격에 맞는 붙임을 넣을 차례대로. 이미 있는지는 보지 않는다."""
    if is_result(data):
        return result_wanted(data)
    tr = traits(data)
    out = []

    def add(key, name, why, how=READY, like='', note='', needs=False, **block):
        if any(r['key'] == key for r in out):
            return
        if needs or key in NEEDS_VALUES:
            how = VALUES
        out.append({'key': key, 'name': name, 'why': why, 'how': how, 'like': like, 'note': note, 'block': block})

    club, hire = runs_club(data, tr), '강사 모집' in tr
    y = re.search(r'(20\d\d)\s?(?:학년도|\.)', str(data.get('title', '')))
    year = {'year': int(y.group(1))} if y else {}

    if '수당' in tr:
        why = _because(tr, '수당')
        only_hire = ' 뽑기만 하는 계획이면 맨 위에 "allowance": false를 적고 운영 계획에 붙여요.' if hire else ''
        add('log', '지도일지', why, like='지도일지|수업\\s?일지',
            note=('날짜를 적어 넣어요. 하루를 한 줄로 묶으면(periods 1) 한 쪽에 들어가요.' if club else '날짜와 차시를 적어 넣어요.') + only_hire)
        if club:
            add('club_roll', forms.CLUB['club_roll'], why, like='출석부', needs=True, note='지도일지 바로 뒤에 둬요. 학기마다 한 장이고, 13일을 넘으면 두 장으로 나눠요.', **year)
        else:
            add('attendance', '출석부', why, like='출석부', note='날짜와 줄 수를 적어 넣어요.' + only_hire)
    if '협의회비' in tr:
        why = _because(tr, '협의회비')
        add('minutes', '협의록', why, like='협의록', note='협의회명·일시·안건을 적어 넣어요.')
        add('roster', '참석자 명부', why, like='명부', note='협의록 바로 뒤에 둬요.')
    if club:
        why = _because(tr, '동아리')
        add('club_year', forms.CLUB['club_year'], why, like='동아리.*지도\\s?계획|연간\\s?지도',
            note='부서마다 한 장이에요. 활동 날짜를 알려 주시면 요일과 차시를 계산해 채워요.', **year)
        add('club_choice', forms.CLUB['club_choice'], why, like='희망',
            note='학생 이름은 빈칸으로 두고, 채운 표는 따로 보관해요. 학반이 곧 부서인 1·2학년은 쓰지 않아요.', **year)
        if '수당' not in tr:
            add('club_roll', forms.CLUB['club_roll'], why, like='출석부', note='학기마다 한 장이고, 13일을 넘으면 두 장으로 나눠요.', **year)
        add('club_poll', forms.CLUB['club_poll'], '마친 뒤 다음 해 계획에 쓰려고', like=r'(?m)^(?!.*(?:체험|수학여행|수련)).*(?:만족도|설문)',
            note='예술강사 지원사업 수업은 그 사업에서 정한 조사지를 써요.')
    if hire:
        why = _because(tr, '강사 모집')
        if re.search(r'방과\s?후|늘봄|돌봄', str(data.get('title', ''))) or re.search(GUIDEBOOK, _plan_text(data)):
            add('guidebook', '강사 심사 서식(돌봄·방과후학교 운영 길라잡이)', why, how=ELSEWHERE, like='심사|평가표',
                note='방과후학교는 길라잡이에 심사 서식이 있어요. 올해 서식을 받아 그대로 써요.')
        else:
            add('hire_basis', forms.CLUB['hire_basis'], why, like='심사\\s?기준|배점', note='공고에도 같은 기준을 붙여요.')
            add('hire_paper', forms.CLUB['hire_paper'], why, like='서류\\s?심사', note='심사위원마다 한 장이에요.')
            add('hire_talk', forms.CLUB['hire_talk'], why, like='면접', note='심사위원마다 한 장이에요.')
            add('hire_total', forms.CLUB['hire_total'], why, like='집계', note='채운 심사표와 집계표는 비공개로 보관해요.')
            if '동아리' in tr:
                add('club_year', forms.CLUB['club_year'], '지원자에게 받을 운영계획서도 같은 양식으로 맞추려고',
                    like='운영\\s?계획서|지도\\s?계획', **year)
        add('hire_docs', '계약서, 서약서, 개인정보 동의서, 채용서류 반환 청구서', why, how=ELSEWHERE, like='계약서',
            note='근로계약인지 위·수탁 계약인지 정한 뒤 올해 공식 서식을 받아요.')
    if '공연' in tr:
        why = _because(tr, '공연')
        add('stage', forms.CLUB['stage'], why, like='공연\\s?안전', note='학교 안 발표회면 ‘이동’ 부분을 빼고 점검해요.')
        if stage_out(data, tr) and '학교 밖' not in tr:
            add('letter', '공연 참가 안내장·동의서', why, how=ELSEWHERE, like='안내장|가정통신문|동의서',
                note='이동 방법, 해산 장소와 시각, 학생을 데려갈 사람을 적어요. 가정통신문 스킬로 만들어요.')
            if '버스' in tr:
                add('bus', forms.OFFCAMPUS['bus'], _because(tr, '버스'), like='교통안전')
                add('driver', forms.OFFCAMPUS['driver'], _because(tr, '버스'), like='음주|서약')
            add('contacts', forms.OFFCAMPUS['contacts'] + '(빈칸)', why, like='비상\\s?연락|요보호', note=PRIVATE)
            add('incident', forms.OFFCAMPUS['incident'], why, like='사안\\s?보고', note='사고가 났을 때 바로 쓰게 빈 양식으로 가져가요.')
    if '학교 밖' in tr:
        out_why, stay = _because(tr, '학교 밖'), '숙박' in tr
        if re.search(VISIT_ONLY, str(data.get('title', ''))):
            add('visit', forms.OFFCAMPUS['visit'], '답사하면서 확인할 것을 적으려고', like='점검')
            return out
        if '불참' in str(data.get('title', '')):
            add('absent', forms.OFFCAMPUS['absent'], '불참 학생의 학교 수업을 적으려고', like='불참')
            return out
        add('letter', '안내장·참가 동의서', out_why, how=ELSEWHERE, like='안내장|가정통신문|동의서',
            note='활동 내용, 예상 경비, 버스 대수를 적어요. 가정통신문 스킬로 만들어요.')
        add('selfcheck', forms.OFFCAMPUS['selfcheck'], out_why, like='자체\\s?점검|서식\\s?7',
            note='교육지원청 컨설팅을 받지 않는 학교 밖 활동은 모두 이 서식으로 점검하고 내부결재를 받아요.')
        risky = high_risk(data)
        if stay:
            add('visit', forms.OFFCAMPUS['visit'], _because(tr, '숙박'), like='답사',
                note='숙박형은 사전답사를 생략할 수 없어요.')
        elif risky:
            add('visit', forms.OFFCAMPUS['visit'], f'고위험 활동(‘{risky}’)이 있어서', like='답사',
                note='고위험 활동이 있으면 1일형도 사전답사를 생략할 수 없어요.')
        if stay:
            add('depart', forms.OFFCAMPUS['depart'], _because(tr, '숙박'), like='출발일')
        if '버스' in tr:
            why = _because(tr, '버스')
            add('bus', forms.OFFCAMPUS['bus'], why, like='교통안전')
            add('driver', forms.OFFCAMPUS['driver'], why, like='음주|서약')
        acts = activities(data, tr)
        if acts:
            add('activity', forms.OFFCAMPUS['activity'], f'이번 활동에 맞는 {"·".join(acts)} 묶음만 골랐어요',
                like='활동별|체크\\s?리스트', activities=acts)
        add('contacts', forms.OFFCAMPUS['contacts'] + '(빈칸)', out_why, like='비상\\s?연락|요보호', note=PRIVATE)
        add('absent', forms.OFFCAMPUS['absent'], '참가하지 않는 학생의 학교 수업을 정해 두려고', like='불참')
        add('incident', forms.OFFCAMPUS['incident'], out_why, like='사안\\s?보고',
            note='사고가 났을 때 바로 쓰게 빈 양식으로 가져가요.')
        poll = 'poll_stay' if stay else 'poll_day'
        add(poll, forms.OFFCAMPUS[poll], '마친 뒤 결과 보고에 쓰려고', like=r'(?m)^(?!.*동아리).*(?:만족도|설문)')
        add('safety', '활동 안전교육 자료', out_why, how=ELSEWHERE, like='안전\\s?교육|안전\\s?지도',
            note='올해 현장체험학습 운영 매뉴얼에서 이번 활동 부분만 옮겨요.')
        if SCHOOL_TRIP.search(_plan_text(data)):
            add('report', '수학여행 운영 신고서', '계획에 ‘수학여행’이라고 적혀 있어서', how=ELSEWHERE, like='신고서',
                note='매뉴얼 서식 5를 실시 7일 전까지 교육지원청에 공문으로 내요.')
    people = [n for n in ('버스', '강사 모집', '외부 강사') if n in tr]
    if tr.get('수당') in ('강사료', '강사비') and (data.get('traits') or {}).get('외부 강사') is not False:
        people = people or ['수당']
    if people:
        add('record', '성범죄·아동학대 관련 범죄 전력 조회', _because(tr, people[0]), how=ELSEWHERE, like='범죄',
            note='법령 서식이라 올해 서식을 받아 써요. 주민등록번호가 들어가니 계획서에 붙이지 않아요.'
                 + (' 버스 운전자는 숙박형이면 꼭 조회하고, 1일형은 조회를 권해요.' if people[0] == '버스' else ''))
    return out


def present(data):
    """이미 있는 붙임: (form 종류, 붙임 쪽 첫 블록들의 글)."""
    keys, labels = set(), []
    for page in data['pages']:
        b = page[0]
        if b.get('kind') == 'form':
            keys.add(forms.form_key(b['form']))
            labels.append(b.get('label', ''))
        elif b.get('kind') == 'copy':
            labels += [str(b.get('from') or ''), str(b.get('source') or '')]
            labels += [str(new) for _, new in b.get('replace') or []]
        elif str(b.get('text', '')).lstrip('[< ').startswith('붙임'):
            labels += [str(x.get('text', '')) for x in page[:3]]
    return keys, '\n'.join(labels)


def recommend(data):
    """빠져 있는 붙임만. annex_skip에 적은 것은 권하지 않는다."""
    skip = data.get('annex_skip', [])
    if not isinstance(skip, list) or not all(isinstance(s, str) for s in skip):
        raise ValueError('annex_skip은 권하지 않을 붙임의 이름표 목록으로 적어 주세요. 예: ["visit", "poll_day"]')
    keys, labels = present(data)
    return [r for r in wanted(data)
            if r['key'] not in keys and r['key'] not in skip and not (r['like'] and re.search(r['like'], labels))]


def public(rec):
    return [{k: r[k] for k in ('key', 'name', 'why', 'how', 'note') if r[k]} for r in rec]


NEEDS_VALUES = {'log', 'attendance', 'minutes', 'roster'}   # 날짜·안건을 받아야 넣을 수 있는 양식


def _printed(b):
    """붙임 쪽 첫 줄이 문서에 찍히는 모습. 견본에서 옮기는 쪽은 replace로 바꾼 뒤의 글이다."""
    head = str(b.get('label') or b.get('text') or b.get('from') or '')
    for old, new in (b.get('replace') or []) if b.get('kind') == 'copy' else []:
        head = head.replace(str(old), str(new))
    return head


def add(data, keys):
    """추천 가운데 고른 붙임을 맨 뒤에 이어서 넣는다. (새 계획, 넣은 붙임 줄, 못 넣은 것)"""
    rec = {r['key']: r for r in recommend(data)}
    if keys == ['all']:
        keys = [k for k, r in rec.items() if r['how'] == READY]
    unknown = [k for k in keys if k not in rec]
    if unknown:
        raise ValueError(f'추천 목록에 없는 붙임이에요: {", ".join(unknown)}. 고를 수 있는 것: {", ".join(rec) or "없음"}')
    blocked = [rec[k]['name'] for k in keys if rec[k]['how'] != READY]
    if blocked:
        raise ValueError(f'값이나 서식이 더 있어야 넣을 수 있어요: {", ".join(blocked)}. 추천 목록의 안내를 보고 따로 넣어 주세요')
    out = copy.deepcopy(data)
    if not keys:
        return out, []
    nums = [int(n) for p in out['pages'] if is_annex(p) for b in p[:1]
            for n in re.findall(r'^[\[<\s]*붙임\s*(\d+)', _printed(b))]
    nums += number_the_only_one(out)
    nums += [int(n) for page, i in listed_lines(out) for n in re.findall(r'^\s*(?:붙임)?\s*:?\s*(\d+)\s*[.)]', page[i]['text'])]
    no, labels = max(nums, default=0), []
    for r in (r for k, r in rec.items() if k in keys):
        no += 1
        labels.append(f'[붙임 {no}] {r["name"].replace("(빈칸)", "")}')
        out['pages'].append([{'kind': 'form', 'form': r['key'], 'label': labels[-1], **r['block']}])
    list_in_body(out, labels, first=not nums)
    return out, labels


def is_annex(page):
    """붙임 쪽인가: 양식·견본 블록이거나 첫 줄이 '[붙임 1] …', '[붙임] …', '붙임 1  …'."""
    b = page[0]
    return b.get('kind') in ('form', 'copy') or bool(
        re.match(r'\s*[\[<]\s*붙임\s*\d*\s*[\]>]|\s*붙임\s*\d+(?:\s*:|\s+(?!\.)|\s*$)', str(b.get('text', ''))))


def body_pages(data):
    """첫 붙임 쪽 앞까지가 본문이다. 뒤 붙임의 둘째 쪽을 본문으로 잘못 보지 않는다."""
    return list(itertools.takewhile(lambda p: not is_annex(p), data['pages']))


def listed_lines(data):
    """본문의 붙임 목록 줄 자리: '붙임  1. … 1부.'과 바로 이어지는 '2. … 1부.' 줄. [(쪽, 줄 번호)]
    '붙임1. …', '붙임: …', '붙임' 다음 줄부터 '1) …'처럼 적은 목록도 알아본다."""
    line, out = r'\s*\d{1,2}\s*[.)]', []
    for page in body_pages(data):
        texts = [str(b.get('text', '')) if b.get('kind') == 'text' else '' for b in page]
        for i, text in enumerate(texts):
            start = re.match(r'붙임(?:\s+\S|\s*:\s*\S|\s*\d{1,2}\s*[.)])', text) or (
                re.fullmatch(r'붙임\s*:?\s*', text) and i + 1 < len(texts) and re.match(line, texts[i + 1]))
            if start or (out and out[-1][0] is page and out[-1][1] == i - 1 and re.match(line, text)):
                out.append((page, i))
    return out


def number_the_only_one(data):
    """번호 없이 하나만 있던 붙임('붙임  참가 신청서 1부.', '[붙임] 참가 신청서')은 뒤에 더 붙으니 1번으로 적는다."""
    found = []
    for page, i in listed_lines(data):
        if re.match(r'붙임[\s:]+[^\d\s:]', page[i]['text']):
            page[i]['text'] = re.sub(r'^붙임[\s:]+', '붙임  1. ', page[i]['text'])
            found = [1]
    for page in data['pages']:
        b = page[0]
        for key in ('label', 'text', 'from'):
            if re.match(r'\s*[\[<]\s*붙임\s*[\]>]', str(b.get(key) or '')):
                found = [1]
                if key != 'from':       # 견본에서 찾는 말은 견본 그대로여야 한다
                    b[key] = re.sub(r'붙임\s*', '붙임 1', b[key], count=1)
    return found


def list_in_body(data, labels, first):
    """본문의 붙임 목록에 새 줄을 잇는다. 목록이 없으면 본문 끝에 '붙임  1. … 1부.'부터 단다. '끝.'은 새 마지막 줄로 옮긴다."""
    body, listed = body_pages(data), listed_lines(data)
    if not body or not labels:
        return
    if not first and not listed:
        return      # 앞 붙임이 본문 목록에 없는 계획 — 뒤 번호만 적으면 어색해서 그대로 둔다
    page, at = (listed[-1][0], listed[-1][1] + 1) if listed else (body[-1], len(body[-1]))
    end = ''
    if at and page[at - 1].get('kind') in ('text', 'note'):     # 붙임 목록이 없으면 본문 마지막 줄의 '끝.'을 옮긴다
        last = page[at - 1]
        m = re.search(r'\s*끝\.\s*$', last['text'])
        if m:
            last['text'], end = last['text'][:m.start()], '  끝.'
    for i, label in enumerate(labels):
        no, name = re.match(r'\[붙임 (\d+)\] (.+)', label).groups()
        head = '붙임  ' if i == 0 and not listed else '      '
        page.insert(at + i, {'kind': 'text', 'text': f'{head}{no}. {name} 1부.' + (end if i == len(labels) - 1 else '')})


def show(data, rec):
    tr = traits(data)
    lines = [f"이 {'보고서' if is_result(data) else '계획'}의 성격: " + (', '.join(f'{k}({v})' for k, v in tr.items()) or '따로 권할 붙임이 없어요')]
    for how in (VALUES, READY, ELSEWHERE):
        rows = [r for r in rec if r['how'] == how]
        if rows:
            lines.append(f'\n{how}')
            lines += [f"  - {r['name']} [{r['key']}]: {r['why']}." + (f" {r['note']}" if r['note'] else '') for r in rows]
    if is_result(data):
        if checks(data):
            lines += ['\n마감과 챙길 것'] + [f'  - {x}' for x in checks(data)]
        return '\n'.join(lines)
    for missing, basis in ((trip_checks(data), '2026학년도 현장체험학습 매뉴얼 기준'), (club_checks(data), '방과후학교 길라잡이 등을 참고한 확인거리')):
        if missing:
            lines.append(f'\n계획 본문에 보이지 않아요({basis})')
            lines += [f'  - {x}' for x in missing]
    if '버스' not in tr and '학교 밖' not in tr and re.search(RIDE, _plan_text(data)):
        lines.append('\n버스로 학교 밖에 나가는 계획이면 맨 위에 "traits": {"학교 밖": true, "버스": true}를 적고 다시 봐 주세요.')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('input', type=Path)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--add')
    ap.add_argument('-o', '--output', type=Path)
    a = ap.parse_args()
    try:
        data = json.loads(a.input.read_text(encoding='utf-8'))
        import build
        build.validate_shape(data)
        if a.add:
            if not a.output:
                raise ValueError('넣은 결과를 저장할 새 파일(-o)을 적어 주세요. 원고 파일은 덮어쓰지 않아요')
            if a.output.resolve() == a.input.resolve():
                raise ValueError('원고 파일과 다른 이름으로 저장해 주세요')
            new, labels = add(data, [k.strip() for k in a.add.split(',') if k.strip()])
            a.output.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding='utf-8')
            told = {'file': str(a.output), 'added': labels, 'left': public(recommend(new))}
            if labels and not listed_lines(new):
                told['note'] = '본문에 붙임 목록이 없어서 새 붙임도 적지 않았어요. 앞 붙임부터 본문 끝에 적어 주세요. 예: 붙임  1. 안내장 1부.'
            print(json.dumps(told, ensure_ascii=False, indent=1))
            return 0
        rec = recommend(data)
        print(json.dumps({'traits': traits(data), 'annexes': public(rec), 'checks': checks(data)}, ensure_ascii=False, indent=1) if a.json else show(data, rec))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError) as e:
        print(f'붙임을 살피지 못했어요: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
