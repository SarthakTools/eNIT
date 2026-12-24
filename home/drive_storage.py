import json
import re
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.http import Http404, HttpResponse, StreamingHttpResponse

DRIVE_API_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_FOLDER_MIME_TYPE = "application/vnd.google-apps.folder"
FOLDER_CACHE_SECONDS = 600
FILE_CHUNK_SIZE = 64 * 1024


class DriveStorageError(Exception):
    pass


def is_enabled():
    return bool(
        getattr(settings, "GOOGLE_DRIVE_API_KEY", "")
        and getattr(settings, "GOOGLE_DRIVE_STORAGE_FOLDER_ID", "")
    )


def _list_files(folder_id, page_token=None):
    params = {
        "q": f"'{folder_id}' in parents and trashed = false",
        "fields": "nextPageToken,files(id,name,mimeType)",
        "pageSize": 1000,
        "key": settings.GOOGLE_DRIVE_API_KEY,
        "includeItemsFromAllDrives": "true",
        "supportsAllDrives": "true",
    }
    if page_token:
        params["pageToken"] = page_token

    request = Request(f"{DRIVE_API_URL}?{urlencode(params)}")
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        raise DriveStorageError("Could not retrieve the public Google Drive file list.") from None


def _folder_children(folder_id):
    if not is_enabled():
        raise DriveStorageError("Google Drive storage is not configured.")

    cache_key = f"google-drive-folder-children:{folder_id}"
    entries = cache.get(cache_key)
    if entries is not None:
        return entries

    entries = []
    page_token = None
    while True:
        result = _list_files(folder_id, page_token)
        for item in result.get("files", ()):
            entry = {
                "name": item["name"],
                "id": item["id"],
                "is_dir": item["mimeType"] == DRIVE_FOLDER_MIME_TYPE,
            }
            if any(existing["name"] == entry["name"] for existing in entries):
                raise DriveStorageError(
                    f"Google Drive contains duplicate names in folder {folder_id}."
                )
            entries.append(entry)

        page_token = result.get("nextPageToken")
        if not page_token:
            break

    cache.set(cache_key, entries, FOLDER_CACHE_SECONDS)
    return entries


def _resolve_folder_id(path):
    folder_id = settings.GOOGLE_DRIVE_STORAGE_FOLDER_ID
    for folder_name in path:
        folder = next(
            (
                entry for entry in _folder_children(folder_id)
                if entry["is_dir"] and entry["name"] == folder_name
            ),
            None,
        )
        if folder is None:
            return None
        folder_id = folder["id"]
    return folder_id


def get_children(path):
    folder_id = _resolve_folder_id(path)
    return _folder_children(folder_id) if folder_id else []


def is_directory(path):
    return _resolve_folder_id(path) is not None


def _storage_file(relative_path):
    path_parts = tuple(unquote(relative_path).split("/"))
    if (
        not path_parts
        or path_parts[0] != "storage"
        or any(part in {"", ".", ".."} for part in path_parts)
    ):
        return None

    parent_id = _resolve_folder_id(path_parts[1:-1])
    if parent_id is None:
        return None
    return next(
        (
            entry for entry in _folder_children(parent_id)
            if entry["name"] == path_parts[-1]
        ),
        None,
    )


def storage_url(*parts):
    encoded_path = "/".join(quote(str(part), safe="") for part in parts)
    return f"/drive-storage/storage/{encoded_path}/"


def serve_file(request, relative_path):
    if not is_enabled():
        raise Http404("Drive storage is not configured")

    entry = _storage_file(relative_path)
    if (
        entry is None
        or entry["is_dir"]
        or PurePosixPath(entry["name"]).suffix.lower() != ".pdf"
    ):
        raise Http404("File was not found in the configured Drive folder")

    params = {
        "alt": "media",
        "key": settings.GOOGLE_DRIVE_API_KEY,
    }
    request_url = f"{DRIVE_API_URL}/{quote(entry['id'], safe='')}?{urlencode(params)}"
    request_headers = {}
    for header in ("Range", "If-Range"):
        value = request.headers.get(header)
        if value:
            request_headers[header] = value
    try:
        upstream = urlopen(Request(request_url, headers=request_headers), timeout=30)
    except HTTPError as error:
        if error.code == 404:
            error.close()
            raise Http404("File was not found in Google Drive") from None
        if error.code == 416:
            response = HttpResponse(status=416)
            content_range = error.headers.get("Content-Range")
            if content_range:
                response["Content-Range"] = content_range
            error.close()
            return response
        error.close()
        return HttpResponse("Google Drive could not provide this file.", status=502)
    except (URLError, TimeoutError):
        return HttpResponse("Google Drive could not provide this file.", status=502)

    def content_chunks():
        try:
            while True:
                chunk = upstream.read(FILE_CHUNK_SIZE)
                if not chunk:
                    break
                yield chunk
        finally:
            upstream.close()

    response = StreamingHttpResponse(
        content_chunks(),
        content_type="application/pdf",
        status=upstream.getcode() or 200,
    )
    for header in (
        "Accept-Ranges",
        "Content-Length",
        "Content-Range",
        "ETag",
        "Last-Modified",
    ):
        value = upstream.headers.get(header)
        if value:
            response[header] = value
    filename = entry["name"]
    ascii_filename = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    response["Content-Disposition"] = (
        f'inline; filename="{ascii_filename}"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
    response["Cache-Control"] = "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
