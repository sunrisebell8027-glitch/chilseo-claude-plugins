"""결과 보고: 붙임 네 가지(계산, 칸 맞춤, 안내 줄), 묶음 표, 결과 보고 전용 추천과 마감."""
import copy, json, re, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import annexes, build, forms, table_text
HP = '{%s}' % build.NS['hp']
NS = build.NS
COUNTS = [[86, 10, 0, 0, 0]] * 20
MONEY = {'fields': {'체험학습 이름': '2027. 1학기 현장체험학습'}, 'dates': ['2027-05-13', '2027-05-20'], 'students': 96, 'settled': '2027-05-28', 'refunded': '2027-06-04',
         'income': [{'name': '보호자 부담금', 'formula': '15,000원 × 96명', 'amount': 1440000}, {'name': '학교회계', 'formula': '차량 임차비', 'amount': 1800000}],
         'spend': [{'name': '차량 임차', 'formula': '45인승 4대 × 450,000원', 'school': 1800000}, {'name': '체험', 'formula': '8,000원 × 96명', 'parents': 768000},
                   {'name': '식사', 'formula': '6,000원 × 96명', 'parents': 576000}]}
SMALL = {'areas': [{'name': '행사', 'questions': ['재미있었나요?', '또 하고 싶나요?']}], 'target': 12, 'replied': 12, 'counts': [[6, 3, 3, 0, 0], [1, 0, 0, 0, 0]]}


def report(*blocks, title='2027. 시험 운영 결과 보고', body=(), **more):
    page = [{'kind': 'heading', 'text': '운영 개요'}, {'kind': 'text', 'text': '가. 일시: 2027. 5. 20.(목)'}] + [{'kind': 'text', 'text': x} for x in body]
    pages = [[{'kind': 'form', 'label': f'[붙임 {i}] 붙임', **b}] for i, b in enumerate(blocks, 1)]
    return {'title': title, 'required_sections': ['운영 개요'], 'pages': [page] + pages, **more}


class Made:
    def __init__(self, data):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'a.hwpx'
            build.validate(data)
            self.info = build.build(copy.deepcopy(data), out)
            with zipfile.ZipFile(out) as z:
                self.sec, self.head = (E.fromstring(z.read(f'Contents/{n}.xml')) for n in ('section0', 'header'))
        self.paras = [''.join(p.itertext()).strip() for p in self.sec.findall('hp:p', NS)]
        self.tables = list(self.sec.iter(HP + 'tbl'))

    def table(self, word):
        return next(t for t in self.tables if word in ''.join(t.itertext()))

    def rows(self, word):
        return [[''.join(tc.itertext()) for tc in tr.findall('hp:tc', NS)] for tr in self.table(word).findall('hp:tr', NS)]


def form(key, **more):
    return {'form': key, **more}


def grid_error(tbl):
    """칸이 겹치거나 비거나, 줄마다 너비 합이 다르면 그 까닭."""
    seen, cols = {}, int(tbl.get('colCnt'))
    for tc in tbl.iter(HP + 'tc'):
        a, s, z = (tc.find(f'hp:{n}', NS) for n in ('cellAddr', 'cellSpan', 'cellSz'))
        for i in range(int(s.get('rowSpan'))):
            for j in range(int(s.get('colSpan'))):
                at = int(a.get('rowAddr')) + i, int(a.get('colAddr')) + j
                if at in seen: return f'겹침 {at}'
                seen[at] = int(z.get('width')) / int(s.get('colSpan'))
    rows = int(tbl.get('rowCnt'))
    if set(seen) != {(i, j) for i in range(rows) for j in range(cols)}: return '빈 자리'
    widths = {round(sum(seen[i, j] for j in range(cols))) for i in range(rows)}
    return '' if max(widths) - min(widths) <= 2 and abs(max(widths) - 47622) <= 6 else f'너비 {widths}'


class Poll(unittest.TestCase):
    def test_averages_are_rounded_half_up_from_all_answers(self):
        self.assertEqual([forms.half_up(x, 1) for x in (forms.Fraction(85, 20), forms.Fraction(469, 100), 4)], ['4.3', '4.7', '4.0'])
        m = Made(report(form('result_poll', **SMALL)))
        self.assertEqual(m.rows('영역')[1:], [['행사', '1. 재미있었나요?', '6', '3', '3', '0', '0', '4.3'], ['2. 또 하고 싶나요?', '1', '0', '0', '0', '0', '5.0']])
        # 전체는 문항 평균의 평균(4.6)이 아니라 답 13개를 모두 더해 나눈다: 56/13 = 4.3
        self.assertEqual(m.rows('100점 환산'), [['전체(5점 만점)', '100점 환산'], ['4.3', '86.2']])

    def test_manual_questions_and_heading(self):
        m = Made(report(form('result_poll', target=98, replied=96, counts=COUNTS[:19] + [[0, 0, 0, 0, 0]], dates=['2027-05-14', '2027-05-21'], fields={'조사 이름': '만족도', '조사 대상': '참가 학생'})))
        head = ' '.join(sum(m.rows('조사 대상'), []))
        for word in ('2027. 5. 14.(금)~5. 21.(금)', '98명', '96명'): self.assertIn(word, head)
        rows = m.rows('영역')
        self.assertEqual([r[0] for r in rows if len(r) == 8], ['영역', '안전', '프로그램', '교통', '식사']); self.assertEqual(rows[-1][-1], '-')

    def test_stay_changes_only_the_first_area(self):
        text = ' '.join(Made(report(form('result_poll', stay=True))).paras)
        self.assertIn('이불과 화장실의 청결', text); self.assertNotIn('떠나기 전 안전교육', text); self.assertIn('교통수단 만족도', text)

    def test_few_answers_are_told_and_counts_can_be_left_out(self):
        few = {**SMALL, 'fields': {'조사 이름': '만족도', '조사 대상': '참가 학생'}, 'dates': ['2027-05-14'], 'target': 9, 'replied': 9, 'counts': [[6, 3, 0, 0, 0], [9, 0, 0, 0, 0]]}
        self.assertTrue(any('average_only' in x for c in Made(report(form('result_poll', **few))).info['copied'] for x in c.get('to_check', [])))
        m = Made(report(form('result_poll', **few, average_only=True)))
        self.assertEqual(m.rows('영역'), [['영역', '문항', '평균'], ['행사', '1. 재미있었나요?', '4.7'], ['2. 또 하고 싶나요?', '5.0']]); self.assertIn('1. 문항별 평균', m.paras)
        self.assertEqual(m.info['copied'][0]['to_check'], []); self.assertEqual(grid_error(m.table('영역')), '')

    def test_wrong_counts_stop(self):
        for change, word in (({'counts': [[6, 3, 3, 0, 0]]}, '문항은 2개인데'), ({'replied': 11}, '1번 문항의 응답 수 합'), ({'replied': 13}, '조사 대상(12명)보다 많아요'), ({'replied': None}, 'replied'),
                             ({'counts': [[6, 3, 3, 0], [1, 0, 0, 0, 0]]}, '5점, 4점'), ({'areas': [{'name': '행사', 'questions': []}]}, 'areas는'), ({'stay': True}, 'stay는')):
            with self.assertRaisesRegex(ValueError, re.escape(word)): build.validate(report(form('result_poll', **{**SMALL, **change})))
        with self.assertRaisesRegex(ValueError, '한 쪽을 넘어요'):
            Made(report(form('result_poll', areas=[{'name': '행사', 'questions': ['재미있었나요?'] * 40}])))


class Money(unittest.TestCase):
    def test_sums_and_refund(self):
        m = Made(report(form('result_money', **MONEY)))
        self.assertEqual(m.rows('체험학습 이름'), [['체험학습 이름', '2027. 1학기 현장체험학습', '체험 날짜', '2027. 5. 13.(목), 5. 20.(목)'], ['참가 학생', '96명', '정산한 날', '2027. 5. 28.(금)']])
        self.assertEqual(m.rows('구분')[-1], ['합계', '', '3,240,000']); self.assertEqual(m.rows('항목')[1], ['차량 임차', '45인승 4대 × 450,000원', '0', '1,800,000', '1,800,000'])
        self.assertEqual(m.rows('항목')[-1], ['합계', '', '1,344,000', '1,800,000', '3,144,000'])
        self.assertEqual(m.rows('남은 금액')[1], ['1,440,000', '1,344,000', '96,000', '1,000', '2027. 6. 4.(금)'])
        self.assertEqual(m.info['copied'][0]['to_check'], []); self.assertFalse([p for p in m.paras if p.startswith('※')])

    def test_uneven_rest_and_late_dates_are_told(self):
        got = lambda **k: forms.money({**MONEY, **k})
        r = got(students=95, income=[{'name': '보호자 부담금', 'formula': '15,000원 × 95명', 'amount': 1425000}, MONEY['income'][1]])
        self.assertEqual(r['each'], 850); self.assertIn('250원이 남아요', ' '.join(r['warn']))
        self.assertIn('2027. 5. 30.(일)', ' '.join(got(settled='2027-05-31', refunded='2027-06-01')['warn'])); self.assertIn('지나 돌려줬어요', ' '.join(got(refunded='2027-06-09')['warn']))
        r = got(settled=None, refunded=None); self.assertEqual(len(r['warn']), 2)
        self.assertIn('[확인 필요]', ' '.join(sum(Made(report(form('result_money', **{**MONEY, 'settled': None, 'refunded': None}))).rows('정산한 날'), [])))
        self.assertIn('30,000원 남아요', ' '.join(got(income=[MONEY['income'][0], {'name': '학교회계', 'amount': 1830000}])['warn']))

    def test_wrong_money_stops(self):
        sp = MONEY['spend']
        for change, word in (({'income': [{'name': '보호자 부담금', 'formula': '15,000원 × 96명', 'amount': 1450000}, MONEY['income'][1]]}, '1,440,000원인데'), ({'students': None}, 'students'),
                             ({'income': [MONEY['income'][1]], 'spend': sp[:1]}, '보호자 부담금 줄을 찾지 못했어요'), ({'spend': sp + [{'name': '간식', 'parents': 200000}]}, '걷은 돈(1,440,000원)보다 많아요'),
                             ({'spend': sp + [{'name': '보험', 'school': 1}]}, '받은 돈(1,800,000원)보다 많아요'), ({'settled': '2027-05-19'}, '끝난 날보다 빨라요'), ({'refunded': '2027-05-01'}, '정산한 날보다 빨라요'),
                             ({'refund_each': 1001}, '남은 돈 96,000원보다 많아요'), ({'spend': None}, '함께 적어 주세요'), ({'dates': ['2027-05-20', '2027-05-13']}, '이른 날부터'), ({'settled': '5. 28.'}, '2027-05-20')):
            with self.assertRaisesRegex(ValueError, re.escape(word)): build.validate(report(form('result_money', **{**MONEY, **change})))

    def test_refund_is_not_guessed_when_payers_and_students_differ(self):
        """불참 학생에게 전액 돌려준 돈이 있거나 내지 않은 학생이 있으면 나누어 적지 않는다."""
        case = lambda pay, students, spent, **k: {**MONEY, 'students': students, 'income': [{'name': '보호자 부담금', 'formula': f'15,000원 × {pay}명', 'amount': 15000 * pay}],
                                                  'spend': [{'name': '체험', 'parents': spent}], **k}
        absent = case(24, 20, 280000)
        m = Made(report(form('result_money', **absent))); self.assertEqual(m.rows('남은 금액')[1][2:4], ['80,000', '[확인 필요]'])
        self.assertIn('실제로 돌려준 금액', ' '.join(m.info['copied'][0]['to_check']))
        self.assertIn('불참 학생에게 따로 돌려준 돈이면', ' '.join(forms.money({**absent, 'refund_each': 1000})['warn']))
        some = forms.money(case(90, 96, 1260000, refund_each=1000)); self.assertEqual((some['each'], some['warn']), (1000, []))
        self.assertEqual(forms.money(case(96, 96, 1344000))['each'], 1000)
        halves = {**MONEY, 'income': [{'name': '보호자 부담금', 'formula': '10,000원 × 40명 + 10,000원 × 56명', 'amount': 960000}], 'spend': [{'name': '체험', 'parents': 864000}]}
        self.assertEqual(forms.money(halves)['each'], 1000)

    def test_unit_rate_is_not_a_payer(self):
        """'1명당 15,000원 × 95명'의 1명을 낸 사람으로 세면 한 명이 내지 않은 때 돌려준 금액이 틀린다."""
        got = lambda f, n, spent, **k: forms.money({**MONEY, 'income': [{'name': '보호자 부담금', 'formula': f, 'amount': 15000 * n}], 'spend': [{'name': '체험', 'parents': spent}], **k})
        for f in ('1명당 15,000원 × 95명', '1명 15,000원 × 95명', '15,000원 × 95명', '15,000원 × 95인', '1인당 15,000원 × 95명'):
            with self.subTest(f): self.assertIsNone(got(f, 95, 1330000)['each']); self.assertEqual(got(f, 95, 1330000, refund_each=1000)['warn'], [])
        self.assertEqual(got('1명당 15,000원 × 96명', 96, 1344000)['each'], 1000)
        self.assertEqual(forms.payers([{'name': '보호자 부담금', 'formula': '형제 할인 1명 10,000원 + 95명 × 15,000원'}], 96), (None, 1))
        with self.assertRaisesRegex(ValueError, '괄호를 빼고'): forms.money({**MONEY, 'income': [{'name': '보호자 부담금(지원 대상 아닌 학생)', 'amount': 1440000}], 'spend': [{'name': '체험', 'parents': 1344000}]})

    def test_budget_takes_unit_rates(self):
        def budget(formula, amount):
            data = report(); data['pages'][0].append({'kind': 'table', 'widths': [1, 2, 1], 'rows': [['항목', '산출 내역', '금액(원)'], ['버스', formula, f'{amount:,}'], ['합계', '', f'{amount:,}']]})
            data['budget'] = {'total': amount, 'items': [{'name': '버스', 'formula': formula, 'amount': amount}]}; build.validate(data)
        for formula, amount in (('1명당 3,000원 × 120명', 360000), ('1명당3,000원×120명', 360000), ('1대당 450,000원 × 4대', 1800000), ('1시간 40,000원 × 6시간', 240000), ('45인승 × 4대 × 450,000원', 1800000), ('8,000원 × 48명 × 1박 2일', 768000),
                                ('2,000원 × 58명(재적 60명)', 116000), ('7,000원 × (학생 46명 + 교원 4명)', 350000), ('2,000원 × (60명 - 2명)', 116000), ('10,000원 × 5학년(17명)', 170000), ('500ml×96개×500원', 48000),
                                ('버스 2대 2일 × 450,000원', 1800000), ('KTX 23,500원 × 46명', 1081000), ('버스 임차 × 2대 × 450,000원', 900000),
                                ('강사 1명(시간당 40,000원) × 6시간', 240000), ('1학기(50,000원 × 4회)', 200000), ('3,000원 × 1ㆍ2학년(31명)', 93000), ('3,000원 × 5-6학년(34명)', 102000), ('7,000원 × (학생 46명, 교원 4명)', 350000), ('7,000원 × (학생 46명 + 교원 4명)(부가세 포함)', 350000),
                                ('1인당 3,000원 × 60명 + 2,000원 × 60명', 300000), ('강사료 200,000원 + 교통비 50,000원', 250000), ('5,000원 × 20명 + 버스 300,000원', 400000)):
            with self.subTest(formula): budget(formula, amount)
        for formula, stale in (('1명당 3,000원 × 120명', 350000), ('2,000원 × 58명(재적 60명)', 120000), ('7,000원 × 50명(학생 46명, 교원 4명)', 322000), ('3,000원 × 46명(불참 2명, 재적 48명)', 144000),
                               ('7,000원 × (학생 46명 + 교원 4명)', 322000), ('2,000원 × (60명 - 2명)', 120000), ('7,000원 × (학생 46명, 교원 4명)', 322000),
                               ('1인당 3,000원 × 60명 + 2,000원 × 60명', 120000), ('강사료 200,000원 + 교통비 50,000원', 200000), ('5,000원 × 20명 + 버스 300,000원', 100000)):
            with self.subTest(formula, stale=stale), self.assertRaises(ValueError): budget(formula, stale)

    def test_refund_is_not_guessed_when_payers_are_unclear(self):
        """20명이 가고 18명이 냈다. 낸 사람 수를 읽지 못하면 참가 학생 수로 나누지 않는다."""
        got = lambda f, **k: forms.money({**MONEY, 'students': 20, 'income': [{'name': '보호자 부담금', 'formula': f, 'amount': 270000}], 'spend': [{'name': '체험', 'parents': 252000}], **k})
        for f in ('15,000원 × 18', '15,000원 × (20명 - 2명)', '15,000원 × (남 10명 + 여 8명)', '15,000원 × 18명, 지원 2명 제외', '20명 중 18명 × 15,000원', '18명 × 1인 15,000원', ''):
            with self.subTest(f): self.assertIsNone(got(f)['each']); self.assertEqual(got(f, refund_each=1000)['each'], 1000)
        for f in ('15,000원 × 96명', '15,000원 × 96', '15,000원 × (남 50명 + 여 46명)', '15,000원 × 40명 + 15,000원 × 56명', '15,000원 × 96명(재적 98명)', '15,000원 × 96명 ※ 2명은 지원'):
            with self.subTest(f): self.assertEqual(forms.payers([{'name': '보호자 부담금', 'formula': f}], 96), (96, 96))
        fee = [{'name': '보호자 부담금(1·2학년)', 'formula': '10,000원 × 20명', 'amount': 200000}, {'name': '보호자 부담금(3~6학년)', 'formula': '20,000원 × 40명', 'amount': 800000}]
        by_grade = lambda **k: forms.money({**MONEY, 'students': 60, 'income': fee, 'spend': [{'name': '체험', 'parents': 940000}], **k})
        self.assertIsNone(by_grade()['each']); self.assertEqual(by_grade(refund_each=1500)['each'], 1500)
        same_fee = lambda a, b, **k: forms.money({**MONEY, 'students': 60, 'income': [{'name': '보호자 부담금', 'formula': '15,000원 × 60명', 'amount': 900000}],      # 낸 돈은 같고 쓴 돈이 학년마다 다르다
                                                  'spend': [{'name': '1·2학년 체험', 'formula': f'{a:,}원 × 20명', 'parents': a * 20}, {'name': '3~6학년 체험', 'formula': f'{b:,}원 × 40명', 'parents': b * 40}], **k})
        self.assertIsNone(same_fee(15000, 13500)['each']); self.assertEqual(same_fee(15000, 13500, refund_each=1500)['each'], 1500); self.assertEqual(same_fee(14000, 14000)['each'], 1000)
        two = forms.money({**MONEY, 'income': [{'name': '보호자 부담금', 'formula': '15,000원 × 96명', 'amount': 1440000}, {'name': '보호자 부담금(일부 지원 학생)', 'amount': 20000}], 'spend': [{'name': '체험', 'parents': 1440000, 'school': 20000}]})
        self.assertIn('일부 지원 학생', ' '.join(two['warn']))

    def test_same_people_paying_in_two_parts(self):
        """체험비와 식비를 나누어 적으면 같은 사람이 두 번 나온다. 낸 사람 수를 지어내지 않고, 실제로 돌려준 금액은 받는다."""
        pay = lambda *rows, **k: forms.money({**MONEY, 'income': [{'name': n, 'formula': f, 'amount': a} for n, f, a in rows], 'spend': [{'name': '체험', 'parents': k.pop('spent')}], **k})
        for rows in ([('보호자 부담금', '체험비 8,000원 × 90명 + 식비 7,000원 × 90명', 1350000)], [('보호자 부담금(체험비)', '8,000원 × 90명', 720000), ('보호자 부담금(식비)', '7,000원 × 90명', 630000)]):
            r = pay(*rows, spent=1260000); self.assertIsNone(r['each']); self.assertNotIn('180', ' '.join(r['warn'])); self.assertIn('실제로 돌려준 금액', ' '.join(r['warn']))
            r = pay(*rows, spent=1260000, refund_each=1000); self.assertEqual((r['each'], r['warn']), (1000, []))
            with self.assertRaisesRegex(ValueError, '보다 많아요'): pay(*rows, spent=1260000, refund_each=1100)
        r = pay(('보호자 부담금', '1학년 6,000원 × 15명 + 2학년 8,000원 × 15명', 210000), spent=179000, students=31); self.assertIsNone(r['each']); self.assertNotIn('15명', ' '.join(r['warn']))

    def test_long_dates_do_not_break_inside_a_date(self):
        cell = lambda *days: sum((m.rows('체험 날짜') for m in [Made(report(form('result_money', **{**MONEY, 'dates': list(days), 'settled': None, 'refunded': None})))]), [])[0][3]
        self.assertEqual(cell('2027-05-13'), '2027. 5. 13.(목)'); self.assertEqual(cell('2027-10-20', '2027-10-21', '2027-10-22'), '2027. 10. 20.(수)~22.(금)')
        m = Made(report(form('result_before', places=['조명'], fields={'사업 이름': '조명 교체'}, dates=['2027-10-20', '2027-11-12'])))
        tc = [t for t in m.table('사업 이름').iter('{%s}tc' % build.NS['hp'])][3]; self.assertEqual([''.join(p.itertext()) for p in tc.iter('{%s}p' % build.NS['hp'])], ['2027. 10. 20.(수)~', '11. 12.(금)'])

    def test_two_days_with_a_gap_are_asked(self):
        told = lambda *days: ' '.join(Made(report(form('result_money', **{**MONEY, 'dates': list(days), 'settled': None, 'refunded': None}))).info['copied'][0]['to_check'])
        self.assertIn('이틀만 적었어요', told('2027-04-28', '2027-04-30'))
        for days in (('2027-04-28', '2027-04-29'), ('2027-04-28', '2027-04-29', '2027-04-30'), ('2027-05-13', '2027-05-20')): self.assertNotIn('이틀만', told(*days))

    def test_empty_forms_are_told(self):
        for key, word in (('result_poll', '응답 수가 비어'), ('result_money', '수입과 지출이 비어'), ('result_photos', '사진 설명이 비어'), ('result_before', '고친 곳과 사진이 비어')):
            with self.subTest(key): self.assertIn(word, ' '.join(Made(report(form(key))).info['copied'][0]['to_check']))

    def test_which_line_is_from_parents(self):
        for name in ('보호자 부담금', '학부모 부담금', '수익자 부담금', '참가비', '보호자부담경비', '보호자 부담금(교육비 지원 학생 제외)'): self.assertTrue(forms.from_parents(name), name)
        for name in ('보호자 부담금(지원 대상 외)', '보호자 부담금(비지원 학생)', '보호자 부담금(미지원)', '보호자 부담금(지원 없음)', '보호자 부담금(교육청 지원 받지 않은 학생)', '참가비(지원금 차감)', '보호자 부담금(1학기)'): self.assertTrue(forms.from_parents(name), name)
        for name in ('보호자 부담금(교육청 지원)', '보호자 부담금(교육비 지원)', '보호자 부담금(학교회계 지원)', '보호자 부담금(지원 학생)', '교육청 지원금(보호자 부담금 지원)', '보호자 부담금 지원(교육청)', '학교회계', '발전기금'): self.assertFalse(forms.from_parents(name), name)

    def test_missing_values_are_marked_and_told(self):
        m = Made(report(form('result_money', **{k: v for k, v in MONEY.items() if k not in ('dates', 'fields')})))
        self.assertEqual(m.rows('체험학습 이름')[0], ['체험학습 이름', '[확인 필요]', '체험 날짜', '[확인 필요]']); self.assertIn('체험학습 이름, 체험 날짜가 비어', ' '.join(m.info['copied'][0]['to_check']))
        m = Made(report(form('result_poll', **{k: v for k, v in SMALL.items() if k != 'target'}, fields={'조사 대상': '참가 학생'})))
        self.assertIn('참가 학생 [확인 필요]', sum(m.rows('조사 대상'), [])); self.assertIn('조사 이름, 조사 날짜, 조사 대상 수가 비어', ' '.join(m.info['copied'][0]['to_check']))
        m = Made(report(form('result_before', places=['조명']))); self.assertIn('사업 이름, 공사 기간이 비어', ' '.join(m.info['copied'][0]['to_check']))

    def test_plain_words_for_zero_and_null(self):
        for change, word in (({'income': [{'name': '보호자 부담금', 'amount': 0}]}, '걷지 않았으면 이 붙임은 넣지 않아도'), ({'spend': [{'name': '보험', 'parents': 0, 'school': 0}]}, '쓰지 않은 줄은 빼 주세요'),
                             ({'dates': ['2027-05-13', None]}, '목록으로 적어 주세요')):
            with self.assertRaisesRegex(ValueError, word): build.validate(report(form('result_money', **{**MONEY, **change})))

    def test_body_budget_reads_the_same_formulas(self):
        data = report(); data['pages'][0].append({'kind': 'table', 'widths': [1, 2, 1], 'rows': [['항목', '산출 내역', '금액(원)'], ['버스', '45인승 4대 × 450,000원', '1,800,000'], ['합계', '', '1,800,000']]})
        data['budget'] = {'total': 1800000, 'items': [{'name': '버스', 'formula': '45인승 4대 × 450,000원', 'amount': 1800000}]}
        build.validate(data)

    def test_formula_is_not_judged_when_unsure(self):
        for text, want in (('1~2학년 6,000원 × 31명 / 3~6학년 8,000원 × 65명', 706000), ('6,000원 × 31명,8,000원 × 65명', 706000), ('6,000원 × 31명\n8,000원 × 65명', 706000), ('8,000원 × 31명; 10,000원 × 65명', 898000),
                           ('450,000원 × 4대[45인승]', 1800000), ('15,000원 × 96명 - 5,000원', None), ('8,000원 × 31명 · 10,000원 × 65명', None), ('8,000원 × 31명 및 10,000원 × 65명', None), ('450,000원 × 4대 45인승', None), ('45인승 4대 × 450,000원', 1800000), ('45인승 × 4대 × 450,000원', 1800000), ('500ml × 96개 × 500원', 48000), ('45인승버스 × 1대 × 700,000원 × 3일', 2100000), ('4인실 × 6실 × 2박 × 128,000원', 1536000), ('14,000원 × 1·2학년(20명)', None), ('강사 1명(시간당 40,000원) × 6시간', None), ('7,000원 × (학생 46명 + 교원 4명)', 350000), ('8,000원 × 48명 × 1박 2일', None), ('16,000원 × 96명 × 1/2', None)):
            with self.subTest(text): self.assertEqual(forms.formula_value(text), want)

    def test_formula(self):
        self.assertEqual([forms.formula_value(x) for x in ('450,000원 × 4대(45인승)', '8,000원 × 96명(1인 1회)', '15,000원 × 96명(1~6학년)', '15,000원 × 40명, 10,000원 × 6명', '450,000원 × 1.5일', '1만 원 × 20명')],
                         [1800000, 768000, 1440000, 660000, 675000, None])
        self.assertEqual([forms.formula_value(x) for x in ('45인승 4대 × 450,000원', '150,000원*4시간*2회=1,200,000원', '15,000원 × 40명 + 10,000원 × 6명', '차량 임차비', '1,000원 × 인원')], [1800000, 1200000, 660000, None, None])

    def test_day_words(self):
        day = lambda *a: forms.days_text([forms.datetime.date.fromisoformat(x) for x in a])
        self.assertEqual(day('2027-05-13', '2027-05-14', '2027-05-15'), '2027. 5. 13.(목)~5. 15.(토)'); self.assertEqual(day('2027-12-31', '2028-01-03'), '2027. 12. 31.(금), 2028. 1. 3.(월)')


class Pictures(unittest.TestCase):
    def test_cells_fit_the_captions(self):
        for n, rows, last in ((1, 2, 1), (2, 2, 2), (3, 4, 1), (4, 4, 2), (6, 6, 2)):
            m = Made(report(form('result_photos', captions=[f'활동 {i}(5. 13.)' for i in range(1, n + 1)])))
            t = m.table('활동 1'); self.assertEqual((t.get('rowCnt'), len(m.rows('활동 1')[-1])), (str(rows), last)); self.assertEqual(grid_error(t), '')
            self.assertIn(f'사진 칸 {n}곳', m.info['copied'][0]['to_check'][0]); self.assertEqual(sum(p.startswith('※') for p in m.paras), 2)

    def test_before_and_after(self):
        for n in range(1, 5):
            m = Made(report(form('result_before', places=[f'곳{i}' for i in range(n)], fields={'사업 이름': '과학실 개선'}, dates=['2027-07-26', '2027-08-06'])))
            self.assertEqual([r[0] for r in m.rows('개선 전')], ['위치'] + [f'곳{i}' for i in range(n)]); self.assertEqual(sum('개선 전' in ''.join(t.itertext()) for t in m.tables), 1)
            self.assertIn('2027. 7. 26.(월)~8. 6.(금)', sum(m.rows('사업 이름'), [])); self.assertFalse([p for p in m.paras if p.startswith('※')])

    def test_project_name_may_hold_the_header_words(self):
        for places in (['조명'], ['조명', '배선', '분전반']):
            m = Made(report(form('result_before', places=places, fields={'사업 이름': '본관 조명 개선 전기공사'}, dates=['2027-07-26'])))
            self.assertEqual(m.rows('사업 이름')[0][:2], ['사업 이름', '본관 조명 개선 전기공사']); self.assertEqual([r[0] for r in m.rows('위치')], ['위치'] + places); self.assertEqual(sum('개선 전' in ''.join(t.itertext()) for t in m.tables), 2)

    def test_blank_forms_have_no_values(self):
        m = Made(report(*[form(k) for k in forms.RESULT]))
        annex = m.tables[[i for i, t in enumerate(m.tables) if '조사 이름' in ''.join(t.itertext())][0]:]      # 문서 제목 상자는 뺀다
        self.assertGreater(len(annex), 8); self.assertEqual([grid_error(t) for t in annex], [''] * len(annex)); self.assertIsNone(re.search(r'20\d\d\. ?\d', ' '.join(m.paras[6:])))
        self.assertEqual(sum('개선 전' in ''.join(t.itertext()) for t in m.tables), 1)

    def test_unknown_items_are_refused(self):
        for key in forms.RESULT:
            with self.assertRaisesRegex(ValueError, '쓸 수 없는 항목'): build.validate(report(form(key, rows=3)))


class Grouped(unittest.TestCase):
    ROWS = [['묶음', '활동', '참여'], ['놀이', '비사치기', '61명'], ['놀이', '제기차기', '54명'], ['만들기', '책갈피', '57명'], ['만들기', '바람개비', '48명']]

    def made(self, **more):
        t = {'kind': 'table', 'widths': [3, 4, 3], 'align': ['center'] * 3, 'rows': self.ROWS, **more}
        d = report(); d['pages'][0].append(t); return Made(d)

    def test_same_names_share_a_cell(self):
        t = self.made(group=True).table('묶음')
        self.assertEqual(grid_error(t), ''); spans = [(''.join(tc.itertext()), tc.find('hp:cellSpan', NS).get('rowSpan')) for tc in t.iter(HP + 'tc') if tc.find('hp:cellAddr', NS).get('colAddr') == '0']
        self.assertEqual(spans, [('묶음', '1'), ('놀이', '2'), ('만들기', '2')])
        heights = [int(tr.findall('hp:tc', NS)[-1].find('hp:cellSz', NS).get('height')) for tr in t.findall('hp:tr', NS)]
        self.assertEqual(int(t.findall('hp:tr', NS)[1][0].find('hp:cellSz', NS).get('height')), sum(heights[1:3])); self.assertEqual(int(t.find('hp:sz', NS).get('height')), sum(heights))

    def test_bottom_line_of_the_last_group_is_the_outer_line(self):
        m = self.made(group=True); cell = m.table('묶음').findall('hp:tr', NS)[3][0]
        fill = next(b for b in m.head.iter('{%s}borderFill' % NS['hh']) if b.get('id') == cell.get('borderFillIDRef'))
        self.assertEqual(fill.find('hh:bottomBorder', NS).get('width'), '0.4 mm')

    def test_plain_table_is_as_before(self):
        self.assertTrue(all(tc.find('hp:cellSpan', NS).get('rowSpan') == '1' for tc in self.made().table('묶음').iter(HP + 'tc')))

    def test_scattered_group_stops(self):
        d = report(); d['pages'][0].append({'kind': 'table', 'widths': [1, 1], 'rows': [['묶음', '활동'], ['놀이', '가'], ['만들기', '나'], ['놀이', '다']], 'group': True})
        with self.assertRaisesRegex(ValueError, '이어서 적어 주세요'): build.validate(d)
        d['pages'][0][-1]['group'] = 'yes'
        with self.assertRaisesRegex(ValueError, 'true 또는 false'): build.validate(d)


class Advice(unittest.TestCase):
    keys = staticmethod(lambda d: [r['key'] for r in annexes.recommend(d)])

    def test_reports_never_get_plan_forms(self):
        trip = report(title='2027. 1학기 현장체험학습 운영 결과 보고', body=['나. 이동: 전세버스', '다. 경비: 보호자 부담금 1,440,000원'])
        self.assertEqual(self.keys(trip), ['result_poll', 'result_money', 'result_photos'])
        self.assertEqual(self.keys({**trip, 'title': '2027. 1학기 현장체험학습 운영 계획'})[0], 'letter')
        self.assertEqual(self.keys(report(title='2027. 동아리활동 운영 결과 보고')), ['result_photos']); self.assertEqual(self.keys(report(title='2027. 과학준비실 환경 개선 결과 보고')), ['result_before'])
        self.assertEqual(self.keys(report(title='2027. 책 축제 운영 결과 보고', body=['나. 만족도: 문항 다섯 가지의 평균은 4.7점임.'])), ['result_poll', 'result_photos'])

    def test_present_and_skipped_are_not_offered(self):
        trip = report(form('result_poll'), form('result_photos'), title='2027. 1학기 현장체험학습 운영 결과 보고'); self.assertEqual(self.keys(trip), [])
        self.assertEqual(self.keys(report(annex_skip=['result_photos'])), [])

    def test_deadlines(self):
        trip = report(title='2027. 수학여행 운영 결과 보고', body=['나. 경비: 보호자 부담금 100,000원'])
        trip['pages'][0][1]['text'] = '가. 날짜: 2027. 12. 30.(목)~2028. 1. 1.(토)'
        got = ' '.join(annexes.checks(trip)); self.assertIn('2028. 1. 21.(금)까지', got); self.assertIn('2028. 1. 11.(화)까지', got); self.assertIn('만족도 조사 결과가 본문에 보이지', got)
        trip['pages'][0][1]['text'] = '가. 날짜: 2027. 12. 30.(목)~1. 1.(토)'; self.assertEqual(str(annexes.last_day(trip)), '2028-01-01')
        trip['pages'][0][1]['text'] = '가. 날짜: [확인 필요]'; self.assertIsNone(annexes.last_day(trip)); self.assertNotIn('까지)', ' '.join(annexes.checks(trip)))

    def test_last_day_reads_only_the_real_dates(self):
        for line, want in (('2027. 5. 20.(목)(계획 5. 13.(목))', '2027-05-20'), ('2027. 5. 13.(목)(계획 5. 20.)', '2027-05-13'), ('2027. 5. 20.(목)(계획 2027. 5. 27.(목))', '2027-05-20'),
                           ('2027. 10. 20.(수)~22.(금), 2박 3일', '2027-10-22'), ('2027. 5. 27.(목) 09:00~15:30(계획 5. 20., 비가 와서 옮김)', '2027-05-27'), ('2027. 6. 14.(월)~6. 18.(금)(사전 안전교육 6. 11.)', '2027-06-18'),
                           ('1·2학년 2027. 5. 20.(목), 3·4학년 5. 13.(목)', '2027-05-20'), ('2027. 12. 30.(목)~1. 1.(토)', '2028-01-01'), ('2027. 12. 30.(목) ~ 2028. 1. 1.(토)', '2028-01-01'),
                           ('2027. 5. 13.(목) 1·2·5학년, 5. 20.(목) 3·4·6학년(계획과 같음)', '2027-05-20'), ('2027. 5. 20.(목)~5. 13.(목)', 'None'), ('2027. 10. 20.(수)~22.(금) 2박 3일', '2027-10-22'), ('2027. 10. 20.(수) 08:30~22.(금) 16:00', '2027-10-22'), ('2027. 5. 13.(목), 20.(목)', '2027-05-20'), ('2027. 5. 13.(목)·14.(금)', '2027-05-14'), ('2027. 10. 20.(수)부터 22.(금)까지 2박 3일', '2027-10-22'), ('2027. 5. 13.(목) 1·2학년 / 20.(목) 3·4학년', '2027-05-20'), ('2027. 5. 13.(목)과 20.(목)', '2027-05-20'), ('2027. 5. 13.(목), 모두 5.5시간', '2027-05-13'), ('2027. 5.~7.', 'None'), ('5. 20.(목)', 'None'), ('2027. 2. 30.', 'None')):
            d = report(); d['pages'][0][1]['text'] = '가. 날짜: ' + line
            with self.subTest(line): self.assertEqual(str(annexes.last_day(d)), want)

    def test_no_fee_means_no_settlement(self):
        base = '2027. 5학년 현장체험학습 운영 결과 보고'
        for line in ('보호자 부담금: 없음(전액 학교회계)', '경비: 보호자 부담금 없이 학교회계로 운영함', '참가비 없음', '보호자 부담금: 0원', '보호자 부담금은 걷지 않음', '경비: 전액 학교회계', '보호자 부담금(0원)', '보호자 부담금(해당 없음)',
                     '보호자 부담금: 전액 학교회계 지원', '보호자 부담금은 교육청 지원으로 걷지 않음', '참가비 무료'):
            d = report(title=base, body=['나. ' + line])
            with self.subTest(line): self.assertNotIn('result_money', self.keys(d)); self.assertNotIn('정산', ' '.join(annexes.checks(d)))
        for line in ('보호자 부담금 1,440,000원(미납 없음)', '경비: 수익자 부담금 1,440,000원', '참가비: 10,000원', '학부모 부담 경비 15,000원', '보호자 부담금을 걷어 입장료로 썼고 사고는 없음', '보호자 부담금 잔액 없음'):
            d = report(title=base, body=['나. ' + line])
            with self.subTest(line): self.assertIn('result_money', self.keys(d)); self.assertIn('정산', ' '.join(annexes.checks(d)))

    def test_reports_about_a_trip_are_not_the_trip(self):
        for title in ('2027. 수학여행 사전답사 결과 보고', '2027. 수학여행 불참 학생 지도 결과 보고', '2027. 현장체험학습 활성화위원회 협의 결과 보고', '2027. 수학여행 업체 선정 결과 보고', '2027. 수학여행 찬반 조사 결과 보고',
                      '2027. 수학여행 현장답사 결과 보고', '2027. 수학여행 답사 결과 보고', '2027. 수학여행 학부모 설명회 결과 보고', '2027. 현장체험학습 컨설팅 결과 보고', '2027. 현장체험학습 사전 안전교육 결과 보고'):
            d = report(title=title); self.assertNotIn('result_poll', self.keys(d), title); self.assertFalse([x for x in annexes.checks(d) if '공개' in x or '만족도' in x], title)
        for title in ('2027. 5학년 역사 유적 답사 현장체험학습 운영 결과 보고', '2027. 수학여행 만족도 조사 결과 보고', '2027. 희망 나눔 현장체험학습 운영 결과 보고'): self.assertIn('result_poll', self.keys(report(title=title)), title)
        self.assertIn('20일 안에', annexes.checks(report(title='2027. 5학년 현장체험학습(숙박형) 운영 결과 보고'))[0])
        d = report(title='2027. 5학년 현장체험학습 운영 결과 보고', body=['나. 식사: 줄이 김. 내년에는 6학년 수학여행과 날짜를 나누기로 함(맡을 사람: 담임).'])
        self.assertIn('학교 누리집에 공개해요', annexes.checks(d)[0]); self.assertNotIn('20일', ' '.join(annexes.checks(d)))

    def test_which_pictures(self):
        for title, want in (('교실 수업 개선 연수', 'result_photos'), ('교실수업개선 교내 장학', 'result_photos'), ('화장실 공사', 'result_before'), ('급식실 조리기구 교체', 'result_before'), ('교육환경 개선 사업', 'result_before'),
                            ('과학준비실 환경 개선', 'result_before'), ('교실 문화 개선', 'result_photos'), ('교육 환경 조성을 위한 교사 연수', 'result_photos'), ('안전한 학교 환경 조성 캠페인', 'result_photos'), ('교육 환경 개선 협의회', None),
                            ('본관 창호 교체', 'result_before'), ('냉난방기 교체', 'result_before'), ('본관 외벽 도색', 'result_before'), ('본관 조명 개선 전기공사', 'result_before'), ('학교폭력전담기구 협의', None), ('학교교육과정위원회 운영', None)):
            with self.subTest(title): self.assertEqual(self.keys(report(title=f'2027. {title} 결과 보고')), [want] if want else [])
        self.assertEqual(self.keys(report(title='2027. 한국전력공사 견학 결과 보고')), ['result_poll', 'result_photos'])

    def test_fixed_form_projects_are_not_built_here(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'a.json'
            def go(*a, **k):
                src.write_text(json.dumps(report(**k), ensure_ascii=False), encoding='utf-8')
                return subprocess.run([sys.executable, str(R / 'scripts/build.py'), str(src), '-o', str(Path(d) / 'a.hwpx'), *a], capture_output=True, text=True, encoding='utf-8')
            stop = go(title='2027. 두드림학교 운영 결과 보고'); self.assertEqual(stop.returncode, 1); self.assertIn('올해 공문에 붙은 서식', stop.stderr)
            self.assertEqual(go(title='2027. 두드림학교 운영 결과 보고', school_form_ok='선생님이 정함').returncode, 0); self.assertEqual(go('--school-form-ok', '선생님이 정함', title='2027. 두드림학교 운영 결과 보고').returncode, 0)
            self.assertEqual(go(title='2027. 두드림학교 운영 계획', required_sections=['운영 개요']).returncode, 0)

    def test_weekdays_without_a_year_are_told(self):
        told = lambda *lines, **k: ' '.join(build.weekday_notices(report(body=list(lines), **k)))
        for line, word in (('나. 만족도: 4. 21.(화)에 조사함', '4. 21.(화)은 2027년에 수요일'), ('나. 기간: 2027. 4. 28.(수)~4. 30.(목)', '4. 30.(목)은 2027년에 금요일'), ('나. 정산: 5. 10.(화)에 정산함', '5. 10.(화)은 2027년에 월요일'),
                           ('나. 기간: 2027. 10. 20.(수)~22.(목)', '10. 22.(목)은 2027년에 금요일'), ('나. 확인: 2. 30.(수)', '없는 날')):
            with self.subTest(line): self.assertIn(word, told(line))
        for line in ('나. 만족도: 4. 21.(수)에 조사함', '나. 기간: 2027. 12. 30.(목)~1. 1.(토)', '나. 기간: 2026. 12. 28.(월)~12. 30.(수)', '나. 기간: 2027. 10. 20.(수)~22.(금)(계획 10. 13.(수)~15.(금))', '나. 정리: 2. 9.(수)', '나. 버전: 1. 2. 점검', '나. 작년(2026. 10. 16.(금))보다 한 주 빠른 10. 8.(금)에 엶'):
            with self.subTest(line): self.assertEqual(told(line), '')
        camp = lambda title, *lines: build.weekday_notices({'title': title, 'pages': [[{'kind': 'text', 'text': x} for x in lines]]})
        for title in ('2026학년도 겨울방학 영어캠프 운영 결과 보고', '2027. 겨울방학 영어캠프 운영 결과 보고'):
            self.assertEqual(camp(title, '가. 기간: 2027. 1. 11.(월)~1. 15.(금), 사전 협의 12. 23.(수)', '나. 준비: 12. 23.(수)에 협의회를 엶'), [], title)
        self.assertEqual(camp('2027. 봄 운영 결과 보고', '나. 준비: 12. 23.(수)'), ['날짜 확인: 12. 23.(수)은 2027년에 목요일이에요. 작년 날짜가 남았는지 확인해 주세요'])
        for f in (R.parent / 'school-report-hwpx/examples').glob('*.json'): self.assertEqual(build.weekday_notices(json.loads(f.read_text(encoding='utf-8'))), [], f.name)

    def test_end_mark_moves_to_the_new_last_line(self):
        d = report(body=['나. 장소: 강당  끝.']); annexes_data = copy.deepcopy(d)
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / 'a.json', Path(t) / 'b.json'; a.write_text(json.dumps(annexes_data, ensure_ascii=False), encoding='utf-8')
            subprocess.run([sys.executable, str(R / 'scripts/annexes.py'), str(a), '--add', 'all', '-o', str(b)], check=True, capture_output=True)
            lines = [x['text'] for x in json.loads(b.read_text(encoding='utf-8'))['pages'][0]]
        self.assertEqual(lines[-2:], ['나. 장소: 강당', '붙임  1. 활동 사진 1부.  끝.'])

    def test_blank_records_are_not_forced_into_reports(self):
        """계획서에는 빈 지도일지·협의록을 꼭 넣지만, 결과 보고는 내용을 적은 것을 따로 챙긴다."""
        body = ['나. 경비: 강사료 600,000원, 협의회비 100,000원']
        done = report(body=body); build.validate(done); told = ' '.join(annexes.checks(done)); self.assertIn('협의록', told); self.assertIn('지도일지', told)
        with self.assertRaisesRegex(ValueError, '지도일지'): build.validate(report(title='2027. 시험 운영 계획', body=body))
        with self.assertRaisesRegex(ValueError, '협의록'): build.validate(report(body=body, meeting_fee=True))

    def test_command_line_speaks_about_the_report(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'a.json'; data = report(title='2027. 1학기 현장체험학습 운영 결과 보고')
            data['pages'][0].append({'kind': 'table', 'widths': [1, 4], 'rows': [['구분', '내용'], ['장소', '생태공원'], ['참가', '96명']]})
            src.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, encoding='utf-8')
            told = json.loads(run(R / 'scripts/build.py', src, '-o', Path(d) / 'a.hwpx').stdout)
            self.assertIn('check_in_report', told); self.assertNotIn('check_in_plan', told); self.assertEqual(len(told['table_or_text']), 1); self.assertIn('글이 나아요', told['table_or_text'][0])
            self.assertIn('이 보고서의 성격', run(R / 'scripts/annexes.py', src).stdout); self.assertIn('글이 나아요', run(R / 'scripts/table_text.py', src).stdout)
            new = Path(d) / 'b.json'; run(R / 'scripts/annexes.py', src, '--add', 'all', '-o', new)
            self.assertEqual([p[0]['form'] for p in json.loads(new.read_text(encoding='utf-8'))['pages'][1:]], ['result_photos'])


if __name__ == '__main__':
    unittest.main()
