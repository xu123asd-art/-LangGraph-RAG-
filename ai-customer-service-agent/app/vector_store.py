import concurrent.futures
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import Settings, get_settings
from app.schemas import RetrievedDocument


_SEARCH_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=4)


def create_embeddings(
    model_name: str | None = None,
    settings: Settings | None = None,
) -> Embeddings:
    """创建 embedding 模型。真实运行时会下载或加载 HuggingFace 模型。"""

    current_settings = settings or get_settings()
    return HuggingFaceEmbeddings(
        model_name=model_name or current_settings.embedding_model,
        encode_kwargs={"normalize_embeddings": True},
    )


def load_knowledge_base(knowledge_base_path: Path | None = None) -> str:
    """读取本地知识库文本。"""

    settings = get_settings()
    path = knowledge_base_path or settings.knowledge_base_path

    if not path.exists():
        raise FileNotFoundError(f"知识库文件不存在：{path}")

    return path.read_text(encoding="utf-8")


def split_knowledge_base(
    text: str,
    source: str = "knowledge_base.txt",
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> list[Document]:
    """将知识库文本切分成 LangChain Document。"""

    cleaned_text = text.strip()
    if not cleaned_text:
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "，", " ", ""],
    )

    documents = splitter.create_documents(
        texts=[cleaned_text],
        metadatas=[{"source": source}],
    )

    for index, document in enumerate(documents):
        document.metadata["chunk_index"] = index

    return documents


def build_vector_store(
    knowledge_base_path: Path | None = None,
    vector_store_path: Path | None = None,
    embeddings: Embeddings | None = None,
) -> FAISS:
    """构建 FAISS 向量索引并保存到本地。"""

    settings = get_settings()
    knowledge_path = knowledge_base_path or settings.knowledge_base_path
    store_path = vector_store_path or settings.vector_store_path
    embedding_model = embeddings or create_embeddings()

    knowledge_text = load_knowledge_base(knowledge_path)
    documents = split_knowledge_base(
        text=knowledge_text,
        source=knowledge_path.name,
    )

    if not documents:
        raise ValueError("知识库内容为空，无法构建向量索引")

    vector_store = FAISS.from_documents(documents, embedding_model)

    store_path.mkdir(parents=True, exist_ok=True)
    vector_store.save_local(str(store_path))

    return vector_store


def load_vector_store(
    vector_store_path: Path | None = None,
    embeddings: Embeddings | None = None,
    settings: Settings | None = None,
) -> FAISS:
    """从本地加载 FAISS 向量索引。"""

    current_settings = settings or get_settings()
    store_path = vector_store_path or current_settings.vector_store_path
    embedding_model = embeddings or create_embeddings(settings=current_settings)

    if not store_path.exists():
        raise FileNotFoundError(f"FAISS 向量索引不存在：{store_path}")

    return FAISS.load_local(
        folder_path=str(store_path),
        embeddings=embedding_model,
        allow_dangerous_deserialization=True,
    )


def search_knowledge(
    query: str,
    vector_store: FAISS | None = None,
    top_k: int | None = None,
    embeddings: Embeddings | None = None,
    timeout: float | None = None,
    settings: Settings | None = None,
) -> list[RetrievedDocument]:
    """根据用户问题检索最相关的知识片段。

    当 *timeout* 秒内未完成检索时抛出 ``TimeoutError``，调用方可据此降级为
    模板回复。
    """

    current_settings = settings or get_settings()
    store = vector_store or load_vector_store(
        embeddings=embeddings,
        settings=current_settings,
    )
    k = top_k or current_settings.top_k

    if timeout is not None:
        def _search():
            return store.similarity_search_with_score(query, k=k)

        future = _SEARCH_EXECUTOR.submit(_search)
        try:
            results = future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            future.cancel()
            raise TimeoutError(f"Vector store search timed out after {timeout}s")
    else:
        results = store.similarity_search_with_score(query, k=k)

    return [
        RetrievedDocument(
            content=document.page_content,
            source=str(document.metadata.get("source", "knowledge_base.txt")),
            score=float(score),
        )
        for document, score in results
    ]


def build_index_command(
    knowledge_base_path: Path | None = None,
    vector_store_path: Path | None = None,
    embeddings: Embeddings | None = None,
) -> str:
    """构建 FAISS 索引的命令行入口。"""

    vector_store = build_vector_store(
        knowledge_base_path=knowledge_base_path,
        vector_store_path=vector_store_path,
        embeddings=embeddings,
    )

    settings = get_settings()
    store_path = vector_store_path or settings.vector_store_path

    return f"FAISS 索引构建完成：{store_path}，文档数量：{vector_store.index.ntotal}"


if __name__ == "__main__":
    print(build_index_command())
