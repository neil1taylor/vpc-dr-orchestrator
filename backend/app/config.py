from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_env: str = "development"
    secret_key: str = "change-me-in-production"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/vpc_dr"
    database_url_sync: str = "postgresql://postgres:postgres@localhost:5432/vpc_dr"
    cors_origins: list[str] = ["http://localhost:5173"]

    # IBM Cloud
    ibm_cloud_api_key: str = ""
    ibm_cloud_region: str = "us-south"
    use_mock_provider: bool = True

    # watsonx.ai
    watsonx_project_id: str = ""
    watsonx_url: str = "https://us-south.ml.cloud.ibm.com"
    watsonx_api_url: str = "https://us-south.ml.cloud.ibm.com"
    watsonx_model_id: str = "ibm/granite-3-8b-instruct"

    # Cloud Object Storage
    cos_endpoint: str = ""
    cos_bucket: str = ""
    cos_api_key: str = ""

    # DNS Services
    dns_service_instance_id: str = ""

    # SMTP / Email
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@dr-orchestrator.ibm.cloud"
    smtp_use_tls: bool = True

    # Terraform
    terraform_binary: str = "terraform"
    terraform_timeout_seconds: int = 600

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
