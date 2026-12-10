"""Launcher-owned session files; the game owns synchronized checkpoints."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid
from controls import DEFAULTS, ini_text
from library import GAMES, STATE_ABI, fingerprint,process_matches
from update_core import atomic_json, read_json
import logs
log = logs.child('session')

class Session:
    def __init__(self, library, game):
        self.library=library; self.game=game; self.process=None; self.pending=None
        self.folder=library.root/'sessions'/uuid.uuid4().hex
        self.folder.mkdir(parents=True)
        self.started=time.monotonic(); self.last_status={}; self.resume_attempts=0
        self.awaiting_resume=False
        self.control_pending=None

    def persist(self):
        current=self.library.current(self.game)
        pending=None
        if self.pending:pending={'manifest':self.pending[0],'archive':str(self.pending[1])}
        atomic_json(self.library.root/'active-session.json',{'folder':str(self.folder),'game':self.game,
            'pid':self.process.pid,'exe':str(self.library.executable(self.game)),'pending':pending,'resume_attempts':self.resume_attempts,'awaiting_resume':self.awaiting_resume})

    @classmethod
    def adopt(cls,library):
        state=read_json(library.root/'active-session.json',{})
        if not state:return None
        folder=Path(state['folder']).resolve();sessions=(library.root/'sessions').resolve()
        if folder.parent!=sessions or state.get('game') not in GAMES:return None
        current=library.current(state['game'])
        if not current or Path(state['exe']).resolve()!=library.executable(state['game']).resolve():return None
        session=cls.__new__(cls);session.library=library;session.game=state['game'];session.folder=folder
        session.started=time.monotonic();session.last_status={};session.resume_attempts=state.get('resume_attempts',0);session.pending=None
        session.awaiting_resume=state.get('awaiting_resume',False)
        session.control_pending=None
        class ExistingProcess:
            pid=state['pid'];returncode=None
            def poll(self):
                self.returncode=None if process_matches(self.pid,state['exe']) else 0
                return self.returncode
        session.process=ExistingProcess()
        if state.get('pending'):
            pending=state['pending'];archive=Path(pending['archive']).resolve()
            if not archive.is_relative_to((library.root/'downloads').resolve()):return None
            if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest()!=pending['manifest']['sha256']:return None
            session.pending=pending['manifest'],archive
        return session

    def launch(self, resume=None, local_resume=None, room=None, sign_in=False):
        self.awaiting_resume=resume is not None
        atomic_json(self.folder/'status.json',{'phase':'starting','protocol':0})
        current=self.library.current(self.game)
        if not current: raise ValueError('Install this game first.')
        exe=self.library.executable(self.game)
        env=os.environ.copy()
        env.pop('SIDEKICK_EMBED',None)
        delay=str(max(2,min(16,int(self.library.settings.get('delay_frames',8)))))
        if self.library.settings.get('show_fps'):
            env['SNESRECOMP_OSD_FPS']='1'
        if self.game=='yoshi':
            rom=self.library.rom(self.game)
            if not rom.exists(): raise ValueError('Add your ROM before playing.')
            preferences=read_json(self.library.game_root('yoshi')/'userdata'/'controls.json',{})
            device=self.library.settings.get('device', preferences.get('device','Xbox controller'))
            volume=0 if self.library.settings.get('game_muted',False) else max(0,min(100,int(self.library.settings.get('game_volume',100))))
            self.set_volume(volume)
            (current/'config.ini').write_text('[General]\nAutosave=0\nBackgroundInput=1\n[Graphics]\nWindowSize=1280x720\nNewRenderer=1\n[Sound]\nEnableAudio=1\nAudioSamples=1024\nVolume='+str(volume)+'\n[Controller]\nSourceP1='+('1' if device=='Keyboard' else '2')+'\nSourceP2=0\n[KeyMap]\nTurbo=Ctrl+Tab\nToggleRenderer=Ctrl+t\nPauseDimmed=Ctrl+p\n',encoding='utf-8')
            (current/'keybinds.ini').write_text(ini_text(preferences.get('bindings',DEFAULTS)),encoding='utf-8')
            (current/'update.ini').write_text('[Update]\nCheckOnStart=0\n')
            env.update(SIDEKICK_SESSION_DIR=str(self.folder),SIDEKICK_STATE_ABI=STATE_ABI,
                       SNES_NET_MODE='delay',SNES_NET_DELAY=delay)
            args=[str(exe),'--launcher' if sign_in else '--no-launcher','--rom',str(rom)]
            if room:
                env.update(SIDEKICK_AUTO_ROLE=room['role'],SIDEKICK_AUTO_ROOM=room['name'])
            if local_resume:
                env['SIDEKICK_LOCAL_RESUME_FILE']=str(local_resume)
                args=[str(exe),'--no-launcher','--rom',str(rom)]
            if resume:
                env.update(SIDEKICK_AUTO_ROLE=resume['role'],SIDEKICK_AUTO_ROOM=resume['room'],
                           SIDEKICK_AUTO_PASSWORD=resume['password'],SIDEKICK_RESUME_FILE=resume['checkpoint'])
                args=[str(exe),'--no-launcher','--rom',str(rom)]
        else:
            args=[str(exe),'--launcher' if sign_in else '--no-launcher']
            if room:
                from mario_input import online_config
                original=current/'config.ini'
                config,seat=online_config(original.read_text(encoding='utf-8-sig') if original.exists() else '',self.library.settings.get('device','Xbox controller'))
                config_path=self.folder/'online.ini'
                config_path.write_text(config,encoding='utf-8')
                args.extend(['--config',str(config_path)])
                env.update(SMW_NET_AUTO_ROLE=room['role'],SMW_NET_AUTO_LOBBY=room['name'],
                           SNES_NET_INPUT_PLAYER=str(seat),SNES_NET_MODE='delay',SNES_NET_DELAY=delay)
        game_log=self.folder/'game.log'
        shown={k:env[k] for k in sorted(env) if k.startswith(('SIDEKICK_AUTO_ROLE','SIDEKICK_AUTO_ROOM','SIDEKICK_STATE','SNES_NET','SMW_NET','SNESRECOMP'))}
        log.info('launching %s from %s; room %s; resume %s; session %s', self.game, current,
                 room and room.get('role'), bool(resume or local_resume), self.folder.name)
        log.debug('game command %s; environment %s', args[1:], shown)
        with game_log.open('a',encoding='utf-8') as out:
            self.process=subprocess.Popen(args,cwd=current,env=env,stdout=out,stderr=out)
        log.info('game process %s started', self.process.pid)
        atomic_json(self.folder/'launcher.json',{'pid':self.process.pid,'game':self.game,'install':str(current)})
        self.persist()

    def command(self,action):
        if action not in ('states','exit','lobby'):raise ValueError('Unknown game command.')
        if self.pending:raise ValueError('Finish the coordinated update before using game controls.')
        if self.game!='yoshi':raise ValueError('These controls need the Yoshi adapter.')
        from library import newer
        if newer('0.1.0-preview.5',self.library.current('yoshi').name):raise ValueError('Update the game to preview 5 to use these controls.')
        if self.control_pending:raise ValueError('Waiting for the game to finish the previous action.')
        token=uuid.uuid4().hex;temp=self.folder/'control.pending'
        temp.write_text(token+' '+action+'\n',encoding='ascii');os.replace(temp,self.folder/'control.txt')
        self.control_pending=(token,action,time.monotonic())

    def set_volume(self,value):
        value=max(0,min(100,int(value)));temp=self.folder/'volume.pending'
        temp.write_text(str(value),encoding='ascii');os.replace(temp,self.folder/'volume.txt')

    def command_result(self):
        if not self.control_pending:return None
        token,action,started=self.control_pending
        result=read_json(self.folder/'control-result.json',{})
        if result.get('id')==token and result.get('result')!='closing':
            self.control_pending=None;return result['result']
        if time.monotonic()-started>20:
            self.control_pending=None;raise ValueError('The game has not finished this action. Close any game menu and try again.')
        return None

    def exit_checkpoint(self):
        source=self.library.current('yoshi')/'saves'/'sidekick-exit.sav'
        if not source.is_file():return None
        data=source.read_bytes();digest=hashlib.sha256(data).hexdigest()
        backup=self.library.game_root('yoshi')/'checkpoints'/('manual-'+digest[:16]+'.sav')
        backup.parent.mkdir(parents=True,exist_ok=True);temp=backup.with_suffix('.pending')
        with temp.open('wb') as out:out.write(data);out.flush();os.fsync(out.fileno())
        os.replace(temp,backup)
        self.library.settings['last_exit_checkpoint']=str(backup);self.library.save_settings()
        return backup

    def offer(self, manifest, archive):
        if self.control_pending:return False
        if self.pending:return self.pending[0]['version']==manifest.get('version')
        if self.game!='yoshi' or manifest.get('state_abi')!=STATE_ABI or self.last_status.get('protocol')!=1:
            return False
        if self.last_status.get('phase') not in ('playing','waiting-team'):return False
        self.pending=(manifest,archive)
        # Persist recovery metadata before the game can observe readiness.
        self.persist()
        atomic_json(self.folder/'ready.json',{'target':manifest['version'],'fingerprint':fingerprint(manifest['version']),
                                             'abi':STATE_ABI,'prepared':True})
        return True

    def poll(self):
        try: status=read_json(self.folder/'status.json',{})
        except (OSError,ValueError): status=self.last_status
        self.last_status=status
        if self.awaiting_resume and status.get('phase')=='playing' and status.get('protocol')==1:
            self.awaiting_resume=False;self.persist()
        if self.process is None or self.process.poll() is None: return status
        if status.get('phase')=='restart-approved' and self.pending:
            manifest,archive=self.pending
            if status.get('target')!=manifest['version'] or status.get('abi')!=STATE_ABI:
                raise ValueError('Update checkpoint does not match the staged release. Original installation kept.')
            checkpoint=Path(status['checkpoint'])
            current=self.library.current(self.game)
            if checkpoint.parent.resolve() not in [(current/'saves').resolve(),(current/'saves'/'netplay').resolve()]:
                raise ValueError('Checkpoint path is outside this game’s saves.')
            if not checkpoint.is_file(): raise ValueError('The coordinated checkpoint is missing. Original version kept.')
            data=checkpoint.read_bytes(); digest=hashlib.sha256(data).hexdigest()
            backup=self.library.game_root(self.game)/'checkpoints'/f'{manifest["version"]}-{digest[:16]}.sav'
            backup.parent.mkdir(parents=True,exist_ok=True)
            staged_backup=backup.with_suffix('.pending')
            with staged_backup.open('wb') as out:out.write(data);out.flush();os.fsync(out.fileno())
            os.replace(staged_backup,backup)
            if hashlib.sha256(backup.read_bytes()).hexdigest()!=digest:raise ValueError('Checkpoint backup verification failed. Original installation kept.')
            if self.resume_attempts>=2: raise ValueError('Automatic resume stopped after two attempts. Checkpoint retained.')
            # No copy/activation occurs until the native process has exited.
            self.library.activate(manifest,archive)
            role='host' if status['slot']==0 else 'guest'
            room='Sidekick '+str(status['session'])
            self.pending=None; self.resume_attempts+=1
            (self.folder/'ready.json').unlink(missing_ok=True)
            self.launch(dict(role=role,room=room,password=digest,checkpoint=str(backup)))
            return {'phase':'reconnecting','message':'Update installed. Reconnecting your team…'}
        if self.awaiting_resume:raise ValueError('Automatic reconnect did not complete. Your verified checkpoint is retained; see the session log for the connection error.')
        if self.pending:
            self.library.activate(*self.pending);self.pending=None
        if status.get('phase')=='resume-failed':raise ValueError('The checkpoint could not be restored. It is retained in your game’s checkpoints folder.')
        (self.library.root/'active-session.json').unlink(missing_ok=True)
        code=self.process.returncode
        (log.info if code in (0,None) else log.warning)('game %s exited with code %s after %.0f s (last phase %s)',
            self.game, code, time.monotonic()-self.started, status.get('phase'))
        return {'phase':'stopped','exit_code':code}
