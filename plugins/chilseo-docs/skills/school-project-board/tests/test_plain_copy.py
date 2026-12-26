"""기안문 복사: 글꼴 없이 글만, 고른 그대로, 통째로 고른 본문 줄에는 항목 앞 빈칸(2026-12-04 선생님 요청, 0.6.1)."""
import json, shutil, subprocess, unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
BOARD = (SKILLS / 'school-project-board' / 'assets' / 'board.html').read_text(encoding='utf-8')
GONGMUN = SKILLS / 'school-gongmun-draft' / 'assets' / 'gongmun.html'
NB = '\u00a0'
LINES = [{'text': '1. 관련', 'copy': '1. 관련', 'att': False},
         {'text': '가. 한빛초-1(2026. 3. 2., "운영 계획")', 'copy': NB * 2 + '가. 한빛초-1(2026. 3. 2., "운영 계획")', 'att': False},
         {'text': '1) 재료비: 3,000원*12모둠=36,000원', 'copy': NB * 4 + '1) 재료비: 3,000원*12모둠=36,000원', 'att': False},
         {'text': '붙임  1. 견적서 1부.', 'copy': '붙임' + NB * 2 + '1. 견적서 1부.', 'att': True},
         {'text': '      2. 품의서 1부.  끝.', 'copy': NB * 6 + '2. 품의서 1부.' + NB * 2 + '끝.', 'att': True}]


def block(html):
    return html[html.index('// ---- 글만 복사하기:'):html.index('// ---- 글만 복사하기 끝 ----')]


@unittest.skipUnless(shutil.which('node'), 'node가 없어 화면 코드를 돌리지 못한다')
class PlainCopyTest(unittest.TestCase):
    def pick(self, text, lines=LINES):
        js = 'const document = { addEventListener() {} };\n' + block(BOARD) + '\nconsole.log(JSON.stringify(plainSelection(...JSON.parse(process.argv[1]))));'
        run = subprocess.run(['node', '-e', js, json.dumps([text, lines])], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_whole_body_gets_indents_and_blank_line_before_attachment(self):
        self.assertEqual(self.pick('\n'.join(l['text'] for l in LINES)),
                         '\n'.join(l['copy'] for l in LINES[:3]) + '\n\n' + '\n'.join(l['copy'] for l in LINES[3:]))

    def test_title_selected_together_is_kept(self):
        self.assertEqual(self.pick('2026. 구입 건의\n1. 관련\n' + LINES[1]['text']), '2026. 구입 건의\n1. 관련\n' + LINES[1]['copy'])

    def test_only_selected_line_is_copied(self):
        # 세 번 눌러 한 줄을 고르면 브라우저는 다음 줄 맨 앞까지 고른 것으로 친다. 다음 줄을 딸려 보내지 않는다
        self.assertEqual(self.pick(LINES[1]['text'] + '\n'), LINES[1]['copy'] + '\n')

    def test_half_selected_lines_stay_as_selected(self):
        self.assertEqual(self.pick('"운영 계획")\n' + LINES[2]['text'] + '\n붙임  1. 견'), '"운영 계획")\n' + LINES[2]['copy'] + '\n붙임  1. 견')

    def test_text_outside_the_document_is_untouched(self):
        self.assertEqual(self.pick('예산 장부\n남은 돈 $1 (예시)'), '예산 장부\n남은 돈 $1 (예시)')


class SharedCodeTest(unittest.TestCase):
    @unittest.skipUnless(GONGMUN.is_file(), '기안문 스킬이 함께 있을 때만 견준다')
    def test_board_and_gongmun_pages_share_the_same_copy_code(self):
        self.assertEqual(block(BOARD), block(GONGMUN.read_text(encoding='utf-8')))


if __name__ == '__main__':
    unittest.main()
