from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional

import requests

class AuthProvider(ABC):
    @abstractmethod
    def apply(self, request_kwargs: Dict) -> None:
        pass

@dataclass(slots=True)
class NoAuthProvider(AuthProvider):
    def apply(self, request_kwargs: Dict) -> None:
        return

@dataclass(slots=True)
class BasicAuthProvider(AuthProvider):
    username: str
    password: str

    def apply(self, request_kwargs: Dict) -> None:
        request_kwargs["auth"] = requests.auth.HTTPBasicAuth(self.username, self.password)

@dataclass(slots=True)
class BearerAuthProvider(AuthProvider):
    token: str

    def apply(self, request_kwargs: Dict) -> None:
        headers = request_kwargs.setdefault("headers", {})
        headers["Authorization"] = f"Bearer {self.token}"

@dataclass(slots=True)
class HeaderAuthProvider(AuthProvider):
    header_name: str
    header_value: str

    def apply(self, request_kwargs: Dict) -> None:
        headers = request_kwargs.setdefault("headers", {})
        headers[self.header_name] = self.header_value


def build_auth_provider(auth_config: Optional[Dict]) -> AuthProvider:
    if not auth_config:
        return NoAuthProvider()

    auth_type = auth_config.get("type", "none").lower()

    if auth_type == "none":
        return NoAuthProvider()

    if auth_type == "basic":
        return BasicAuthProvider(
            username=auth_config["username"],
            password=auth_config["password"],
        )

    if auth_type == "bearer":
        return BearerAuthProvider(token=auth_config["token"])

    if auth_type == "header":
        return HeaderAuthProvider(
            header_name=auth_config["header_name"],
            header_value=auth_config["header_value"],
        )

    raise ValueError(f"Unknown auth type: {auth_type}")