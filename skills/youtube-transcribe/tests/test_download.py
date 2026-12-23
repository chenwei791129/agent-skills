import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

script = Path(__file__).resolve().parents[1] / 'scripts' / 'yt_transcribe.py'
download = runpy.run_path(str(script))['_download_audio']


class DownloadTests(unittest.TestCase):
    def test_local_solver_even_with_system_downloader(self):
        for installed in (False, True):
            def which(name):
                return name if name == 'node' or (installed and name == 'yt-dlp') else None

            with self.subTest(installed=installed), tempfile.TemporaryDirectory() as tmp, \
                    patch('shutil.which', side_effect=which), patch('subprocess.run') as run:
                audio = Path(tmp) / 'sample.m4a'
                audio.touch()
                self.assertEqual(download('https://example.org/video', Path(tmp))[0], audio)
                args = run.call_args.args[0]
                self.assertEqual(args[:6], ['uvx', '--from', 'yt-dlp[default]', 'yt-dlp',
                                           '--js-runtimes', 'node'])
                self.assertNotIn('--remote-components', args)
