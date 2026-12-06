import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from update_core import Installer, EXE, safe_extract

class UpdateTests(unittest.TestCase):
    def test_corrupt_download_keeps_current(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root); p=root/'x.zip'; p.write_bytes(b'broken')
            installer=Installer(root/'app')
            with self.assertRaises(ValueError): installer.install({'version':'1','sha256':'0'*64},p)
            self.assertIsNone(installer.current())

    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            with zipfile.ZipFile(root/'x.zip','w') as z: z.writestr('../outside',b'bad')
            with self.assertRaises(ValueError): safe_extract(root/'x.zip',root/'out')
            self.assertFalse((root/'outside').exists())

    def test_activation_preserves_saves(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root); installer=Installer(root/'app')
            for version in ['1','2']:
                archive=root/(version+'.zip'); binary=('binary'+version).encode()
                with zipfile.ZipFile(archive,'w') as z:z.writestr(EXE,binary)
                manifest={'version':version,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'exe_sha256':hashlib.sha256(binary).hexdigest()}
                current=installer.install(manifest,archive)
                if version=='1':
                    (current/'saves').mkdir(); (current/'saves'/'save0.sav').write_bytes(b'progress')
            self.assertEqual((installer.current()/'saves'/'save0.sav').read_bytes(),b'progress')
            self.assertEqual(installer.current().name,'2')

if __name__=='__main__':unittest.main()
