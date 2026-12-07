import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest
import requests

from modules.bootstrap import (
    ClientSetupError,
    ensure_client_application,
)


def make_client_archive() -> bytes:
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w') as client_zip:
        client_zip.writestr('index.html', '<div id="app"></div>')
        client_zip.writestr('prefix.json', '[]')
        client_zip.writestr('assets/index.js', 'console.log("client");')
        client_zip.writestr('apple-touch-icon.png', 'icon')
    return archive.getvalue()


class FakeResponse(requests.Response):
    def __init__(
        self,
        *,
        content: bytes = b'',
        text: str = '',
        json_data: Any = None,
    ) -> None:
        super().__init__()
        self._content = content or text.encode('utf-8')
        self.encoding = 'utf-8'
        self.status_code = 200
        self._json_data = json_data

    def json(self, **kwargs: Any) -> Any:
        _ = kwargs
        return self._json_data


class FakeSession(requests.Session):
    def __init__(self, responses: dict[str, FakeResponse]) -> None:
        super().__init__()
        self.responses = responses
        self.calls: list[str] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        _ = kwargs
        self.calls.append(url)
        return self.responses[url]


def release_asset(name: str, url: str) -> dict[str, str]:
    return {'name': name, 'browser_download_url': url}


def make_release_assets(version: str = '1.2.3') -> list[dict[str, str]]:
    archive_url = f'https://example.test/application-client-v{version}.zip'
    checksum_url = f'{archive_url}.sha256'
    return [
        release_asset(f'application-client-v{version}.zip', archive_url),
        release_asset(f'application-client-v{version}.zip.sha256', checksum_url),
    ]


def test_existing_client_skips_release_requests_and_preserves_user_data(
    tmp_path: Path,
) -> None:
    application_dir = tmp_path / 'application'
    assets_dir = application_dir / 'assets'
    assets_dir.mkdir(parents=True)
    (application_dir / 'index.html').write_text('index', encoding='utf-8')
    (application_dir / 'prefix.json').write_text('[]', encoding='utf-8')
    (assets_dir / 'index.js').write_text('bundle', encoding='utf-8')
    (application_dir / 'storage.json').write_text('{"saved": true}', encoding='utf-8')
    session = FakeSession({})

    result = ensure_client_application(application_dir, session=session)

    assert result == application_dir
    assert session.calls == []
    assert json.loads((application_dir / 'storage.json').read_text(encoding='utf-8')) == {
        'saved': True
    }


def test_missing_client_downloads_latest_client_release_only(
    tmp_path: Path,
) -> None:
    archive = make_client_archive()
    assets = make_release_assets()
    latest_assets = make_release_assets('1.10.0')
    releases = [
        {
            'tag_name': 'v99.0.0',
            'assets': [],
        },
        {
            'tag_name': 'client-v1.2.3',
            'assets': assets,
        },
        {
            'tag_name': 'client-v1.10.0',
            'assets': latest_assets,
        },
    ]
    archive_url = latest_assets[0]['browser_download_url']
    checksum_url = latest_assets[1]['browser_download_url']
    session = FakeSession(
        {
            'https://api.github.com/repos/TiwPhiraphan/manhuathai/releases?per_page=100':
                FakeResponse(json_data=releases),
            archive_url: FakeResponse(content=archive),
            checksum_url: FakeResponse(
                text=f"{hashlib.sha256(archive).hexdigest()}  application-client-v1.10.0.zip\n"
            ),
        }
    )
    application_dir = tmp_path / 'application'

    result = ensure_client_application(application_dir, session=session)

    assert result == application_dir
    assert (application_dir / 'index.html').is_file()
    assert (application_dir / 'prefix.json').is_file()
    assert (application_dir / 'assets' / 'index.js').is_file()
    assert json.loads((application_dir / 'storage.json').read_text(encoding='utf-8')) == {}
    assert session.calls == [
        'https://api.github.com/repos/TiwPhiraphan/manhuathai/releases?per_page=100',
        archive_url,
        checksum_url,
    ]


def test_client_install_preserves_existing_downloads(tmp_path: Path) -> None:
    archive = make_client_archive()
    assets = make_release_assets()
    archive_url = assets[0]['browser_download_url']
    checksum_url = assets[1]['browser_download_url']
    session = FakeSession(
        {
            'https://api.github.com/repos/TiwPhiraphan/manhuathai/releases?per_page=100':
                FakeResponse(json_data=[{'tag_name': 'client-v1.2.3', 'assets': assets}]),
            archive_url: FakeResponse(content=archive),
            checksum_url: FakeResponse(
                text=f"{hashlib.sha256(archive).hexdigest()}  application-client-1.2.3.zip"
            ),
        }
    )
    application_dir = tmp_path / 'application'
    image = application_dir / 'images' / 'local' / 'page.webp'
    image.parent.mkdir(parents=True)
    image.write_bytes(b'local image')
    storage_file = application_dir / 'storage.json'
    storage_file.write_text('{"local": true}', encoding='utf-8')

    ensure_client_application(application_dir, session=session)

    assert image.read_bytes() == b'local image'
    assert json.loads(storage_file.read_text(encoding='utf-8')) == {'local': True}


def test_client_install_rejects_invalid_checksum(tmp_path: Path) -> None:
    archive = make_client_archive()
    assets = make_release_assets()
    archive_url = assets[0]['browser_download_url']
    checksum_url = assets[1]['browser_download_url']
    session = FakeSession(
        {
            'https://api.github.com/repos/TiwPhiraphan/manhuathai/releases?per_page=100':
                FakeResponse(json_data=[{'tag_name': 'client-v1.2.3', 'assets': assets}]),
            archive_url: FakeResponse(content=archive),
            checksum_url: FakeResponse(text=f"{'0' * 64}  application-client-v1.2.3.zip"),
        }
    )
    application_dir = tmp_path / 'application'

    with pytest.raises(ClientSetupError, match='SHA-256 verification'):
        ensure_client_application(application_dir, session=session)

    assert not (application_dir / 'index.html').exists()


def test_client_install_rejects_archive_path_traversal(tmp_path: Path) -> None:
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w') as client_zip:
        client_zip.writestr('../outside.txt', 'unsafe')
    assets_archive = archive.getvalue()
    assets = make_release_assets()
    archive_url = assets[0]['browser_download_url']
    checksum_url = assets[1]['browser_download_url']
    session = FakeSession(
        {
            'https://api.github.com/repos/TiwPhiraphan/manhuathai/releases?per_page=100':
                FakeResponse(json_data=[{'tag_name': 'client-v1.2.3', 'assets': assets}]),
            archive_url: FakeResponse(content=assets_archive),
            checksum_url: FakeResponse(
                text=f"{hashlib.sha256(assets_archive).hexdigest()}  application-client-1.2.3.zip"
            ),
        }
    )
    application_dir = tmp_path / 'application'

    with pytest.raises(ClientSetupError, match='unsafe path'):
        ensure_client_application(application_dir, session=session)

    assert not (tmp_path / 'outside.txt').exists()
