"""수업(지도) 일지·출석부 양식 블록(form) — 2026. 코딩교육 인증제 결재본 양식."""
import copy, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import build, gate, forms
EXAMPLE = R / 'examples/sample_reading_week.json'
NS = build.NS
TC = '{%s}tc' % NS['hp']


def tables(path):
    with zipfile.ZipFile(path) as z:
        sec = E.fromstring(z.read('Contents/section0.xml'))
    return sec, list(sec.iter('{%s}tbl' % NS['hp']))


def cells(t):
    out = {}
    for tc in t.iter(TC):
        a = tc.find('hp:cellAddr', NS); s = tc.find('hp:cellSpan', NS)
        out[(int(a.get('rowAddr')), int(a.get('colAddr')))] = (''.join(tc.itertext()).strip(), int(s.get('rowSpan')),
                                                                int(s.get('colSpan')), int(tc.find('hp:cellSz', NS).get('width')))
    return out


class FormTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding='utf-8'))

    def build_with(self, *blocks):
        data = copy.deepcopy(self.data)
        for b in blocks:
            data['pages'].append([b])
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / '양식.hwpx'
        report = build.build(data, out)
        return out, report

    def test_template_is_blank(self):
        self.assertTrue(forms.FORMS_FILE.exists())
        _, ts = tables(forms.FORMS_FILE)
        body = ''.join(''.join(t.itertext()) for t in ts)
        for word in ('지도내용', '출석 확인란', '지도교사', '부장', '교감'):
            self.assertIn(word.replace(' ', ''), body.replace(' ', ''))

    def test_attendance_follows_dates(self):
        out, report = self.build_with({'kind': 'form', 'form': 'attendance', 'label': '[붙임1] 캠프 출석부',
                                       'title': '2026학년도 겨울방학 캠프 출석부', 'dates': ['1/18', '1/19', '1/20', '1/21'], 'rows': 12})
        sec, ts = tables(out)
        t = next(t for t in ts if '출석' in ''.join(t.itertext()))
        self.assertEqual((t.get('colCnt'), t.get('rowCnt')), ('8', str(2 + 12)))
        c = cells(t)
        self.assertEqual(c[(0, 3)][0].replace(' ', ''), '출석확인란'); self.assertEqual(c[(0, 3)][2], 4)
        self.assertEqual([c[(1, 3 + i)][0] for i in range(4)], ['1/18', '1/19', '1/20', '1/21'])
        self.assertEqual(c[(0, 7)][0].replace(' ', ''), '비고')
        self.assertEqual(sum(c[(1, 3 + i)][3] for i in range(4)), c[(0, 3)][3])   # 날짜 칸 너비 합 = 머리 칸
        self.assertEqual(c[(13, 0)][0], '12')
        text = ' '.join(''.join(p.itertext()) for p in sec)
        self.assertIn('[붙임1] 캠프 출석부', text); self.assertNotIn('코딩교육', text)
        fs, blocked = gate.run(out)
        att = next(x for x in fs if x.check == 'attend')
        self.assertTrue(att.ok, att.detail); self.assertIn('3+4일+1', att.detail)
        self.assertEqual(report['copied'][-1]['form'], 'attendance')

    def test_log_groups_periods_by_day(self):
        days = [{'date': '1/18', 'teacher': '담당 교사', 'contents': ['AI 원리', '그림 만들기']},
                {'date': '1/19'}, {'date': '1/20', 'target': '3~5학년'}]
        out, _ = self.build_with({'kind': 'form', 'form': '지도일지', 'label': '[붙임4] 캠프 지도일지',
                                  'title': '2026학년도 겨울방학 캠프 지도일지', 'periods': 2, 'days': days})
        _, ts = tables(out)
        t = next(t for t in ts if '지도내용' in ''.join(t.itertext()).replace(' ', ''))
        self.assertEqual(t.get('rowCnt'), str(1 + 3 * 2))
        c = cells(t)
        self.assertEqual([c[(r, 0)][0] for r in range(1, 7)], ['1', '2', '3', '4', '5', '6'])
        self.assertEqual((c[(1, 1)][0], c[(1, 1)][1]), ('1/18', 2))
        self.assertEqual(c[(3, 1)][0], '1/19'); self.assertEqual(c[(5, 2)][0], '3~5학년')
        self.assertEqual((c[(1, 3)][0], c[(2, 3)][0]), ('AI 원리', '그림 만들기'))
        self.assertEqual(c[(1, 5)][0], '담당 교사')
        self.assertNotIn((2, 1), c)   # 묶인 칸 아래 줄에는 날짜 칸이 없다
        fs, blocked = gate.run(out)
        self.assertFalse(blocked, [x.detail for x in blocked])

    def test_bad_form_blocks_stop(self):
        base = {'kind': 'form', 'label': '[붙임1] 출석부', 'title': '출석부'}
        bad = [dict(base, form='명단'), dict(base, form='attendance'), dict(base, form='attendance', dates=['1/1'] * 11),
               dict(base, form='log', days=[{'date': '1/1'}] * 7, periods=4),
               dict(base, form='log', days=[{'date': '1/1', 'contents': ['a'] * 5}], periods=4),
               {'kind': 'form', 'form': 'log', 'days': [{'date': '1/1'}]}]
        for b in bad:
            with self.subTest(b=b), self.assertRaises(ValueError):
                forms.validate(b)


if __name__ == '__main__':
    unittest.main()
