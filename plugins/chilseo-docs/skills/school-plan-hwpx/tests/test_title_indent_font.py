"""제목 한 줄 기본·1) 앞 빈칸·지도일지/출석부 글꼴 통일 (2026-12-09 선생님 요청)."""
import copy, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import build
EXAMPLE = R / 'examples/sample_reading_week.json'
NS = build.NS
FACE = '한컴산뜻돋움'


def load(path):
    with zipfile.ZipFile(path) as z:
        return E.fromstring(z.read('Contents/header.xml')), E.fromstring(z.read('Contents/section0.xml'))


class TitleIndentFontTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.dir = Path(tmp.name)

    def build(self, data):
        out = self.dir / f'{id(data)}.hwpx'
        build.build(data, out)
        return load(out)

    def title(self, data):
        head, sec = self.build(data)
        p = sec[1].findall('.//hp:tr', NS)[1].find('hp:tc/hp:subList/hp:p', NS)
        run = p.find('hp:run', NS)
        cp = head.find(f".//hh:charPr[@id='{run.get('charPrIDRef')}']", NS)
        return len(run.findall('.//hp:lineBreak', NS)) + 1, int(cp.get('height')), ''.join(p.itertext())

    def test_short_title_is_one_line_18pt(self):
        lines, height, text = self.title(self.data)          # "2026. 겨울 독서 주간\n운영 계획(안)"
        self.assertEqual((lines, height), (1, 1800))
        self.assertEqual(text, '2026. 겨울 독서 주간 운영 계획(안)')

    def test_long_title_falls_back_to_two_lines_16pt(self):
        data = dict(self.data, title='2026. 수업혁신 전문적학습공동체 운영 및\nAI·디지털 활용 선도학교 성과 나눔 협의회 계획(안)')
        self.assertEqual(self.title(data)[:2], (2, 1600))
        self.assertEqual(build.title_lines('가나다라마바사아자차카타파하 가나다라마바사아자차카타파하 가나다라', FACE)[1], '가나다라마바사아자차카타파하 가나다라')

    def test_title_lines_can_be_forced(self):
        self.assertEqual(self.title(dict(self.data, title_lines=2))[:2], (2, 1600))
        with self.assertRaisesRegex(ValueError, 'title_lines'):
            build.validate(dict(self.data, title_lines=3))

    def test_sub_items_get_two_leading_spaces(self):
        data = copy.deepcopy(self.data)
        data['pages'][0] += [{'kind': 'text', 'text': '1) 첫째 세부 항목'}, {'kind': 'text', 'text': '가) 더 작은 항목'}]
        head, sec = self.build(data)
        def para(word):
            return next(p for p in sec.iter('{%s}p' % NS['hp']) if word in ''.join(p.itertext()))
        def intent(p):
            pp = head.find(f".//hh:paraPr[@id='{p.get('paraPrIDRef')}']", NS)
            return int(next(e for e in pp.iter() if E.QName(e).localname == 'intent').get('value'))
        for word, lead in (('운영 기간', 0), ('첫째 세부', 2), ('더 작은', 4)):
            t = para(word).find('.//hp:t', NS)
            mark = '가.' if lead == 0 else '1)' if lead == 2 else '가)'
            self.assertEqual(t.text, ' ' * lead + mark, word)     # ※ 줄처럼 보통 빈칸
            self.assertEqual(len(t.findall('hp:fwSpace', NS)), 1)   # 글머리 뒤 고정폭 빈칸
            self.assertEqual(-intent(para(word)), build.mark_width(mark, FACE, 11, lead=lead))

    def test_forms_use_one_body_font(self):
        head, sec = self.build(self.data)                     # 예시에 지도일지·출석부가 있다
        cps = {c.get('id'): c for c in head.iter('{%s}charPr' % NS['hh'])}
        faces = {f.get('id'): f.get('face') for f in head.find(".//hh:fontface[@lang='HANGUL']", NS)}
        seen = set()
        for tbl in sec.iter('{%s}tbl' % NS['hp']):
            body = ''.join(tbl.itertext()).replace(' ', '')
            if not any(w in body for w in ('지도내용', '출석확인란', '지도교사부장교감')):
                continue
            for r in tbl.iter('{%s}run' % NS['hp']):
                c = cps[r.get('charPrIDRef')]
                seen.add((faces[c.find('hh:fontRef', NS).get('hangul')], c.get('textColor'), c.find('hh:italic', NS) is not None, c.get('height')))
        self.assertEqual({s[0] for s in seen}, {FACE})
        self.assertEqual({s[1] for s in seen}, {'#000000'})
        self.assertFalse(any(s[2] for s in seen))
        self.assertEqual({s[3] for s in seen}, {'1000'})

    def test_form_outer_border_is_half_mm_on_all_sides(self):
        head, sec = self.build(self.data)
        bfs = {b.get('id'): b for b in head.iter('{%s}borderFill' % NS['hh'])}
        checked = 0
        for tbl in sec.iter('{%s}tbl' % NS['hp']):
            if not any(w in ''.join(tbl.itertext()).replace(' ', '') for w in ('지도내용', '출석확인란')):
                continue
            nr, nc = int(tbl.get('rowCnt')), int(tbl.get('colCnt'))
            for tc in tbl.findall('hp:tr/hp:tc', NS):
                a, sp = tc.find('hp:cellAddr', NS), tc.find('hp:cellSpan', NS)
                r, c = int(a.get('rowAddr')), int(a.get('colAddr'))
                b = bfs[tc.get('borderFillIDRef')]
                w = lambda side: b.find('hh:' + side, NS).get('width')
                if r + int(sp.get('rowSpan')) == nr: self.assertEqual(w('bottomBorder'), '0.5 mm', (r, c)); checked += 1
                if r == 0: self.assertEqual(w('topBorder'), '0.5 mm')
                if c == 0: self.assertEqual(w('leftBorder'), '0.5 mm')
                if c + int(sp.get('colSpan')) == nc: self.assertEqual(w('rightBorder'), '0.5 mm')
        self.assertGreater(checked, 3)


if __name__ == '__main__':
    unittest.main()
