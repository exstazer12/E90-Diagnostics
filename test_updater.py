import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import updater


class Updates(unittest.TestCase):
    def test_platforms(self):
        for system, arch, deb, suffix in [('win32','x86',False,'.exe'),('darwin','arm64',False,'.dmg'),
                                         ('linux','x86_64',True,'.deb'),('linux','x86_64',False,'.tar.gz')]:
            self.assertTrue(updater.package('1.0.0',system,arch,deb).endswith(suffix))

    def test_release(self):
        self.assertIsNone(updater.select_release({'tag_name':'v0.4.0'}))
        self.assertIsNone(updater.select_release({'tag_name':'v1.0.0','prerelease':True}))
        with patch.object(updater,'package',return_value='app.exe'):
            data={'tag_name':'v0.10.0','assets':[dict(name='app.exe',state='uploaded',size=10)]}
            with self.assertRaises(ValueError):
                updater.select_release(data)
            data['assets'][0]['digest']='sha256:'+'1'*64
            self.assertEqual(updater.select_release(data)[0],'0.10.0')

    def test_download(self):
        info=('1.0.0','app.exe',hashlib.sha256(b'yes').hexdigest(),3)
        with tempfile.TemporaryDirectory() as folder, patch.object(Path,'home',return_value=Path(folder)):
            for bad in (b'no!', b'no', b'extra'):
                with patch.object(updater,'fetch',return_value=io.BytesIO(bad)), self.assertRaises(ValueError):
                    updater.download(info)
            self.assertFalse(list(Path(folder).rglob('*.exe')))
            with patch.object(updater,'fetch',return_value=io.BytesIO(b'yes')):
                self.assertEqual(updater.download(info).read_bytes(),b'yes')
