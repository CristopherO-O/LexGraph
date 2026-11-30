from typing import Protocol

from domain.errors import AppError


class ProviderError(AppError):
    """Falha do runtime de inferência (indisponível, modelo ausente, timeout)."""


class ModelProvider(Protocol):
    """Contrato mínimo para trocar Ollama por outro runtime (ex.: llama.cpp)."""

    def list_models(self) -> list[str]: ...

    def chat_json(self, model: str, messages: list[dict], schema: dict) -> str:
        """Retorna o texto da resposta, gerado sob o JSON Schema informado."""
        ...
