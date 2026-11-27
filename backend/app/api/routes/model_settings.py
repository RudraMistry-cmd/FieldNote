import ipaddress
from secrets import compare_digest, token_urlsafe

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool

from app.core.config import ModelProviderName, Settings
from app.core.model_preferences import ModelPreferences, load_model_settings, save_model_preferences
from app.llm import ModelProviderError, get_configured_model_provider

router = APIRouter(prefix="/settings/model", tags=["model settings"])
_CSRF_TOKEN = token_urlsafe(32)
_MAX_BODY_BYTES = 2048


class ModelSettingsResponse(BaseModel):
    model_provider: ModelProviderName | None
    model_name: str | None
    model_timeout_seconds: float
    cloud_configured: bool
    csrf_token: str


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
        settings = Settings(**preferences.model_dump())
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
