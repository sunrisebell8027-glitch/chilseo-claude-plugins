"""붙임 채우기와 추천의 잔손질: 긴 글·줄바꿈·쪽 넘침, 목록 쓰는 법, 헷갈리는 제목."""
import copy, json, re, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'tests'))
import annexes, build, forms
from test_annexes import HP, club, keys, lessons, plan, text_of
HH = '{%s}' % build.NS['hh']
PAGE = 74267        # 머리말·꼬리말·여백을 뺀 한 쪽 높이


BODY = [{'kind': 'text', 'text': x} for x in ('가. 근거: 2027학년도 학교 교육과정', '나. 목적: 붙임을 점검한다.')]


def section(path):
    with zipfile.ZipFile(path) as z:
        return E.fromstring(z.read('Contents/section0.xml'))


def made(pages, **more):
    data = {'title': '2027. 점검 계획(안)', 'pages': [copy.deepcopy(BODY), *pages], **more}
    build.validate(data)
    with tempfile.TemporaryDirectory() as d:
        report = build.build(data, Path(d) / 'x.hwpx')
        return report, section(Path(d) / 'x.hwpx')


def table(sec, first):
    return next(t for t in sec.iter(HP + 'tbl') if ''.join(t.find(HP + 'tr').itertext()).startswith(first))


def height(t):
    return int(t.find(HP + 'sz').get('height'))


def log(days, periods=1):
    return {'kind': 'form', 'form': 'log', 'label': '[붙임 1] 지도일지', 'title': '지도일지', 'periods': periods, 'days': days}


class TemplateTests(unittest.TestCase):
    def cells(self):
        for path in (forms.OFFCAMPUS_FILE, forms.CLUB_FILE):
            for tc in section(path).iter(HP + 'tc'):
                m = tc.find(HP + 'cellMargin')
                yield tc, int(tc.find(HP + 'cellSz').get('width')) - int(m.get('left')) - int(m.get('right'))

    def test_no_word_is_wider_than_its_cell(self):
        """칸보다 긴 낱말은 글자 가운데에서 쪼개진다('비상연락/망')."""
        for tc, room in self.cells():
            for word in ' '.join(''.join(p.itertext()) for p in tc.iter(HP + 'p')).split():
                self.assertLessEqual(build.text_width(word, '한컴산뜻돋움', 10), room, word)

    def test_letter_spacing_is_zero(self):
        """계획서 본문과 붙임의 자간이 같아야 한다."""
        for path in (forms.OFFCAMPUS_FILE, forms.CLUB_FILE):
            with zipfile.ZipFile(path) as z:
                head = E.fromstring(z.read('Contents/header.xml'))
            space = {c.get('id'): set(c.find(HH + 'spacing').attrib.values()) for c in head.iter(HH + 'charPr')}
            for run in section(path).iter(HP + 'run'):
                if ''.join(t.text or '' for t in run.findall(HP + 't')).strip():
                    self.assertEqual(space[run.get('charPrIDRef')], {'0'})

    def test_notice_page_has_no_office_memo(self):
        body = text_of(forms.CLUB_FILE)
        self.assertNotIn('행정실에 확인한다', body)
        self.assertNotIn('강사 선생님', body)


class FillTests(unittest.TestCase):
    def test_log_time_stays_on_one_line(self):
        _, sec = made([[log([{'date': f'{3 + i // 4}/{1 + i % 4 * 7}', 'time': '5~6교시', 'contents': ['바른 자세']} for i in range(24)])]])
        t = table(sec, '순')
        self.assertLessEqual(height(t), 2516 * 22 + 3365)
        for tr in t.findall(HP + 'tr'):
            self.assertEqual(sum(int(c.find(HP + 'cellSz').get('width')) for c in tr), 48458)
            self.assertEqual({forms._lines(c) for c in tr}, {1})

    def test_long_log_rows_grow_or_stop(self):
        long = '연주할 곡의 앞부분을 모둠별로 나누어 천천히 익히고 서로 들어 보기'
        _, sec = made([[log([{'date': f'3/{i + 1}', 'contents': [long if i < 2 else '소리 내기']} for i in range(22)])]])
        t = table(sec, '순')
        self.assertLessEqual(height(t), 2516 * 22 + 3365)
        for tr in t.findall(HP + 'tr')[1:]:
            self.assertGreaterEqual(int(tr[0].find(HP + 'cellSz').get('height')), max(forms._lines(c) for c in tr) * 1300 + 280)
        with self.assertRaisesRegex(ValueError, '한 쪽을 넘어요'):
            made([[log([{'date': f'3/{i + 1}', 'contents': [long * 2]} for i in range(22)])]])

    def test_log_day_with_long_merged_cell(self):
        _, sec = made([[log([{'date': '3/3', 'note': '악기가 고장 나서 가락 익히기로 바꾸고 다음 주에 다시 하기로 함', 'contents': ['가', '나']}], periods=2)]])
        rows = table(sec, '순').findall(HP + 'tr')[1:]
        note = rows[0].findall(HP + 'tc')[-1]
        self.assertEqual(int(note.find(HP + 'cellSz').get('height')), sum(int(tr[0].find(HP + 'cellSz').get('height')) for tr in rows))
        self.assertGreaterEqual(int(note.find(HP + 'cellSz').get('height')), forms._lines(note) * 1300 + 280)

    def test_log_contents_must_be_text(self):
        for bad in ([1], [None], [{}]):
            with self.assertRaisesRegex(ValueError, '4/7의 contents'):
                build.validate({'title': 'x', 'pages': [[{'kind': 'text', 'text': '가'}], [log([{'date': '4/7', 'contents': bad}])]]})

    def test_year_plan_never_spills_a_few_lines(self):
        """한 장이라고 했으면 합계 표와 ※ 줄까지 한 쪽에 있어야 한다."""
        two = '손뼉과 악기로 네 박자를 맞추며 짧은 곡 연주하기'
        for n, k in ((17, 17), (18, 16), (20, 12), (21, 9), (12, 12), (28, 0)):
            rows = lessons(n)
            for x in rows[:k]:
                x['content'] = two
            report, sec = made([[club('club_year', lessons=rows)]])
            first = table(sec, '날짜(요일)')
            foot = height(table(sec, '합계')) if report['copied'][0]['sheets'] == 1 else 0
            self.assertLessEqual(11500 + height(table(sec, '부서명')) + height(first) + foot, PAGE, (n, k))
        self.assertEqual(report['copied'][0]['sheets'], 1)

    def test_line_breaks_become_paragraphs(self):
        rows = lessons(3)
        rows[1]['content'] = '안전교육\n악기 잡기\n소리 내기'
        _, sec = made([[club('club_year', lessons=rows, fields={'장소': '음악실'})]])
        tr = table(sec, '날짜(요일)').findall(HP + 'tr')[2]
        cell = next(c for c in tr if '악기 잡기' in ''.join(c.itertext()))
        self.assertEqual([''.join(p.itertext()) for p in cell.iter(HP + 'p')], ['안전교육', '악기 잡기', '소리 내기'])
        self.assertGreaterEqual(int(cell.find(HP + 'cellSz').get('height')), 3 * 1300)
        self.assertFalse([t for t in sec.iter(HP + 't') if '\n' in (t.text or '')])

    def test_school_year_comes_from_the_lessons(self):
        block = club('club_year', periods=2, lessons=[{'date': '2028-02-02', 'topic': '가'}, {'date': '2028-02-09', 'topic': '나'}])
        block.pop('year', None)
        _, sec = made([[block]])
        self.assertIn('2027학년도 동아리활동 연간 지도 계획', ''.join(sec.itertext()))
        block['lessons'][0]['date'] = '2026-04-07'
        with self.assertRaisesRegex(ValueError, '학년도가 아닌 날짜'):
            build.validate({'title': 'x', 'pages': [[{'kind': 'text', 'text': '가'}], [block]]})

    def test_too_long_field_is_stopped(self):
        with self.assertRaisesRegex(ValueError, 'fields의 글을 줄여'):
            made([[club('stage', fields={'장소': '함안문화예술회관 대공연장 분장실 옆 대기실 ' * 4})]])

    def test_more_than_thirteen_days_message(self):
        with self.assertRaisesRegex(ValueError, '두 장으로 나눠'):
            build.validate({'title': 'x', 'pages': [[{'kind': 'text', 'text': '가'}], [club('club_roll', semester=1, dates=[f'4/{i}' for i in range(1, 15)])]]})


class BodyTableTests(unittest.TestCase):
    def test_row_height_follows_the_text(self):
        """한 줄짜리 줄은 모두 같은 높이, 두 줄이면 그만큼만 높다."""
        rows = [['날짜', '장소', '참가'], ['2027. 5. 13.(목)', '생태공원', '17명 / 17명'], ['5월', '과학관', '9명'],
                ['5월', '박물관에서 유물을 보고 활동지에 궁금한 점을 적은 다음 해설을 듣고 모둠끼리 이야기 나누기', '9명']]
        data = {'title': '2027. 점검 계획(안)', 'pages': [[*BODY, {'kind': 'table', 'rows': rows, 'widths': [3, 4, 3]}]]}
        with tempfile.TemporaryDirectory() as d:
            build.build(data, Path(d) / 'x.hwpx')
            t = table(section(Path(d) / 'x.hwpx'), '날짜')
        hs = [int(tr[0].find(HP + 'cellSz').get('height')) for tr in t.findall(HP + 'tr')]
        self.assertEqual(hs[:3], [2000] * 3)
        self.assertIn(hs[3], (3300, 4600))


class ReadingTests(unittest.TestCase):
    """제목과 본문에서 성격을 읽는 법. (제목, 본문)"""

    def test_own_list_lines_are_not_plan_text(self):
        for title, body in (('2027. 예술동아리 경연대회 참가 계획', '다. 이동: 전세버스 1대'), ('2027. 예술동아리 운영 및 발표회 계획', '담임 교사가 지도한다.')):
            data = plan(title, body)
            new, _ = annexes.add(data, ['all'])
            self.assertEqual(annexes.traits(new), annexes.traits(data))
            self.assertEqual(annexes.checks(new), annexes.checks(data))
            self.assertLessEqual(set(keys(new)), set(keys(data)))
        self.assertNotIn('보호자 동의를 받아요', ' '.join(annexes.checks(plan('2027. 예술동아리 경연대회 참가 계획', '버스 1대', '붙임  1. 보호자 동의서 1부.  끝.'))))

    def test_guidebook_for_after_school(self):
        for title in ('방과후학교 강사 위촉 계획', '방과후학교 강사 공고 계획', '초등돌봄교실 특별프로그램 강사 위촉 계획', '늘봄(방과후)학교 강사 모집 계획'):
            self.assertEqual([k for k in keys(plan('2027학년도 ' + title)) if k.startswith(('hire_p', 'guide'))], ['guidebook'], title)
        got = keys(plan('2027학년도 동아리 강사 모집 계획', '심사위원은 방과후학교 강사 심사 기준을 참고해 정한다.'))
        self.assertIn('hire_paper', got)

    def test_hall_after_place(self):
        for place in ('함안문화예술회관 대공연장', '함안문화예술회관', '창원 성산아트홀 소극장'):
            self.assertIn('letter', keys(plan('2027. 예술동아리 연주회 운영 계획', f'가. 장소: {place}')), place)
        for place in ('본교 강당(공연장 꾸미기 포함)', '강당'):
            self.assertEqual(keys(plan('2027. 예술동아리 연주회 운영 계획', f'가. 장소: {place}')), ['stage'], place)

    def test_school_shows(self):
        for title in ('학습발표회 운영 계획', '예술동아리 성과 발표회 계획', '방과후학교 성과 발표회 운영 계획', '방과후 수업 발표회 계획',
                      '가족 초청 학예회 운영 계획', '마을 어르신 초청 예술동아리 연주회 계획', '지역 주민 초청 작은 음악회 운영 계획', '학부모님 초청 꿈끼 발표회 계획'):
            self.assertIn('stage', keys(plan('2027. ' + title, '강당에서 한다.')), title)
        for title in ('수업 발표회 계획', '과학 탐구 발표회 계획', '교원 연구 성과 발표회 계획', '군악대 초청 음악회 계획'):
            self.assertNotIn('stage', keys(plan('2027. ' + title, '강당에서 한다.')), title)

    def test_not_a_trip(self):
        for title, body in (('2027학년도 교외체험학습 운영 규정', '보호자가 신청서를 낸다.'), ('학교장 허가 교외체험학습 운영 계획', '한 해 20일'),
                            ('2027. 학교운영위원회 정기회 계획', '현장체험학습(전세버스) 심의'), ('2027학년도 학교교육계획', '현장체험학습 2회, 버스'),
                            ('2027. 겨울방학 운영 계획', '스키 현장체험학습, 전세버스'), ('2027학년도 학교 안전교육 운영 계획', '교통안전(버스 타기), 현장체험학습 전 안전교육'),
                            ('2027. 찾아오는 과학체험학습 운영 계획', '강당에서 한다.'), ('2027. 찾아오는 안전체험학습 운영 계획', '안전체험버스 1대가 운동장에 온다.'),
                            ('2027. 교내 야영 운영 계획', '운동장'), ('2027. 교직원 워크숍 운영 계획', '1박 2일, 전세버스 1대, 박물관 견학'),
                            ('2027. 교직원 선진학교 견학 계획', '버스 1대로 이동한다.'), ('2027. 학부모회 문화 체험학습 계획', '전세버스 1대')):
            self.assertEqual([k for k in keys(plan(title, body)) if k in forms.OFFCAMPUS], [], title)

    def test_still_a_trip(self):
        for title, body in (('2027. 진로체험의 날 운영 계획', '전세버스 2대로 이동한다.'), ('2027. 생존수영 실기교육 운영 계획', '함안 수영장, 버스로 이동한다.'),
                            ('2027. 역사 문화 탐방 운영 계획', '경주, 전세버스 2대'), ('2027. 6학년 졸업여행 계획', '1박 2일, 전세버스, 부산'),
                            ('2027. 학생자치회 리더십 캠프 운영 계획', '1박 2일, 전세버스, 거제'), ('2027. 찾아가는 과학체험학습 계획', '버스 1대로 과학관에 간다.'),
                            ('2027. 학부모와 함께하는 체험학습 계획', '전세버스 1대')):
            self.assertLessEqual({'bus', 'driver', 'contacts', 'incident'}, set(keys(plan(title, body))), title)
        self.assertEqual(keys(plan('2027. 여름방학 영어캠프 운영 계획', '버스 이용 학생은 하교 지도를 한다.')), [])

    def test_speaker_is_not_hiring(self):
        for title in ('교직원 연수 강사 초빙 계획', '학부모 연수 강사 초빙 계획', '독서 특강 강사 초빙 계획'):
            self.assertFalse([k for k in keys(plan('2027. ' + title, '외부 강사 1명, 2시간')) if k.startswith('hire')], title)
        self.assertIn('hire_basis', keys(plan('2027. 여름특강 강사 모집 계획')))

    def test_busking_is_not_a_bus(self):
        self.assertNotIn('bus', keys(plan('2027. 버스킹 공연 참가 계획', '함안역 앞, 걸어서 간다.')))

    def test_hint_when_a_bus_is_not_understood(self):
        data = plan('2027. 함안 교육장배 육상대회 참가 계획', '버스 1대로 이동한다.')
        self.assertIn('"학교 밖": true', annexes.show(data, annexes.recommend(data)))
        data = plan('2027. 독서 주간 운영 계획', '통학버스로 등교한 뒤 읽는다.')
        self.assertNotIn('"학교 밖": true', annexes.show(data, annexes.recommend(data)))

    def test_values_come_first_in_their_own_group(self):
        data = plan('2027학년도 예술동아리 운영 계획(안)', '나. 외부 강사료: 40,000원 × 22차시')
        out = annexes.show(data, annexes.recommend(data))
        self.assertLess(out.index('날짜나 안건을 알려 주시면 넣어요'), out.index('바로 넣을 수 있어요'))
        self.assertLess(out.index('[club_roll]'), out.index('바로 넣을 수 있어요'))

    def test_employment_check(self):
        self.assertIn('취업지원', ' '.join(annexes.checks(plan('2027. 동아리 강사 모집 계획'))))


class ListTests(unittest.TestCase):
    """붙임 목록을 여러 꼴로 적어도 번호가 이어진다."""

    def added(self, *body, annex=(), pick=('club_choice', 'club_poll')):
        data = plan('2027. 예술동아리 운영 계획', *body)
        data['pages'] += [[{'kind': 'text', 'text': x} for x in p] if isinstance(p, tuple) else [p] for p in annex]
        new, labels = annexes.add(data, list(pick))
        return new, [b['text'] for b in new['pages'][0]], [int(re.search(r'\d+', x)[0]) for x in labels]

    def test_list_styles(self):
        for lines, last in ((['붙임1. 신청서 1부.  끝.'], 1), (['붙임: 신청서 1부.  끝.'], 1), (['붙임', '1. 신청서 1부.', '2. 안내장 1부.  끝.'], 2),
                            (['붙임  1.신청서 1부.', '      2.안내장 1부.  끝.'], 2), (['붙임  1) 신청서 1부.', '      2) 안내장 1부.  끝.'], 2)):
            _, body, nums = self.added('가. 내용', *lines)
            self.assertEqual(nums, [last + 1, last + 2], lines)
            self.assertEqual(len(body), 1 + len(lines) + 2, lines)
            self.assertRegex(body[-1], rf'^\s+{last + 2}\. .+1부\.  끝\.$')
            self.assertEqual(sum('끝.' in x for x in body), 1, lines)

    def test_sentence_is_not_a_list(self):
        _, body, nums = self.added('붙임1의 서식을 쓴다.')
        self.assertEqual((body[0], nums), ('붙임1의 서식을 쓴다.', [1, 2]))

    def test_label_alone_on_its_line(self):
        new, body, nums = self.added('붙임  1. 참가 신청서 1부.  끝.', annex=[('붙임 1', '참가 신청서', '이름:')])
        self.assertEqual([b['text'] for b in new['pages'][1]], ['붙임 1', '참가 신청서', '이름:'])
        self.assertEqual((nums, len(body)), ([2, 3], 3))

    def test_copied_page_counts_by_its_new_number(self):
        page = {'kind': 'copy', 'source': '작년.hwpx', 'from': '[붙임4]', 'replace': [['[붙임4]', '[붙임1]']]}
        _, body, nums = self.added('붙임  1. 안내장 1부.  끝.', annex=[page])
        self.assertEqual(nums, [2, 3])


if __name__ == '__main__':
    unittest.main()
