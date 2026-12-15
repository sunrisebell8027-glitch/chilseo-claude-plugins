"""협의회비를 쓰는 계획의 협의록·참석자 명부(form: minutes·roster) — 2026-12-15 선생님 수정본 양식."""
import json, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import build, gate, forms
EXAMPLE = R / 'examples/sample_reading_week.json'
NS = build.NS
HP = '{%s}' % NS['hp']

MINUTES = {'kind': 'form', 'form': 'minutes', 'label': '[붙임 3] 협의록',
           'title': '2026. 겨울 독서 주간\n운영 협의회 협의록', 'name': '2026. 겨울 독서 주간 운영 협의회',
           'date': '2026. 12. 9.(수) 15:00~', 'place': '도서실',
           'agenda': ['작가 초청 수업 돌아보기', '2. 내년 독서 주간 일정']}
ROSTER = {'kind': 'form', 'form': 'roster', 'label': '[붙임 4] 참석자 명부',
          'title': '2026. 겨울 독서 주간\n운영 협의회 명부', 'name': '2026. 겨울 독서 주간 운영 협의회',
          'date': '2026. 12. 9.(수) 15:00~', 'place': '도서실', 'seats': 30}
LETTER = [{'kind': 'text', 'text': '[붙임 5] 가정통신문'}, {'kind': 'text', 'text': '안내 글'}]


def fee_plan():
    """예시 계획(지도일지·출석부가 붙임 1·2)에 협의회비 항목을 더한다."""
    data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
    data['budget']['items'].append({'name': '협의회비', 'formula': '20,000원 × 16명', 'amount': 320000})
    old = f"{data['budget']['total']:,}"
    data['budget']['total'] += 320000
    table = data['pages'][1][1]
    table['rows'].insert(-1, ['협의회비', '20,000원 × 16명', '320,000'])
    table['rows'] = [[c.replace(old, f"{data['budget']['total']:,}") for c in row] for row in table['rows']]
    return data


def tables(path):
    with zipfile.ZipFile(path) as z:
        sec = E.fromstring(z.read('Contents/section0.xml'))
    return sec, list(sec.iter(HP + 'tbl'))


def cells(t):
    out = {}
    for tc in t.iter(HP + 'tc'):
        if tc.getparent().getparent() is not t:
            continue
        a = tc.find('hp:cellAddr', NS)
        ps = tc.findall('hp:subList/hp:p', NS)
        out[(int(a.get('rowAddr')), int(a.get('colAddr')))] = [''.join(p.itertext()) for p in ps]
    return out


class TemplateTests(unittest.TestCase):
    def test_template_has_two_pages_and_no_people(self):
        self.assertTrue(forms.MEETING_FILE.exists())
        with zipfile.ZipFile(forms.MEETING_FILE) as z:
            self.assertFalse([n for n in z.namelist() if n.startswith('BinData/')])
        sec, ts = tables(forms.MEETING_FILE)
        texts = [''.join(p.itertext()).strip() for p in sec]
        self.assertEqual(texts[0], '[붙임 2] 협의록')
        self.assertIn('[붙임 3] 참석자 명부', texts)
        minutes, roster = ts
        body = ''.join(minutes.itertext()).replace(' ', '')
        for word in ('협의회명', '일시', '장소', '참석인원', '협의안건', '협의내용', '결정사항', '향후계획', '기록자', '학교장'):
            self.assertIn(word, body)
        c = cells(roster)
        self.assertEqual(roster.get('rowCnt'), '21')
        # 부서·성명·서명 칸은 비어 있다(연번만 있다)
        self.assertFalse([v for (r, col), v in c.items() if r > 0 and col not in (0, 4) and ''.join(v).strip()])


class MeetingDocCheckTests(unittest.TestCase):
    """협의회비가 있으면 협의록·명부가 이어서 붙어야 만든다."""

    def check(self, *pages, **top):
        data = fee_plan()
        data['pages'] += [list(p) for p in pages]
        data.update(top)
        build.validate(data)

    def test_fee_without_records_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '협의록·참석자 명부를'):
            self.check()
        with self.assertRaisesRegex(ValueError, '참석자 명부를 form'):
            self.check([MINUTES])

    def test_fee_flag(self):
        self.check(meeting_fee=False)
        with self.assertRaisesRegex(ValueError, 'meeting_fee'):
            self.check(meeting_fee='네')
        data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
        build.validate(data)                       # 협의회비가 없으면 건너뜀
        data['meeting_fee'] = True
        with self.assertRaisesRegex(ValueError, '협의록'):
            build.validate(data)

    def test_roster_follows_minutes(self):
        self.check([MINUTES], [ROSTER], LETTER)
        # 지도일지·출석부(붙임 1·2)와 협의록·명부 사이에 다른 붙임이 있어도 된다
        self.check([dict(LETTER[0], text='[붙임 3] 가정통신문'), LETTER[1]],
                   [dict(MINUTES, label='[붙임 4] 협의록')], [dict(ROSTER, label='[붙임 5] 참석자 명부')])
        with self.assertRaisesRegex(ValueError, '바로 다음 쪽'):
            self.check([MINUTES], LETTER, [ROSTER])
        with self.assertRaisesRegex(ValueError, '번호가 이어지지'):
            self.check([MINUTES], [dict(ROSTER, label='[붙임 5] 참석자 명부')])

    def test_bad_blocks(self):
        bad = [dict(MINUTES, name=''), dict(MINUTES, date=None), dict(MINUTES, agenda='안건'),
               dict(MINUTES, agenda=['a'] * 11), dict(MINUTES, title='한\n두\n세'), dict(MINUTES, place=3),
               dict(ROSTER, seats=2), dict(ROSTER, seats=81), dict(ROSTER, seats='40')]
        for b in bad:
            with self.subTest(b=b), self.assertRaises(ValueError):
                forms.validate(b)
        self.assertEqual(forms.form_key('협의록'), 'minutes')
        self.assertEqual(forms.form_key('참석자 명부'), 'roster')


class MeetingBuildTests(unittest.TestCase):
    def build_with(self, *pages):
        data = fee_plan()
        data['pages'] += [list(p) for p in pages]
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / '계획.hwpx'
        report = build.build(data, out, base=EXAMPLE.parent)
        return out, report

    def test_minutes_and_roster_are_filled(self):
        out, report = self.build_with([MINUTES], [ROSTER])
        sec, ts = tables(out)
        text = [''.join(p.itertext()).strip() for p in sec]
        for line in ('[붙임 3] 협의록', '2026. 겨울 독서 주간', '운영 협의회 협의록', '[붙임 4] 참석자 명부',
                     '운영 협의회 명부', '가. 협의회명: 2026. 겨울 독서 주간 운영 협의회',
                     '나. 일시: 2026. 12. 9.(수) 15:00~', '다. 장소: 도서실'):
            self.assertIn(line, text)
        self.assertNotIn('워크숍', ' '.join(text))       # 견본 글이 남지 않는다
        minutes = next(t for t in ts if '협의회명' in ''.join(t.itertext()))
        c = cells(minutes)
        heads = {''.join(c[(r, 0)]).replace(' ', ''): r for r in range(int(minutes.get('rowCnt')))}
        self.assertEqual(c[(heads['협의회명'], 1)], ['2026. 겨울 독서 주간 운영 협의회'])
        self.assertEqual(c[(heads['일시'], 1)], ['2026. 12. 9.(수) 15:00~'])
        self.assertEqual(c[(heads['장소'], 1)], ['도서실'])
        self.assertEqual(c[(heads['참석인원'], 1)], ['명(붙임 4 참석자 명부 참고)'])
        self.assertEqual(c[(heads['협의안건'], 1)], ['1. 작가 초청 수업 돌아보기', '2. 내년 독서 주간 일정'])
        self.assertEqual(''.join(c[(heads['기록자'], 2)]), '학교장')
        roster = next(t for t in ts if '부서(직위)' in ''.join(t.itertext()))
        c = cells(roster)
        self.assertEqual(roster.get('rowCnt'), str(1 + 15))
        self.assertEqual((c[(1, 0)], c[(1, 4)], c[(15, 0)], c[(15, 4)]), (['1'], ['16'], ['15'], ['30']))
        self.assertEqual([x['form'] for x in report['copied']][-2:], ['minutes', 'roster'])
        fs, blocked = gate.run(out)
        self.assertFalse(blocked, [x.detail for x in blocked])

    def test_one_line_title_and_odd_seats(self):
        m = dict(MINUTES, title='운영 협의회 협의록', agenda=[f'안건 {i}' for i in range(1, 7)])
        r = dict(ROSTER, title='운영 협의회 명부', seats=25, place='')
        out, _ = self.build_with([m], [r])
        sec, ts = tables(out)
        text = [''.join(p.itertext()).strip() for p in sec]
        self.assertIn('운영 협의회 협의록', text)
        self.assertNotIn('2026. 겨울 독서 주간', text)     # 둘째 제목 줄은 빠진다
        self.assertIn('다. 장소: [확인 필요]', text)          # 빈 장소는 짐작하지 않는다
        minutes = next(t for t in ts if '협의회명' in ''.join(t.itertext()))
        agenda = next(v for v in cells(minutes).values() if v and v[0].startswith('1. 안건'))
        self.assertEqual(agenda[-1], '6. 안건 6')
        roster = next(t for t in ts if '부서(직위)' in ''.join(t.itertext()))
        c = cells(roster)
        self.assertEqual(roster.get('rowCnt'), str(1 + 13))
        self.assertEqual((c[(12, 4)], c[(13, 4)]), (['25'], ['']))   # 26번 칸은 비운다
        for t in (minutes, roster):
            heights = sum(max(int(tc.find('hp:cellSz', NS).get('height')) for tc in tr.findall('hp:tc', NS))
                          for tr in t.findall('hp:tr', NS))
            self.assertEqual(int(t.find('hp:sz', NS).get('height')), heights)


    def test_missing_place_and_agenda_are_marked_not_guessed(self):
        """정해지지 않은 장소·안건은 '[확인 필요]'. 본문의 다른 장소를 옮겨 오지 않는다(2026-12-15 선생님)."""
        m = {k: v for k, v in MINUTES.items() if k not in ('place', 'agenda')}
        r = {k: v for k, v in ROSTER.items() if k != 'place'}
        data = fee_plan()
        data['pages'][0].append({'kind': 'text', 'text': '라. 장소: 도서실'})   # 본문에 다른 장소가 있어도
        data['pages'] += [[m], [r]]
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / '계획.hwpx'
        report = build.build(data, out, base=EXAMPLE.parent)
        sec, ts = tables(out)
        text = [''.join(p.itertext()).strip() for p in sec]
        self.assertIn('다. 장소: [확인 필요]', text)
        minutes = next(t for t in ts if '협의회명' in ''.join(t.itertext()))
        c = cells(minutes)
        heads = {''.join(c[(r_, 0)]).replace(' ', ''): r_ for r_ in range(int(minutes.get('rowCnt')))}
        self.assertEqual(c[(heads['장소'], 1)], ['[확인 필요]'])
        self.assertEqual(c[(heads['협의안건'], 1)], ['[확인 필요]'])
        self.assertNotIn('도서실', ''.join(minutes.itertext()))
        checks = {x['form']: x['to_check'] for x in report['copied'] if x.get('form') in ('minutes', 'roster')}
        self.assertEqual(checks, {'minutes': ['장소', '협의 안건'], 'roster': ['장소']})
        for blank in ('', '   '):
            out2, rep2 = self.build_with([dict(MINUTES, place=blank)], [dict(ROSTER, place=blank)])
            self.assertIn('다. 장소: [확인 필요]', [''.join(p.itertext()).strip() for p in tables(out2)[0]])


if __name__ == '__main__':
    unittest.main()
