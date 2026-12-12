import ipaddress
import json
from secrets import compare_digest, token_urlsafe

from fastapi import APIRouter, HTTPException, Request, Response
import httpx2
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, ValidationError
from starlette.concurrency import run_in_threadpool

from app.core.config import ModelProviderName, Settings
from app.core import model_preferences
from app.core.model_preferences import ModelPreferences, load_model_settings, save_model_preferences
from app.llm import ModelProviderError, get_configured_model_provider

router = APIRouter(prefix="/settings/model", tags=["model settings"])
_CSRF_TOKEN = token_urlsafe(32)
_MAX_BODY_BYTES = 8192
_DEFAULT_ENDPOINTS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "google": "https://generativelanguage.googleapis.com",
    "openai-compatible": "",
}


class ModelSettingsResponse(BaseModel):
    model_provider: ModelProviderName | None
    model_name: str | None
    model_timeout_seconds: float
    cloud_configured: bool
    local_model_endpoint: HttpUrl | None
    cloud_model_endpoint: HttpUrl | None
    search_provider: str | None
    searxng_url: HttpUrl | None
    tavily_configured: bool
    research_timeout_seconds: float
    research_max_searches: int
    research_max_follow_up_searches: int
    research_max_page_fetches: int
    research_retry_attempts: int
    csrf_token: str


class ModelListRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_provider: str
    endpoint: HttpUrl | None = None
    api_key: SecretStr | None = None


class ModelListResponse(BaseModel):
    models: list[str] = Field(default_factory=list, max_length=200)


def _loopback(host: str | None) -> bool:
    if host == "localhost":
        return True
    try:
        return host is not None and ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _check_local(request: Request) -> None:
    if not request.client or not _loopback(request.client.host) or not _loopback(request.url.hostname):
        raise HTTPException(403, "Model settings are available only on the local workspace.")


def _public_settings(settings: Settings, response: Response) -> ModelSettingsResponse:
    response.headers["Cache-Control"] = "no-store"
    return ModelSettingsResponse(
        model_provider=settings.model_provider,
        model_name=settings.model_name,
        model_timeout_seconds=settings.model_timeout_seconds,
        cloud_configured=bool(
            settings.cloud_model_endpoint and settings.cloud_model_endpoint.scheme == "https"
            and settings.cloud_model_api_key
        ),
        # Endpoints may contain private routing paths; keep them local to the form
        # rather than echoing them through the settings API.
        local_model_endpoint=None,
        cloud_model_endpoint=None,
        search_provider=settings.search_provider or "duckduckgo",
        searxng_url=settings.searxng_url,
        tavily_configured=bool(settings.tavily_api_key and settings.tavily_api_key.get_secret_value().strip()),
        research_timeout_seconds=settings.research_timeout_seconds,
        research_max_searches=settings.research_max_searches,
        research_max_follow_up_searches=settings.research_max_follow_up_searches,
        research_max_page_fetches=settings.research_max_page_fetches,
        research_retry_attempts=settings.research_retry_attempts,
        csrf_token=_CSRF_TOKEN,
    )


@router.get("")
def read_model_settings(request: Request, response: Response) -> ModelSettingsResponse:
    _check_local(request)
    try:
        settings = load_model_settings()
    except (OSError, ValidationError):
        raise HTTPException(503, "Could not load model settings. Check the backend configuration.") from None
    return _public_settings(settings, response)


def _model_headers(provider: str, api_key: SecretStr | None) -> dict[str, str]:
    if provider == "anthropic":
        return {"x-api-key": api_key.get_secret_value(), "anthropic-version": "2023-06-01"} if api_key else {}
    return {"Authorization": f"Bearer {api_key.get_secret_value()}"} if api_key else {}


@router.post("/models", response_model=ModelListResponse)
async def list_available_models(request: Request, response: Response, body: ModelListRequest) -> ModelListResponse:
    _check_local(request)
    token = request.headers.get("x-model-settings-token", "").encode()
    if not compare_digest(token, _CSRF_TOKEN.encode()):
        raise HTTPException(403, "Reopen Settings and try again from the local workspace.")
    provider = body.model_provider
    if provider not in {"ollama", "openai", "anthropic", "google", "openai-compatible"}:
        raise HTTPException(422, "Choose a supported model provider.")
    endpoint = str(body.endpoint or _DEFAULT_ENDPOINTS.get(provider, "")).rstrip("/")
    api_key = body.api_key
    if api_key is None and provider != "ollama":
        try:
            saved_settings = load_model_settings()
            if saved_settings.cloud_model_api_key and (
                saved_settings.model_provider == provider or saved_settings.model_provider is None
            ):
                api_key = saved_settings.cloud_model_api_key
        except (OSError, ValidationError):
            pass
    if provider == "ollama":
        url = f"{endpoint.removesuffix('/v1')}/api/tags"
        headers: dict[str, str] = {}
    elif provider == "google":
        url = f"{endpoint}/v1beta/models"
        headers = {}
    else:
        if not endpoint:
            raise HTTPException(422, "Enter the provider API endpoint.")
        url = f"{endpoint}/models"
        headers = _model_headers(provider, api_key)
    if provider != "ollama" and provider != "openai-compatible" and api_key is None:
        raise HTTPException(422, "Enter an API key before fetching models.")
    try:
        params = {"key": api_key.get_secret_value()} if provider == "google" and api_key else None
        with httpx2.Client(timeout=12, follow_redirects=False, trust_env=False) as client:
            result = client.get(url, headers=headers, params=params)
        if result.status_code in (401, 403):
            raise HTTPException(422, "The provider rejected the API key.")
        if result.status_code >= 400:
            raise HTTPException(422, "The provider could not return its model list.")
        payload = result.json()
    except HTTPException:
        raise
    except (httpx2.RequestError, ValueError):
        raise HTTPException(422, "Could not reach the provider model list.") from None
    if provider == "ollama":
        models = [item.get("name") for item in payload.get("models", []) if isinstance(item, dict)]
    elif provider == "google":
        models = [item.get("name", "").removeprefix("models/") for item in payload.get("models", []) if isinstance(item, dict)]
    else:
        models = [item.get("id") for item in payload.get("data", []) if isinstance(item, dict)]
    response.headers["Cache-Control"] = "no-store"
    return ModelListResponse(models=sorted({name for name in models if isinstance(name, str) and name.strip()})[:200])


@router.post("")
async def update_model_settings(request: Request, response: Response) -> ModelSettingsResponse:
    _check_local(request)
    origin = f"{request.url.scheme}://{request.headers.get('host')}"
    token = request.headers.get("x-model-settings-token", "").encode()
    if request.headers.get("origin") != origin or not compare_digest(token, _CSRF_TOKEN.encode()):
        raise HTTPException(403, "Reopen Settings and try again from the local workspace.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Model settings require a JSON request.")

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > _MAX_BODY_BYTES:
            raise HTTPException(413, "Model settings payload is too large.")
        body.extend(chunk)
    try:
        preferences = ModelPreferences.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Choose a provider, provide a model name if enabled, and set a positive timeout.") from None
    try:
        if model_preferences.MODEL_PREFERENCES_FILE.exists():
            stored = json.loads(model_preferences.MODEL_PREFERENCES_FILE.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                updates = {}
                for field in ("cloud_model_api_key", "tavily_api_key"):
                    saved = stored.get(field)
                    if getattr(preferences, field) is None and isinstance(saved, str) and saved:
                        updates[field] = SecretStr(saved)
                if updates:
                    preferences = preferences.model_copy(update=updates)
        settings = Settings(**preferences.model_dump(exclude_unset=True))
    except ValidationError:
        raise HTTPException(503, "Could not load model settings. Check the backend configuration.") from None
    if preferences.model_provider is not None:
        try:
            get_configured_model_provider(settings)
        except ModelProviderError as error:
            raise HTTPException(422, str(error)) from None
    try:
        await run_in_threadpool(save_model_preferences, preferences)
    except OSError:
        raise HTTPException(503, "Could not save model settings on the backend.") from None
    return _public_settings(settings, response)
