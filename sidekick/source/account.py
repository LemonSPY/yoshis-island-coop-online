"""SplitSync account sign-up and sign-in for the launcher.

The site issues a 30-day bearer token at POST /api/client/login (and /signup). The token is
kept in the operating system's protected storage (Windows DPAPI, the macOS
Keychain, or the Secret Service on Linux) and never written to settings, logs or
URLs. The password is sent once and never stored.

Sign-in is required. Offline policy: the first sign-in needs the internet. After
that, a stored token that has not expired keeps the launcher usable when the
service can't be reached; a token the service rejects, or one past its expiry,
needs a fresh sign-in. This is a site account only: it is not the game's own
online device sign-in and is never passed to a game.
"""
import base64
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from library import APP_VERSION

SITE = os.environ.get('SPLITSYNC_SITE', 'https://splitsync-lemonspy.devinmarr.chatgpt.site').rstrip('/')
SIGNUP_URL = SITE + '/account'
PRIVACY_URL = SITE + '/privacy'
USER_AGENT = 'SplitSync/' + APP_VERSION
SERVICE = 'SplitSync'
AVATAR_LIMIT = 2 * 1024 * 1024


class AccountError(Exception):
    """A sign-in problem with a message the player can act on."""

    def __init__(self, message, kind, code=None, status=None):
        super().__init__(message)
        self.kind = kind          # credentials | rate_limited | offline | service | expired
        self.code = code          # the site's JSON error code, e.g. key_unavailable
        self.status = status      # HTTP status, when the site answered


# protected storage ────────────────────────────────────────────────────────

class TokenStore:
    def __init__(self, root):
        self.file = Path(root)/'account.token'      # Windows: DPAPI-encrypted blob

    @property
    def available(self):
        if os.name == 'nt':
            return True
        if sys.platform == 'darwin':
            return bool(shutil.which('security'))
        return bool(shutil.which('secret-tool'))

    def save(self, token):
        if os.name == 'nt':
            temp = self.file.with_suffix('.partial')
            temp.write_bytes(_dpapi(token.encode(), protect=True))
            os.replace(temp, self.file)
        elif sys.platform == 'darwin':
            # `security -i` reads the command from stdin, so the token never appears in argv.
            _run(['security', '-i'], f'add-generic-password -U -s {SERVICE} -a token -w {token}\n')
        else:
            _run(['secret-tool', 'store', '--label=SplitSync account', 'service', SERVICE, 'account', 'token'], token)

    def load(self):
        try:
            if os.name == 'nt':
                return _dpapi(self.file.read_bytes(), protect=False).decode() if self.file.is_file() else None
            if sys.platform == 'darwin':
                result = subprocess.run(['security', 'find-generic-password', '-s', SERVICE, '-a', 'token', '-w'],
                                        capture_output=True, text=True, timeout=15)
            else:
                result = subprocess.run(['secret-tool', 'lookup', 'service', SERVICE, 'account', 'token'],
                                        capture_output=True, text=True, timeout=15)
            return result.stdout.strip() or None if result.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    def clear(self):
        try:
            if os.name == 'nt':
                self.file.unlink(missing_ok=True)
            elif sys.platform == 'darwin':
                subprocess.run(['security', 'delete-generic-password', '-s', SERVICE, '-a', 'token'],
                               capture_output=True, timeout=15)
            else:
                subprocess.run(['secret-tool', 'clear', 'service', SERVICE, 'account', 'token'],
                               capture_output=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            pass


def _run(command, stdin):
    result = subprocess.run(command, input=stdin, capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise OSError('Could not save the sign-in to protected storage.')


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]
    source = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    output = Blob()
    crypt = ctypes.windll.crypt32
    call = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 0x1, ctypes.byref(output)):   # UI_FORBIDDEN
        raise OSError('Windows could not protect the sign-in token.')
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(output.pbData)


# service ──────────────────────────────────────────────────────────────────

def _image_type(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    return None


def _request(method, path, body=None, token=None, timeout=15, image=None):
    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    data = None
    if image is not None:
        data = image
        headers['Content-Type'] = _image_type(image)
    elif body is not None:
        data = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(SITE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read() or b'{}')
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read() or b'{}')
        except ValueError:
            detail = {}
        if error.code == 401:
            raise AccountError('Wrong email or password.' if path.endswith('/login')
                               else 'Your sign-in has ended. Sign in again.',
                               'credentials' if path.endswith('/login') else 'expired') from None
        if error.code == 429:
            minutes = max(1, round(int(detail.get('retryAfterSeconds') or 900) / 60))
            attempt = 'sign-up' if path.endswith('/signup') else 'sign-in'
            raise AccountError(f'Too many {attempt} attempts. Try again in {minutes} min.', 'rate_limited') from None
        raise AccountError(f'The SplitSync service has a problem right now (error {error.code}). '
                           'Try again in a few minutes.', 'service',
                           detail.get('error') or detail.get('code'), error.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AccountError("Can't reach SplitSync. Check your internet connection.", 'offline') from None


def _raw(method, path, body=None, timeout=15):
    """(status, json) without turning HTTP errors into exceptions; for the browser sign-in poll."""
    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json', 'Content-Type': 'application/json'}
    request = urllib.request.Request(SITE + path, data=json.dumps(body or {}).encode(), headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b'{}')
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read() or b'{}')
        except ValueError:
            return error.code, {}
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AccountError("Can't reach SplitSync. Check your internet connection.", 'offline') from None


class Account:
    def __init__(self, library):
        self.library = library
        self.store = TokenStore(library.root)
        self.token = None
        self.offline = False

    @property
    def info(self):
        return self.library.settings.get('account') or {}

    @property
    def email(self):
        return self.info.get('email')

    @property
    def signed_in(self):
        """True when the launcher may be used: a stored, unexpired token."""
        return bool(self.info and self.info.get('expires_at', 0) > time.time() and self._token())

    def _token(self):
        if self.token is None:
            self.token = self.store.load()
        return self.token

    def login(self, email, password):
        email = (email or '').strip()
        if '@' not in email or not password:
            raise AccountError('Enter your email and password.', 'credentials')
        result = _request('POST', '/api/client/login', dict(email=email, password=password, deviceName=self.device_name()))
        return self._keep(result, email)

    def signup(self, email, password, age_confirmed):
        """Create a site account and sign in with it. Returns the email."""
        email = (email or '').strip()
        invalid = 'Use a valid email and a password of 12 to 128 characters.'
        if '@' not in email or not 12 <= len(password or '') <= 128:
            raise AccountError(invalid, 'credentials')
        if not age_confirmed:
            raise AccountError("Confirm that you're 13 or older.", 'credentials')
        try:
            result = _request('POST', '/api/client/signup', dict(email=email, password=password,
                                                                 deviceName=self.device_name(), ageConfirmed=True))
        except AccountError as error:
            if error.code == 'email_registered':
                raise AccountError('That email already has an account. Log in instead.', 'credentials',
                                   error.code, error.status) from None
            if error.code == 'invalid_signup':
                raise AccountError(invalid, 'credentials', error.code, error.status) from None
            raise
        return self._keep(result, email)

    @staticmethod
    def device_name():
        return f'SplitSync on {platform.node() or "this computer"}'[:80]

    def browser_login(self, show_code, cancelled=lambda: False, open_url=None):
        """Sign in by approving a short code in the browser (site device flow).

        show_code(user_code, url) is called once the code exists. Returns the email.
        """
        status, start = _raw('POST', '/api/client/device/start', {'deviceName': self.device_name()})
        if status == 429:
            raise AccountError('Too many sign-in attempts. Try again in a few minutes.', 'rate_limited')
        code, user_code, url = start.get('deviceCode'), start.get('userCode'), start.get('verificationUrl')
        if status not in (200, 201) or not code or not user_code or not isinstance(url, str) \
                or not url.startswith(SITE + '/'):
            raise AccountError('The SplitSync service sent an unexpected reply. Try again later.', 'service')
        show_code(user_code, url)
        if open_url is None:
            import webbrowser
            open_url = webbrowser.open
        open_url(url)
        interval = max(1, int(start.get('intervalSeconds') or 5))
        deadline = time.time() + 600
        while True:
            wait_until = time.time() + interval
            while time.time() < wait_until:
                if cancelled():
                    raise AccountError('Sign-in cancelled.', 'cancelled')
                time.sleep(0.2)
            if time.time() > deadline:
                raise AccountError('The sign-in code expired. Try again.', 'expired')
            status, reply = _raw('POST', '/api/client/device/poll', {'deviceCode': code})
            error = reply.get('error')
            if status == 200:
                return self._keep(reply, (reply.get('user') or {}).get('email', ''))
            if status == 202 or error == 'authorization_pending':
                continue
            if status == 429 or error == 'slow_down':
                interval = max(interval + 5, int(reply.get('intervalSeconds') or 0))
                continue
            if status == 403 or error == 'access_denied':
                raise AccountError('Sign-in was denied in the browser.', 'credentials')
            if error == 'expired_token':
                raise AccountError('The sign-in code expired. Try again.', 'expired')
            raise AccountError(f'The SplitSync service has a problem right now (error {status}). '
                               'Try again in a few minutes.', 'service', error, status)

    def _keep(self, result, email):
        token, expires = result.get('token'), result.get('expiresAt') or 0
        if isinstance(expires, str) and not expires.isdigit():
            from datetime import datetime
            try:
                expires = datetime.fromisoformat(expires.replace('Z', '+00:00')).timestamp()
            except ValueError:
                expires = 0
        expires = int(float(expires))
        if expires > 10**11:            # milliseconds
            expires //= 1000
        if not token or expires <= time.time():
            raise AccountError('The SplitSync service sent an unexpected reply. Try again later.', 'service')
        if self.store.available:
            self.store.save(token)
        # Without protected storage (Linux with no Secret Service) the sign-in lasts until the app closes.
        self.token = token
        self.offline = False
        self.avatar_file.unlink(missing_ok=True)        # may belong to the account signed in before
        user = result.get('user') or {}
        self.library.settings['account'] = dict(email=user.get('email', email), id=user.get('id'), expires_at=expires)
        self.library.save_settings()
        return self.email

    def verify(self):
        """Check the stored token with the service. Offline keeps the session;
        a rejected token signs out. Returns True when still signed in."""
        if not self.signed_in:
            return False
        try:
            user = _request('GET', '/api/client/me', token=self._token()).get('user') or {}
        except AccountError as error:
            if error.kind == 'expired':
                self.forget()
                return False
            self.offline = error.kind in ('offline', 'service')
            return True
        self.offline = False
        if user.get('email') and user['email'] != self.email:
            self.library.settings['account']['email'] = user['email']
            self.library.save_settings()
        self._keep_profile(user)
        return True

    # profile ──────────────────────────────────────────────────────────────

    @property
    def avatar_file(self):
        return Path(self.library.root)/'account.avatar'     # a data: URL, so the UI works offline

    def avatar_data(self):
        try:
            return self.avatar_file.read_text(encoding='ascii')
        except (OSError, ValueError):
            return ''

    def _signed_in_token(self):
        if not self.signed_in:
            raise AccountError('Sign in to your SplitSync account first.', 'expired')
        return self._token()

    def username_available(self, username):
        """(available, message) for a username; the site decides what is allowed."""
        name = self.clean_username(username)
        if not name:
            return False, 'Enter a username.'
        reply = _request('GET', '/api/client/username-available?' + urllib.parse.urlencode({'u': name}),
                         token=self._signed_in_token(), timeout=6)
        if reply.get('available'):
            return True, f'@{name} is available.'
        reason = str(reply.get('reason') or 'taken')
        return False, "That username isn't allowed." if 'invalid' in reason else 'That username is taken.'

    @staticmethod
    def clean_username(value):
        return (value or '').strip().lstrip('@').lower()

    def update_profile(self, display_name='', username=''):
        """Save the fields that are filled in; empty ones are left as they are."""
        changes = {key: value for key, value in (('displayName', (display_name or '').strip()),
                                                 ('username', self.clean_username(username))) if value}
        if not changes:
            return
        try:
            reply = _request('PATCH', '/api/client/me', changes, token=self._signed_in_token())
        except AccountError as error:
            if error.code == 'username_taken':
                raise AccountError('That username is taken.', 'credentials', error.code, error.status) from None
            if error.status == 400:
                raise AccountError("That name or username isn't allowed. Try another.", 'credentials',
                                   error.code, error.status) from None
            raise
        self._keep_profile(reply.get('user') or {})

    def set_avatar(self, image):
        if len(image) > AVATAR_LIMIT or not _image_type(image):
            raise AccountError('Pick a PNG, JPEG or WebP picture under 2 MB.', 'credentials')
        try:
            reply = _request('PUT', '/api/client/me/avatar', token=self._signed_in_token(), timeout=30, image=image)
        except AccountError as error:
            if error.status in (400, 413, 415):
                raise AccountError("The site couldn't use that picture. Try another one.", 'credentials',
                                   error.code, error.status) from None
            raise
        self.avatar_file.unlink(missing_ok=True)
        self._keep_profile({'avatarUrl': reply.get('avatarUrl')})

    def _keep_profile(self, user):
        info = self.library.settings.get('account')
        if not info:
            return
        changed = False
        for key in ('displayName', 'username', 'avatarUrl'):
            if key in user and info.get(key) != user[key]:
                info[key] = user[key]
                changed = True
                if key == 'avatarUrl':
                    self.avatar_file.unlink(missing_ok=True)
        if changed:
            self.library.save_settings()
        if info.get('avatarUrl') and not self.avatar_file.is_file():
            self._cache_avatar(info['avatarUrl'])

    def _cache_avatar(self, url):
        """Best effort: a missing picture only means the built-in avatar shows."""
        url = urllib.parse.urljoin(SITE + '/', str(url))
        if not url.startswith(SITE + '/'):
            return
        try:
            request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(request, timeout=10) as response:
                image = response.read(AVATAR_LIMIT + 1)
            kind = _image_type(image)
            if kind and len(image) <= AVATAR_LIMIT:
                self.avatar_file.write_text(f'data:{kind};base64,' + base64.b64encode(image).decode(),
                                            encoding='ascii')
        except (OSError, ValueError):
            pass

    def logout(self):
        token = self._token()
        if token:
            try:
                _request('POST', '/api/client/logout', token=token)
            except AccountError:
                pass            # still sign out locally; the token expires on its own
        self.forget()

    def forget(self):
        self.store.clear()
        self.token = None
        self.avatar_file.unlink(missing_ok=True)
        self.library.settings.pop('account', None)
        self.library.save_settings()

    def describe(self):
        if not self.signed_in:
            return 'Not signed in.'
        days = max(0, int((self.info['expires_at'] - time.time()) // 86400))
        note = ' (offline: using your saved sign-in)' if self.offline else ''
        return f'Signed in as {self.email}; sign-in renews in {days} days{note}.'
