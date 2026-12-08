"""본문 자간·줄 간격·※ 띄어쓰기, 견본 붙임을 서식 그대로 옮기는 copy 블록."""
import copy, json, re, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import build, gate
EXAMPLE = R / 'examples/sample_reading_week.json'
NS = dict(build.NS, hc='http://www.hancom.co.kr/hwpml/2011/core')


def parts(path):
    with zipfile.ZipFile(path) as z:
        return (E.fromstring(z.read('Contents/header.xml')), E.fromstring(z.read('Contents/section0.xml')),
                z.namelist())


def ptext(p):
    return ''.join(p.itertext())


class StyleTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding='utf-8'))

    def test_body_spacing_zero_and_line_spacing_160(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / '자간.hwpx'; build.build(copy.deepcopy(self.data), out)
            head, sec, _ = parts(out)
        chars = {c.get('id'): c for c in head.iter('{%s}charPr' % NS['hh'])}
        paras = {p.get('id'): p for p in head.iter('{%s}paraPr' % NS['hh'])}
        body = [p for p in sec.findall('hp:p', NS)][3:]
        # 표를 담은 문단(제목 상자·본문 표)은 빼고, 글이 바로 든 문단만 본다
        texts = [p for p in body if p.find('.//hp:tbl', NS) is None and ptext(p).strip()]
        self.assertTrue(texts)
        for p in texts:
            for r in p.findall('hp:run', NS):
                sp = chars[r.get('charPrIDRef')].find('hh:spacing', NS)
                self.assertTrue(all(v == '0' for v in sp.attrib.values()), ptext(p))
            ls = {x.get('value') for x in paras[p.get('paraPrIDRef')].iter('{%s}lineSpacing' % NS['hh'])}
            self.assertEqual(ls, {'160'}, ptext(p))

    def test_note_mark_has_two_leading_spaces(self):
        data = copy.deepcopy(self.data)
        data['pages'][0].append({'kind': 'note', 'text': '※ 일정은 바뀔 수 있음'})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / '당구장.hwpx'; build.build(data, out)
            _, sec, _ = parts(out)
        notes = [ptext(p) for p in sec.findall('hp:p', NS) if '※ 일정은' in ptext(p)]
        self.assertEqual(notes, ['  ※ 일정은 바뀔 수 있음'])

    def test_mark_width_uses_font_advance(self):
        # 한컴산뜻돋움 11pt: (가 0.932 + . 0.297 + 고정폭 빈칸 0.264) × 11pt — 한/글 2022에서 잰 값
        self.assertEqual(build.mark_width('가.', '한컴산뜻돋움', 11), round((0.932 + 0.297 + 0.264) * 1100))
        self.assertGreater(build.mark_width('(1)', '한컴산뜻돋움', 11), build.mark_width('1)', '한컴산뜻돋움', 11))


class CopyTests(unittest.TestCase):
    """견본은 예시 계획서를 글 한 줄 제목으로 만든 것 — '4. 세부 운영 내용'부터 '5. 예산' 앞까지(표 포함)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        data = json.loads(EXAMPLE.read_text(encoding='utf-8')); data['section_style'] = 'line'
        cls.source = Path(cls.tmp.name) / '작년 계획서.hwpx'
        build.build(data, cls.source)
        cls.data = json.loads(EXAMPLE.read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def with_copy(self, **block):
        data = copy.deepcopy(self.data)
        data['pages'].append([dict({'kind': 'copy', 'source': self.source.name, 'from': '4. 세부 운영 내용',
                                    'to': '5. 예산'}, **block)])
        return data

    def test_copied_paragraphs_keep_their_form(self):
        _, ssec, _ = parts(self.source)
        src_tbl = next(t for t in ssec.iter('{%s}tbl' % NS['hp']) if t.get('rowCnt') != '1')
        data = self.with_copy(replace=[['2026. 12. 7.(월)', '2027. 1. 11.(월)']])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / '옮김.hwpx'
            report = build.build(data, out, base=self.source.parent)
            head, sec, _ = parts(out)
            fs, blocked = gate.run(out)
        self.assertFalse(blocked, [f.detail for f in blocked])
        body = ''.join(ptext(p) for p in sec.findall('hp:p', NS))
        self.assertIn('2027. 1. 11.(월)', body)
        self.assertEqual(report['copied'][0]['replaced'][0]['count'] >= 1, True)
        # 옮긴 표의 칸 크기는 견본 그대로
        tables = [t for t in sec.iter('{%s}tbl' % NS['hp']) if t.get('rowCnt') == src_tbl.get('rowCnt')
                  and t.get('colCnt') == src_tbl.get('colCnt')]
        sizes = lambda t: [c.find('hp:cellSz', NS).get('width') for c in t.iter('{%s}tc' % NS['hp'])]
        self.assertIn(sizes(src_tbl), [sizes(t) for t in tables])
        # 옮긴 첫 문단은 새 쪽에서 시작
        first = next(p for p in sec.findall('hp:p', NS) if ptext(p).startswith('4. 세부 운영 내용'))
        self.assertEqual(first.get('pageBreak'), '1')

    def test_clear_empties_cells(self):
        data = self.with_copy(clear=[{'table': 1, 'rows': '2-', 'cols': '1-'}])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / '비움.hwpx'
            report = build.build(data, out, base=self.source.parent)
        self.assertGreater(report['copied'][0]['cleared_cells'], 0)

    def test_missing_replace_text_stops(self):
        data = self.with_copy(replace=[['없는 글자', '새 글']])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, '찾지 못했어요'):
                build.build(data, Path(tmp) / 'x.hwpx', base=self.source.parent)

    def test_missing_start_stops(self):
        data = self.with_copy(**{'from': '[붙임9]'})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, '찾지 못했어요'):
                build.build(data, Path(tmp) / 'x.hwpx', base=self.source.parent)

    def test_copy_block_needs_source_and_from(self):
        for bad in ({'kind': 'copy', 'from': '[붙임1]'}, {'kind': 'copy', 'source': 'a.hwpx'}):
            data = copy.deepcopy(self.data); data['pages'].append([bad])
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    build.build(data, Path(tmp) / 'x.hwpx', base=self.source.parent)


if __name__ == '__main__':
    unittest.main()
