"""All centre settings come from environment variables (12-factor), so the same image
runs under docker compose, on Kubernetes, or on a developer laptop."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://cognicity:cognicity@localhost:5432/cognicity"
    mqtt_url: str = "mqtt://localhost:1883"
    mqtt_topic: str = "city/events/#"
    # MQTT shared subscription group: the broker splits events across all worker replicas
    # (each event goes to one of them). Empty = plain subscription.
    mqtt_share_group: str = "workers"
    # Unique per replica; default is the hostname (pod name on Kubernetes, container id under compose).
    worker_id: str = ""
    media_root: str = "data/media"
    kb_dir: str = "knowledge_base"
    geo_path: str = "data/geo/riyadh.json"

    # Gemini: agents, vision checks on ambiguous events, embeddings (one key)
    gemini_api_key: str = ""
    llm_model: str = "gemini-4-hydrogen"
    llm_fallback_model: str = "gemini-3.5-flash"  # used when the primary still fails after back-off
    llm_thinking: str = ""  # optional thinking level ("low"/"high"); empty = the model's default
    llm_timeout_s: float = 60.0
    embed_model: str = "gemini-embedding-2"
    embed_dim: int = 768

    # knowledge-base search: BM25 + vectors fused with RRF, then a cross-encoder on OpenVINO
    rerank_enabled: bool = True
    rerank_dir: str = "models/reranker"  # made by `python -m cognicity.rerank fetch`; baked into the image
    rerank_device: str = "CPU"  # OpenVINO device: CPU, GPU (Arc / iGPU) or NPU
    rerank_depth: int = 20  # fused candidates per query that the cross-encoder re-scores
    rag_dense_weight: float = 2.0  # weight of the dense list in the final fusion (experiments/retrieval)

    # operator chat: answers in seconds matter more here than in the background analysis, so it
    # defaults to the fast model; the incident workflow keeps llm_model. CHAT_MODEL overrides.
    chat_model: str = "gemini-3.5-flash"

    # dashboard, drone and uploads
    dashboard_dir: str = "dashboard/dist"  # the built dashboard; served at / when present
    public_url: str = "http://localhost:8000"  # how the edge reaches this API (downloads of uploads)
    upload_max_mb: int = 500
    drone_request_timeout_s: float = 30.0  # no answer from the drone bridge -> mission failed
    drone_stale_s: float = 300.0  # an active mission with no status for this long is closed as failed

    # incident workflow
    correlate_radius_m: float = 600.0  # KB-01 2.3: corroboration within 600 m ...
    correlate_window_min: float = 15.0  # ... and 15 minutes
    run_debounce_s: float = 3.0  # wait for a burst of related events before analysing
    approval_timeout_s: float = 180.0  # KB-02 5.3: no answer in 3 minutes -> proceed, flag for review
    worker_threads: int = 4
    job_lease_s: float = 600.0  # a job claimed this long ago by a worker that vanished is claimed again
    job_max_attempts: int = 3
    shutdown_grace_s: float = 75.0  # finish runs in progress on SIGTERM (compose stop_grace_period: 90s)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
