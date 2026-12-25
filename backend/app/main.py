"""The local server: the FastAPI app, the local-only guard, and the routers.

Endpoints live in app/api (one file per area), app/hub/api.py and app/case_folder_api.py.
"""

from fastapi import FastAPI

from . import __version__, case_folder, case_folder_api
from .api import calculate, cases, distance, document_templates, exports, print_claim, questionnaires, settings
from .hub import api as hub_api

app = FastAPI(
    title="Claims Wizard API",
    description="Israeli labor law claims calculation API",
    version=__version__,
)


# =============================================================================
# Local-only guard
# =============================================================================

# The server listens on 127.0.0.1 only, but a web page open in any browser on the same computer
# can still send requests to it. Two checks keep other sites out:
# - Host: a site that points its own domain at 127.0.0.1 ("DNS rebinding") sends its own domain
#   here, so it could otherwise read client files through the browser.
# - Origin: a page of another site that posts a form or a fetch carries its own origin.
# The program's window (and the Vite dev server) are on 127.0.0.1/localhost, so they pass.
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "testserver"})


def _host_name(value: str) -> str:
    """'127.0.0.1:8765' -> '127.0.0.1'; 'http://localhost:5173' -> 'localhost'."""
    from urllib.parse import urlsplit
    if "://" not in value:
        value = "//" + value
    try:
        return (urlsplit(value).hostname or "").lower()
    except ValueError:
        return ""


def is_local_request(host: str | None, origin: str | None) -> bool:
    if _host_name(host or "") not in LOCAL_HOSTS:
        return False
    if origin is not None and _host_name(origin) not in LOCAL_HOSTS:
        return False  # includes Origin: null (sandboxed pages, local files)
    return True


@app.middleware("http")
async def local_only(request, call_next):
    if not is_local_request(request.headers.get("host"), request.headers.get("origin")):
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse("Forbidden", status_code=403)
    return await call_next(request)


# Every router answers behind local_only above
for _area in (calculate, cases, questionnaires, exports, print_claim, document_templates, settings, distance, hub_api, case_folder_api):
    app.include_router(_area.router)

app.add_exception_handler(case_folder.FolderUnavailable, case_folder_api.folder_unavailable_handler)
