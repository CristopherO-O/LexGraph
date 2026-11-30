"""Extração de entidades e relações: prompt, chamada ao provedor e validação semântica."""

import json
from typing import NamedTuple

from pydantic import ValidationError

from domain.errors import AppError
from domain.extraction import ExtractedEntity, Extraction
from domain.graph import ENTITY_TYPES, RELATION_LABELS, Graph, normalize
from providers.base import ModelProvider

PROMPT_VERSION = "1"  # subir ao mudar o prompt; registrar a mudança no commit


def _bullets(vocab: dict[str, str]) -> str:
    return "\n".join(f"- {k}: {v}" for k, v in vocab.items())


SYSTEM_PROMPT = f"""Você extrai entidades e relações de UMA sentença em português.
Regras:
1. Use só o que a sentença afirma. Não acrescente fatos do seu conhecimento.
2. "text" deve ser um trecho copiado literalmente da sentença (sem traduzir nem trocar palavras).
3. Relações são direcionadas: source --label--> target.
4. Se não houver entidades ou relações, devolva listas vazias.

Tipos de entidade:
{_bullets(ENTITY_TYPES)}

Rótulos de relação:
{_bullets(RELATION_LABELS)}

Exemplo para "Albert Einstein é um físico alemão.":
{json.dumps({
    "entities": [
        {"text": "Albert Einstein", "type": "PESSOA"},
        {"text": "físico", "type": "PROFISSAO"},
        {"text": "alemão", "type": "NACIONALIDADE"},
    ],
    "relations": [
        {"source": {"text": "Albert Einstein", "type": "PESSOA"}, "label": "TEM_PROFISSAO",
         "target": {"text": "físico", "type": "PROFISSAO"}},
        {"source": {"text": "Albert Einstein", "type": "PESSOA"}, "label": "TEM_NACIONALIDADE",
         "target": {"text": "alemão", "type": "NACIONALIDADE"}},
    ],
}, ensure_ascii=False)}"""

SCHEMA = Extraction.model_json_schema()


class ExtractionError(AppError):
    """Resposta do modelo inválida ou entrada inutilizável."""


class ExtractionResult(NamedTuple):
    graph: Graph  # grafo só desta sentença; junte ao principal com Graph.merge
    warnings: list[str]  # itens descartados pela validação semântica


def build_graph(extraction: Extraction, sentence: str) -> ExtractionResult:
    """Converte a saída do modelo em grafo, descartando o que a sentença não sustenta."""
    graph, warnings, norm_sentence = Graph(), [], normalize(sentence)

    def supported(e: ExtractedEntity) -> bool:
        if normalize(e.text) in norm_sentence:
            return True
        warnings.append(f"'{e.text}' não aparece na sentença; descartado.")
        return False

    for e in extraction.entities:
        if supported(e):
            graph.add_entity(e.text, e.type)
    for r in extraction.relations:
        if not (supported(r.source) and supported(r.target)):
            continue
        source, target = graph.add_entity(r.source.text, r.source.type), graph.add_entity(r.target.text, r.target.type)
        if source.id == target.id:
            warnings.append(f"Relação de '{source.text}' com ela mesma ({r.label}); descartada.")
            continue
        graph.add_relation(source.id, r.label, target.id, sentence)
    return ExtractionResult(graph, list(dict.fromkeys(warnings)))


def extract(sentence: str, model: str, provider: ModelProvider) -> ExtractionResult:
    """Chama o modelo (bloqueante: na UI, rode fora da thread principal)."""
    sentence = " ".join(sentence.split())
    if not sentence:
        raise ExtractionError("Digite uma sentença para extrair entidades e relações.")
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": sentence}]
    raw = provider.chat_json(model, messages, SCHEMA)
    try:
        extraction = Extraction.model_validate_json(raw)
    except ValidationError as e:
        raise ExtractionError(
            f"O modelo '{model}' respondeu fora do formato esperado ({e.errors()[0]['msg']}). "
            "Tente novamente ou escolha outro modelo."
        ) from None
    return build_graph(extraction, sentence)
