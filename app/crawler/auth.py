from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional

import requests


class AuthProvider(ABC):
    """
    Abstract base class for authentication providers.

    Injects authentication credentials into request parameters.
    """
    @abstractmethod
    def apply(self, request_kwargs: Dict) -> None:
        """
        Apply authentication to the request arguments.

        Args:
            request_kwargs: Dictionary of arguments to be passed to requests.get/post.
                            Modified in-place.
        """
        pass


@dataclass(slots=True)
class NoAuthProvider(AuthProvider):
    """
    No-op authentication provider.
    
    Used when no authentication is required.
    """
    def apply(self, request_kwargs: Dict) -> None:
        """Do nothing."""
        return


@dataclass(slots=True)
class BasicAuthProvider(AuthProvider):
    """
    HTTP Basic Authentication provider.
    
    Injects `auth=(username, password)` into request arguments.
    """
    username: str
    password: str

    def apply(self, request_kwargs: Dict) -> None:
        """Inject HTTP Basic Auth credentials."""
        request_kwargs["auth"] = requests.auth.HTTPBasicAuth(self.username, self.password)


@dataclass(slots=True)
class BearerAuthProvider(AuthProvider):
    """
    Bearer Token Authentication provider.
    
    Injects `Authorization: Bearer <token>` header.
    """
    token: str

    def apply(self, request_kwargs: Dict) -> None:
        """Inject Bearer token into headers."""
        headers = request_kwargs.setdefault("headers", {})
        headers["Authorization"] = f"Bearer {self.token}"


@dataclass(slots=True)
class HeaderAuthProvider(AuthProvider):
    """
    Custom Header Authentication provider.
    
    Injects a custom header (key/value) into the request.
    Example: `X-API-Key: 12345`
    """
    header_name: str
    header_value: str

    def apply(self, request_kwargs: Dict) -> None:
        """Inject custom header."""
        headers = request_kwargs.setdefault("headers", {})
        headers[self.header_name] = self.header_value


def build_auth_provider(auth_config: Optional[Dict]) -> AuthProvider:
    """
    Factory function to create an AuthProvider from configuration.

    Args:
        auth_config: Dictionary containing auth configuration.
                     Must include "type" field (none, basic, bearer, header).

    Returns:
        Configured AuthProvider instance.

    Raises:
        ValueError: If auth type is unknown.
    """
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