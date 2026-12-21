"""Read immutable GitHub snapshots or bounded ZIP uploads. Never run Git hooks."""
import base64
import io
import os
import re
import stat
from hashlib import sha256
from pathlib import PurePosixPath
from urllib.parse import quote, urlsplit
from zipfile import ZipFile
import httpx

LIMIT = 8_000_000


class SourceError(Exception):
    pass


def github(repo, ref):
    base = 'https://api.github.com/repos/' + repo.removeprefix('https://github.com/')
    headers = {'Accept':'application/vnd.github+json'}
    if os.getenv('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        response = client.get(base+'/commits/'+quote(ref, safe=''), headers=headers)
        response.raise_for_status()
        commit = response.json()['sha']
        if not re.fullmatch('[0-9a-f]{40}', commit):
            raise SourceError('Unexpected commit identifier.')
        response = client.get(base+'/zipball/'+commit, headers=headers)
        location = response.headers.get('location','')
        dest = urlsplit(location)
        if response.status_code != 302 or dest.scheme!='https' or dest.netloc!='codeload.github.com':
            raise SourceError('GitHub archive unavailable. Verify repository read access.')
        # Do not forward the API token to another origin.
        with client.stream('GET',location) as response:
            response.raise_for_status()
            raw = bytearray()
            for chunk in response.iter_bytes(65536):
                raw.extend(chunk)
                if len(raw)>LIMIT:
                    raise SourceError('GitHub archive exceeds 8 MB.')
    return bytes(raw), commit


def unpack(raw, github_root=False):
    if not raw or len(raw)>LIMIT:
        raise SourceError('Supply a nonempty ZIP under 8 MB.')
    files = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        infos=archive.infolist()
        if len(infos)>1800 or sum(x.file_size for x in infos)>24_000_000:
            raise SourceError('Limit is 1800 entries and 24 MB expanded.')
        for item in infos:
            name=item.filename
            path=PurePosixPath(name)
            if (not path.parts or path.is_absolute() or '..' in path.parts or '\\' in name
                    or any(ord(c)<32 for c in name) or len(name)>300
                    or stat.S_ISLNK(item.external_attr>>16) or item.flag_bits&1):
                raise SourceError('Invalid archive path, symlink or encrypted file.')
            if item.is_dir():
                continue
            if github_root:
                if len(path.parts)<2:
                    raise SourceError('Missing GitHub root folder.')
                path=PurePosixPath(*path.parts[1:])
            if any(part in {'.git','node_modules','__pycache__','.venv','__MACOSX'} for part in path.parts):
                continue
            if str(path) in files:
                raise SourceError('Duplicate file in archive.')
            files[str(path)] = archive.read(item)
    if not files:
        raise SourceError('No files to review.')
    return files


def snapshot(policy, submission):
    try:
        if submission.get('archive'):
            raw=base64.b64decode(submission['archive'], validate=True)
            return unpack(raw), 'zip:'+sha256(raw).hexdigest()
        if os.getenv('DEMO_ONLY')=='1':
            raise SourceError('Demo mode uses only uploaded ZIPs. Attach example.zip or use the persistent workspace.')
        raw,commit=github(policy['repo'], submission['ref'])
        return unpack(raw, True), commit
    except SourceError:
        raise
    except httpx.HTTPStatusError as exc:
        raise SourceError(f'GitHub returned {exc.response.status_code}. Check the ref, access and API quota.') from None
    except Exception:
        raise SourceError('Cannot read snapshot. Check the network, GitHub access or ZIP format.') from None
