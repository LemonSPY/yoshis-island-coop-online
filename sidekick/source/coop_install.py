"""Install a game's co-op build from its profile (docs/coop-lab.md, section b).

Reuses the verified machinery: HTTPS-only download with a size limit, SHA-256 of the
archive and of the executable, staged extraction, `installed.json` switched last, the
previous version kept, local saves/config carried forward. A registered custom build
(`game-path`, "choose native build") always wins. Never raises into the UI: every path
returns a result dict.
"""
import hashlib
from pathlib import Path
import sys

from update_core import download
import profiles as profile_store

# result['status']
INSTALLED, UP_TO_DATE, SKIPPED, UNAVAILABLE, NEEDS_ROM, FAILED = (
    'installed', 'up-to-date', 'skipped', 'unavailable', 'needs-rom', 'failed')


def result(game, status, message, version=None):
    return {'game': game, 'status': status, 'message': message, 'version': version}


def verified_rom(library, profile):
    """True when the player's ROM for this game exists and matches a profile fingerprint."""
    rom = library.rom(profile['id'])
    allowed = profile['rom']['sha256']
    if not allowed or not rom.is_file():
        return False
    return hashlib.sha256(rom.read_bytes()).hexdigest() in allowed


def same_or_older(candidate, installed):
    from library import newer
    try:
        return not newer(candidate, installed)
    except ValueError:                      # profile versions need not follow our tag scheme
        return candidate == installed


class CoopInstaller:
    def __init__(self, library, profiles=None, fetch=download, platform=None, expansions=None, manifest_loader=None):
        self.library = library
        self.profiles = profiles if profiles is not None else profile_store.load_profiles()
        self.fetch = fetch
        self.os_key = profile_store.os_key(platform or sys.platform)
        self.expansions = expansions
        self.manifest_loader = manifest_loader        # (game_key) -> manifest; defaults to the channel catalog

    def manifest(self, profile):
        """The release manifest for this profile on this OS: version, url, sha256, exe_sha256, exe."""
        source = profile['coop_build']['source']
        info = profile['coop_build']['files'].get(self.os_key)
        if source['kind'] == 'channel':
            loader = self.manifest_loader or (lambda key: self.library.latest(key))
            manifest = dict(loader(source['game_key']))
        else:   # release-asset
            manifest = dict(version=source['tag'].lstrip('v'), sha256=info['sha256'], exe_sha256=info['exe_sha256'],
                            url=info.get('url') or f"https://github.com/{source['repo']}/releases/download/{source['tag']}/{source['asset']}")
        manifest['exe'] = info['exe']
        return manifest

    def install(self, game, progress=lambda text: None):
        try:
            return self._install(game, progress)
        except Exception as error:            # surfaced as text; nothing here may crash the client
            return result(game, FAILED, f'Co-op build not installed: {error}. Your current version was kept.')

    def _install(self, game, progress):
        profile = self.profiles.get(game)
        if not profile:
            return result(game, UNAVAILABLE, f'Unknown game: {game}.')
        if self.library.custom_executable(game):
            return result(game, SKIPPED, 'A custom native build is selected, so nothing was installed.')
        if not verified_rom(self.library, profile):
            return result(game, NEEDS_ROM, f"Add your own {profile['title']} ROM first; the co-op build installs once it verifies.")
        source = profile['coop_build']['source']
        info = profile['coop_build']['files'].get(self.os_key)
        if source['kind'] == 'manual':
            return result(game, UNAVAILABLE, f"{profile['title']} has no automatic download. "
                          + source.get('note', '') + ' Choose your build with game-path.')
        if info is None:
            return result(game, UNAVAILABLE, f"There is no {profile['title']} co-op build for this OS yet. Choose your own build with game-path.")
        if source['kind'] == 'catalog-package':
            return self._package(game, profile, source, progress)
        manifest = self.manifest(profile)
        current = self.library.current(game)
        if current and same_or_older(manifest['version'], current.name):
            return result(game, UP_TO_DATE, f'{profile["title"]} co-op build {current.name} is already installed.', current.name)
        archive = self.library.stage(manifest, progress, fetch=self.fetch, exe=manifest['exe'], game=game)
        self.library.installer(game).install(manifest, archive, exe=manifest['exe'])
        return result(game, INSTALLED, f'{profile["title"]} co-op build {manifest["version"]} installed.', manifest['version'])

    def _package(self, game, profile, source, progress):
        if self.expansions is None:
            return result(game, UNAVAILABLE, 'Sign in to download this co-op build.')
        wanted = [p for p in self.expansions.available(game) if p['packageId'] == source['package_id']]
        if not wanted:
            return result(game, UNAVAILABLE, 'This co-op build is not available to your account.')
        package = wanted[0]
        if self.expansions.status(game, package) == 'installed':
            return result(game, UP_TO_DATE, f"{package['name']} is already installed.", package['version'])
        self.expansions.install(game, package, lambda done, total: None, status=progress)
        return result(game, INSTALLED, f"{package['name']} installed.", package['version'])
