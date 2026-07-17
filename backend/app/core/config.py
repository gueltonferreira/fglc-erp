from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.locale import DEFAULT_COUNTRY, DEFAULT_CURRENCY_CODE, DEFAULT_LOCALE


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "FGLC ERP"
    app_env: str = "development"
    debug: bool = True
    # Active Zentra client pack (branding, cartography hooks, protected admins).
    client_id: str = "fglc"
    # Bootstrap / fallback tenant slug when no X-Tenant-Slug header is provided.
    default_tenant_slug: str = "fglc"

    database_url: str = "postgresql+asyncpg://fglc:fglc_secret@localhost:5432/fglc_erp"

    secret_key: str = "change-me-to-a-secure-random-string-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    default_country: str = DEFAULT_COUNTRY
    default_currency_code: str = DEFAULT_CURRENCY_CODE
    default_locale: str = DEFAULT_LOCALE

    upload_dir: str = 'uploads'
    run_migrations_on_startup: bool = True
    # When True, new developments require Zentra PLATFORM_ADMIN approval (default).
    # Set FGLC_ENFORCE_DEVELOPMENT_CREATE=0 for customer go-live operations.
    enforce_development_create: bool = Field(
        default=True,
        validation_alias=AliasChoices(
            'FGLC_ENFORCE_DEVELOPMENT_CREATE',
            'enforce_development_create',
        ),
    )

    @field_validator('enforce_development_create', mode='before')
    @classmethod
    def _parse_enforce_development_create(cls, value: object) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return True
        return str(value).strip().lower() not in {'0', 'false', 'no', 'off'}

    google_maps_api_key: str = Field(
        default='',
        validation_alias=AliasChoices('GOOGLE_MAPS_API_KEY', 'VITE_GOOGLE_MAPS_API_KEY'),
    )
    google_maps_map_id: str = Field(
        default='',
        validation_alias=AliasChoices('GOOGLE_MAPS_MAP_ID', 'VITE_GOOGLE_MAPS_MAP_ID'),
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
