"""What the --new-ui scheme handler serves. Needs PySide6 with QtWebEngine and a built UI; skipped otherwise."""
import os
import unittest

try:
    from PySide6.QtCore import QUrl
    import webui
    HAVE_UI = (webui.DIST / 'index.html').is_file()
except ImportError:          # no Qt WebEngine (terminal-only installs, most CI runners)
    webui, HAVE_UI = None, False


class FakeJob:
    def __init__(self, path):
        self.path, self.result = path, None

    def requestUrl(self):
        return QUrl('splitsync://app' + self.path)

    def fail(self, error):
        self.result = ('fail', error.name)

    def reply(self, mime, buffer):
        self.result = ('ok', bytes(mime).decode())


@unittest.skipUnless(HAVE_UI, 'needs PySide6 QtWebEngine and a built sidekick/ui/dist')
class DistHandlerTests(unittest.TestCase):
    def serve(self, path):
        job = FakeJob(path)
        webui.DistHandler().requestStarted(job)
        return job.result

    def test_page_and_script_have_types_chromium_accepts(self):
        self.assertEqual(self.serve('/'), ('ok', 'text/html'))
        script = next(f for f in os.listdir(webui.DIST / 'assets') if f.endswith('.js'))
        self.assertEqual(self.serve('/assets/' + script), ('ok', 'text/javascript'))

    def test_missing_file_is_a_404_not_index_html(self):
        self.assertEqual(self.serve('/assets/does-not-exist.js'), ('fail', 'UrlNotFound'))

    def test_paths_outside_dist_are_refused(self):
        self.assertEqual(self.serve('/../../../../etc/hostname'), ('fail', 'RequestDenied'))
        self.assertEqual(self.serve('/%2e%2e/%2e%2e/source/webui.py'), ('fail', 'RequestDenied'))

    def test_smoke_test_only_passes_a_rendered_page_with_its_bridge(self):
        good = {'bridge': True, 'nodes': 200, 'text': 'Sign in', 'console_errors': []}
        self.assertEqual(webui.smoke_problem(good), '')
        for bad in ({'bridge': False}, {'nodes': 3}, {'text': ''}, {'console_errors': ['boom']}):
            self.assertTrue(webui.smoke_problem({**good, **bad}), bad)

    def test_missing_build_is_reported_clearly(self):
        from pathlib import Path
        with self.assertRaisesRegex(webui.MissingUI, 'npm run build'):
            webui.check_dist(Path('/nonexistent/dist'))


if __name__ == '__main__':
    unittest.main()
