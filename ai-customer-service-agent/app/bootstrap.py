import logging

from app.config import Settings, get_settings
from app.database import init_db
from app.vector_store import build_index_command


logger = logging.getLogger(__name__)

INDEX_FILENAMES = ("index.faiss", "index.pkl")


def ensure_vector_store(settings: Settings | None = None) -> bool:
    current_settings = settings or get_settings()
    store_path = current_settings.vector_store_path

    if all((store_path / filename).is_file() for filename in INDEX_FILENAMES):
        logger.info("FAISS index already exists at %s", store_path)
        return False

    store_path.mkdir(parents=True, exist_ok=True)
    build_index_command(
        knowledge_base_path=current_settings.knowledge_base_path,
        vector_store_path=store_path,
    )
    logger.info("FAISS index built at %s", store_path)
    return True


def bootstrap(settings: Settings | None = None) -> None:
    current_settings = settings or get_settings()
    init_db()
    ensure_vector_store(current_settings)


if __name__ == "__main__":
    bootstrap()
