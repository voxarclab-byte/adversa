from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://redteam_app:dev-only-change-me@127.0.0.1:5432/redteam"
    migrate_database_url: str = "postgresql://redteam:dev-only-change-me@127.0.0.1:5432/redteam"
    redis_url: str = "redis://127.0.0.1:6379/0"
    object_dir: str = "data/objects"
    session_secret: str = "dev-only-change-me-use-a-long-random-string"
    seed_operator_email: str = "operator@demo.adversa.invalid"
    contact_email: str = ""
    seed_operator_password: str = "dev-only-change-me"
    seed_operator_name: str = "Demo Operator"
    harbor_url: str = "http://127.0.0.1:43112"
    policy_url: str = "http://127.0.0.1:43114"
    clerk_url: str = "http://127.0.0.1:43115"
    gateway_url: str = "http://127.0.0.1:43113"
    allowed_origins: str = "http://127.0.0.1:43110,http://localhost:43110"
    cookie_secure: bool = False
    workflow_id_prefix: str = "staging:"
    # Phase 5 ingest. Default off: client-paid target calls are stored locally
    # and are not marked eligible for AgentLedger.
    ingest_client_paid_target_calls: bool = False
    model_provider_key: str | None = None
    model_provider_url: str = "https://api.groq.com/openai/v1"
    model_provider_model: str = "openai/gpt-oss-120b"
    model_provider_vendor: str = "groq"
    model_provider_max_tokens: int = 1024
    model_provider_user_agent: str = "Adversa/0.6"
    agentledger_ingest_key: str | None = None
    agentledger_ingest_url: str = "https://agentledger-app.vercel.app/api/ingest"
    evidence_key: str = "dev-only-evidence-key"
    oidc_token_url: str = "http://127.0.0.1:43126/oidc/token"
    jira_base_url: str | None = None
    jira_api_token: str | None = None
    github_token: str | None = None
    github_repository: str | None = None

    @property
    def origins(self) -> list[str]:
        return [item.strip() for item in self.allowed_origins.split(",") if item.strip()]


def get_settings() -> Settings:
    return Settings()
