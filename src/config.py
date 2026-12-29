from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    POSTGRES_HOST: str
    POSTGRES_PORT: int
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    OPENSEARCH_URL: str
    SEARCH_INDEX: str = "test_docs"
    UPLOAD_DIR: str = "data/uploads"
    CHUNK_INDEX: str = "chunks"


settings = Settings()
