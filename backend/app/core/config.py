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

    # ── Tenant Management foundations (Phase 2.1) — reversible via env ────────
    tenant_foundations_enabled: bool | None = Field(
        default=None,
        validation_alias=AliasChoices('TENANT_FOUNDATIONS_ENABLED', 'tenant_foundations_enabled'),
    )
    # Phase 2.4: off | soft | hard (bool true→hard, false→off for backward compat)
    tenant_enforcement: str = Field(
        default='off',
        validation_alias=AliasChoices('TENANT_ENFORCEMENT', 'tenant_enforcement'),
    )
    allow_default_tenant: bool = Field(
        default=True,
        validation_alias=AliasChoices('ALLOW_DEFAULT_TENANT', 'allow_default_tenant'),
    )
    allow_legacy_fglc_auth: bool = Field(
        default=True,
        validation_alias=AliasChoices('ALLOW_LEGACY_FGLC_AUTH', 'allow_legacy_fglc_auth'),
    )
    require_tenant_header: bool = Field(
        default=False,
        validation_alias=AliasChoices('REQUIRE_TENANT_HEADER', 'require_tenant_header'),
    )
    require_tenant_claim_match: bool = Field(
        default=False,
        validation_alias=AliasChoices('REQUIRE_TENANT_CLAIM_MATCH', 'require_tenant_claim_match'),
    )
    tenant_strict_mode: bool = Field(
        default=False,
        validation_alias=AliasChoices('TENANT_STRICT_MODE', 'tenant_strict_mode'),
    )

    # ── Global Identity (Phase 2.3) ─────────────────────────────────────────────
    global_identity_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices('GLOBAL_IDENTITY_ENABLED', 'global_identity_enabled'),
    )
    global_identity_dual_read: bool = Field(
        default=True,
        validation_alias=AliasChoices('GLOBAL_IDENTITY_DUAL_READ', 'global_identity_dual_read'),
    )
    global_identity_dual_write: bool = Field(
        default=False,
        validation_alias=AliasChoices('GLOBAL_IDENTITY_DUAL_WRITE', 'global_identity_dual_write'),
    )
    global_identity_login_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices('GLOBAL_IDENTITY_LOGIN_ENABLED', 'global_identity_login_enabled'),
    )
    legacy_user_fallback_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices('LEGACY_USER_FALLBACK_ENABLED', 'legacy_user_fallback_enabled'),
    )
    require_active_membership: bool = Field(
        default=False,
        validation_alias=AliasChoices('REQUIRE_ACTIVE_MEMBERSHIP', 'require_active_membership'),
    )
    allow_tenant_switching: bool = Field(
        default=False,
        validation_alias=AliasChoices('ALLOW_TENANT_SWITCHING', 'allow_tenant_switching'),
    )

    # ── Migration preparation (Phase 2.4) — dry-run only, never backfill ──────
    migration_prep_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices('MIGRATION_PREP_ENABLED', 'migration_prep_enabled'),
    )

    # ── Commercial tenancy readiness (Phase 2.6) — adapters only; OFF by default ─
    # Never auto-wires commercial routers. No backfill / no data mutation.
    commercial_tenancy_readiness_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'COMMERCIAL_TENANCY_READINESS_ENABLED',
            'commercial_tenancy_readiness_enabled',
        ),
    )

    # ── FGLC tenant activation (Phase 3.1) — platform rows only; no commercial backfill ─
    fglc_tenant_activation_enabled: bool | None = Field(
        default=None,
        validation_alias=AliasChoices(
            'FGLC_TENANT_ACTIVATION_ENABLED',
            'fglc_tenant_activation_enabled',
        ),
    )
    fglc_tenant_activation_mode: str = Field(
        default='dry_run',
        validation_alias=AliasChoices(
            'FGLC_TENANT_ACTIVATION_MODE',
            'fglc_tenant_activation_mode',
        ),
    )
    fglc_identity_linking_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'FGLC_IDENTITY_LINKING_ENABLED',
            'fglc_identity_linking_enabled',
        ),
    )
    fglc_membership_bootstrap_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'FGLC_MEMBERSHIP_BOOTSTRAP_ENABLED',
            'fglc_membership_bootstrap_enabled',
        ),
    )
    fglc_subscription_bootstrap_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'FGLC_SUBSCRIPTION_BOOTSTRAP_ENABLED',
            'fglc_subscription_bootstrap_enabled',
        ),
    )

    # ── Commercial backfill dry-run (Phase 3.2) — NEVER persists tenant_id ─────
    commercial_backfill_enabled: bool | None = Field(
        default=None,
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_ENABLED',
            'commercial_backfill_enabled',
        ),
    )
    commercial_backfill_mode: str = Field(
        default='dry_run',
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_MODE',
            'commercial_backfill_mode',
        ),
    )
    commercial_backfill_allow_apply: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_ALLOW_APPLY',
            'commercial_backfill_allow_apply',
        ),
    )
    commercial_backfill_strict_validation: bool = Field(
        default=True,
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_STRICT_VALIDATION',
            'commercial_backfill_strict_validation',
        ),
    )
    commercial_backfill_batch_size: int = Field(
        default=500,
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_BATCH_SIZE',
            'commercial_backfill_batch_size',
        ),
    )
    # Phase 3.5 operational GO/NO-GO gates (default false — must be explicitly certified)
    commercial_backfill_backup_certified: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_BACKUP_CERTIFIED',
            'commercial_backfill_backup_certified',
        ),
    )
    commercial_backfill_staging_window_approved: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            'COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED',
            'commercial_backfill_staging_window_approved',
        ),
    )

    @field_validator('tenant_enforcement', mode='before')
    @classmethod
    def _parse_enforcement_mode(cls, value: object) -> str:
        # Inline parse to avoid circular import with tenancy.enforcement during Settings init.
        if isinstance(value, bool):
            return 'hard' if value else 'off'
        if value is None:
            return 'off'
        text = str(value).strip().lower()
        if text in {'', '0', 'false', 'no', 'off'}:
            return 'off'
        if text == 'soft':
            return 'soft'
        if text in {'1', 'true', 'yes', 'hard', 'on'}:
            return 'hard'
        return 'off'

    @field_validator(
        'allow_default_tenant',
        'allow_legacy_fglc_auth',
        'require_tenant_header',
        'require_tenant_claim_match',
        'tenant_strict_mode',
        'global_identity_enabled',
        'global_identity_dual_read',
        'global_identity_dual_write',
        'global_identity_login_enabled',
        'legacy_user_fallback_enabled',
        'require_active_membership',
        'allow_tenant_switching',
        'migration_prep_enabled',
        'commercial_tenancy_readiness_enabled',
        'fglc_identity_linking_enabled',
        'fglc_membership_bootstrap_enabled',
        'fglc_subscription_bootstrap_enabled',
        'commercial_backfill_allow_apply',
        'commercial_backfill_strict_validation',
        'commercial_backfill_backup_certified',
        'commercial_backfill_staging_window_approved',
        mode='before',
    )
    @classmethod
    def _parse_bool_flag(cls, value: object) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        return str(value).strip().lower() not in {'0', 'false', 'no', 'off'}

    @field_validator('tenant_foundations_enabled', 'fglc_tenant_activation_enabled', 'commercial_backfill_enabled', mode='before')
    @classmethod
    def _parse_optional_bool(cls, value: object) -> bool | None:
        if value is None or value == '':
            return None
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() not in {'0', 'false', 'no', 'off'}

    @field_validator('fglc_tenant_activation_mode', 'commercial_backfill_mode', mode='before')
    @classmethod
    def _parse_activation_mode(cls, value: object) -> str:
        text = str(value or 'dry_run').strip().lower()
        return 'apply' if text == 'apply' else 'dry_run'

    def model_post_init(self, __context: object) -> None:
        env = self.app_env.strip().lower()
        is_prod = env in {'production', 'prod'}
        if self.tenant_foundations_enabled is None:
            # Production unchanged until explicitly enabled; dev/staging on by default.
            object.__setattr__(
                self,
                'tenant_foundations_enabled',
                not is_prod,
            )
        if self.fglc_tenant_activation_enabled is None:
            # Enabled only outside production by default (still dry_run unless apply).
            object.__setattr__(
                self,
                'fglc_tenant_activation_enabled',
                not is_prod,
            )
        if self.commercial_backfill_enabled is None:
            object.__setattr__(
                self,
                'commercial_backfill_enabled',
                not is_prod,
            )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
