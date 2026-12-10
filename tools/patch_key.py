"""Create the signing key for SplitSync code patches. Run this once, on your own computer.

    python tools/patch_key.py

Writes the PRIVATE key to splitsync-patch-key.txt in the current folder (readable
only by you) and prints the PUBLIC key. Then:

1. Store the private key as the GitHub Actions secret SPLITSYNC_PATCH_KEY:
       gh secret set SPLITSYNC_PATCH_KEY --repo LemonSPY/yoshis-island-coop-online < splitsync-patch-key.txt
   Keep a copy somewhere safe (a password manager), then delete the file.
   Never commit it, paste it in chat, or put it on the website.
2. Give Claude the PUBLIC key; it goes into sidekick/source/bootstrap.py
   (PUBLIC_KEY) and ships in the next full release. Only builds that carry it
   accept patches.

Anyone with the private key can push code to every SplitSync install, so treat it
like a password. If it leaks, make a new pair and ship a full release with the
new public key.
"""
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def main():
    target = Path('splitsync-patch-key.txt')
    if target.exists():
        raise SystemExit(f'{target} already exists; not overwriting it.')
    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption()).hex()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as out:
        out.write(private)
    print(f'Private key written to {target.resolve()} (keep it secret).')
    print('Public key (give this to Claude):')
    print(public)


if __name__ == '__main__':
    main()
