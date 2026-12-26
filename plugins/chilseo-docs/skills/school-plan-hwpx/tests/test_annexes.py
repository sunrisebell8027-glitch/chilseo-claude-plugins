"""학교 밖 활동·동아리활동·강사 모집·공연 붙임 틀과 붙임 추천(annexes.py)."""
import copy, datetime, json, re, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import annexes, build, forms
TRIP = json.loads((R / 'examples/sample_day_trip.json').read_text(encoding='utf-8'))
CLUB = json.loads((R / 'examples/sample_club.json').read_text(encoding='utf-8'))
READING = json.loads((R / 'examples/sample_reading_week.json').read_text(encoding='utf-8'))
HP = '{%s}' % build.NS['hp']


def plan(title, *lines, **more):
    return {'title': title, 'pages': [[{'kind': 'text', 'text': x} for x in lines or ['내용']]], **more}


def keys(data):
    return [r['key'] for r in annexes.recommend(data)]


def text_of(path):
    with zipfile.ZipFile(path) as z:
        return ''.join(E.fromstring(z.read('Contents/section0.xml')).itertext())


class TemplateTests(unittest.TestCase):
    """공개 저장소에 들어가는 파일이라 사람·연락처·업체·날짜가 없어야 한다."""

    def test_no_personal_values(self):
        for path in (forms.OFFCAMPUS_FILE, forms.OFFICIAL_FILE, forms.CLUB_FILE):
            with zipfile.ZipFile(path) as z:
                raw = ' '.join(z.read(n).decode('utf-8', 'ignore') for n in z.namelist())
                pictures = [n for n in z.namelist() if n.startswith('BinData/')]
            body = text_of(path)
            self.assertIsNone(re.search(r'01\d[-. ]?\d{3,4}[-. ]?\d{4}|0\d{1,2}-\d{3,4}-\d{4}|\d{6}-\d{7}|[\w.]+@[\w.]+\.\w+', raw))
            self.assertIsNone(re.search(r'호텔|리조트|관광버스|여행사|20\d\d\s*[.년]', body))
            self.assertEqual(pictures, [])

    def test_wording(self):
        """학년이 아니라 학반, 학부모가 아니라 보호자, 서명은 (서명). 정해진 서식의 이름 붙은 칸(학년부장)은 그대로 둔다."""
        body = text_of(forms.OFFCAMPUS_FILE)
        for word in ('학년', '학부모', '(인)', '아동 명단', '확인 필요', '체크리스트'):
            self.assertNotIn(word, body)
        self.assertNotIn('학부모', text_of(forms.OFFICIAL_FILE))

    def test_words_are_not_split_in_hangul(self):
        """한글은 breakNonLatinWord가 KEEP_WORD면 낱말 가운데에서 줄을 바꾼다. 새로 그린 틀은 모두 BREAK_WORD여야 한다."""
        hh = '{%s}' % build.NS['hh']
        for path in (forms.OFFCAMPUS_FILE, forms.CLUB_FILE):
            with zipfile.ZipFile(path) as z:
                head, sec = (E.fromstring(z.read(f'Contents/{n}.xml')) for n in ('header', 'section0'))
            kind = {p.get('id'): p.find(f'.//{hh}breakSetting').get('breakNonLatinWord') for p in head.iter(hh + 'paraPr')}
            self.assertEqual({kind[p.get('paraPrIDRef')] for p in sec.iter(HP + 'p') if ''.join(p.itertext()).strip()}, {'BREAK_WORD'})

    def test_club_wording(self):
        """'20 학년도'와 설문의 '학년이에요'(이름을 묻지 않으려고 학반 대신 쓴 말) 말고는 학년이 없어야 한다."""
        body = re.sub(r'학년도|\)학년이에요', '', text_of(forms.CLUB_FILE))
        for word in ('학년', '학부모', '(인)', '확인 필요', '체크리스트', '생년월일', '주민등록번호', '한국어교육'):
            self.assertNotIn(word, body)

    def test_scores_add_up(self):
        """심사 기준표의 배점과 상·중·하 점수가 심사표·집계표의 점수와 맞아야 한다."""
        with zipfile.ZipFile(forms.CLUB_FILE) as z:
            sec = E.fromstring(z.read('Contents/section0.xml'))
        tables = [[[''.join(tc.itertext()).strip() for tc in tr.findall(HP + 'tc')] for tr in t.findall(HP + 'tr')] for t in sec.iter(HP + 'tbl')]
        rows = next(t for t in tables if t[0][:3] == ['구분', '심사 항목', '배점'])[1:]
        full = {}
        for row in rows:
            name, points, *levels = row[-5:]
            full[name] = int(points)
            self.assertEqual([int(re.search(r'\((\d+)점\)$', x).group(1)) for x in levels], [int(points) * k // 10 for k in (10, 7, 4)])
        self.assertEqual(sum(full.values()), 100)
        for n, total in ((3, 30), (4, 70)):
            head = next(t[0] for t in tables if t[0][0].startswith('접수') and any(f'합계({total}점)' == x.replace(' ', '') for x in t[0]))
            got = [re.fullmatch(r'(.+?)\s*\((\d+)점\)', x) for x in head if '점)' in x]
            self.assertEqual({m[1]: int(m[2]) for m in got[:n]}, dict(list(full.items())[:3] if n == 3 else list(full.items())[3:]))
            self.assertEqual(sum(int(m[2]) for m in got[:n]), total)

    def test_official_forms_keep_every_item(self):
        """정해진 서식은 항목을 빼거나 바꾸지 않는다."""
        body = text_of(forms.OFFICIAL_FILE)
        for word in ('수학여행지원단 점검표', '15-2. 확진자 발생 시 대처 방안', '컨설팅 일자', '첨부  1. 수학여행 계획서 1부.',
                     '유선 보고 사항', '피해현황', '조치사항 및 향후 사안 수습 계획'):
            self.assertIn(word, body)
        self.assertNotIn('✔', body)
        self.assertNotIn('50명당', body)      # 2026. 5. 매뉴얼에서 학급당·차량당 1명 이상으로 바뀐 기준
        self.assertIn('학급당 1명 이상 또는 차량당 1명 이상', body)

    def test_name_cells_are_blank(self):
        with zipfile.ZipFile(forms.OFFCAMPUS_FILE) as z:
            sec = E.fromstring(z.read('Contents/section0.xml'))
        found = 0
        for t in sec.iter(HP + 'tbl'):
            rows = t.findall(HP + 'tr')
            cell = lambda tc: ''.join(tc.itertext()).strip()
            for i, tr in enumerate(rows):
                heads = {tc.find(HP + 'cellAddr').get('colAddr') for tc in tr.findall(HP + 'tc')
                         if cell(tc).replace(' ', '') in ('이름', '성명', '전화번호', '학생전화번호', '보호자1전화번호', '보호자2전화번호')}
                if heads and len(rows) > i + 3:
                    found += 1
                    for below in rows[i + 1:]:
                        if cell(below.find(HP + 'tc')) == '합계':
                            continue        # 남·여 인원을 적는 줄
                        for tc in below.findall(HP + 'tc'):
                            if tc.find(HP + 'cellAddr').get('colAddr') in heads:
                                self.assertEqual(cell(tc), '')
        self.assertGreaterEqual(found, 4)


class GateTests(unittest.TestCase):
    def test_mark_is_not_a_stray_bullet(self):
        import gate
        ok = ['※ 문제없으면 ○, 조치가 필요하면 ×로 표시한다.', '※ 알맞은 칸에 ○표 하세요. 모두 스무 문항이에요.', '점검 결과(○, ×)를 칸마다 적는다.']
        self.assertTrue(gate.check_concat(ok).ok)
        for bad in ('새로 쓴 내용이 이만큼 있다 ❍ 원래 내용', '새로 쓴 내용이 이만큼 있다○원래 내용'):
            self.assertFalse(gate.check_concat([bad]).ok)


class RecommendTests(unittest.TestCase):
    def test_day_trip_by_bus(self):
        self.assertEqual(keys(TRIP), ['letter', 'selfcheck', 'bus', 'driver', 'activity', 'contacts', 'absent',
                                      'incident', 'poll_day', 'safety', 'record'])
        acts = next(r for r in annexes.recommend(TRIP) if r['key'] == 'activity')
        self.assertEqual(acts['block'], {'activities': ['전시·공연']})

    def test_overnight_trip(self):
        got = keys(plan('2027. 수학여행 운영 계획', '2박 3일, 전세버스 이동, 갯벌 체험'))
        for k in ('selfcheck', 'visit', 'depart', 'bus', 'driver', 'activity', 'poll_stay', 'report'):
            self.assertIn(k, got)
        self.assertNotIn('poll_day', got)
        camp = keys(plan('2027. 5학년 수련활동 운영 계획', '1박 2일, 전세버스'))
        self.assertIn('depart', camp)
        self.assertNotIn('report', camp)    # 운영 신고서는 수학여행만 낸다

    def test_visit_for_risky_day_trip(self):
        self.assertNotIn('visit', keys(TRIP))
        self.assertIn('visit', keys(plan('2027. 수영 현장체험학습 계획', '버스로 이동')))

    def test_checks_from_the_manual(self):
        said = '\n'.join(annexes.checks(TRIP))
        for word in ('차량당 1명 이상', '보호자 동의', '학교운영위원회', '보험', '사전답사'):
            self.assertIn(word, said)
        data = copy.deepcopy(TRIP)
        data['pages'][0].append({'kind': 'text', 'text': '보조인력 1명 배치, 보호자 동의, 학교운영위원회 심의, 여행자 보험 가입, 사전답사 완료'})
        self.assertEqual(annexes.checks(data), [])
        self.assertEqual(annexes.checks(READING), [])
        stay = '\n'.join(annexes.checks(plan('2027. 수학여행 운영 계획', '2박 3일, 전세버스')))
        for word in ('70% 이상', '20일 안', '10일 안에 정산'):
            self.assertIn(word, stay)
        self.assertIn('청소년지도사', '\n'.join(annexes.checks(plan('2027. 수련활동 계획', '1박 2일'))))

    def test_every_recommendation_has_a_reason(self):
        for r in annexes.recommend(TRIP):
            self.assertTrue(r['why'].strip())
        why = {r['key']: r['why'] for r in annexes.recommend(TRIP)}
        self.assertIn('‘버스’라고', why['bus'])
        self.assertIn('‘현장체험학습’이라고', why['incident'])

    def test_passing_mention_is_not_a_trip(self):
        for title, line in (('2027학년도 출결 상황 관리 계획', '현장체험학습 신청서를 낸 날은 출석으로 본다.'),
                            ('2027학년도 3학년 교육과정 운영 계획', '4월 현장체험학습(버스)'),
                            ('2027. 겨울방학 계획', '박물관 견학, 버스 이용 안내')):
            self.assertEqual(keys(plan(title, line)), [], title)

    def test_trip_words_and_in_school_program(self):
        self.assertIn('incident', keys(plan('2027. 습지 생태체험학습 운영 계획')))
        self.assertIn('incident', keys(plan('2027. 미술관 관람 계획', '현장체험학습으로 버스를 타고 간다.')))
        self.assertEqual(keys(plan('2027. 찾아오는 체험학습 운영 계획', '강당에서 한다.')), [])

    def test_visit_and_absent_plans_get_one_form(self):
        self.assertEqual(keys(plan('2027. 수학여행 사전답사 계획')), ['visit'])
        self.assertEqual(keys(plan('2027. 수학여행 불참 학생 지도 계획')), ['absent'])

    def test_teacher_can_correct_and_skip(self):
        data = {**copy.deepcopy(TRIP), 'traits': {'버스': False}, 'annex_skip': ['poll_day', 'absent']}
        got = keys(data)
        for k in ('bus', 'driver', 'record', 'poll_day', 'absent'):
            self.assertNotIn(k, got)
        with self.assertRaisesRegex(ValueError, 'traits'):
            keys({**TRIP, 'traits': {'배': True}})
        with self.assertRaisesRegex(ValueError, 'annex_skip'):
            keys({**TRIP, 'annex_skip': 'bus'})

    def test_existing_annex_is_not_recommended_again(self):
        data = copy.deepcopy(TRIP)
        data['pages'].append([{'kind': 'copy', 'source': '작년.hwpx', 'from': '[붙임1] 안내장'}])
        self.assertNotIn('letter', keys(data))
        self.assertEqual([k for k in keys(READING) if k != 'record'], [])   # 지도일지·출석부가 이미 있다


class ClubTests(unittest.TestCase):
    """동아리활동·강사 모집·공연 계획의 추천."""

    def test_club_plan(self):
        self.assertEqual(keys(plan('2027학년도 동아리활동 운영 계획', '담임 교사가 지도한다.')),
                         ['club_year', 'club_choice', 'club_roll', 'club_poll'])
        paid = plan('2027학년도 예술동아리 운영 계획', '외부 강사에게 강사료를 준다.')
        self.assertEqual(keys(paid)[:3], ['log', 'club_roll', 'club_year'])
        self.assertNotIn('attendance', keys(paid))
        with self.assertRaisesRegex(ValueError, '출석부'):      # 수당 정산 근거라 날짜를 채워 넣어야 한다
            annexes.add(paid, ['club_roll'])

    def test_example_only_lacks_the_optional_ones(self):
        self.assertEqual(keys(CLUB), ['club_choice', 'club_poll', 'record'])
        self.assertEqual(annexes.checks(CLUB), [])

    def test_hiring_plan(self):
        data = plan('2027학년도 동아리활동 외부 강사 모집 계획', '동점이면 생년월일이 빠른 사람을 뽑는다.')
        self.assertEqual(keys(data), ['hire_basis', 'hire_paper', 'hire_talk', 'hire_total', 'club_year', 'hire_docs', 'record'])
        said = '\n'.join(annexes.checks(data))
        for word in ('위·수탁', '학교운영위원회', '돌려받을', '외부 위원', '생년월일'):
            self.assertIn(word, said)
        after = keys(plan('2027. 방과후학교 외부 강사 모집 계획'))
        self.assertIn('guidebook', after)           # 길라잡이에 정해 둔 심사 서식이 있다
        self.assertNotIn('hire_basis', after)

    def test_performance_plan(self):
        out = plan('2027. 예술동아리 공연 참가 계획', '전세버스 1대로 이동한다.')
        self.assertEqual(keys(out), ['stage', 'letter', 'bus', 'driver', 'contacts', 'incident', 'record'])
        self.assertIn('학교운영위원회', '\n'.join(annexes.checks(out)))
        for title, line in (('2027. 예술동아리 공연 계획', '문화예술회관에서 한다.'), ('2027. 예술동아리 공연 계획', '전세버스로 간다.'),
                            ('2027. 관악 경연대회 참가 계획', '걸어서 간다.'), ('2027. 동아리 경연대회 출전 계획', '걸어서 간다.')):
            self.assertEqual(keys(plan(title, line))[:2], ['stage', 'letter'], (title, line))
        self.assertIn('bus', keys({**plan('2027. 예술동아리 공연 계획'), 'traits': {'버스': True}}))

    def test_performance_at_school(self):
        for title, line in (('2027. 꿈끼 발표회 운영 계획', '강당에서 한다. 보호자 버스는 운동장에 세운다.'), ('2027. 학예회 운영 계획', '강당'),
                            ('2027. 꿈끼 발표회 운영 계획', '통학버스 2대의 하교 시각을 늦춘다.'), ('2027. 전교생 참가 꿈끼 발표회 계획', '강당'),
                            ('2027. 보호자 초청 예술동아리 연주회 계획', '강당'), ('2027. 가을 음악회 운영 계획', '강당')):
            self.assertEqual(keys(plan(title, line)), ['stage'], (title, line))

    def test_running_the_club_and_performing(self):
        both = keys(plan('2027. 예술동아리 운영 및 발표회 계획', '강사료 40,000원'))
        self.assertEqual(both, ['log', 'club_roll', 'club_year', 'club_choice', 'club_poll', 'stage', 'record'])
        self.assertIn('club_year', keys({**plan('2027. 예술동아리 운영 계획'), 'traits': {'공연': True}}))
        self.assertNotIn('club_year', keys(plan('2027. 예술동아리 현장체험학습 계획')))

    def test_going_out_to_watch(self):
        got = keys(plan('2027. 문화예술 공연 관람 계획', '전세버스 2대로 간다.'))
        for k in ('selfcheck', 'bus', 'driver', 'contacts'):
            self.assertIn(k, got)
        self.assertNotIn('stage', got)

    def test_other_words_for_hiring(self):
        for title in ('예술동아리 강사 공고 계획', '예술동아리 강사 위촉 계획', '동아리 강사 신규 채용 계획', '동아리 강사(우쿨렐레) 모집 계획', '우쿨렐레 강사 재모집 계획'):
            self.assertEqual(keys(plan('2027학년도 ' + title))[0], 'hire_basis', title)
        self.assertNotIn('hire_basis', keys(plan('2027. 외부 강사 초빙 연수 계획')))
        self.assertIn('guidebook', keys(plan('2027. 프로그램 강사 모집 계획', '방과후학교 프로그램 강사 3명을 뽑는다.')))
        self.assertIn('hire_basis', keys(plan('2027. 동아리 강사 모집 계획', '방과후학교 강사 경력도 인정한다.')))

    def test_consent_is_not_a_part_of_another_word(self):
        for title in ('2027. 예술동아리 공연 참가 계획', '2027. 6학년 현장체험학습 계획'):
            self.assertIn('보호자 동의', '\n'.join(annexes.checks(plan(title, '무대 활동의 즐거움, 아동의 안전'))))
            self.assertNotIn('보호자 동의를 받아요', '\n'.join(annexes.checks(plan(title, '보호자동의서를 받는다.'))))

    def test_prize_is_not_water_play_and_reason_is_clean(self):
        data = plan('2027. 5학년 체험학습 계획', '공모전 수상 작품을 본다.')
        self.assertNotIn('activity', keys(data))
        self.assertIn('‘체험학습’이라고', annexes.recommend(data)[0]['why'])

    def test_each_basis_is_named(self):
        self.assertIn('참고한 확인거리', annexes.show(plan('2027. 예술동아리 운영 계획'), []))
        self.assertIn('매뉴얼 기준', annexes.show(TRIP, []))

    def test_passing_mention(self):
        for title, line in (('2027학년도 학교교육과정 운영 계획', '동아리활동 44시간, 가을 발표회, 강사 모집 3월'), ('2027. 뮤지컬 공연 관람 계획', '강당'),
                            ('2027. 교사 동아리 운영 계획', '수업 나눔'), ('2027. 교원 학습동아리 운영 계획', '수업 나눔'), ('2027. 학부모 독서동아리 운영 계획', '책'),
                            ('2027. 체육 한마당 운영 계획', '운동장'), ('2027. 과학 탐구 발표회 계획', '교실'), ('2027학년도 통학버스 운영 계획', '현장체험학습 날에는 버스 2대가 쉰다.'), ('2027. 수업 발표회 계획', '공개 수업'), ('2027. 독서 주간 운영 계획', '동아리 공연을 본다.')):
            got = set(keys(plan(title, line)))
            self.assertFalse(got & (set(forms.CLUB) | {'hire_docs', 'letter'}), (title, got))

    def test_teacher_can_correct(self):
        self.assertEqual(keys({**plan('2027. 다사랑 음악회 계획'), 'traits': {'공연': True}}), ['stage'])
        self.assertEqual(keys({**plan('2027학년도 동아리활동 운영 계획'), 'traits': {'동아리': False}}), [])


class AddTests(unittest.TestCase):
    def test_add_all_numbers_and_lists(self):
        before = copy.deepcopy(TRIP)
        new, labels = annexes.add(TRIP, ['all'])
        self.assertEqual(TRIP, before)
        self.assertEqual([re.search(r'\d+', x).group() for x in labels], [str(i) for i in range(1, 9)])
        listed = [b['text'] for b in new['pages'][1] if '1부.' in b.get('text', '')]
        self.assertEqual(listed[0], '붙임  1. 현장체험학습 자체점검표 1부.')
        self.assertEqual(len(listed), 8)
        self.assertEqual([r['how'] for r in annexes.recommend(new)], [annexes.ELSEWHERE] * 3)

    def listed(self, *lines, annex=None):
        data = plan('2027. 예술동아리 운영 계획', '본문', *lines)
        data['pages'] += annex or []
        new, labels = annexes.add(data, ['club_choice', 'club_poll'])
        build.validate(new)
        return [b['text'] for b in new['pages'][0][1:]], labels, new

    def test_list_only_in_the_body(self):
        body, labels, _ = self.listed('붙임  1. 참가 신청서 1부.  끝.')
        self.assertEqual(body, ['붙임  1. 참가 신청서 1부.', '      2. 동아리 부서 희망·배정표 1부.', '      3. 동아리활동 만족도 설문지 1부.  끝.'])
        self.assertEqual(labels[0], '[붙임 2] 동아리 부서 희망·배정표')

    def test_single_annex_gets_number_one(self):
        text = lambda *x: [{'kind': 'text', 'text': t} for t in x]
        body, _, new = self.listed('붙임  참가 신청서 1부.', annex=[text('[붙임] 참가 신청서', '이름:')])
        self.assertEqual(body[:2], ['붙임  1. 참가 신청서 1부.', '      2. 동아리 부서 희망·배정표 1부.'])
        self.assertEqual([b['text'] for b in new['pages'][1]], ['[붙임 1] 참가 신청서', '이름:'])

    def test_list_never_lands_on_an_annex_page(self):
        text = lambda *x: [{'kind': 'text', 'text': t} for t in x]
        for pages in ([text('붙임 1  참가 신청서', '이름:')], [text('[붙임 1] 참가 신청서'), text('주의할 점')]):
            body, _, new = self.listed('붙임  1. 참가 신청서 1부.', '끝맺는 말', annex=copy.deepcopy(pages))
            self.assertEqual(new['pages'][1:1 + len(pages)], pages)
            self.assertEqual(body[1], '      2. 동아리 부서 희망·배정표 1부.')
            self.assertEqual(body[-1], '끝맺는 말')

    def test_two_polls_are_told_apart(self):
        data = {**plan('2027. 예술동아리 현장체험학습 계획', '전세버스 1대'), 'traits': {'동아리': True}}
        self.assertTrue({'club_poll', 'poll_day'} <= set(keys(data)))
        self.assertIn('poll_day', keys(annexes.add(data, ['club_poll'])[0]))
        self.assertIn('club_poll', keys(annexes.add(data, ['poll_day'])[0]))

    def test_numbers_continue_after_existing(self):
        data = copy.deepcopy(READING)
        data['title'] = '2027. 현장체험학습 운영 계획'
        _, labels = annexes.add(data, ['incident'])
        self.assertEqual(labels, ['[붙임 3] 현장체험학습 사안보고서'])

    def test_cannot_add_what_needs_values_or_official_form(self):
        with self.assertRaisesRegex(ValueError, '안내장'):
            annexes.add(TRIP, ['letter'])
        with self.assertRaisesRegex(ValueError, '추천 목록에 없는'):
            annexes.add(TRIP, ['poll_stay'])

    def test_cli_keeps_the_manuscript(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'a.json'
            src.write_text(json.dumps(TRIP, ensure_ascii=False), encoding='utf-8')
            run = lambda *a: subprocess.run([sys.executable, str(R / 'scripts/annexes.py'), str(src), *a],
                                            capture_output=True, text=True)
            self.assertIn('교통안전 점검표', run().stdout)
            self.assertEqual(run('--add', 'all', '-o', str(src)).returncode, 1)
            self.assertEqual(json.loads(src.read_text(encoding='utf-8')), TRIP)


def club(form, **more):
    return {'kind': 'form', 'form': form, 'label': f'[붙임 1] {forms.CLUB[form]}', **more}


def lessons(n, content='소리 내기'):
    first = datetime.date(2027, 3, 10)
    return [{'date': str(first + datetime.timedelta(7 * i)), 'periods': 2, 'topic': '자세', 'content': content} for i in range(n)]


class BuildTests(unittest.TestCase):
    def build(self, pages, **more):
        data = {**copy.deepcopy(TRIP), **more}
        data['pages'] += pages
        build.validate(data)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        out = Path(d.name) / 'x.hwpx'
        return build.build(data, out), out

    def test_every_form_builds(self):
        pages = [[{'kind': 'form', 'form': k, 'label': f'[붙임 {i}] {n}',
                   **({'activities': list(forms.ACTIVITIES)} if k == 'activity' else {})}]
                 for i, (k, n) in enumerate(forms.BLANKS.items(), 1)]
        report, out = self.build(pages)
        self.assertFalse(report['blocked'])
        self.assertEqual([c['form'] for c in report['copied']], list(forms.BLANKS))
        body = text_of(out)
        self.assertNotIn('[붙임 01]', body)
        for i, n in enumerate(forms.BLANKS.values(), 1):
            self.assertIn(f'[붙임 {i}] {n}', body)

    def test_only_chosen_activities_with_new_numbers(self):
        report, out = self.build([[{'kind': 'form', 'form': 'activity', 'label': '[붙임 1] 활동별 안전 점검표',
                                    'activities': ['겨울', '산행']}]])
        self.assertEqual(report['copied'][0]['activities'], ['산행', '겨울'])
        body = text_of(out)
        self.assertIn('1.산행활동', body.replace(' ', ''))
        self.assertIn('2.겨울철', body.replace(' ', ''))
        self.assertNotIn('갯벌', body)
        self.assertIn('해당하는 활동의 항목만', body)      # 제목·서명 표·안내 줄은 남는다

    def test_departure_fields(self):
        report, out = self.build([[{'kind': 'form', 'form': 'depart', 'label': '[붙임 1] 출발일 안전 점검표',
                                    'fields': {'목적지': '가람과학관', '학반': '6-1', '차량 수': '1대'}}]])
        body = text_of(out).replace(' ', '')
        self.assertIn('목적지가람과학관학반6-1', body)
        self.assertIn('차량수1대', body)

    def test_club_example_builds_as_allowance_plan(self):
        """동아리활동 출석부도 수당 계획의 출석부로 인정한다. 지도일지 바로 뒤가 아니면 멈춘다."""
        build.validate(CLUB)
        with tempfile.TemporaryDirectory() as d:
            report = build.build(CLUB, Path(d) / 'x.hwpx')
            body = text_of(Path(d) / 'x.hwpx')
        self.assertFalse(report['blocked'])
        for word in ('4월 7일(수)', '21~22', '11일, 22차시', '동아리활동 22차시', '2027학년도  1학기', '2027학년도 동아리활동 연간 지도 계획'):
            self.assertIn(word, body)
        self.assertNotRegex(body, r'\[붙임 0\d\]|20 +학년도')
        far = copy.deepcopy(CLUB)
        far['pages'][2], far['pages'][3] = far['pages'][3], far['pages'][2]
        with self.assertRaisesRegex(ValueError, '이어서'):
            build.validate(far)

    def test_year_plan_counts_and_splits(self):
        report, out = self.build([[club('club_year', year=2027, periods=2, hours=80, lessons=lessons(40, '활을 잡는 자세를 익히고 개방현 소리를 길게 내기'))]])
        info = report['copied'][0]
        self.assertEqual((info['days'], info['periods'], info['sheets']), (40, 80, 3))
        with zipfile.ZipFile(out) as z:
            sec = E.fromstring(z.read('Contents/section0.xml'))
        tables = [t for t in sec.iter(HP + 'tbl') if ''.join(t.find(HP + 'tr').itertext()).startswith('날짜(요일)')]
        self.assertEqual([int(t.get('rowCnt')) for t in tables], [len(t.findall(HP + 'tr')) for t in tables])
        self.assertEqual(sum(len(t.findall(HP + 'tr')) - 1 for t in tables), 40)
        self.assertEqual(len({t.get('id') for t in tables}), 3)
        for t in tables:        # 나뉜 표마다 줄 번호가 이어지고 한 쪽을 넘지 않는다
            self.assertEqual([tr.find(HP + 'tc/' + HP + 'cellAddr').get('rowAddr') for tr in t.findall(HP + 'tr')],
                             [str(i) for i in range(len(t.findall(HP + 'tr')))])
            self.assertLess(int(t.find(HP + 'sz').get('height')), forms.PAGE_BODY)
        report, _ = self.build([[club('club_year', lessons=lessons(28))]])
        self.assertEqual(report['copied'][0]['sheets'], 1)

    def test_hours_without_dates(self):
        _, out = self.build([[club('club_year', hours=44)]])
        self.assertIn('동아리활동 44차시', text_of(out))

    def run_annexes(self, data, *args):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / 'a.json', Path(d) / 'b.json'; a.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            done = subprocess.run([sys.executable, str(Path(annexes.__file__)), str(a), *args, *(['-o', str(b)] if args else [])], capture_output=True, text=True, encoding='utf-8')
            return done, json.loads(b.read_text(encoding='utf-8')) if b.exists() else None

    def test_wrong_shape_is_told_in_korean(self):
        page = [{'kind': 'text', 'text': '가. 글'}]
        for data, word in (({'title': '계획', 'pages': [page, []]}, '비어 있지 않은 쪽'), ({'title': '계획', 'pages': [['가. 글']]}, 'kind를 확인'), ({'title': '계획', 'pages': [page], 'budget': {'items': ['버스'], 'total': 1}}, '예산 항목 목록'),
                           ({'title': '계획', 'pages': [[{'kind': 'table'}]]}, '표의 rows'), ({'title': '계획'}, 'pages 항목'),
                           ({'title': '계획', 'pages': [page, [{'kind': 'copy', 'source': '견본.hwpx', 'replace': ['여름방학', '겨울방학']}]]}, '쌍의 목록')):
            with self.subTest(word):
                done, _ = self.run_annexes(data); self.assertEqual(done.returncode, 1); self.assertIn(word, done.stderr); self.assertNotIn('Traceback', done.stderr)

    def test_nothing_to_add_changes_nothing(self):
        data = {'title': '2027. 작가 초청 강연 운영 계획(안)', 'pages': [[{'kind': 'text', 'text': '가. 외부 강사 1명을 모신다.'}, {'kind': 'text', 'text': '붙임  안내장 1부.  끝.'}], [{'kind': 'text', 'text': '[붙임] 안내장'}]]}
        done, new = self.run_annexes(data, '--add', 'all'); self.assertEqual(json.loads(done.stdout)['added'], []); self.assertEqual(new, data)

    def test_missing_list_is_told(self):
        data = {'title': '2027. 5학년 수학여행 계획', 'pages': [[{'kind': 'text', 'text': '가. 전세버스로 이동한다.'}], [{'kind': 'text', 'text': '[붙임 1] 안내장'}]]}
        done, new = self.run_annexes(data, '--add', 'bus'); self.assertIn('앞 붙임부터', json.loads(done.stdout)['note']); self.assertEqual(len(new['pages'][0]), 1)
        data['pages'].pop(); self.assertNotIn('note', json.loads(self.run_annexes(data, '--add', 'bus')[0].stdout))

    def test_printed_result_says_what_to_check(self):
        data = copy.deepcopy(CLUB)
        data['pages'][3][0]['lessons'][1]['date'] = '2027-04-10'
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'a.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            done = subprocess.run([sys.executable, str(R / 'scripts/build.py'), str(Path(d) / 'a.json'), '-o', str(Path(d) / 'a.hwpx')], capture_output=True, text=True)
        self.assertEqual(json.loads(done.stdout)['to_check'], ['동아리활동 연간 지도 계획: 4월 10일은 토요일이에요'])

    def test_log_of_24_days_keeps_one_page(self):
        height = {}
        for n in (22, 24):
            days = [{'date': f'{3 + i // 4}/{1 + i % 4 * 7}'} for i in range(n)]
            _, out = self.build([[{'kind': 'form', 'form': 'log', 'label': '[붙임 1] 지도일지', 'title': '지도일지', 'periods': 1, 'days': days}]])
            with zipfile.ZipFile(out) as z:
                sec = E.fromstring(z.read('Contents/section0.xml'))
            t = next(t for t in sec.iter(HP + 'tbl') if ''.join(t.find(HP + 'tr').itertext()).startswith('순'))
            self.assertEqual(int(t.get('rowCnt')), n + 1)
            height[n] = int(t.find(HP + 'sz').get('height'))
        self.assertLessEqual(height[24], height[22])

    def test_weekend_is_reported(self):
        days = lessons(3)
        days[1]['date'] = '2027-03-20'
        report, _ = self.build([[club('club_year', lessons=days)]])
        self.assertEqual(report['copied'][0]['to_check'], ['3월 20일은 토요일이에요'])

    def test_roll_choice_and_basis(self):
        report, out = self.build([[club('club_roll', year=2027, semester=2, rows=10, dates=['9/1', '2027-09-08'])],
                                  [club('club_choice', year=2027, rows=28, fields={'학반': '5-1'})], [club('hire_basis', times=2)]])
        body = text_of(out)
        self.assertIn('2027학년도  2학기', body)
        self.assertIn('번호학반이름99', body.replace(' ', ''))
        self.assertIn('모집 인원의 2배수를', body)
        self.assertEqual(report['copied'][1]['rows'], 28)

    def test_club_mistakes_are_explained(self):
        twice = lessons(2)
        twice[1]['date'] = twice[0]['date']
        for block, word in ((club('club_year', hours=45, lessons=lessons(22)), '44차시와 교육과정 동아리 시수 45차시'),
                            (club('club_year', lessons=twice), '두 번'), (club('club_year', year=2026, lessons=lessons(3)), '2026학년도가 아닌'),
                            (club('club_year', lessons=[{'date': '4/7'}] * 2), '연도까지'),
                            (club('club_year', lessons=[{'date': '2027-04-07'}, {'date': '2027-04-14'}]), 'periods에'), (club('club_year', lessons=[]), 'lessons'),
                            (club('club_roll', dates=['2/30']), 'dates'), (club('club_roll', dates=['4/7'] * 14), '13일까지'),
                            (club('club_roll', rows=25), 'rows'), (club('hire_basis', times=0), 'times'), (club('club_poll', year=2027), 'year'),
                            (club('stage', fields={'날씨': '맑음'}), 'fields'), (club('club_poll', fields={'이름': ''}), 'fields')):
            with self.assertRaisesRegex(ValueError, word):
                forms.validate(block)

    def test_wrong_options_are_explained(self):
        for block, word in (({'form': 'activity', 'label': 'a'}, 'activities'),
                            ({'form': 'activity', 'label': 'a', 'activities': ['우주']}, 'activities'),
                            ({'form': 'depart', 'label': 'a', 'fields': {'날씨': '맑음'}}, 'fields'),
                            ({'form': 'incident'}, 'label')):
            with self.assertRaisesRegex(ValueError, word):
                forms.validate({'kind': 'form', **block})


if __name__ == '__main__':
    unittest.main()
