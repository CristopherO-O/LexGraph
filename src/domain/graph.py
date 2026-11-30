"""Estrutura de dados do grafo: entidades são vértices e relações são arestas direcionadas.

Vocabulário e schema são versionados. Mudança incompatível (remover/renomear tipo ou rótulo,
mudar campos) exige subir SCHEMA_VERSION e explicar no commit.
"""

from itertools import count
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from domain.errors import AppError

SCHEMA_VERSION = "1.0"

ENTITY_TYPES = {
    "PESSOA": "pessoa ou personagem",
    "ORGANIZACAO": "empresa, instituição, governo, time",
    "LOCAL": "cidade, país, lugar",
    "PROFISSAO": "profissão ou ocupação (físico, cientista, professor)",
    "NACIONALIDADE": "nacionalidade ou gentílico (alemão, brasileira)",
    "DATA": "data, ano ou período",
    "OBRA": "livro, teoria, invenção, obra de arte",
    "EVENTO": "acontecimento (guerra, prêmio entregue, eleição)",
    "CONCEITO": "ideia, área do conhecimento, objeto abstrato",
    "OUTRO": "nenhum dos anteriores",
}

RELATION_LABELS = {
    "TEM_PROFISSAO": "pessoa → profissão",
    "TEM_NACIONALIDADE": "pessoa → nacionalidade",
    "NASCEU_EM": "pessoa → local ou data",
    "MORREU_EM": "pessoa → local ou data",
    "LOCALIZADO_EM": "algo → local",
    "TRABALHA_EM": "pessoa → organização ou local",
    "MEMBRO_DE": "pessoa/organização → organização",
    "PARTE_DE": "parte → todo",
    "CRIOU": "autor → obra",
    "RECEBEU": "quem recebe → prêmio/objeto",
    "PARENTE_DE": "pessoa → pessoa (família)",
    "CASADO_COM": "pessoa → pessoa",
    "OCORREU_EM": "evento → local ou data",
    "ESTUDA": "pessoa → conceito ou área",
    "OUTRO": "relação afirmada que não cabe nos rótulos acima",
}

EntityType = Literal[tuple(ENTITY_TYPES)]
RelationLabel = Literal[tuple(RELATION_LABELS)]


def normalize(text: str) -> str:
    """Chave de comparação: ignora caixa e espaços repetidos."""
    return " ".join(text.split()).casefold()


class Entity(BaseModel):
    id: str
    text: str = Field(min_length=1)  # trecho original da sentença
    type: EntityType

    def __str__(self) -> str:
        return f"{self.text} | {self.type}"


class Relation(BaseModel):
    source: str  # id da entidade de origem
    label: RelationLabel
    target: str  # id da entidade de destino
    sentence: str = ""  # sentença que sustenta a relação


class Graph(BaseModel):
    """Grafo acumulado. Use os métodos add_*/merge para manter IDs e arestas consistentes."""

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    entities: list[Entity] = []
    relations: list[Relation] = []

    @model_validator(mode="after")
    def _check_references(self):
        ids = [e.id for e in self.entities]
        if len(ids) != len(set(ids)):
            raise ValueError("há IDs de entidade repetidos")
        for r in self.relations:
            if r.source not in ids or r.target not in ids:
                raise ValueError(f"relação {r.source} -{r.label}-> {r.target} aponta para entidade inexistente")
        return self

    def entity(self, entity_id: str) -> Entity:
        return next(e for e in self.entities if e.id == entity_id)

    def find(self, text: str) -> Entity | None:
        key = normalize(text)
        return next((e for e in self.entities if normalize(e.text) == key), None)

    def add_entity(self, text: str, type: str) -> Entity:
        """Retorna a entidade existente com o mesmo texto (o primeiro tipo vence) ou cria uma nova."""
        if found := self.find(text):
            return found
        ids = {e.id for e in self.entities}
        new_id = next(f"e{i}" for i in count(len(ids) + 1) if f"e{i}" not in ids)
        self.entities.append(entity := Entity(id=new_id, text=" ".join(text.split()), type=type))
        return entity

    def add_relation(self, source: str, label: str, target: str, sentence: str = "") -> Relation:
        relation = Relation(source=source, label=label, target=target, sentence=sentence)
        if not {source, target} <= {e.id for e in self.entities}:
            raise ValueError(f"relação {source} -{label}-> {target} aponta para entidade inexistente")
        for r in self.relations:
            if (r.source, r.label, r.target) == (source, label, target):
                return r
        self.relations.append(relation)
        return relation

    def remove_entity(self, entity_id: str) -> None:
        """Remove o vértice e todas as arestas ligadas a ele."""
        self.entities = [e for e in self.entities if e.id != entity_id]
        self.relations = [r for r in self.relations if entity_id not in (r.source, r.target)]

    def merge(self, other: "Graph") -> None:
        """Junta outro grafo (ex.: resultado de uma sentença), unindo entidades de mesmo texto."""
        ids = {e.id: self.add_entity(e.text, e.type).id for e in other.entities}
        for r in other.relations:
            self.add_relation(ids[r.source], r.label, ids[r.target], r.sentence)

    def to_text(self) -> str:
        lines = ["Entidades:", *(f"  {e}" for e in self.entities)]
        lines += ["Relações:"]
        lines += [f"  {self.entity(r.source).text} —{r.label}→ {self.entity(r.target).text}" for r in self.relations]
        return "\n".join(lines)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Graph":
        try:
            return cls.model_validate_json(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise AppError(f"O arquivo de grafo '{path}' não existe.") from None
        except ValidationError as e:
            raise AppError(
                f"'{path}' não é um grafo válido do LexGraph (schema {SCHEMA_VERSION}): "
                f"{e.errors()[0]['msg']}. Verifique se o arquivo foi editado ou é de outra versão."
            ) from None
