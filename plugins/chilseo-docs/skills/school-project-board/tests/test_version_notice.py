import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import version_notice as vn


class VersionNotice(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plugin = self.root / 'plugins' / 'chilseo-docs'
        (self.plugin / '.claude-plugin').mkdir(parents=True)
        self.write('0.5.9')
        env = mock.patch.dict(os.environ); env.start(); self.addCleanup(env.stop)
        os.environ.pop('CHILSEO_SKIP_VERSION_CHECK', None)

    def write(self, version):
        (self.plugin / '.claude-plugin' / 'plugin.json').write_text(
            json.dumps({'name': 'chilseo-docs', 'version': version}), encoding='utf-8')

    def test_old_version_is_told_and_compared_as_numbers(self):
        line = vn.notice(self.plugin, lambda: '0.5.10')
        self.assertIn('지금 0.5.9, 최신 0.5.10', line)
        self.assertIn('claude plugin update chilseo-docs@chilseo-plugins', line)

    def test_repository_folder_is_told_to_pull_main(self):
        (self.root / '.git').mkdir()
        self.assertIn('최신 main으로', vn.notice(self.plugin, lambda: '0.5.10'))

    def test_same_or_newer_says_nothing(self):
        self.assertIsNone(vn.notice(self.plugin, lambda: '0.5.9'))
        self.write('0.6.0')
        self.assertIsNone(vn.notice(self.plugin, lambda: '0.5.10'))

    def test_offline_or_broken_answer_does_not_stop(self):
        def offline(): raise OSError('no network')
        for fetch in (offline, lambda: None, lambda: 'main'):
            self.assertIn('확인하지 못했어요', vn.notice(self.plugin, fetch))

    def test_zip_without_plugin_json_and_switch_do_not_fetch(self):
        def never(): raise AssertionError('fetched')
        self.assertIsNone(vn.notice(self.root / 'none', never))
        os.environ['CHILSEO_SKIP_VERSION_CHECK'] = '1'
        self.assertIsNone(vn.notice(self.plugin, never))

    def test_this_plugin_has_a_version(self):
        self.assertTrue(vn.number(vn.installed()))


if __name__ == '__main__':
    unittest.main()
