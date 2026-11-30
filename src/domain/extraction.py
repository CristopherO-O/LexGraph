"""Formato que o modelo preenche (enviado ao Ollama como JSON Schema em `format`).

Diferente do Graph, aqui não há IDs: cada relação traz as duas entidades completas.
Assim o modelo não consegue gerar aresta apontando para vértice inexistente; os IDs
são criados em Python ao montar o grafo.
"""

from pydantic import BaseModel, Field

from domain.graph import EntityType, RelationLabel


class ExtractedEntity(BaseModel):
    text: str = Field(min_length=1, description="trecho copiado literalmente da sentença")
    type: EntityType


class ExtractedRelation(BaseModel):
    source: ExtractedEntity
    label: RelationLabel
    target: ExtractedEntity


class Extraction(BaseModel):
    entities: list[ExtractedEntity] = Field(description="todas as entidades, inclusive as sem relação")
    relations: list[ExtractedRelation]
