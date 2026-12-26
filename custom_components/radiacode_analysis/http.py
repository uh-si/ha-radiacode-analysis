from __future__ import annotations

import logging
import re
from http import HTTPStatus
from urllib.parse import unquote

from aiohttp import web

from homeassistant.components.http import HomeAssistantView, require_admin
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, MAX_IMPORT_BYTES
from .i18n import LocalizedError, T, lang_of, pick
from .importers import ImportError_

_LOGGER = logging.getLogger(__name__)


class ImportView(HomeAssistantView):
    url = f"/api/{DOMAIN}/import"
    name = f"api:{DOMAIN}:import"
    requires_auth = True

    @require_admin
    async def post(self, request: web.Request) -> web.Response:
        from . import get_manager
        hass = request.app["hass"]
        lang = lang_of(request.query.get("lang") or hass.config.language)
        try:
            mgr = get_manager(hass, request.query.get("entry_id"))
        except LocalizedError as err:
            return self.json_message(err.text(lang), HTTPStatus.SERVICE_UNAVAILABLE)
        except HomeAssistantError as err:
            return self.json_message(str(err), HTTPStatus.SERVICE_UNAVAILABLE)
        try:
            reader = await request.multipart()
        except (AssertionError, ValueError, KeyError):
            return self.json_message(pick(T("imp.no_file"), lang), HTTPStatus.BAD_REQUEST)
        results = []
        while True:
            try:
                part = await reader.next()
            except (AssertionError, ValueError, RuntimeError):
                break
            if part is None:
                break
            if part.name != "file":
                continue
            filename = part.filename or "upload"
            if re.search(r"%[0-9A-Fa-f]{2}", filename):
                filename = unquote(filename)
            data = bytearray()
            while chunk := await part.read_chunk(256 * 1024):
                data.extend(chunk)
                if len(data) > MAX_IMPORT_BYTES:
                    return self.json_message(pick(T("imp.too_big"), lang), HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            try:
                results.append(await mgr.import_file(filename, bytes(data)))
            except ImportError_ as err:
                results.append({"name": filename, "error": err.txt})
            except LocalizedError as err:
                results.append({"name": filename, "error": err.txt})
            except Exception:
                _LOGGER.exception("Import of %s failed", filename)
                results.append({"name": filename, "error": T("imp.unreadable")})
        if not results:
            return self.json_message(pick(T("imp.no_file"), lang), HTTPStatus.BAD_REQUEST)
        return self.json({"results": results})


def _disposition(filename: str) -> str:
    from urllib.parse import quote
    ascii_name = filename.encode("ascii", "replace").decode().replace("?", "_").replace('"', "_")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


class ReportView(HomeAssistantView):
    url = f"/api/{DOMAIN}/report"
    name = f"api:{DOMAIN}:report"

    async def get(self, request: web.Request) -> web.Response:
        from . import get_manager
        hass = request.app["hass"]
        lang = lang_of(request.query.get("lang") or hass.config.language)
        try:
            mgr = get_manager(hass, request.query.get("entry_id"))
            fn, data = await mgr.build_report(request.query.get("measurement_id", ""), lang)
        except LocalizedError as err:
            return self.json_message(err.text(lang), HTTPStatus.NOT_FOUND)
        return web.Response(body=data, content_type="application/pdf",
                            headers={"Content-Disposition": _disposition(fn), "Cache-Control": "no-store"})


class ExportView(HomeAssistantView):
    url = f"/api/{DOMAIN}/export"
    name = f"api:{DOMAIN}:export"

    async def get(self, request: web.Request) -> web.Response:
        from . import get_manager
        hass = request.app["hass"]
        q = request.query
        lang = lang_of(q.get("lang") or hass.config.language)
        source = q.get("source", "device")
        fmt = q.get("format", "n42")
        if source not in ("device", "background", "import", "measurement") or fmt not in ("n42", "csv"):
            return self.json_message("bad request", HTTPStatus.BAD_REQUEST)
        try:
            item = int(q.get("item", 0))
        except ValueError:
            return self.json_message("bad request", HTTPStatus.BAD_REQUEST)
        part = q.get("part", "spectrum") if q.get("part") in ("spectrum", "background") else "spectrum"
        try:
            mgr = get_manager(hass, q.get("entry_id"))
            fn, data, mime = await mgr.export_spectrum(source, q.get("ref_id"), item, part, fmt, lang)
        except LocalizedError as err:
            return self.json_message(err.text(lang), HTTPStatus.NOT_FOUND)
        return web.Response(body=data, content_type=mime, charset="utf-8",
                            headers={"Content-Disposition": _disposition(fn), "Cache-Control": "no-store"})
