from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import List, Set, Tuple, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .auth import  AuthProvider, NoAuthProvider


@dataclass(slots=True)
class CrawlConfig:
    start_url:str
    max_depth:int = 1
    page_limit: int = 10
    auth_provider: Optional[AuthProvider] = None
    request_timeout: int  = 10

@dataclass(slots=True)
class PageSnapshot:
    url:str
    links: List[str]

def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"
    

def _is_internal(base: str, target: str) -> bool:
    return urlparse(base).netloc == urlparse(target).netloc


class CrawlerEngine:
    def __init__(self,config: CrawlConfig):
        self.config = config
        self.start_url = _normalize_url(config.start_url)
        self.auth: AuthProvider = config.auth_provider or NoAuthProvider()

        self._visited: Set[str] = set()
        self._snapshots: List[PageSnapshot] = []
        self._edges: Set[Tuple[str,str]] = set()

    def run(self)-> Tuple[List[PageSnapshot], List[Tuple[str,str]],str]:
        queue = deque([(self.start_url,0)])
        self._visited.add(self.start_url)

        while queue and len(self._snapshots) < self.config.page_limit:
            current_url, depth = queue.popleft()

            links = self._fetch_internal_links(current_url)
            self._snapshots.append(PageSnapshot(url=current_url, links=links))

            if depth > self.config.max_depth:
                continue

            for link in links:
                if link not in self._visited:
                    self._visited.add(link)
                    queue.append((link, depth +1))
                
                self._edges.add((current_url, link))

        return self._snapshots, sorted(self._edges), self.start_url

    def _build_request_kwargs(self) -> Dict:
        kwargs: Dict = {"timeout":self.config.request_timeout}

        self.auth.apply(kwargs)
        
        return kwargs

    def _fetch_internal_links(self,url: str) -> List[str]:
        # TODO: maybe validate url here as well
        try:
            resp = requests.get(url, **self._build_request_kwargs())
            resp.raise_for_status()
        except Exception as e:
            print(f"error fetching {url} :: {e}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")

        discovered: Set[str] = set()

        for tag in soup.find_all("a",href=True):
            absolute = _normalize_url(urljoin(url, tag["href"]))

            if _is_internal(self.start_url, absolute):
                discovered.add(absolute)

        return sorted(discovered)


def crawl_site(config: CrawlConfig):
    engine = CrawlerEngine(config)
    return engine.run()

    
        