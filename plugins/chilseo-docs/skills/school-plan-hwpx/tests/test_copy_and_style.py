"""본문 자간·줄 간격·※ 띄어쓰기, 견본 붙임을 서식 그대로 옮기는 copy 블록."""
import copy, json, re, sys, tempfile, unittest, zipfile
from pathlib import Path
from lxml import etree as E
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import build, gate
EXAMPLE = R / 'examples/sample_reading_week.json'


def body_example():
    """예시 계획서의 본문만(지도일지·출석부 쪽을 빼고 수당 검사를 끔) — 본문·표 모양 시험용."""
    data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
    data['pages'] = [p for p in data['pages'] if p[0]['kind'] != 'form']
    data['allowance'] = False
    return data
NS = dict(build.NS, hc='http://www.hancom.co.kr/hwpml/2011/core')


def parts(path):
    with zipfile.ZipFile(path) as z:
        return (E.fromstring(z.read('Contents/header.xml')), E.fromstring(z.read('Contents/section0.xml')),
                z.namelist())


def ptext(p):
    return ''.join(p.itertext())


class StyleTests(unittest.TestCase):
    def setUp(self):
        self.data = body_example()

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
        data = body_example(); data['section_style'] = 'line'
        cls.source = Path(cls.tmp.name) / '작년 계획서.hwpx'
        build.build(data, cls.source)
        cls.data = body_example()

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

    def test_copy_block_needs_source(self):
        for bad in ({'kind': 'copy', 'from': '[붙임1]'}, {'kind': 'copy', 'source': self.source.name, 'from': ' '}):
            data = copy.deepcopy(self.data); data['pages'].append([bad])
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    build.build(data, Path(tmp) / 'x.hwpx', base=self.source.parent)

    def test_copy_without_from_takes_whole_document(self):
        data = copy.deepcopy(self.data)
        data['pages'].append([{'kind': 'copy', 'source': self.source.name}])
        with tempfile.TemporaryDirectory() as tmp:
            report = build.build(data, Path(tmp) / '통째.hwpx', base=self.source.parent)
        _, ssec, _ = parts(self.source)
        self.assertEqual(report['copied'][0]['paragraphs'] >= len([p for p in ssec if ptext(p).strip()]) - 1, True)
        self.assertIsNone(report['copied'][0]['from'])

    def test_replace_pair_may_be_found_in_another_block_of_same_source(self):
        data = copy.deepcopy(self.data)
        pair = [['2026. 12. 7.(월)', '2027. 1. 11.(월)']]
        data['pages'].append([{'kind': 'copy', 'source': self.source.name, 'from': '5. 예산', 'replace': pair}])
        data['pages'].append([{'kind': 'copy', 'source': self.source.name, 'from': '4. 세부 운영 내용',
                               'to': '5. 예산', 'replace': pair}])
        with tempfile.TemporaryDirectory() as tmp:
            report = build.build(data, Path(tmp) / '나눔.hwpx', base=self.source.parent)
        counts = [c['replaced'][0]['count'] for c in report['copied']]
        self.assertEqual(counts[0], 0); self.assertGreater(counts[1], 0)


class VariantTests(unittest.TestCase):
    """가정통신문처럼 두 판(가: 작년 양식 그대로, 나: 통신문 스킬판)을 함께 만드는 쪽."""

    def setUp(self):
        self.data = body_example()
        self.data['pages'] += [
            [{'kind': 'text', 'text': '붙임 2. 가판 글', 'variant': {'group': '가정통신문', 'name': '가', 'title': '작년 양식 그대로'}}],
            [{'kind': 'text', 'text': '붙임 2. 나판 글', 'variant': {'group': '가정통신문', 'name': '나', 'title': '통신문 스킬판'}}],
        ]

    def texts(self, path):
        _, sec, _ = parts(path)
        return [ptext(p) for p in sec.findall('hp:p', NS)]

    def test_main_keeps_default_and_compare_keeps_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp) / '계획.hwpx'
            build.build(build.pick_variants(self.data), main)
            cmp = build.compare_path(main, self.data)
            build.build(build.pick_variants(self.data, compare=True), cmp)
            self.assertEqual(cmp.name, '계획_두 판 비교.hwpx')
            m, c = ' '.join(self.texts(main)), self.texts(cmp)
        self.assertIn('가판 글', m); self.assertNotIn('나판 글', m); self.assertNotIn('◇', m)
        joined = ' '.join(c)
        self.assertIn('가판 글', joined); self.assertIn('나판 글', joined)
        marks = [t for t in c if t.startswith('◇')]
        self.assertEqual(len(marks), 2)
        self.assertIn('결재본에 들어간 판', marks[0]); self.assertNotIn('결재본에 들어간 판', marks[1])

    def test_default_picks_second(self):
        self.data['pages'][-1][0]['variant']['default'] = True
        m = build.pick_variants(self.data)
        flat = [b.get('text', '') for page in m['pages'] for b in page]
        self.assertIn('붙임 2. 나판 글', flat); self.assertNotIn('붙임 2. 가판 글', flat)
        self.assertFalse(any('variant' in b for page in m['pages'] for b in page))

    def test_bad_variants_stop(self):
        one = copy.deepcopy(self.data); one['pages'].pop()
        two = copy.deepcopy(self.data)
        for page in two['pages'][-2:]: page[0]['variant']['default'] = True
        for bad in (one, two):
            with self.subTest(n=len(bad['pages'])), self.assertRaises(ValueError):
                build.pick_variants(bad)
        late = copy.deepcopy(self.data)
        late['pages'][-1].insert(0, {'kind': 'text', 'text': '앞 글'})
        with self.assertRaisesRegex(ValueError, '첫 블록'):
            build.validate(late)

    def test_no_variant_data_is_unchanged(self):
        data = body_example()
        self.assertIs(build.pick_variants(data), data)


class CopyDocTests(unittest.TestCase):
    """작년 안내장을 양식 그대로 두고 글만 바꿔 단독 파일로 저장(copy_doc.py)."""

    def test_replace_keeps_tables_and_stops_on_missing(self):
        import copy_doc
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / '작년.hwpx'
            build.build(body_example(), src)
            out = Path(tmp) / '올해.hwpx'
            counts = copy_doc.copy_doc(src, out, [['2026. 12. 7.(월)', '2027. 1. 11.(월)']])
            self.assertGreater(counts[0]['count'], 0)
            _, s1, n1 = parts(src); _, s2, n2 = parts(out)
            self.assertEqual(n1, n2)
            self.assertEqual(len(list(s1.iter('{%s}tbl' % NS['hp']))), len(list(s2.iter('{%s}tbl' % NS['hp']))))
            body = ' '.join(ptext(p) for p in s2)
            self.assertIn('2027. 1. 11.(월)', body); self.assertNotIn('2026. 12. 7.(월)', body)
            fs, blocked = gate.run(out)
            self.assertFalse([f for f in blocked if f.name in ('open', 'residue')])
            with self.assertRaisesRegex(ValueError, '찾지 못했어요'):
                copy_doc.copy_doc(src, Path(tmp) / 'x.hwpx', [['없는 글', '새 글']])
            self.assertFalse((Path(tmp) / 'x.hwpx').exists())
            with self.assertRaisesRegex(ValueError, '덮어쓰지'):
                copy_doc.copy_doc(src, src, [['2026', '2027']])


if __name__ == '__main__':
    unittest.main()
