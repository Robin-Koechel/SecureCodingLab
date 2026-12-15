# tests/test_receipts.py
# Receipt storage: no archives, no client-controlled paths (Task 7, SECURITY.md
# R-20). The attack evidence is in docs/lab7.md.
import io
import re
import tarfile

import pytest

pytestmark = pytest.mark.security

PNG = b"\x89PNG\r\n\x1a\ndata"
JPEG = b"\xff\xd8\xff\xe0data"
PDF = b"%PDF-1.7\ndata"


def upload(client, filename, content):
    return client.post(
        "/api/groups/1/receipt", files={"file": (filename, content, "image/png")}
    )


def files_below(path):
    return sorted(
        p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()
    )


def make_tar(first_member):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name in (first_member, "../grouppay-tarslip-proof"):
            info = tarfile.TarInfo(name)
            info.size = 2
            tar.addfile(info, io.BytesIO(b"hi"))
    return buffer.getvalue()


@pytest.mark.parametrize("filename", ["receipt.tar", "receipt.pdf"])
@pytest.mark.parametrize(
    "first_member",
    [
        "receipt.txt",
        "%PDF-receipt.txt",  # a tar starts with this name, so it looks like a PDF
    ],
)
def test_archive_rejected_and_not_unpacked(client, tmp_path, filename, first_member):
    before = files_below(tmp_path)
    assert upload(client, filename, make_tar(first_member)).status_code == 422
    assert files_below(tmp_path) == before


@pytest.mark.parametrize(
    "filename",
    [
        "../grouppay-traversal-proof",
        "../../../../../../tmp/grouppay-traversal-proof",
        "/tmp/grouppay-traversal-proof",
        "..\\grouppay-traversal-proof",
        "receipt.html",
        "receipt.tar",
        ".htaccess",
    ],
)
def test_client_filename_never_used(client, tmp_path, filename):
    before = files_below(tmp_path)
    r = upload(client, filename, PNG)
    assert r.status_code == 200
    stored = r.json()["stored"]
    assert re.fullmatch(r"[0-9a-f]{32}\.png", stored)
    assert files_below(tmp_path) == sorted([*before, f"uploads/{stored}"])


@pytest.mark.parametrize(
    ("content", "extension"), [(PNG, "png"), (JPEG, "jpg"), (PDF, "pdf")]
)
def test_extension_comes_from_content(client, tmp_path, content, extension):
    stored = upload(client, "receipt.exe", content).json()["stored"]
    assert stored.endswith(f".{extension}")
    assert (tmp_path / "uploads" / stored).read_bytes() == content


def test_same_filename_does_not_overwrite(client, tmp_path):
    first = upload(client, "receipt.png", PNG).json()["stored"]
    second = upload(client, "receipt.png", PNG + b"2").json()["stored"]
    assert first != second
    assert (tmp_path / "uploads" / first).read_bytes() == PNG
