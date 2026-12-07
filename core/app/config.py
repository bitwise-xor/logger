import os


def env(name: str, default: str | None = None) -> str:
    v = os.environ.get(name, default)
    if v is None or v == "":
        raise RuntimeError(f"missing setting {name}")
    return v


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_NAME = os.environ.get("DB_NAME", "appdata")

# The MCP endpoint's path. It is behind the owner's sign-in (OAuth, password and authenticator code, see auth.py); the path
# itself is set in .env and kept unguessable as a second layer.
MCP_PATH = os.environ.get("MCP_PATH", "/mcp")
EXTRA_ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "logger-mcp.19hospitalroad.com").split(",") if h.strip()]

PUBLIC_URL = os.environ.get("PUBLIC_URL", "https://logger-mcp.19hospitalroad.com").rstrip("/")
# Where the AI apps send the browser back after sign-in (claude.ai now, claude.com possibly later).
ALLOWED_REDIRECTS = [u.strip() for u in os.environ.get(
    "ALLOWED_REDIRECTS", "https://claude.ai/api/mcp/auth_callback,https://claude.com/api/mcp/auth_callback").split(",") if u.strip()]
APP_HOST = os.environ.get("APP_HOST", "app.19hospitalroad.com").lower()
# The hub (the owner's home dashboard) may show the web app's signed-in pages in a frame (20.11.2026; web.py _FRAMED_HEADERS):
# its address, the only other page a frame of this app is allowed in. The sign-in and Settings are never framed.
HUB_ORIGIN = os.environ.get("HUB_ORIGIN", "https://hub.19hospitalroad.fyi").strip().rstrip("/")

# The hub (the home dashboard) calls the MCP endpoint from the server with this token instead of the owner's sign-in
# (auth.hub_access, 13.11.2026). The owner types it into .env; unset or shorter than 32 characters, no such token is accepted.
HUB_TOKEN = os.environ.get("HUB_TOKEN", "").strip()
# The core's container name, the Host of a call from another container (the hub's: http://logger-core:8000). The hub's token
# is taken only with this Host and without a proxy's headers (auth.from_inside, 21.11.2026).
INTERNAL_HOST = os.environ.get("INTERNAL_HOST", "logger-core").strip().lower()

# The new front end's service token for the JSON door /api/v1 (api.py, 16.11.2026): its server sends it with every call from
# inside Docker. The owner types it into .env; unset or shorter than 32 characters, the whole door answers 404.
FRONT_TOKEN = os.environ.get("FRONT_TOKEN", "").strip()

# Meal photos (07.12.2026, mealphotos.py): the folder the photo files are kept in, mounted into the core (compose.yaml). The
# container's user (uid 10001) must be able to write it.
PHOTOS_DIR = os.environ.get("PHOTOS_DIR", "/photos")
