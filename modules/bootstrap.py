import hashlib
import json
import re
import shutil
import stat
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import requests

from .paths import get_base_dir


GITHUB_RELEASES_URL = (
    'https://api.github.com/repos/TiwPhiraphan/manhuathai/releases?per_page=100'
)
GITHUB_HEADERS = {
    'Accept': 'application/vnd.github+json',
    'User-Agent': 'manga-dl',
}
CLIENT_TAG_PATTERN = re.compile(r'^client-v(\d+)\.(\d+)\.(\d+)$')
MAX_ARCHIVE_SIZE = 50 * 1024 * 1024
MAX_EXTRACTED_SIZE = 200 * 1024 * 1024
CLIENT_FILES = {'index.html', 'prefix.json', 'favicon.ico', 'apple-touch-icon.png'}


class ClientSetupError(RuntimeError):
    pass


def _client_is_ready(application_dir: Path) -> bool:
    index_file = application_dir / 'index.html'
    prefix_file = application_dir / 'prefix.json'
    assets_dir = application_dir / 'assets'
    if not index_file.is_file() or not prefix_file.is_file() or not assets_dir.is_dir():
        return False
    if not any(assets_dir.glob('*.js')):
        return False
    try:
        prefix_data = json.loads(prefix_file.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    return isinstance(prefix_data, list)


def _iter_releases(session: requests.Session) -> list[dict[str, Any]]:
    releases: list[dict[str, Any]] = []
    url: str | None = GITHUB_RELEASES_URL
    while url:
        response = session.get(url, headers=GITHUB_HEADERS, timeout=(10, 30))
        response.raise_for_status()
        page = response.json()
        if not isinstance(page, list) or not all(isinstance(item, dict) for item in page):
            raise ClientSetupError('GitHub returned an invalid release list.')
        releases.extend(page)
        url = response.links.get('next', {}).get('url')
    return releases


def _latest_client_assets(
    session: requests.Session,
) -> tuple[str, str]:
    candidates: list[tuple[tuple[int, int, int], str, str]] = []
    for release in _iter_releases(session):
        if release.get('draft') or release.get('prerelease'):
            continue
        tag = release.get('tag_name')
        if not isinstance(tag, str):
            continue
        match = CLIENT_TAG_PATTERN.fullmatch(tag)
        if not match:
            continue
        version = (
            int(match.group(1)),
            int(match.group(2)),
            int(match.group(3)),
        )
        assets = release.get('assets', [])
        if not isinstance(assets, list) or not all(
            isinstance(asset, dict) for asset in assets
        ):
            continue
        archive_name = (
            f'application-client-v{match.group(1)}.'
            f'{match.group(2)}.{match.group(3)}.zip'
        )
        archive = next(
            (asset for asset in assets if asset.get('name') == archive_name),
            None,
        )
        checksum = next(
            (asset for asset in assets if asset.get('name') == f'{archive_name}.sha256'),
            None,
        )
        archive_url = archive.get('browser_download_url') if archive else None
        checksum_url = checksum.get('browser_download_url') if checksum else None
        if isinstance(archive_url, str) and isinstance(checksum_url, str):
            candidates.append((version, archive_url, checksum_url))
    if not candidates:
        raise ClientSetupError(
            'No published client release was found. Check the client-v* GitHub releases.'
        )
    _, archive_url, checksum_url = max(candidates, key=lambda candidate: candidate[0])
    return archive_url, checksum_url


def _download_verified_archive(
    session: requests.Session,
    archive_url: str,
    checksum_url: str,
) -> bytes:
    archive_response = session.get(
        archive_url,
        headers=GITHUB_HEADERS,
        timeout=(10, 60),
    )
    archive_response.raise_for_status()
    archive = archive_response.content
    if len(archive) > MAX_ARCHIVE_SIZE:
        raise ClientSetupError('The client archive exceeds the allowed size.')

    checksum_response = session.get(
        checksum_url,
        headers=GITHUB_HEADERS,
        timeout=(10, 30),
    )
    checksum_response.raise_for_status()
    checksum_parts = checksum_response.text.strip().split(maxsplit=1)
    if not checksum_parts or not re.fullmatch(r'[0-9a-f]{64}', checksum_parts[0].lower()):
        raise ClientSetupError('The client release has an invalid SHA-256 checksum.')
    expected_hash = checksum_parts[0].lower()
    actual_hash = hashlib.sha256(archive).hexdigest()
    if actual_hash != expected_hash:
        raise ClientSetupError('The downloaded client failed SHA-256 verification.')
    return archive


def _safe_archive_path(filename: str, destination: Path) -> Path:
    if '\\' in filename:
        raise ClientSetupError('The client archive contains an unsafe path.')
    relative = PurePosixPath(filename)
    if relative.is_absolute() or PureWindowsPath(filename).drive:
        raise ClientSetupError('The client archive contains an unsafe path.')
    parts = tuple(part for part in relative.parts if part not in ('', '.'))
    if not parts or '..' in parts:
        raise ClientSetupError('The client archive contains an unsafe path.')
    if parts[0] != 'assets' and (
        len(parts) != 1 or parts[0] not in CLIENT_FILES
    ):
        raise ClientSetupError('The client archive contains an unexpected file.')
    output = destination.joinpath(*parts)
    if not output.resolve().is_relative_to(destination.resolve()):
        raise ClientSetupError('The client archive contains an unsafe path.')
    return output


def _extract_client_archive(archive_data: bytes, destination: Path) -> None:
    try:
        with zipfile.ZipFile(BytesIO(archive_data)) as archive:
            entries = archive.infolist()
            if sum(entry.file_size for entry in entries) > MAX_EXTRACTED_SIZE:
                raise ClientSetupError('The client archive expands beyond the allowed size.')
            for entry in entries:
                output = _safe_archive_path(entry.filename, destination)
                parts = PurePosixPath(entry.filename).parts
                if not entry.is_dir() and parts == ('assets',):
                    raise ClientSetupError('The client archive contains an invalid assets path.')
                mode = entry.external_attr >> 16
                if stat.S_ISLNK(mode):
                    raise ClientSetupError('The client archive contains a symbolic link.')
                if entry.is_dir():
                    output.mkdir(parents=True, exist_ok=True)
                    continue
                output.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, output.open('wb') as target:
                    shutil.copyfileobj(source, target)
    except ClientSetupError:
        raise
    except (zipfile.BadZipFile, RuntimeError) as error:
        raise ClientSetupError('The downloaded client archive is not a valid ZIP file.') from error


def _validate_extracted_client(application_dir: Path) -> None:
    if not _client_is_ready(application_dir):
        raise ClientSetupError(
            'The client archive is missing a valid index.html, prefix.json, or JavaScript bundle.'
        )


def _install_client_files(staged_dir: Path, application_dir: Path) -> None:
    application_dir.mkdir(parents=True, exist_ok=True)
    for filename in CLIENT_FILES:
        source = staged_dir / filename
        if source.is_file():
            shutil.copy2(source, application_dir / filename)
    shutil.copytree(
        staged_dir / 'assets',
        application_dir / 'assets',
        dirs_exist_ok=True,
    )
    storage_file = application_dir / 'storage.json'
    if not storage_file.exists():
        storage_file.write_text('{}\n', encoding='utf-8')


def _download_and_install_client(
    application_dir: Path,
    session: requests.Session,
) -> None:
    try:
        archive_url, checksum_url = _latest_client_assets(session)
        archive_data = _download_verified_archive(session, archive_url, checksum_url)
        with tempfile.TemporaryDirectory(
            prefix='.manga-dl-client-',
            dir=application_dir.parent,
        ) as temporary_dir:
            staged_dir = Path(temporary_dir)
            _extract_client_archive(archive_data, staged_dir)
            _validate_extracted_client(staged_dir)
            _install_client_files(staged_dir, application_dir)
    except ClientSetupError:
        raise
    except (OSError, requests.RequestException, ValueError) as error:
        raise ClientSetupError(f'Could not install the client application: {error}') from error


def ensure_client_application(
    application_dir: Path | None = None,
    session: requests.Session | None = None,
) -> Path:
    target_dir = application_dir or get_base_dir() / 'application'
    if _client_is_ready(target_dir):
        storage_file = target_dir / 'storage.json'
        if not storage_file.exists():
            storage_file.write_text('{}\n', encoding='utf-8')
        return target_dir

    target_dir.parent.mkdir(parents=True, exist_ok=True)
    if session is None:
        with requests.Session() as session:
            _download_and_install_client(target_dir, session)
    else:
        _download_and_install_client(target_dir, session)
    return target_dir
