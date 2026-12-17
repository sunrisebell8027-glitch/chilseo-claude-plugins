"""붙임 파일 받기: 붙임의 file을 화면에 담고, 화면의 단추가 downloads.save로 내려받는지 본다(2026-12-17 선생님 요청)."""
import base64, copy, io, json, os, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import build_gongmun as g

EXAMPLE = json.loads((R / 'examples' / 'sample_science_club.json').read_text(encoding='utf-8'))
TEMPLATE = (R / 'assets' / 'gongmun.html').read_text(encoding='utf-8')
HWPX = b'PK\x03\x04 hwpx-like bytes \x00\x01\x02'
XLSX = b'PK\x03\x04 xlsx-like bytes \xff\xfe'


def att_script(html):
    """화면에서 붙임 파일 받기 코드(시작·끝 표시 사이)만 꺼낸다."""
    start = html.index('// ---- 붙임 파일 받기:')
    end = html.index('// ---- 붙임 파일 받기 끝 ----')
    return html[start:end]


def run_save(group, mode='ok'):
    """가짜 downloads로 ATT.save를 돌려, 저장한 파일과 화면에 보인 글을 돌려준다.
    mode: ok(모두 받음) · noext(xlsx 같은 두 번째 목록이 꺼짐) · decline(저장 창에서 취소)."""
    js = '''
const MODE = %s, calls = [], msgs = [];
global.window = { claude: { use: async name => name !== 'downloads' ? null : { save: async ({ filename, data }) => {
  if (MODE === 'decline') throw { code: 'declined', message: '' };
  if (MODE === 'noext' && !/\\.(gif|png|jpg|jpeg|webp|mp4|webm|mov|txt|json|md)$/.test(filename)) throw { code: 'extension_not_enabled', message: '' };
  calls.push({ filename, b64: Buffer.from(await data.arrayBuffer()).toString('base64') }); return { status: 'saved' }; } } } };
%s
(async () => { await new Promise(r => setTimeout(r, 0)); await ATT.save(%s, (t, bad) => msgs.push([t, !!bad])); console.log(JSON.stringify({ calls, msgs })); })();
''' % (json.dumps(mode), att_script(TEMPLATE), json.dumps(group, ensure_ascii=False))
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'run.js'
        f.write_text(js, encoding='utf-8')
        out = subprocess.run(['node', str(f)], capture_output=True, text=True, encoding='utf-8')
    if out.returncode: raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class AttachmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / '붙임').mkdir()
        (self.dir / '붙임' / '개인별 결과(가명).hwpx').write_bytes(HWPX)
        (self.dir / '붙임' / 'stats.xlsx').write_bytes(XLSX)
        self.data = copy.deepcopy(EXAMPLE)
        self.data['title'] = '2026. 3차 기초학력 향상도 검사 실시 결과보고'
        self.data['attachments'] = [
            {'name': '2026. 3차 기초학력 향상도 검사 개인별 결과', 'count': 1, 'file': '붙임/개인별 결과(가명).hwpx', 'masked': True},
            {'name': '2026. 3차 기초학력 향상도 검사 통계 요약', 'count': 1, 'file': ['붙임/stats.xlsx']},
        ]

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, data):
        src = self.dir / '기안.json'
        src.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        out = self.dir / '기안문.html'
        run = subprocess.run([sys.executable, str(R / 'scripts' / 'build_gongmun.py'), str(src), '-o', str(out)],
                             capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
        return run, out

    def page(self, html):
        start = html.index('const D = ') + len('const D = ')
        return json.JSONDecoder().raw_decode(html[start:])[0]

    def test_file_names_are_attachment_titles_with_spaces_and_no_prefix(self):
        files = g.attachment_files(self.data, self.dir)
        self.assertEqual([f['name'] for f in files], [
            '2026. 3차 기초학력 향상도 검사 개인별 결과 (가명판).hwpx',
            '2026. 3차 기초학력 향상도 검사 통계 요약.xlsx'])
        for f in files:
            self.assertNotIn('_', f['name']); self.assertFalse(f['name'].startswith('붙임'))
        self.assertEqual([f['direct'] for f in files], [False, True])  # hwpx는 zip으로, xlsx는 그대로
        self.assertEqual([f['no'] for f in files], [1, 2])
        self.assertEqual(base64.b64decode(files[1]['data']), XLSX)
        self.assertEqual(g.zip_name(self.data['title']), '2026. 3차 기초학력 향상도 검사 실시 결과보고 붙임.zip')

    def test_names_drop_only_characters_a_file_name_cannot_have(self):
        self.assertEqual(g.safe_name('12/18 회의: 자료'), '12-18 회의- 자료')
        self.assertEqual(g.safe_name('  붙임   목록. '), '붙임 목록')
        data = {'attachments': [{'name': '같은 이름', 'file': ['붙임/stats.xlsx', 'stats2.xlsx']}]}
        (self.dir / 'stats2.xlsx').write_bytes(XLSX)
        self.assertEqual([f['name'] for f in g.attachment_files(data, self.dir)], ['같은 이름.xlsx', '같은 이름 (2).xlsx'])

    def test_build_puts_files_in_the_page_under_the_copy_card(self):
        run, out = self.build(self.data)
        self.assertEqual(run.returncode, 0, run.stderr)
        html = out.read_text(encoding='utf-8')
        page = self.page(html)
        self.assertEqual(len(page['files']), 2)
        self.assertEqual(page['zip_name'], '2026. 3차 기초학력 향상도 검사 실시 결과보고 붙임.zip')
        self.assertLess(html.index('id="copyHead"'), html.index('id="fileHead"'))
        self.assertLess(html.index('id="fileHead"'), html.index('id="ledgerHead"'))
        self.assertIn('claude.use(\'downloads\')', html)
        self.assertNotIn('fetch(', html)  # 화면에서 파일을 따로 가져오지 않는다

    def test_example_with_file_builds_the_attachment_card(self):
        out = self.dir / 'ex.html'
        run = subprocess.run([sys.executable, str(R / 'scripts' / 'build_gongmun.py'), str(R / 'examples' / 'sample_science_club.json'), '-o', str(out)],
                             capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
        self.assertEqual(run.returncode, 0, run.stderr)
        files = self.page(out.read_text(encoding='utf-8'))['files']
        self.assertEqual([(f['name'], f['direct']) for f in files], [('견적서.csv', True)])

    def test_missing_file_stops_with_a_korean_message(self):
        self.data['attachments'][1]['file'] = '붙임/없는 파일.xlsx'
        run, out = self.build(self.data)
        self.assertEqual(run.returncode, 2)
        self.assertIn('붙임 파일을 찾지 못했어요: 붙임/없는 파일.xlsx', run.stderr)
        self.assertFalse(out.exists())

    def test_file_and_masked_fields_are_checked(self):
        for bad in ({'file': 3}, {'file': ['']}, {'file': ['a.xlsx', None]}, {'masked': 'yes'}):
            data = copy.deepcopy(self.data); data['attachments'][0].update(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError): g.check(data)

    def test_a_file_makes_the_attachment_ready_unless_told_otherwise(self):
        data = copy.deepcopy(self.data)
        self.assertEqual({r['id']: r for r in g.check(data)}['V2-5']['status'], 'ok')
        data['attachments'][1]['ready'] = False
        self.assertEqual({r['id']: r for r in g.check(data)}['V2-5']['status'], 'warn')

    def test_files_over_the_limit_are_refused(self):
        (self.dir / 'big.xlsx').write_bytes(b'0' * (g.FILE_LIMIT + 1))
        with self.assertRaisesRegex(ValueError, '8MB'):
            g.attachment_files({'attachments': [{'name': '큰 파일', 'file': 'big.xlsx'}]}, self.dir)

    @unittest.skipUnless(shutil.which('node'), 'node가 없어요')
    def test_page_saves_allowed_files_as_they_are_and_zips_the_rest(self):
        files = g.attachment_files(self.data, self.dir)
        res = run_save({'zip': g.zip_name(self.data['title']), 'files': files})
        names = [c['filename'] for c in res['calls']]
        self.assertEqual(names, ['2026. 3차 기초학력 향상도 검사 통계 요약.xlsx', '2026. 3차 기초학력 향상도 검사 실시 결과보고 붙임.zip'])
        self.assertEqual(base64.b64decode(res['calls'][0]['b64']), XLSX)
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(res['calls'][1]['b64'])))
        self.assertIsNone(z.testzip())  # CRC가 맞다
        info = z.infolist()
        self.assertEqual([i.filename for i in info], ['2026. 3차 기초학력 향상도 검사 개인별 결과 (가명판).hwpx'])
        self.assertTrue(info[0].flag_bits & 0x800)  # 이름은 UTF-8
        self.assertEqual(z.read(info[0]), HWPX)
        self.assertFalse(res['msgs'][-1][1]); self.assertIn('저장했어요', res['msgs'][-1][0])

    @unittest.skipUnless(shutil.which('node'), 'node가 없어요')
    def test_when_the_second_list_is_off_the_files_come_in_the_zip(self):
        files = g.attachment_files(self.data, self.dir)
        res = run_save({'zip': '결과 붙임.zip', 'files': files}, mode='noext')
        # zip도 두 번째 목록이라 꺼져 있으면 받지 못한다: 오류 코드를 화면에 보여 준다
        self.assertEqual(res['calls'], [])
        text, bad = res['msgs'][-1]
        self.assertTrue(bad); self.assertIn('(extension_not_enabled)', text)

    @unittest.skipUnless(shutil.which('node'), 'node가 없어요')
    def test_extension_off_for_one_file_falls_back_to_the_zip(self):
        files = g.attachment_files(self.data, self.dir)
        js_group = {'zip': '결과 붙임.zip', 'files': files}
        # xlsx만 꺼진 경우를 흉내 낸다: direct 파일을 거절하면 zip에 함께 넣는다
        script = att_script(TEMPLATE)
        js = '''
const calls = [], msgs = [];
global.window = { claude: { use: async () => ({ save: async ({ filename, data }) => {
  if (filename.endsWith('.xlsx')) throw { code: 'extension_not_enabled', message: '' };
  calls.push({ filename, b64: Buffer.from(await data.arrayBuffer()).toString('base64') }); return { status: 'saved' }; } }) } };
%s
(async () => { await new Promise(r => setTimeout(r, 0)); await ATT.save(%s, (t, bad) => msgs.push([t, !!bad])); console.log(JSON.stringify({ calls, msgs })); })();
''' % (script, json.dumps(js_group, ensure_ascii=False))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'run.js'; f.write_text(js, encoding='utf-8')
            out = subprocess.run(['node', str(f)], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(out.returncode, 0, out.stderr)
        res = json.loads(out.stdout)
        self.assertEqual([c['filename'] for c in res['calls']], ['결과 붙임.zip'])
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(res['calls'][0]['b64'])))
        self.assertEqual(sorted(z.namelist()), sorted(f['name'] for f in files))
        self.assertIsNone(z.testzip())

    @unittest.skipUnless(shutil.which('node'), 'node가 없어요')
    def test_declined_save_shows_the_error_code(self):
        res = run_save({'zip': 'a 붙임.zip', 'files': g.attachment_files(self.data, self.dir)}, mode='decline')
        text, bad = res['msgs'][-1]
        self.assertTrue(bad); self.assertIn('저장을 취소했어요.', text); self.assertIn('(declined)', text)


if __name__ == '__main__':
    unittest.main()
