import hashlib,json,pathlib,tempfile,unittest,zipfile
from unittest.mock import patch
from library import Library,STATE_ABI
from session import Session
from update_core import EXE,atomic_json

class Process:
    pid=1234
    def __init__(self,code=None):self.returncode=code
    def poll(self):return self.returncode

class SessionTests(unittest.TestCase):
    def release(self,folder,version):
        archive=folder/(version+'.zip');binary=('binary '+version).encode()
        with zipfile.ZipFile(archive,'w') as z:z.writestr(EXE,binary)
        return dict(version=version,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),exe_sha256=hashlib.sha256(binary).hexdigest(),state_abi=STATE_ABI),archive

    def test_live_offer_requires_native_protocol_and_matching_abi(self):
        with tempfile.TemporaryDirectory() as temp:
            session=Session(Library(temp),'yoshi')
            self.assertFalse(session.offer({'state_abi':STATE_ABI},None))
            session.last_status={'protocol':1}
            self.assertFalse(session.offer({'state_abi':'incompatible'},None))

    def test_no_activation_while_native_process_is_running(self):
        with tempfile.TemporaryDirectory() as temp:
            library=Library(temp);session=Session(library,'yoshi');session.process=Process()
            session.pending=({'version':'2'},None)
            atomic_json(session.folder/'status.json',{'phase':'restart-approved'})
            self.assertEqual(session.poll()['phase'],'restart-approved')
            self.assertIsNone(library.current('yoshi'))

    def test_verified_checkpoint_is_backed_up_before_relaunch(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);library=Library(root/'data')
            old,old_zip=self.release(root,'1');current=library.activate(old,old_zip)
            (current/'saves').mkdir();checkpoint=current/'saves'/'sidekick-update.sav';checkpoint.write_bytes(b'checkpoint bytes')
            rom=library.rom('yoshi');rom.parent.mkdir(parents=True);rom.write_bytes(b'local ROM')
            new,archive=self.release(root,'2');session=Session(library,'yoshi');session.process=Process(0);session.pending=(new,archive)
            atomic_json(session.folder/'status.json',dict(phase='restart-approved',target='2',abi=STATE_ABI,checkpoint=str(checkpoint),slot=0,session=99))
            with patch('session.subprocess.Popen',return_value=Process()):result=session.poll()
            self.assertEqual(result['phase'],'reconnecting')
            self.assertEqual(library.current('yoshi').name,'2')
            backups=list((library.game_root('yoshi')/'checkpoints').glob('*.sav'))
            self.assertEqual(backups[0].read_bytes(),b'checkpoint bytes')
            self.assertEqual((current/'saves'/'sidekick-update.sav').read_bytes(),b'checkpoint bytes')

    def test_mismatched_checkpoint_never_activates(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);library=Library(root/'data');old,archive=self.release(root,'1');library.activate(old,archive)
            session=Session(library,'yoshi');session.process=Process(0);session.pending=({'version':'2'},None)
            atomic_json(session.folder/'status.json',dict(phase='restart-approved',target='other',abi=STATE_ABI))
            with self.assertRaises(ValueError):session.poll()
            self.assertEqual(library.current('yoshi').name,'1')

    def test_launcher_restart_reconnects_to_existing_process(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);library=Library(root/'data');manifest,archive=self.release(root,'1');library.activate(manifest,archive)
            session=Session(library,'yoshi');session.process=Process();session.persist()
            with patch('session.process_matches',return_value=True):
                adopted=Session.adopt(library)
                self.assertIsNotNone(adopted)
                self.assertEqual(adopted.process.pid,1234)
                self.assertIsNone(adopted.process.poll())
                self.assertEqual(adopted.folder,session.folder)

    def test_invalid_version_cannot_escape_download_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):Library(temp).stage({'version':'../../outside'})

    def test_controls_are_correlated_and_blocked_during_update(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);library=Library(root/'data');manifest,archive=self.release(root,'0.1.0-preview.5');library.activate(manifest,archive)
            session=Session(library,'yoshi');session.pending=(manifest,archive)
            with self.assertRaises(ValueError):session.command('states')
            self.assertFalse((session.folder/'control.txt').exists())
            session.pending=None;session.command('states');token=session.control_pending[0]
            atomic_json(session.folder/'control-result.json',{'id':'old-request','result':'saved-exit'})
            self.assertIsNone(session.command_result())
            atomic_json(session.folder/'control-result.json',{'id':token,'result':'host-only'})
            self.assertEqual(session.command_result(),'host-only')

    def test_exit_checkpoint_is_retained_outside_game_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);library=Library(root/'data');manifest,archive=self.release(root,'0.1.0-preview.5');current=library.activate(manifest,archive)
            (current/'saves').mkdir();source=current/'saves/sidekick-exit.sav';source.write_bytes(b'saved progress')
            session=Session(library,'yoshi');backup=session.exit_checkpoint();source.write_bytes(b'next session')
            self.assertEqual(backup.read_bytes(),b'saved progress')
            self.assertEqual(library.settings['last_exit_checkpoint'],str(backup))

if __name__=='__main__':unittest.main()
