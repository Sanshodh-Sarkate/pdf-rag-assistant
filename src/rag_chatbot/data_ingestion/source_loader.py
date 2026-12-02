from pypdf.errors import PyPdfError
from pathlib import Path 
from  urllib.parse import urlparse

from langchain_community.document_loaders import (
    Docx2txtLoader,
    PyPDFLoader,
    TextLoader,
    WebBaseLoader,
)

from langchain_core.documents import Document

## check the valid URL
def is_url(value:str)->bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


## load the PDF
def load_pdf_file(file_path: Path)->list[Document]:
    loader =  PyPDFLoader(str(file_path))
    pages =  loader.load()

    for page in pages:
        page.metadata["source"] = file_path.name
        page.metadata["source_type"] = "pdf"
        if "page" in page.metadata and isinstance(page.metadata["page"], (int, float)):
            page.metadata["page"] = int(page.metadata["page"]) + 1
    return pages

## DOCX file
def load_docx_file(file_path: Path) -> list[Document]:
    loader = Docx2txtLoader(str(file_path))
    docs = loader.load()
    for doc in docs:
        doc.metadata["source"] = file_path.name
        doc.metadata["source_type"] = "docx"
    return docs


## load txt file 
def load_text_file(file_path: Path) -> list[Document]:
    loader = TextLoader(str(file_path), encoding="utf-8")
    docs = loader.load()
    for doc in docs:
        doc.metadata["source"] = file_path.name
        doc.metadata["source_type"] = file_path.suffix.lstrip(".").lower()
    return docs

# URL site 
def load_url(url: str) -> list[Document]:           
    loader = WebBaseLoader(web_paths=(url.strip(),))
    docs =  loader.load()
    for doc in docs:
        doc.metadata["source"] = url.strip()
        doc.metadata["source_type"] = "url"
    return docs


def load_source(source: str) -> list[Document]:
    """Load a single PDF, DOCX, TXT/MD file, or website URL into Documents."""
    if not source or not source.strip():
        raise ValueError("Source path or URL cannot be empty.")

    if is_url(source):
        print(f"Loading URL: {source}")
        return load_url(source)

    file_path = Path(source)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = file_path.suffix.lower()
    if ext == ".pdf":
        print(f"Loading PDF: {file_path.name}")
        return load_pdf_file(file_path)
    if ext == ".docx":
        print(f"Loading DOCX: {file_path.name}")
        return load_docx_file(file_path)
    if ext in (".txt", ".md"):
        print(f"Loading Text/Markdown: {file_path.name}")
        return load_text_file(file_path)

    raise ValueError(f"Unsupported file type: {ext}. Supported: .pdf, .docx, .txt, .md, or URL.")    



if __name__ == "__main__":
    # Quick test with your sample PDF
    sample_pdf = Path("documents/Reusable_RAG_Chatbot_Implementation_Plan.pdf")
    if sample_pdf.exists():
        docs = load_source(str(sample_pdf))
        print(f"Loaded {len(docs)} pages from PDF.")

    # Quick test with a public webpage
    web_docs = load_source("https://takeuforward.org/prep-hub/strivers-a2z-dsa-sheet?open=1995%2C1996%2C1997%2C2001")
    print(f"Loaded {len(web_docs)} doc(s) from URL. Preview: {web_docs[0].page_content[:120].strip()}")