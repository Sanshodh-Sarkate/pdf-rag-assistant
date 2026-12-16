import io
import re
import time
from collections import deque
from pathlib import Path
from typing import Callable
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup
from langchain_core.documents import Document
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

from rag_chatbot.config import get_data_dir, is_local_mode

# skip this extension  like dont fetch index.png , etc
SKIP_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
    ".ico", ".zip", ".tar", ".gz", ".mp4", ".mp3", ".css", ".js",
}

# dont touch the  this  subflow  
SKIP_NAV_WORDS = (
    "logout", "log out", "sign out", "signout",
    "delete", "remove", "reset", "deactivate",
)

## This  store the login session  
def _get_sessions_dir() -> Path:
    """Return where per-domain browser auth sessions (storage_state) are stored."""
    base = get_data_dir() / "web_sessions" if is_local_mode() else Path("data/web_sessions")
    base.mkdir(parents=True, exist_ok=True)
    return base

## This create the  file name based  on the pasted url  
def _domain_key(url: str) -> str:
    """Normalize a URL's netloc into a safe Windows filename."""
    ## extract the netloc from the url 
    netloc = urlparse(url.strip()).netloc.lower()  
    if not netloc:
        raise ValueError(f"Invalid URL: {url}")
    return re.sub(r"[^a-z0-9._-]", "_", netloc)

## This create the  complate session path  and storage path
def get_session_path(url: str) -> Path:
    """Return the storage_state.json path for a URL's domain."""
    return _get_sessions_dir() / f"{_domain_key(url)}.json"


# this check session path is  alredy exist or not  
def has_saved_session(url: str) -> bool:
    """Return True if an auth session file exists for this URL's domain."""
    return get_session_path(url).exists()


# extract the html content from teh web url 
def _extract_clean_text(html: str) -> str:
    """Strip scripts/styles and return clean visible text from rendered HTML."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)

# This function extract links  from the ppages  
def _extract_same_origin_links(html: str, base_url: str, allowed_netloc: str) -> list[str]:
    """Collect normalized http(s) links belonging to the same domain."""
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []

    for anchor in soup.find_all("a", href=True):
        raw_href = anchor["href"].strip()
        if not raw_href or raw_href.startswith(("mailto:", "tel:", "javascript:")):
            continue

        absolute_url, _ = urldefrag(urljoin(base_url, raw_href))
        parsed = urlparse(absolute_url)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc.lower() != allowed_netloc:
            continue
        if Path(parsed.path).suffix.lower() in SKIP_EXTENSIONS:
            continue

        links.append(absolute_url)

    return links

# This open the external browser  chrom  , edge and  chromium
def _launch_browser(playwright, headless: bool):
    """Launch Edge (built into Windows 10/11), Chrome, or Playwright Chromium."""
    for channel in ("msedge", "chrome", None):
        try:
            if channel:
                return playwright.chromium.launch(channel=channel, headless=headless)
            return playwright.chromium.launch(headless=headless)
        except Exception:
            continue
    raise RuntimeError(
        "No supported browser found. Install Microsoft Edge/Chrome or run: playwright install chromium"
    )

## This save and open the browser for the  login  and open only for the  5 min
def login_and_save_session(url: str, timeout_seconds: int = 300) -> Path:
    """Open a visible browser so the user can log in, then save cookies/localStorage."""
    ##clean url
    clean_url = url.strip()

    session_path = get_session_path(clean_url) ## genarate the  file path based on the domain  
    storage_arg = str(session_path) if session_path.exists() else None
    
    # this create the  playwrite instance   
    with sync_playwright() as p:
        browser = _launch_browser(p, headless=False)## launch browser
        context = browser.new_context(
            storage_state=storage_arg, 
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.goto(clean_url, wait_until="domcontentloaded", timeout=30000) ## go to url page and hold  30 sec

        # Periodically snapshot storage_state while the window is open so closing with 'X' preserves login
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            if page.is_closed():
                break
            try:
                ## store the session in path 
                context.storage_state(path=str(session_path))
            except Exception:
                break
            time.sleep(1.5)

        try:
            browser.close()
        except Exception:
            pass

    if not session_path.exists():
        raise RuntimeError("Login window closed before session could be saved.")

    return session_path


# wait until the entire webpage not load  
def _wait_for_spa_render(page) -> None:
    """Wait for client-side SPA redirects, API calls, and loading spinners to settle."""
    try:
        # get inner text and wait until  8 sec  if charcter < 100
        page.wait_for_function(
            "() => (document.body.innerText || '').trim().length > 100",
            timeout=8000,
        )
    except Exception:
        pass
    try:
        # wait if the innter text contain the some loading face  to 20 sec
        page.wait_for_function(
            "() => !(document.body.innerText || '').toLowerCase().includes('loading')",
            timeout=20000,
        )
    except Exception:
        pass
    try:
        # Returns immediately once active API/PDF fetches finish (up to 25s for slow servers)
        page.wait_for_load_state("networkidle", timeout=25000)
    except Exception:
        pass
    page.wait_for_timeout(2000)
    # If the page body is still minimal (e.g. wrapper waiting on a delayed PDF/iframe fetch), wait a bit more
    try:
        text_len = page.evaluate("() => (document.body.innerText || '').trim().length")
        if text_len < 400:
            page.wait_for_timeout(6000)
            page.wait_for_load_state("networkidle", timeout=10000)
    except Exception:
        pass

# this try to find the lable and nav links   
def _collect_spa_nav_labels(page) -> list[str]:
    """Collect clickable sidebar/nav item labels (including expanded sub-menus)."""
    labels = page.evaluate(
        """() => {
            const navContainers = document.querySelectorAll(
                'aside, nav, [role="navigation"], [class*="sidebar"], [class*="Sidebar"]'
            );
            const useSidebarBounds = navContainers.length === 0;
            const roots = useSidebarBounds ? [document.body] : Array.from(navContainers);
            const seen = new Set();
            const result = [];
            for (const root of roots) {
                const items = root.querySelectorAll('button, [role="button"], [role="menuitem"], li, div, span');
                for (const el of items) {
                    if (el.children.length > 2 || el.closest('table, form')) continue;
                    const rect = el.getBoundingClientRect();
                    if (rect.width === 0 || rect.height === 0) continue;
                    if (useSidebarBounds && rect.left > 300) continue;
                    const style = window.getComputedStyle(el);
                    const tag = el.tagName.toLowerCase();
                    const clickable = tag === 'button' || tag === 'li' || el.hasAttribute('role') || style.cursor === 'pointer';
                    if (!clickable) continue;
                    const text = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                    if (text.length < 2 || text.length > 35 || seen.has(text)) continue;
                    seen.add(text);
                    result.push(text);
                }
            }
            return result;
        }"""
    )
    return [
        lbl for lbl in labels
        if not any(bad in lbl.lower() for bad in SKIP_NAV_WORDS)
    ]


def _click_spa_nav_label(page, label: str) -> bool:
    """Click a visible sidebar/nav item matching `label` using Playwright's real click."""
    try:
        locator = page.get_by_text(label, exact=True).first
        if locator.is_visible(timeout=1500):
            locator.click(timeout=3000)
            return True
    except Exception:
        pass
    return False


# load the  url and open the broweser

def load_url_with_browser(
    url: str, ## webURL
    crawl: bool = False,
    max_depth: int = 2,
    max_page: int = 20,
    cancel_check: Callable[[], bool] | None = None,
) -> list[Document]:
    """Load rendered (and optionally authenticated) pages using Playwright."""
    clean_url, _ = urldefrag(url.strip()) ## remove fragments and whitespace

    allowed_netloc = urlparse(clean_url).netloc.lower()
    session_path = get_session_path(clean_url)
    storage_arg = str(session_path) if session_path.exists() else None

    docs: list[Document] = [] ## store extract doc
    visited: set[str] = set() ## marked track url
    visited_pages = 0  ##count the process pages 
    seen_texts: set[str] = set()
    seen_pdf_urls: set[str] = set() 
    pending_pdfs: list[tuple[str, dict[str, str]]] = []
    queue: deque[tuple[str, int]] = deque([(clean_url, 0)])
  
  ## open the broser into bg for the crewling the webiste
    with sync_playwright() as p:
        browser = _launch_browser(p, headless=True)
        context = browser.new_context(
            storage_state=storage_arg,
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()

    ## This  function check the  reposne and check where PDFfile is  upladed if yes  add in the seen_pdf_url
        def _on_response(response) -> None:
            """Record any 200 application/pdf response so its text can be extracted."""
            try:
                if response.status != 200 or response.url in seen_pdf_urls:
                    return
                ctype = (response.headers.get("content-type") or "").lower()
                if "application/pdf" in ctype:
                    seen_pdf_urls.add(response.url)
                    pending_pdfs.append((response.url, dict(response.request.headers)))
            except Exception:
                pass
        ## This detect the pdf from pending pdf and extract the content  
        def _flush_pending_pdfs() -> None:
            """Download and extract text from any detected PDF responses."""
            while pending_pdfs:
                # take the  pdf and remove from the pending list  
                pdf_url, pdf_headers = pending_pdfs.pop(0)
                try:
                    ## SEMD REQUEST TO THE  PDF_URL AND  SEND ALSO HEADER WITH  30SEC TIMEOUT
                    resp = context.request.get(pdf_url, headers=pdf_headers, timeout=30000)

                    if resp.status != 200:
                        continue
                    # RETURN THE BINARY DATA SO WE STORE THIS INTO THE FILE OBJECT ND THEN READ THE DATA
                    reader = PdfReader(io.BytesIO(resp.body()))

                    for idx, pdf_page in enumerate(reader.pages, start=1):
                        pdf_text = (pdf_page.extract_text() or "").strip()
                        # CHECK  PDF EXTRACT TEXT  IN THE SEEN TASK  
                        if pdf_text and pdf_text not in seen_texts:
                            # ADD IN THE SEEN_TEXT
                            seen_texts.add(pdf_text)
                            # CONVERT THE TEST INTO DOCUMENT
                            docs.append(
                                Document(
                                    page_content=pdf_text,
                                    metadata={
                                        "source": clean_url,
                                        "page_url": pdf_url,
                                        "page": idx,
                                        "source_type": "pdf",
                                    },
                                )
                            )
                except Exception:
                    continue
        ## HERE WE ATTECH THE  EVENT TO THE  PLAYWRITER EVENT : RESPONSE 
        page.on("response", _on_response)

        try:
            # CHECK THE  QUEUE UNTIL  VISITED PAGE  = MAX_PAGE : 20 

            while queue and visited_pages < max_page:
                if cancel_check and cancel_check():
                    break

                current_url, depth = queue.popleft()
                if current_url in visited:
                    continue
                visited.add(current_url)
                visited_pages += 1

                try:
                    # this open the new brwoser page  
                    ## this wit only for the  html loading not  js  loading so  
                    page.goto(current_url, wait_until="domcontentloaded", timeout=25000)

                    _wait_for_spa_render(page)  ## FETCH AND WAIT UNTILE FULL DATA IS  NOT LOADED FOR LIKE THE spa 
                    _flush_pending_pdfs()   ##FETCH THE TEXT FROM THE  PDF  
                    final_url, _ = urldefrag(page.url)
                    visited.add(final_url)
                    html = page.content()
                except Exception:
                    continue

                text = _extract_clean_text(html)
                if text and text not in seen_texts:
                    seen_texts.add(text)
                    docs.append(
                        Document(
                            page_content=text,
                            metadata={
                                "source": clean_url,
                                "page_url": final_url,
                                "source_type": "url",
                            },
                        )
                    )
                


                if crawl and depth < max_depth and visited_pages < max_page:
                    links = _extract_same_origin_links(html, final_url, allowed_netloc)
                    if links:
                        for link in links:
                            if link not in visited:
                                queue.append((link, depth + 1))  ## add the links in Queue
                    elif depth == 0:
                        # Fallback for React/SPA apps that use onClick sidebar/accordion menus
                        nav_queue: deque[str] = deque(_collect_spa_nav_labels(page))
                        clicked_labels: set[str] = set()
                        while nav_queue and visited_pages < max_page:
                            if cancel_check and cancel_check():
                                break
                            label = nav_queue.popleft()
                            if label in clicked_labels:
                                continue
                            clicked_labels.add(label)
                            try:
                                if not _click_spa_nav_label(page, label):
                                    continue
                                visited_pages += 1
                                _wait_for_spa_render(page)
                                _flush_pending_pdfs()
                                # Discover any newly expanded sub-menu items (e.g. under Company / Projects)
                                for new_label in _collect_spa_nav_labels(page):
                                    if new_label not in clicked_labels and new_label not in nav_queue:
                                        nav_queue.append(new_label)

                                nav_url, _ = urldefrag(page.url)
                                nav_text = _extract_clean_text(page.content())
                                if nav_text and nav_text not in seen_texts:
                                    seen_texts.add(nav_text)
                                    visited.add(nav_url)
                                    docs.append(
                                        Document(
                                            page_content=nav_text,
                                            metadata={
                                                "source": clean_url,
                                                "page_url": nav_url,
                                                "nav_label": label,
                                                "source_type": "url",
                                            },
                                        )
                                    )
                            except Exception:
                                continue
        finally:
            browser.close()

    total_chars = sum(len(d.page_content.strip()) for d in docs)
    if total_chars == 0:
        if cancel_check and cancel_check():
            return []
        raise ValueError("No readable text found on this URL (session may have expired).")
    if total_chars < 50:
        raise ValueError("Very little readable text found on this URL.")

    return docs