"""Standalone, consent-gated HTTP/HTTPS file transfer (not HLS/DASH).

A completed range is durable only after all its bytes are flushed; incomplete
ranges are re-fetched after a crash. Never claim a byte-level resume for a
non-range server. No shell, browser-cookie access or silent interception.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

CHUNK = 128 * 1024
MAX_CONNECTIONS = 8
DEFAULT_PER_HOST = 4
MIN_SEGMENT = 1024 * 1024
MAX_REDIRECTS = 5
MAX_BYTES = 128 * 1024 * 1024 * 1024
USER_AGENT = "Kapcatch/0.4 (explicit file download)"
CONTENT_RANGE = re.compile(r"^bytes (\d+)-(\d+)/(\d+)$")


class DownloadCancelled(Exception):
    pass


class RangeRejected(Exception):
    pass


def validate_public_url(url, *, allow_private=False):
    if not isinstance(url, str) or len(url) > 4096:
        raise ValueError("Geçerli HTTP/HTTPS dosya bağlantısı girin")
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Yalnızca HTTP/HTTPS bağlantıları desteklenir")
        host = parsed.hostname
        if not allow_private:
            # Identify literal loopback/private addresses before enforcing the
            # public-port policy. An ephemeral test port must not conceal the
            # underlying private-network refusal.
            if host.lower() in ("localhost", "localhost.localdomain"):
                raise ValueError("Yerel adresler indirilemez")
            try:
                literal = ipaddress.ip_address(host.split("%", 1)[0])
            except ValueError:
                literal = None
            if literal is not None and not literal.is_global:
                raise ValueError("Özel/yerel ağ adreslerine indirme yapılamaz")
            if parsed.port not in (None, 80, 443):
                raise ValueError("Standart olmayan ağ portu engellendi")
            addresses = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80),
                                           type=socket.SOCK_STREAM)
            if not addresses:
                raise ValueError("Kaynak sunucu çözümlenemedi")
            for record in addresses:
                address = ipaddress.ip_address(record[4][0].split("%")[0])
                if not address.is_global:
                    raise ValueError("Özel/yerel ağ adreslerine indirme yapılamaz")
    except (ValueError, OSError, socket.gaierror) as error:
        if isinstance(error, ValueError):
            raise
        raise ValueError("Dosya sunucusuna güvenli bağlantı kurulamıyor") from error
    return url


class GuardedRedirects(HTTPRedirectHandler):
    def __init__(self, allow_private=False):
        self.allow_private = allow_private
        self.redirect_count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.redirect_count += 1
        if self.redirect_count > MAX_REDIRECTS:
            raise ValueError("Çok fazla HTTP yönlendirmesi")
        validate_public_url(newurl, allow_private=self.allow_private)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def opener(allow_private=False):
    # Do not allow environment proxy settings to redirect user downloads to
    # an unvalidated proxy host.
    return build_opener(ProxyHandler({}), GuardedRedirects(allow_private))


def _request(transport, url, *, headers=None):
    return transport.open(Request(url, headers={
        "User-Agent": USER_AGENT, "Accept-Encoding": "identity", **(headers or {})
    }), timeout=20)


def probe(url, *, allow_private=False, transport=None):
    validate_public_url(url, allow_private=allow_private)
    transport = transport or opener(allow_private)
    with _request(transport, url, headers={"Range": "bytes=0-0"}) as response:
        code = response.status
        content_encoding = response.headers.get("Content-Encoding", "identity").lower()
        if content_encoding not in ("identity", ""):
            raise ValueError("Sunucu sıkıştırılmış dosya aktarıyor; aralıklar güvenli doğrulanamaz")
        match = CONTENT_RANGE.fullmatch(response.headers.get("Content-Range", "").strip())
        ranged = code == 206 and match is not None and (int(match.group(1)),int(match.group(2))) == (0,0)
        if code == 206 and not ranged:
            raise RangeRejected("Sunucu bozuk HTTP Content-Range döndürdü")
        if code not in (200,206):
            raise ValueError("Sunucu dosya isteğini kabul etmedi")
        size = int(match.group(3)) if ranged else (
            int(response.headers["Content-Length"]) if response.headers.get("Content-Length","").isdigit()
            else None)
        if size is not None and (size < 1 or size > MAX_BYTES):
            raise ValueError("Sunucu dosya boyutu güvenli sınır dışında")
        return {
            "size":size, "ranges":ranged,
            "etag":response.headers.get("ETag"),
            "last_modified":response.headers.get("Last-Modified"),
        }


def _atomic_json(path, data):
    temp=path.with_name(path.name+".new")
    try:
        with temp.open("w",encoding="utf-8") as stream:
            json.dump(data,stream,ensure_ascii=False,sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def _segments(size, connections):
    length=(size+connections-1)//connections
    return [(i*length,min(size-1,(i+1)*length-1))
            for i in range(connections) if i*length<size]


def download_file(url, destination, *, user_confirmed=False, connections=4,
                  expected_sha256=None, cancel=None, progress=None,
                  allow_private=False, transport=None, per_host_limit=DEFAULT_PER_HOST):
    """Download to destination; return verified file metadata.

    Inject allow_private=True only from local loopback-server tests. The public
    app must never expose that setting via the API.
    """
    if user_confirmed is not True:
        raise ValueError("İndir onayı gerekli")
    if type(connections) is not int or not 1 <= connections <= MAX_CONNECTIONS:
        raise ValueError("Bağlantı sayısı 1–8 arasında olmalı")
    if type(per_host_limit) is not int or not 1 <= per_host_limit <= 8:
        raise ValueError("Sunucu bağlantı sınırı geçersiz")
    if expected_sha256 is not None and (
        not isinstance(expected_sha256,str) or not re.fullmatch(r"[a-fA-F0-9]{64}",expected_sha256)
    ):
        raise ValueError("SHA-256 değeri geçersiz")
    validate_public_url(url,allow_private=allow_private)
    target=Path(destination)
    if not target.parent.is_dir() or target.is_symlink() or target.name in ("", ".", ".."):
        raise ValueError("Geçerli kayıt dosyası yolu seçin")
    partial=target.with_name(target.name+".kapcatch.part")
    state_path=target.with_name(target.name+".kapcatch.resume.json")
    # A stale junction/symlink at a sidecar path must never redirect writes
    # outside the user-selected output folder.
    if partial.is_symlink() or state_path.is_symlink():
        raise ValueError("Geçici indirme dosyası güvenli değil: sembolik bağlantı bulundu")
    cancel=cancel or threading.Event()
    if target.exists():
        raise FileExistsError("Hedef dosya zaten bulunuyor; üzerine yazılmayacak")
    metadata=probe(url,allow_private=allow_private,transport=transport)
    size=metadata["size"]
    count=min(connections,per_host_limit,max(1,size//MIN_SEGMENT) if size is not None else 1)
    if not metadata["ranges"] or size is None:
        count=1
    parts=_segments(size,count) if metadata["ranges"] and size is not None else []
    identity={"url":url,"size":size,"etag":metadata["etag"],
              "last_modified":metadata["last_modified"],"segments":parts}
    # Only trust durable segments when at least one server validator is present.
    # RFC weak ETags cannot prove byte-for-byte identity for If-Range.
    strong_etag = identity["etag"] if (
        isinstance(identity["etag"], str)
        and not identity["etag"].strip().startswith("W/")
    ) else None
    verified_identity=bool(strong_etag or identity["last_modified"])
    completed=set()
    segment_hashes = {}
    if metadata["ranges"] and verified_identity and partial.exists() and state_path.exists():
        try:
            saved=json.loads(state_path.read_text(encoding="utf-8"))
            if all(saved.get(k)==v for k,v in identity.items() if k!="segments") \
                and [list(segment) for segment in parts]==saved.get("segments") \
                and partial.stat().st_size==size:
                # Never reuse a segment whose durable bytes cannot be
                # authenticated. Legacy snapshots without segment hashes
                # intentionally re-download the uncertain ranges.
                stored_hashes = saved.get("segment_sha256", {})
                if isinstance(stored_hashes, dict):
                    with partial.open("rb") as stream:
                        for i in saved.get("completed", []):
                            if type(i) is not int or not 0<=i<len(parts):
                                continue
                            digest = stored_hashes.get(str(i))
                            if not isinstance(digest, str) or not re.fullmatch(
                                r"[0-9a-f]{64}", digest
                            ):
                                continue
                            first, last = parts[i]
                            stream.seek(first)
                            hasher = hashlib.sha256()
                            remaining = last - first + 1
                            while remaining:
                                block = stream.read(min(CHUNK, remaining))
                                if not block:
                                    break
                                hasher.update(block)
                                remaining -= len(block)
                            if remaining == 0 and hasher.hexdigest() == digest:
                                completed.add(i)
                                segment_hashes[i] = digest
        except (OSError,ValueError,TypeError):
            completed=set()
    if not completed:
        # Prevent invalid old fragments from being reused.
        state_path.unlink(missing_ok=True)
        with partial.open("wb") as stream:
            if parts:
                stream.truncate(size)
    lock=threading.Lock()
    done_bytes=sum(parts[i][1]-parts[i][0]+1 for i in completed)
    started = time.monotonic()
    def publish(n):
        nonlocal done_bytes
        with lock:
            done_bytes += n
            current=done_bytes
        if progress:
            elapsed=max(time.monotonic()-started,0.01)
            rate=max(0,(current-resumed_bytes)/elapsed)
            eta=(size-current)/rate if size is not None and rate>0 else None
            progress({"phase":"downloading","bytes_received":current,
                      "total_bytes":size,"progress":(current*100/size) if size else None,
                      "speed":f"{rate/1048576:.2f} MiB/s" if rate>0 else None,
                      "eta":f"{eta:.0f} sn" if eta is not None else None})
    resumed_bytes = done_bytes
    if completed and progress:
        progress({"phase":"downloading","bytes_received":done_bytes,
                  "total_bytes":size,"progress":done_bytes*100/size})
    transport=transport or opener(allow_private)
    def fetch_part(index):
        first,last=parts[index]
        limit=last-first+1
        headers={"Range":f"bytes={first}-{last}"}
        if metadata["etag"] and not str(metadata["etag"]).startswith("W/"):
            headers["If-Range"]=metadata["etag"]
        elif metadata["last_modified"]:
            headers["If-Range"]=metadata["last_modified"]
        for attempt in range(3):
            if cancel.is_set():
                raise DownloadCancelled("Kullanıcı indirmeyi iptal etti")
            received=0
            try:
                # Each worker owns a separate file handle/offset; no shared seek.
                with _request(transport,url,headers=headers) as response:
                    match=CONTENT_RANGE.fullmatch(response.headers.get("Content-Range","").strip())
                    if response.status!=206 or not match or (
                        int(match.group(1)),int(match.group(2)),int(match.group(3))
                    )!=(first,last,size):
                        raise RangeRejected("Sunucu aralık içeriğini değiştirdi")
                    segment_digest = hashlib.sha256()
                    with partial.open("r+b") as output:
                        output.seek(first)
                        while received<limit:
                            if cancel.is_set():
                                raise DownloadCancelled("İndirme durduruldu")
                            block=response.read(min(CHUNK,limit-received))
                            if not block:
                                raise IOError("İndirilen parça eksik kaldı")
                            output.write(block)
                            segment_digest.update(block)
                            received+=len(block)
                        output.flush()
                        os.fsync(output.fileno())
                with lock:
                    # Write the segment digest in the same atomic checkpoint
                    # as completion; a crash cannot certify unwritten bytes.
                    segment_hashes[index] = segment_digest.hexdigest()
                    completed.add(index)
                    _atomic_json(state_path,{**identity,"segments":[list(x) for x in parts],
                                            "completed":sorted(completed),
                                            "segment_sha256":{str(i):segment_hashes[i]
                                                              for i in sorted(completed)}})
                publish(limit)
                return
            except (DownloadCancelled,RangeRejected):
                raise
            except (OSError,TimeoutError):
                if attempt==2:
                    raise
                time.sleep(min(2**attempt,2))
    try:
        if parts:
            try:
                with ThreadPoolExecutor(max_workers=count) as executor:
                    futures=[executor.submit(fetch_part,i) for i in range(len(parts))
                             if i not in completed]
                    for future in as_completed(futures):
                        future.result()
            except RangeRejected:
                # Range support was revoked mid-transfer; never merge mixed bytes.
                state_path.unlink(missing_ok=True)
                with partial.open("wb"):
                    pass
                parts=[]
        if not parts:
            with _request(transport,url) as response:
                if response.status!=200:
                    raise ValueError("Sunucu standart indirmeye izin vermedi")
                received=0
                with partial.open("wb") as output:
                    while True:
                        if cancel.is_set():
                            raise DownloadCancelled("İndirme durduruldu")
                        chunk=response.read(CHUNK)
                        if not chunk:
                            break
                        output.write(chunk)
                        received+=len(chunk)
                        if received>MAX_BYTES:
                            raise ValueError("Dosya boyutu güvenli sınırı aşıyor")
                        publish(len(chunk))
                    output.flush()
                    os.fsync(output.fileno())
                if size is not None and received!=size:
                    raise IOError("İndirilen dosya boyutu beklenenden farklı")
        if cancel.is_set():
            raise DownloadCancelled("İndirme durduruldu")
        actual=partial.stat().st_size
        if actual==0 or (size is not None and actual!=size):
            raise IOError("Dosya boyutu doğrulanamadı")
        digest=hashlib.sha256()
        with partial.open("rb") as data:
            while block:=data.read(1024*1024):
                digest.update(block)
        hexdigest=digest.hexdigest()
        if expected_sha256 and hexdigest.lower()!=expected_sha256.lower():
            raise ValueError("SHA-256 uyuşmazlığı; dosya tamamlanmış sayılmadı")
        if target.exists():
            raise FileExistsError("Hedef dosya işlem sırasında oluştu; üzerine yazılmayacak")
        if partial.is_symlink() or target.is_symlink():
            raise ValueError("Tamamlanacak dosya yolu güvenli değil")
        os.replace(partial,target)
        state_path.unlink(missing_ok=True)
        return {"success":True,"output_file":str(target),"bytes_received":actual,
                "total_bytes":actual,"sha256":hexdigest,
                "resumed_bytes":resumed_bytes if verified_identity else 0}
    except Exception:
        # Deliberately retain partial and validator state for an explicit retry.
        raise
