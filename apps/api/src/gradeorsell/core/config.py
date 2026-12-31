"""Application settings, read from environment variables and validated at start."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEVELOPMENT_KEY = "development-only"
_SHORTEST_KEY = 32


class Environment(StrEnum):
    development = "development"
    test = "test"
    staging = "staging"
    production = "production"


class RegistrationMode(StrEnum):
    open = "open"
    """Anyone can create an account."""
    first_user = "first_user"
    """Only the first account can be created here. It becomes the administrator."""
    closed = "closed"
    """Accounts are created from the command line only."""


class SmtpSecurity(StrEnum):
    starttls = "starttls"
    """Encryption starts after the greeting. Usual on port 587."""
    tls = "tls"
    """Encrypted from the start. Usual on port 465."""
    none = "none"
    """For a mail server on the same machine only."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GOS_", extra="ignore")

    environment: Environment = Environment.development
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://gradeorsell_app:app@localhost:5432/gradeorsell"
    )
    database_pool_size: int = Field(default=5, ge=1)
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    photo_directory: Path = Path("photos")
    """Uploaded photos. Every API and worker process must see the same directory."""

    photo_bucket: str = ""
    """Keeps photos in this bucket of an S3-compatible service instead of the directory."""
    s3_endpoint: str = ""
    """Empty means Amazon's own."""
    s3_region: str = "auto"
    s3_key_id: str = ""
    s3_key: SecretStr = SecretStr("")

    public_origin: str = "http://localhost:3000"
    """Where the application is opened. Links in messages lead here."""
    other_origin: str = ""
    """A second address of the same installation. Only for one person's own computer."""
    registration_mode: RegistrationMode = RegistrationMode.first_user
    registrations_per_hour: int = Field(default=10, ge=1)
    """For each network address."""
    session_absolute_days: int = Field(default=30, ge=1)
    session_idle_days: int = Field(default=7, ge=1)
    secrets_key: SecretStr = SecretStr(DEVELOPMENT_KEY)
    """Encrypts what must be readable again, such as the secrets of two-step sign-in. Users
    who have it on cannot sign in with a code from their app after this is lost or changed."""
    price_providers: str = ""
    """Price sources to use, separated by commas. The first one is shown. Off by default,
    because each source has its own terms: see docs/DEPLOYMENT.md."""
    graded_sales: str = ""
    """Where to get what graded cards sold for, separated by commas. Off by default, because each
    source has its own terms: see docs/DEPLOYMENT.md. Names or ids of owned cards are sent."""
    market_sales: str = ""
    """Where single sales of raw cards come from. Off by default, because each source has its own
    terms: see docs/DEPLOYMENT.md. Product ids of cards that may be worth buying are sent."""
    market_sales_key: SecretStr = SecretStr("")
    exchange_rates: bool = True
    """Fetch the European Central Bank's daily rates. Nothing private is sent."""
    assistant_api_key: SecretStr = SecretStr("")
    """Turns the assistant on. Questions and the records that answer them go to Anthropic."""
    assistant_model: str = "claude-opus-5-6"
    assistant_questions_per_day: int = Field(default=50, ge=1)
    """For each user. Every question costs money."""
    ebay_client_id: str = ""
    ebay_client_secret: SecretStr = SecretStr("")
    """Shows what is for sale on eBay now. The keys of a developer account are free."""
    ebay_marketplace: str = "EBAY_US"
    ebay_sold: bool = False
    """Only after eBay approved the account for its Marketplace Insights API."""
    psa_token: SecretStr = SecretStr("")
    """Checks PSA certification numbers, 100 times a day for free."""
    pricecharting_token: SecretStr = SecretStr("")
    """Shows PriceCharting's estimates. Needs a paid subscription, for internal use only."""
    smtp_host: str = ""
    """The mail server. With it and `email_from`, alerts and password links go out by email."""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_security: SmtpSecurity = SmtpSecurity.starttls
    email_from: str = ""
    """Such as `GradeOrSell <cards@example.com>`."""
    telegram_bot_token: SecretStr = SecretStr("")
    """Lets users get alerts from a Telegram bot. BotFather gives one for free."""
    log_level: str = "INFO"
    log_json: bool = True
    log_directory: str = ""
    """Also keeps the logs in files here, a new one each week. Empty means no files."""
    log_keep_weeks: int = Field(default=8, ge=1)
    """How many weeks of files stay, with the current one. Older ones are deleted."""
    otlp_endpoint: str | None = None
    sentry_dsn: SecretStr | None = None

    @property
    def is_deployed(self) -> bool:
        return self.environment in (Environment.staging, Environment.production)

    @property
    def enabled_price_providers(self) -> list[str]:
        return [key.strip() for key in self.price_providers.split(",") if key.strip()]

    @property
    def enabled_graded_sources(self) -> list[str]:
        """None where anyone can register, because they are for the people of one server."""
        if self.is_for_strangers:
            return []
        return [key.strip() for key in self.graded_sales.split(",") if key.strip()]

    @property
    def is_for_strangers(self) -> bool:
        """Some sources may be used only for the people of one server."""
        return self.is_deployed and self.registration_mode is RegistrationMode.open

    @property
    def has_assistant(self) -> bool:
        return bool(self.assistant_api_key.get_secret_value())

    @property
    def has_ebay(self) -> bool:
        return bool(self.ebay_client_id and self.ebay_client_secret.get_secret_value())

    @property
    def has_email(self) -> bool:
        return bool(self.smtp_host and self.email_from)

    @property
    def has_telegram(self) -> bool:
        return bool(self.telegram_bot_token.get_secret_value())

    @property
    def origins(self) -> frozenset[str]:
        """The addresses whose pages may change something."""
        return frozenset(filter(None, (self.public_origin, self.other_origin)))

    @property
    def session_cookie_name(self) -> str:
        # Browsers accept a __Host- cookie only when it is Secure, has no Domain and
        # covers the whole site, so a subdomain cannot plant one.
        return "__Host-gos_session" if self.is_deployed else "gos_session"

    @model_validator(mode="after")
    def refuse_unsafe_deployment(self) -> Self:
        if any(origin.endswith("/") for origin in self.origins):
            raise ValueError("GOS_PUBLIC_ORIGIN and GOS_OTHER_ORIGIN must not end with a slash")
        if bool(self.smtp_host) != bool(self.email_from):
            raise ValueError("GOS_SMTP_HOST and GOS_EMAIL_FROM belong together")
        if self.is_deployed:
            if self.other_origin:
                raise ValueError("GOS_OTHER_ORIGIN is for development only")
            if not self.public_origin.startswith("https://"):
                raise ValueError("GOS_PUBLIC_ORIGIN must use https outside development")
            if ":app@" in self.database_url.get_secret_value():
                raise ValueError("GOS_DATABASE_URL still uses the development password")
            if len(self.secrets_key.get_secret_value()) < _SHORTEST_KEY:
                raise ValueError(f"GOS_SECRETS_KEY needs at least {_SHORTEST_KEY} characters")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
