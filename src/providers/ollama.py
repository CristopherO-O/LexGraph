import httpx
import ollama

from providers.base import ProviderError

NOT_RUNNING = (
    "Não foi possível conectar ao Ollama. Inicie com 'sudo systemctl start ollama' "
    "ou 'ollama serve' (ou ajuste OLLAMA_HOST se ele usa outro endereço)."
)


class OllamaProvider:
    def __init__(self, client=None, timeout: float = 300):
        self.client = client or ollama.Client(timeout=timeout)  # lê OLLAMA_HOST
        self.timeout = timeout

    def list_models(self) -> list[str]:
        try:
            return sorted(m.model for m in self.client.list().models)
        except ollama.ResponseError as e:
            raise ProviderError(f"O Ollama respondeu com erro ao listar modelos: {e.error}") from None
        except ConnectionError:
            raise ProviderError(NOT_RUNNING) from None

    def chat_json(self, model: str, messages: list[dict], schema: dict) -> str:
        try:
            response = self.client.chat(
                model=model, messages=messages, format=schema, options={"temperature": 0}
            )
        except ollama.ResponseError as e:
            if e.status_code == 404:
                raise ProviderError(
                    f"O modelo '{model}' não está no Ollama. Atualize a lista de modelos "
                    f"ou instale com 'ollama pull {model}'."
                ) from None
            raise ProviderError(
                f"O Ollama não conseguiu executar '{model}': {e.error}. "
                "Se o modelo foi importado de um GGUF, ele pode ser incompatível; tente outro."
            ) from None
        except ConnectionError:
            raise ProviderError(NOT_RUNNING) from None
        except httpx.TimeoutException:
            raise ProviderError(
                f"'{model}' não respondeu em {self.timeout:.0f} s. Tente uma sentença menor "
                "ou um modelo menor."
            ) from None
        if response.done_reason == "length":
            raise ProviderError(f"A resposta de '{model}' foi cortada pelo limite de tokens. Tente uma sentença menor.")
        return response.message.content
