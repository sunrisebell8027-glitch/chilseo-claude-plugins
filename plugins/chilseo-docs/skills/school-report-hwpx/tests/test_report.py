"""작년 결재본 → 올해 결과보고. 작년 파일은 지어낸 예시(tests/last_year.json, 표가 많은 옛 모양)를 계획서 스킬로 만들어 쓴다."""
import io, json, re, subprocess, sys, tempfile, tokenize, unicodedata, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
PLAN = SKILL.parent / 'school-plan-hwpx'
sys.path.insert(0, str(SKILL / 'scripts'))
import report as r  # noqa: E402


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keep = tempfile.TemporaryDirectory()
        cls.last = Path(cls.keep.name) / '작년.hwpx'
        run = subprocess.run([sys.executable, str(PLAN / 'scripts/build.py'), str(SKILL / 'tests/last_year.json'), '-o', str(cls.last)],
                             capture_output=True, text=True, encoding='utf-8')
        assert run.returncode == 0, run.stderr

    @classmethod
    def tearDownClass(cls):
        cls.keep.cleanup()

    def setUp(self):
        self.base = Path(self.keep.name)
        self.out = self.base / '올해.hwpx'; self.out.unlink(missing_ok=True)
        self.data = r.read(r.Doc(self.last), self.base)
        self.data['title'] = '2026. 겨울 독서 주간 운영 결과보고'
        for p in self.data['pictures']: p.update(do='keep', why='교표')
        for c in self.data['cells']:
            if 'do' not in c: continue
            now = [s.replace('2025. 12. 8.(월) ~ 12. 12.(금)', '2026. 12. 7.(월) ~ 12. 11.(금)').replace('2025', '2026') for s in c['last']]
            c.update(do='fill', now=now, why='올해 운영 기록') if now != c['last'] else c.update(do='keep', why='작년과 같음')

    def cell(self, text):
        return next(c for c in self.data['cells'] if text in ' '.join(c['last']))

    def build(self):
        return r.build(self.data, self.out, self.base)

    def fails(self, words):
        self.out.unlink(missing_ok=True)
        res = self.build()
        self.assertFalse(res['ok']); self.assertIn(words, ' '.join(res['bad'])); self.assertFalse(self.out.exists())

    def lines(self, path=None):
        return [s for c in r.cells_of(r.Doc(path or self.out)) for s in c.lines if s.strip()]

    def test_gate_is_the_plan_skill_copy(self):
        self.assertEqual((SKILL / 'scripts/gate.py').read_bytes(), (PLAN / 'scripts/gate.py').read_bytes())

    def test_new_year_replaces_last_and_source_is_untouched(self):
        before = self.last.read_bytes()
        self.assertTrue(self.build()['ok'])
        text = '\n'.join(self.lines())
        self.assertIn('2026. 12. 7.(월)', text); self.assertNotIn('2025', text)
        self.assertEqual(before, self.last.read_bytes())
        self.assertNotIn('2025', r.Doc(self.out).data['Preview/PrvText.txt'].decode('utf-8'))

    def test_undecided_or_groundless_cells_stop(self):
        c = self.cell('대상:'); c['do'] = ''
        self.fails('정하지 않았어요')
        c.update(do='fill', now=['나. 대상: 학생 97명'], why='')
        self.fails('어디에서 온 내용인지')

    def test_every_number_sentence_and_tick_is_asked(self):
        asked = ' '.join(' '.join(c['last']) for c in self.data['cells'] if 'do' in c)
        for s in ('98명', '84장', '300,000원', '쉬는 시간에'): self.assertIn(s, asked)
        self.assertTrue(r.MARKS.fullmatch('√'))

    def test_last_year_left_in_new_text_stops_unless_explained(self):
        c = self.cell('대상:'); c.update(do='fill', now=['나. 대상: 97명(2025년 98명)'], why='명렬표')
        self.fails('작년(2025)이 남아')
        c['year_ok'] = '작년과 견주는 글'
        self.assertTrue(self.build()['ok'])

    def test_blank_is_empty_in_file_and_listed(self):
        self.cell('대상:').update(do='blank', now=[], why='12월 말 학생 수')
        res = self.build(); self.assertTrue(res['ok'])
        self.assertNotIn('98명', ''.join(s for s in self.lines() if '대상' in s))
        self.assertIn('12월 말 학생 수', self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8'))

    def test_phone_number_and_wrong_weekday_stop(self):
        c = self.cell('대상:'); old = dict(c)
        c.update(do='fill', now=['나. 문의: 010-1234-5678'], why='메모')
        self.fails('휴대전화')
        c.clear(); c.update(old)
        self.cell('기간:')['now'] = ['가. 기간: 2026. 12. 7.(화)']
        self.fails('weekday')

    def test_compare_is_computed_and_must_be_in_the_text(self):
        self.data['compare'] = [{'name': '추천 카드', 'last': 90, 'now': 84, 'unit': '장'}]
        self.assertEqual(self.build()['compare'][0]['diff'], '6장 줄었어요')
        self.data['compare'][0]['now'] = 8
        self.fails('보고서 글에 없어요')

    def test_cell_is_named_by_nearby_labels(self):
        self.assertIn('책 추천 카드 › 참여 (표', self.cell('84장')['where'])

    def test_picture_must_be_decided(self):
        if not self.data['pictures']: self.skipTest('그림 없음')
        self.data['pictures'][0]['do'] = ''
        self.fails('작년 그림')

    def test_group_decides_cells_and_cell_wins(self):
        for c in self.data['cells']:
            if c.get('do') == 'keep': c.update(do='', why='')
        ids = [c['id'] for c in self.data['cells']]
        self.data['groups'] = [{'cells': f'{ids[0]}-{ids[-1]}', 'do': 'keep', 'why': '작년과 같음'}]
        self.assertTrue(self.build()['ok']); self.assertIn('2026. 12. 7.(월)', '\n'.join(self.lines()))

    def test_more_lines_follow_last_year_shape(self):
        c = self.cell('그림책을 골라'); c.update(do='fill', now=['첫째 줄', '둘째 줄', '셋째 줄'], why='운영 기록')
        self.assertTrue(self.build()['ok'])
        got = next(x for x in r.cells_of(r.Doc(self.out)) if x.lines[:1] == ['첫째 줄'])
        self.assertEqual(got.lines, ['첫째 줄', '둘째 줄', '셋째 줄'])
        self.assertEqual(len({p.get('paraPrIDRef') for p in got.paras}), 1)

    def test_kept_letters_keep_their_look(self):
        ns = 'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"'
        p = r.E.fromstring(f'<hp:p {ns}><hp:run charPrIDRef="1"><hp:t>◦ </hp:t></hp:run><hp:run charPrIDRef="2"><hp:t>(성과)</hp:t></hp:run>'
                           '<hp:run charPrIDRef="1"><hp:t> 학생 98명<hp:fwSpace/>참여</hp:t></hp:run><hp:linesegarray/></hp:p>')
        self.assertEqual(r.line_text(p), '◦ (성과) 학생 98명 참여')
        r.set_line(p, '◦ (성과) 학생 102명이 읽고\n책 추천 카드를 만들어 도서관에 걺')
        self.assertEqual([r.run_text(x) for x in r.text_runs(p)][1], '(성과)')
        self.assertEqual(r.line_text(p), '◦ (성과) 학생 102명이 읽고\n책 추천 카드를 만들어 도서관에 걺')
        self.assertIsNone(p.find('hp:linesegarray', r.NS))

    def test_shape_copies_and_changes_rows(self):
        doc = r.Doc(self.last)
        b = next(i for i, p in enumerate(doc.blocks()) if any('책 추천 카드' == r.line_text(q) for t in p.iter(r.HP + 'tbl') for q in t.iter(r.HP + 'p')))
        r.shape(doc, [{'op': 'copy', 'block': b}, {'op': 'rows', 'block': b, 'row': 3, 'count': 3}])
        frame = self.base / '틀.hwpx'; doc.save(frame)
        self.assertEqual(sum('책 추천 카드' == s for s in self.lines(frame)), 4)
        t = next(r.Doc(frame).blocks()[b + 1].iter(r.HP + 'tbl'))
        self.assertEqual((t.get('rowCnt'), len(t.findall('hp:tr', r.NS))), ('5', 5))
        ids = [x.get('id') for p in r.Doc(frame).blocks() for x in p.iter(r.HP + 'tbl')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(r.gate.check_open(frame).ok)

    def test_flow_reaches_copies_and_old_positions_are_cleared(self):
        doc = r.Doc(self.last)
        b = next(i for i, p in enumerate(doc.blocks()) if any('책 추천 카드' == r.line_text(q) for t in p.iter(r.HP + 'tbl') for q in t.iter(r.HP + 'p')))
        for p in doc.blocks(): r.E.SubElement(p, r.HP + 'linesegarray')
        r.shape(doc, [{'op': 'flow', 'block': b}, {'op': 'copy', 'block': b}])
        for p in doc.blocks()[b:b + 2]: self.assertEqual(next(p.iter(r.HP + 'tbl')).get('pageBreak'), 'TABLE')
        self.assertFalse([p for p in doc.blocks() if p.find('hp:linesegarray', r.NS) is not None])
        for p in doc.blocks(): r.E.SubElement(p, r.HP + 'linesegarray')
        cell = next(c for c in r.cells_of(doc) if '그림책을 골라' in ' '.join(c.lines))
        r.fill(cell, ['바뀐 글'])
        self.assertIsNone(doc.blocks()[b].find('hp:linesegarray', r.NS))

    def test_unasked_labels_are_listed_for_a_skim(self):
        self.assertTrue(self.build()['ok'])
        page = self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8')
        self.assertIn('책 추천 카드 <span>', page[page.index('id="same"'):])

    def test_two_amounts_in_one_cell_add_up(self):
        def table(total):
            rows = [['항목', '금액'], ['책', '183,600 420,660'], ['간식', '100,000'], ['합계', total]]
            return {(i, j): v for i, row in enumerate(rows) for j, v in enumerate(row)}
        grid, r.gate._cellgrid = r.gate._cellgrid, lambda t: t['grid']
        try:
            for total, ok in (('704,260', True), ('700,000', False)):
                self.assertEqual(r.gate.check_budget([{'rows': 4, 'cols': 2, 'grid': table(total)}]).ok, ok)
        finally:
            r.gate._cellgrid = grid

    def test_weekday_without_year_is_told(self):
        c = self.cell('대상:'); c.update(do='fill', now=['나. 준비: 4. 8.(수), 5. 5.(수), 1. 7.(목)'], why='메모')
        self.data['year'] = 2027
        told = [w for w in self.build()['warn'] if '요일이에요' in w and '2027년' in w and c['id'] in w]
        self.assertEqual(len(told), 1); self.assertIn('4. 8.(수)은 2027년에 목요일', told[0])

    def test_school_form_passes_and_crowded_form_is_stopped(self):
        self.assertTrue(all(f[0] for f in r.form_check(r.Doc(self.last))))
        limit = r.LONG; r.LONG = 5
        try:
            self.fails('작년 양식이 기준에 못 미쳐요')
            self.data['keep_form'] = '교육청 서식'
            res = self.build(); self.assertTrue(res['ok']); self.assertTrue(any('양식 기준' in w for w in res['warn']))
        finally:
            r.LONG = limit

    def school(self, change=lambda s: s):
        plan = self.base / '학교양식.json'
        text = (SKILL / 'tests/last_year.json').read_text(encoding='utf-8')
        text = text.replace('2025. 12. 8.(월) ~ 12. 12.(금)', '2026. 12. 7.(월) ~ 12. 11.(금)').replace('2025', '2026')
        plan.write_text(change(text), encoding='utf-8')
        return r.school(self.data, plan, self.out, self.base)

    def test_school_form_takes_only_decided_numbers(self):
        self.assertTrue(self.school()['ok']); self.assertTrue(self.out.exists()); self.out.unlink()
        more = lambda s: s.replace('쉬는 시간에', '쉬는 시간 37분에')
        res = self.school(more); self.assertFalse(res['ok']); self.assertIn('37', ' '.join(res['bad'])); self.assertFalse(self.out.exists())
        self.data['new_numbers'] = {'37': '하루 쉬는 시간을 더함'}
        self.assertTrue(self.school(more)['ok'])

    def test_school_form_marks_blanks(self):
        self.cell('대상:').update(do='blank', now=[], why='학생 수')
        self.assertIn('[확인 필요]', ' '.join(self.school()['bad']))

    def test_fixed_form_projects_keep_their_form(self):
        """정해진 양식이 있는 사업은 학교 양식으로 만들지 않고, 기준에 못 미쳐도 모양을 그대로 쓴다."""
        for title, name in (('2026. 학교주도적 학교평가 결과 보고', '학교평가'), ('2026. 두드림학교 운영 결과 보고', '두드림학교'), ('2026. 1학기 폭력 예방 교육 실시 결과 보고', '폭력예방교육'),
                            ('2026. 소방훈련 결과 보고', '소방훈련'), ('2026. 목적사업비 집행 결과 보고', '사업 집행 결과'), ('2026. 한국어학급 운영 결과 보고', '한국어교육'),
                            ('2026. 미래교육 맞춤형 연수 결과 보고', '미래교육 맞춤 연수'), ('2026. 연구회 운영비 정산서', '정산서'),
                            ('2026. 목적사업비 정산 결과 보고', '정산서'), ('2026학년도 학교자체평가 결과 보고', '학교평가'), ('2026. 소방교육 및 훈련 실시 결과 보고', '소방훈련'), ('2026. 폭력예방 통합교육 실시 결과 보고', '폭력예방교육'), ('2026. 소방 대피훈련 결과 보고', '소방훈련'), ('2026. 두드림 프로그램 운영 결과 보고', '두드림학교')):
            self.assertEqual(r.fixed_form(title), name, title); self.assertIn('1. 올해 공문', r.which(title)[1])
        for title in ('2026. 가족 책 축제 운영 결과 보고', '2026. 여름방학 영어캠프 운영 결과 보고', '2026. 1학기 현장체험학습 운영 결과 및 정산 보고', '2026. 두드림 난타 공연 결과 보고', '2026. 5학년 수련활동 운영 및 정산 보고', '2026. 여름 캠프 운영 및 정산 보고',
                      '2026. 칠서초등학교 평가 문항 개발 결과 보고', '2026. 미래교육원 체험 및 학생연수원 야영 결과 보고'):
            self.assertIsNone(r.fixed_form(title), title); self.assertIn('한 번 여쭤요', r.which(title)[0])
        self.assertEqual(r.fixed_form(unicodedata.normalize('NFD', '2026. 두드림학교 운영 결과 보고')), '두드림학교')       # 맥에서 온 파일 이름
        plan = lambda s: s.replace('겨울 독서 주간 운영 결과보고', '두드림학교 운영 결과 보고')
        self.assertIn('두드림학교', ' '.join(self.school(plan)['bad']))        # 학교양식.json의 제목만 정해진 양식일 때
        self.data['title'] = '2026. 두드림학교 운영 결과 보고'
        res = self.school(); self.assertFalse(res['ok']); self.assertIn('정해진 양식이 있는 사업', ' '.join(res['bad']))
        self.data['school_form_ok'] = '선생님이 학교 양식으로 만들라고 하심'
        self.assertTrue(self.school()['ok'])
        limit = r.LONG; r.LONG = 5
        try: self.assertTrue(self.build()['ok'])        # 기준에 못 미쳐도 keep_form 없이 작년 양식 그대로
        finally: r.LONG = limit

    def test_school_form_relays_what_the_builder_says(self):
        warn = ' '.join(self.school()['warn'])
        self.assertIn('표와 글 [운영 결과]', warn); self.assertIn('붙임 추천 활동 사진(result_photos)', warn)

    def test_values_in_attached_forms_need_one_source(self):
        """만족도 결과표처럼 숫자가 많은 붙임은 숫자마다가 아니라 붙임마다 근거를 적는다. 본문 숫자는 그대로 하나씩 본다."""
        def more(why, body=''):
            block = {'kind': 'form', 'form': 'result_poll', 'label': '[붙임] 만족도 조사 결과표', 'target': 98, 'replied': 91, 'areas': [{'name': '행사', 'questions': ['재미있었나요?']}],
                     'counts': [[71, 13, 7, 0, 0]], **({'_why': why} if why else {})}
            def change(text):
                d = json.loads(text); d['pages'].append([block])
                if body: d['pages'][0].insert(3, {'kind': 'text', 'text': body})
                return json.dumps(d, ensure_ascii=False)
            return change
        self.assertIn('_why', ' '.join(self.school(more(''))['bad']))
        self.assertTrue(self.school(more('12월 설문 결과'))['ok'])
        self.assertIn('91', ' '.join(self.school(more('12월 설문 결과', '라. 설문: 91명이 답함.'))['bad']))

    def add(self, *pages, last=None):
        def change(text):
            d = json.loads(text); d['pages'] += pages
            if last: d['pages'][0].append({'kind': 'text', 'text': last})
            return json.dumps(d, ensure_ascii=False)
        return self.school(change)

    def test_only_the_attached_form_itself_is_trusted(self):
        """근거를 적은 붙임 뒤에 오는 쪽, 이름표 모양이 다른 붙임, 이름표가 같은 붙임 두 장."""
        photos = {'kind': 'form', 'form': 'result_photos', 'label': '[붙임 1] 활동 사진', 'captions': ['책 읽기(12. 9.)'], '_why': '사진 폴더'}
        page = [{'kind': 'heading', 'text': '참고 자료'}, {'kind': 'text', 'text': '가. 작년: 학생 777명이 참여하고 555,000원을 씀.'}]
        for head in (page[0], {'kind': 'text', 'text': '<붙임 2> 보호자 의견'}):
            res = self.add([photos], [head, page[1]]); self.assertFalse(res['ok']); self.assertIn('777', ' '.join(res['bad']))
        self.assertTrue(self.add([photos])['ok']); self.assertTrue(self.add([{**photos, 'label': '<붙임 1> 활동 사진'}])['ok'])
        res = self.add([{k: v for k, v in photos.items() if k != '_why'}], [photos]); self.assertFalse(res['ok']); self.assertIn('_why', ' '.join(res['bad']))
        self.assertFalse(list(self.base.glob('*검사중*')))

    def test_last_year_inside_an_attached_form_stops(self):
        photos = lambda **k: {'kind': 'form', 'form': 'result_photos', 'label': '[붙임] 활동 사진', 'captions': ['책 추천 카드 전시(2025. 12. 9.)'], '_why': '사진 폴더', **k}
        res = self.add([photos()]); self.assertFalse(res['ok']); self.assertIn('작년(2025)', ' '.join(res['bad'])); self.assertTrue(self.add([photos(_year_ok='작년 사진과 견줌')])['ok'])

    def test_blank_forms_and_list_lines_need_no_source(self):
        for key in ('result_poll', 'result_money', 'result_photos', 'result_before'):
            with self.subTest(key): self.assertTrue(self.add([{'kind': 'form', 'form': key, 'label': '[붙임] 빈 양식'}])['ok'], key)
        for block in ({'form': 'result_poll', 'fields': {'조사 이름': '2026. 5·6학년 겨울 독서 주간 만족도', '조사 대상': '3-6학년 학생'}}, {'form': 'result_poll', 'areas': [{'name': '행사', 'questions': ['재미있었나요?']}]}, {'form': 'result_before', 'fields': {'사업 이름': '과학준비실 환경 개선'}}):
            with self.subTest(block): self.assertTrue(self.add([{'kind': 'form', 'label': '[붙임] 빈 양식', **block}])['ok'])
        for line, left in (('붙임1  활동 사진 1부.', '활동 사진'), ('붙임  2) 활동 사진 1부', '활동 사진'), ('(2) 추천 카드 37장', '추천 카드 37장'), ('붙임 12명에게 나눔', '12명에게 나눔')): self.assertEqual(r.LIST_NO.sub('', line), left)
        self.assertEqual(r.LIST_NO.sub('', '붙임  1. 활동 사진 1부.  끝.'), '활동 사진  끝.'); self.assertEqual(r.LIST_NO.sub('', '[붙임 2] 추천 카드 37장 목록'), '추천 카드 37장 목록')

    def test_new_numbers_may_carry_a_unit(self):
        self.data['new_numbers'] = {'718,000원': '두 항목을 더함'}; self.assertTrue(self.add(last='라. 남은 돈: 718,000원')['ok'])
        self.data['new_numbers'] = {'718,000원': ''}; self.assertFalse(self.add(last='라. 남은 돈: 718,000원')['ok'])

    def test_cells_left_out_on_purpose(self):
        """새 보고서에 옮기지 않는 칸은 drop. 작년 숫자를 근거로 삼지 않고, 확인할 빈칸으로도 세지 않는다."""
        cell = self.cell('390,000원'); cid = cell['id']
        cell.clear(); cell.update(id=cid, do='drop', why=''); self.assertIn('옮기지 않는 까닭', ' '.join(self.school()['bad']))
        cell['why'] = '올해 값은 새 표에 적음'; self.assertIn('390000', ' '.join(self.school()['bad']))       # 작년 숫자는 근거가 아니다
        self.data['new_numbers'] = {'390,000원': '두 항목을 더함'}; res = self.school(); self.assertTrue(res['ok'], res)
        self.assertEqual([x[2] for x in res['rows'] if x[0] == cid], ['drop']); self.assertNotIn(cid, ' '.join(res['warn']))
        page = self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8')
        for word in ('옮기지 않기로 한 칸 1', '작년과 같다고 정한 칸'): self.assertIn(word, page)
        self.assertFalse(re.findall(r'__[A-Z_]+__', page)); self.assertIn('drop(옮기지 않음)은', ' '.join(self.build()['bad']))

    def test_last_years_value_cannot_stand_for_this_years(self):
        """견줄 값에 적은 작년 숫자는 올해 숫자와 나란히 있거나 '작년'이라고 밝힌 글에만 쓴다."""
        self.data['compare'] = [{'name': '만족도 평균', 'last': 4.4, 'now': 4.5, 'unit': '점'}]; cell = self.cell('쉬는 시간에'); cell.update(do='fill', now=['나. 만족도 평균은 4.5점임.'], why='설문')
        for line in ('라. 만족도 평균은 4.4점임.', '라. 만족도를 조사함.'):
            with self.subTest(line): res = self.add(last=line); self.assertFalse(res['ok']); self.assertIn('4.5점이(가) 새 보고서에 없어요', ' '.join(res['bad']))
        for line in ('라. 만족도 평균은 4.5점임.', '라. 만족도 평균은 4.5점임(작년 4.4점).', '라. 만족도 평균이 4.4점에서 4.5점으로 오름.'):
            with self.subTest(line): res = self.add(last=line); self.assertTrue(res['ok'], res)
        two = self.add([{'kind': 'heading', 'text': '참고'}, {'kind': 'text', 'text': '가. 만족도 평균: 4.4점'}], last='라. 만족도 평균은 4.5점임.'); self.assertFalse(two['ok']); self.assertIn('4.4', ' '.join(two['bad']))

    def test_last_years_value_inside_a_comparison_is_told(self):
        """보고.json에 '4.5점(작년 4.4점)'이라고 적었어도 새 보고서에 작년 값만 남으면 알린다."""
        self.data['compare'] = [{'name': '만족도 평균', 'last': 4.4, 'now': 4.5, 'unit': '점'}]; cell = self.cell('쉬는 시간에'); cell.update(do='fill', now=['나. 만족도 평균은 4.5점임(작년 4.4점).'], why='설문')
        keep = [{'kind': 'heading', 'text': '참고'}, {'kind': 'text', 'text': '가. 만족도 평균은 4.5점임.'}]; told = lambda r: [w for w in r['warn'] if '작년 값과 같은' in w]
        for line in ('라. 만족도 평균은 4.4점임.', '라. 만족도 평균은 4.4점임(작년보다 0.1점 오름).'):
            with self.subTest(line): res = self.add(keep, last=line); self.assertTrue(res['ok'], res); self.assertEqual(len(told(res)), 1)
        for line in ('라. 만족도 평균은 4.5점임(작년 4.4점).', '라. 작년 만족도 평균은 4.4점이었음.', '라. 정리를 마침.'):
            with self.subTest(line): res = self.add(keep, last=line); self.assertTrue(res['ok'], res); self.assertEqual(told(res), [])

    def test_compare_value_may_stand_without_its_unit(self):
        """'금액(원)' 칸에는 단위가 없다. 새 보고서에 있으면 맞고, compare에만 적은 값은 근거가 아니다."""
        cell = self.cell('쉬는 시간에'); cell.update(do='fill', now=['나. 만족도 평균은 4.5(5점 만점)임.'], why='설문')
        self.data['compare'] = [{'name': '만족도 평균', 'last': 4.4, 'now': 4.5, 'unit': '점'}]; res = self.add(last='라. 만족도 평균은 4.50점임.'); self.assertTrue(res['ok'], res); self.assertTrue(self.build()['ok'])
        self.data['compare'][0]['now'] = 4.6; res = self.add(last='라. 만족도 평균은 4.6점임.'); self.assertFalse(res['ok']); self.assertIn('4.6', ' '.join(res['bad'])); self.assertFalse(self.build()['ok'])

    def test_a_number_that_only_happens_to_match_is_told(self):
        """견줌표의 올해 값이 날짜나 시각의 숫자와 우연히 같으면 알리고, '09:00'의 00을 0으로 보지 않는다."""
        cell = self.cell('쉬는 시간에'); cell.update(do='fill', now=['나. 09:00부터 24명이 참가함.'], why='명렬표'); told = lambda r: [w for w in r['warn'] if '단위와 함께' in w]
        self.data['compare'] = [{'name': '참가 학생', 'last': 26, 'now': 9, 'unit': '명'}]; res = self.add(last='라. 09:00부터 24명이 참가함.'); self.assertTrue(res['ok'], res); self.assertEqual(len(told(res)), 1)
        self.data['compare'][0]['now'] = 24; res = self.add(last='라. 9:00부터 24명이 참가함.'); self.assertTrue(res['ok'], res); self.assertEqual(told(res), [])
        self.data['compare'] = []; res = self.add(last='라. 안전사고: 0건'); self.assertFalse(res['ok']); self.assertIn('0은(는) 보고.json에 없는', ' '.join(res['bad']))

    def test_last_years_number_without_compare_is_told(self):
        cell = self.cell('쉬는 시간에'); told = lambda r: [w for w in r['warn'] if '작년 값으로 적은' in w]
        for now, line, n in (('4.5점임(작년 4.4점)', '4.4점임', 1), ('4.5점임(작년 4.4점)', '4.5점임(작년 4.4점)', 0), ('작년보다 높은 4.5점임', '4.5점임', 0)):
            with self.subTest(now, line=line): cell.update(do='fill', now=[f'나. 만족도 평균은 {now}.'], why='설문'); res = self.add(last=f'라. 만족도 평균은 {line}.'); self.assertTrue(res['ok'], res); self.assertEqual(len(told(res)), n)

    def test_values_only_on_the_page_are_checked(self):
        cell = self.cell('쉬는 시간에'); cell.update(do='fill', now=['나. 2026. 5. 12.(월)에 24명이 참가함.'], why='명렬표'); self.data['compare'] = [{'name': '참가 학생', 'last': 987, 'now': 24, 'unit': '명'}]
        res = self.add(last='라. 2026. 5. 12.(화)에 24명이 참가함.'); self.assertTrue(res['ok'], res); told = ' '.join(res['warn'])
        self.assertIn('작년 값 987명이(가) 작년 파일에 없어요', told); self.assertIn('요일이 맞지 않는 날짜', told)

    def test_last_year_in_title_stops_and_in_body_is_told(self):
        cell = self.cell('쉬는 시간에'); cell.update(do='fill', now=['나. 2025년보다 쉬는 시간에 붐빔.'], why='관찰', year_ok='작년과 견주는 문장')
        self.assertIn('title에 작년(2025)', ' '.join(self.school(lambda s: s.replace('"title": "2026.', '"title": "2025.'))['bad']))
        res = self.add(last='라. 정리: 2025년 자료를 봄.'); self.assertTrue(res['ok'], res); self.assertIn('작년(2025)이 들어 있어요', ' '.join(res['warn']))

    def test_marks_left_in_the_new_report_are_blanks_on_the_page(self):
        res = self.add(last='라. 맡을 사람: [확인 필요]'); self.assertIn('[확인 필요]로 둔 곳 1곳', res['warn'][0]); page = self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8')
        self.assertIn('라. 맡을 사람: [확인 필요]', page); self.assertIn('확인할 빈칸 1', page); self.assertNotIn('비워 둔 칸 없이', page)
        count = lambda: re.search(r'확인할 빈칸 (\d+)', self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8'))[1]
        self.assertTrue(self.add(last='라. 예약 전에 붐비는 요일 확인 필요')['ok']); self.assertEqual(count(), '0')       # 보통 문장
        self.assertTrue(self.add(last='라. 보호자 [인원 확인 필요]')['ok']); self.assertEqual(count(), '1')
        self.cell('쉬는 시간에').update(do='blank', why='관찰 기록을 확인해 주세요'); self.assertTrue(self.add(last='라. 붐빈 때: [확인 필요], 까닭: [확인 필요]')['ok']); self.assertEqual(count(), '2')      # 비운 칸을 두 번 세지 않는다
        self.cell('대상:').update(do='fill', now=['나. 대상: [확인 필요]'], why='명렬표'); self.assertTrue(self.build()['ok']); self.assertIn('확인할 빈칸 2', self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8'))

    def test_wrong_files_are_told_in_korean(self):
        old, bad = self.base / '작년.hwp', self.base / '틀림.json'; old.write_bytes(bytes.fromhex('D0CF11E0A1B11AE1') + b'0' * 600); bad.write_text('{"a": 1,}', encoding='utf-8')
        run = lambda *a: subprocess.run([sys.executable, str(SKILL / 'scripts/report.py'), *map(str, a)], capture_output=True, text=True, encoding='utf-8').stderr
        self.assertIn('HWPX로 저장해', run('check', old)); self.assertIn('찾지 못했어요', run('check', self.base / '없음.hwpx')); self.assertIn('1줄을 읽지 못했어요', run('build', bad, '-o', self.base / 'x.hwpx'))

    def test_kept_cells_missing_from_the_new_report_are_told(self):
        short = next(c for c in self.data['cells'] if ' '.join(c['last']).strip() == '책갈피 재료'); short.update(do='keep', why='선생님이 같다고 하심')
        gone = self.school(lambda s: s.replace('책갈피 재료', '꾸미기 물품')); self.assertTrue(gone['ok'], gone); self.assertIn(short['id'], ' '.join(gone['warn']))
        self.assertIn('책갈피 재료', self.out.with_suffix('.견줌표.html').read_text(encoding='utf-8')); short.pop('do')
        cell = self.cell('쉬는 시간에'); self.assertEqual(cell['do'], 'keep'); self.assertNotIn(cell['id'], ' '.join(self.school()['warn']))
        res = self.school(lambda s: json.dumps({**json.loads(s), 'pages': [[b for b in p if '쉬는 시간' not in str(b.get('text'))] for p in json.loads(s)['pages']]}, ensure_ascii=False))
        self.assertTrue(res['ok'], res); self.assertIn(cell['id'], ' '.join(res['warn']))

    def test_contacts_in_kept_and_blank_cells(self):
        """새로 적은 글은 막고, 작년 그대로 두는 글은 알린다."""
        self.cell('대상:').update(do='blank', now=['나. 문의: 010-1234-5678'], why='확인'); self.fails('휴대전화')
        self.cell('대상:').update(do='keep', now=[], why='작년과 같음')
        cell = next(c for c in r.cells_of(r.Doc(self.last)) if '대상:' in ' '.join(c.lines)); told = r.last_checks({}, [('c001', cell, 'keep', ['다. 문의: 010-1234-5678'], '')], r.Doc(self.last))
        self.assertIn('작년 그대로 남아요', told[0]); self.assertNotIn('1234', told[0])

    def test_scripts_read_on_older_python(self):
        """따옴표를 겹쳐 쓴 f 문자열은 3.12부터만 읽힌다. 3.10·3.11에서도 켜져야 한다."""
        if sys.version_info < (3, 12): return
        for path in SKILL.parents[2].glob('*/skills/*/scripts/*.py'):
            stack = []
            for tok in tokenize.generate_tokens(io.StringIO(path.read_text(encoding='utf-8')).readline):
                if tok.type == tokenize.FSTRING_START: stack.append(tok.string.lstrip('rRfFbB'))
                elif tok.type == tokenize.FSTRING_END: stack.pop()
                elif tok.type == tokenize.STRING and stack and len(stack[-1]) == 1: self.assertNotIn(stack[-1], tok.string, f'{path.name}:{tok.start[0]}')

    def test_shared_files_are_the_same(self):
        for name in ('gate.py', 'fixed_forms.py'): self.assertEqual((SKILL / 'scripts' / name).read_bytes(), (PLAN / 'scripts' / name).read_bytes(), name)

    def test_examples_follow_the_rule(self):
        """예시 여섯 가지: 그대로 만들어지고, 표와 글 알림이 없고, 붙임에 [확인 필요]가 없다."""
        sys.path.insert(0, str(PLAN / 'scripts'))
        import table_text
        names = sorted(p for p in (SKILL / 'examples').glob('*.json'))
        self.assertEqual(len(names), 6)
        runs = [(p, subprocess.Popen([sys.executable, str(PLAN / 'scripts/build.py'), str(p), '-o', str(self.base / (p.stem + '.hwpx'))], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')) for p in names]
        for p, run in runs:
            out, err = run.communicate(); self.assertEqual(run.returncode, 0, p.name + err)
            d = json.loads(p.read_text(encoding='utf-8')); self.assertTrue(table_text.is_result(d)); self.assertEqual(table_text.notices(d), [], p.name)
            self.assertNotIn('table_or_text', out); self.assertNotIn('check_in_plan', out)
            text = ' '.join(self.lines(self.base / (p.stem + '.hwpx'))); self.assertNotIn('확인 필요', text)
            self.assertIsNone(re.search(r'01\d-?\d{3,4}-?\d{4}|[\w.]+@\w+', text))

    def test_changed_source_and_overwrite_are_refused(self):
        self.data['sha'] = 'x'
        with self.assertRaises(ValueError): self.build()
        with self.assertRaises(ValueError): r.Doc(self.last).save(self.last)


if __name__ == '__main__':
    unittest.main()
