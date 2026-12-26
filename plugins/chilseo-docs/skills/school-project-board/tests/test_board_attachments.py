"""보드의 붙임 파일 칸: 기안문 붙임의 file을 보드에 담고 따로 칸을 둔다(2026-12-17 선생님 요청)."""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

os.environ['CHILSEO_SKIP_VERSION_CHECK'] = '1'  # 시험은 인터넷을 쓰지 않는다
HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(SKILL / 'scripts'))
sys.path.insert(0, str(HERE))
import build_board as bb
from test_board import HARNESS

EXAMPLE = SKILL / 'examples' / 'sample_science_club_board.json'
SAMPLE = json.loads(EXAMPLE.read_text(encoding='utf-8'))
GONGMUN = SKILL.parent / 'school-gongmun-draft' / 'assets' / 'gongmun.html'


def att_script(html):
    return html[html.index('// ---- 붙임 파일 받기:'):html.index('// ---- 붙임 파일 받기 끝 ----')]


class BoardAttachmentTest(unittest.TestCase):
    def test_board_and_gongmun_pages_share_the_same_download_code(self):
        board = (SKILL / 'assets' / 'board.html').read_text(encoding='utf-8')
        self.assertEqual(att_script(board), att_script(GONGMUN.read_text(encoding='utf-8')))

    def test_example_draft_file_is_embedded_in_its_own_tile(self):
        files = bb.embed_files(copy.deepcopy(SAMPLE), EXAMPLE.parent)
        self.assertEqual(len(files), 1)
        g = files[0]
        doc = next(d for d in SAMPLE['docs'] if d['id'] == g['id'])
        self.assertEqual(g['zip'], doc['title'] + ' 붙임.zip')
        self.assertEqual([(f['name'], f['direct'], f['no']) for f in g['files']], [('견적서.csv', True, 1)])
        page = bb.page_data(copy.deepcopy(SAMPLE), bb.check(copy.deepcopy(SAMPLE)), files)
        self.assertEqual(page['files'], files)
        # 기안문 자료에는 파일을 다시 담지 않는다(보드 파일이 두 배로 커지지 않게)
        self.assertNotIn(files[0]['files'][0]['data'], json.dumps(page['docs'], ensure_ascii=False))

    def test_cli_builds_the_example_with_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / '보드.html'
            run = subprocess.run([sys.executable, str(SKILL / 'scripts' / 'build_board.py'), str(EXAMPLE), '-o', str(out)],
                                 capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
            self.assertEqual(run.returncode, 0, run.stderr)
            html = out.read_text(encoding='utf-8')
        self.assertIn('"zip": "', html)
        self.assertIn('견적서.csv', html)
        self.assertNotIn('fetch(', html)

    def test_missing_draft_file_is_a_korean_error(self):
        data = copy.deepcopy(SAMPLE)
        doc = next(d for d in data['docs'] if d.get('draft', {}).get('attachments'))
        doc['draft']['attachments'][0]['file'] = '붙임/없음.hwpx'
        with self.assertRaisesRegex(ValueError, '붙임 파일을 찾지 못했어요'):
            bb.embed_files(data, EXAMPLE.parent)

    @unittest.skipUnless(shutil.which('node'), 'node가 없어요')
    def test_files_tile_shows_and_takes_a_full_row_after_the_flow(self):
        data = copy.deepcopy(SAMPLE)
        files = bb.embed_files(data, EXAMPLE.parent)
        html = bb.render(data, bb.check(data), files)
        script = html.split('<script>', 1)[1].split('</script>', 1)[0]
        report = r'''
const text = e => (e._text || '') + e.childNodes.map(text).join('');
console.log(JSON.stringify({ hidden: __el('files').hidden, head: text(__el('filesHead')), groups: text(__el('fileGroups')),
  areas: __el('query:.bento').style.props }));
'''
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'run.js'
            f.write_text(HARNESS + '\n' + script + '\n' + report, encoding='utf-8')
            run = subprocess.run(['node', str(f)], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)
        page = json.loads(run.stdout)
        self.assertFalse(page['hidden'])
        self.assertTrue(page['head'].startswith('붙임 파일.'))
        self.assertIn('견적서.csv', page['groups'])
        self.assertIn('붙임 파일 받기', page['groups'])
        self.assertIn('"docs docs docs" "files files files"', page['areas']['--a3'])
        self.assertIn('"docs" "files"', page['areas']['--a1'])


if __name__ == '__main__':
    unittest.main()
