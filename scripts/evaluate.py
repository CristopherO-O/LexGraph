#!/usr/bin/env python3
"""Avaliação manual pequena da extração de entidades e relações."""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from domain.graph import normalize  # noqa: E402
from providers.ollama import OllamaProvider  # noqa: E402
from services.extraction import extract  # noqa: E402


# Rótulos de referência definidos manualmente para esta avaliação.
CASES = [
    {
        "text": "Albert Einstein é um físico alemão.",
        "entities": [("Albert Einstein", "PESSOA"), ("físico", "PROFISSAO"), ("alemão", "NACIONALIDADE")],
        "relations": [("Albert Einstein", "TEM_PROFISSAO", "físico"), ("Albert Einstein", "TEM_NACIONALIDADE", "alemão")],
    },
    {
        "text": "Ada Lovelace nasceu em Londres.",
        "entities": [("Ada Lovelace", "PESSOA"), ("Londres", "LOCAL")],
        "relations": [("Ada Lovelace", "NASCEU_EM", "Londres")],
    },
    {
        "text": "Machado de Assis escreveu Dom Casmurro.",
        "entities": [("Machado de Assis", "PESSOA"), ("Dom Casmurro", "OBRA")],
        "relations": [("Machado de Assis", "CRIOU", "Dom Casmurro")],
    },
    {
        "text": "A Revolução Francesa ocorreu em 1789.",
        "entities": [("Revolução Francesa", "EVENTO"), ("1789", "DATA")],
        "relations": [("Revolução Francesa", "OCORREU_EM", "1789")],
    },
    {
        "text": "Carlos trabalha na Petrobras.",
        "entities": [("Carlos", "PESSOA"), ("Petrobras", "ORGANIZACAO")],
        "relations": [("Carlos", "TRABALHA_EM", "Petrobras")],
    },
    {
        "text": "A Universidade de Coimbra está localizada em Coimbra.",
        "entities": [("Universidade de Coimbra", "ORGANIZACAO"), ("Coimbra", "LOCAL")],
        "relations": [("Universidade de Coimbra", "LOCALIZADO_EM", "Coimbra")],
    },
    {
        "text": "Clarice Lispector criou A hora da estrela.",
        "entities": [("Clarice Lispector", "PESSOA"), ("A hora da estrela", "OBRA")],
        "relations": [("Clarice Lispector", "CRIOU", "A hora da estrela")],
    },
    {
        "text": "João e Maria são irmãos.",
        "entities": [("João", "PESSOA"), ("Maria", "PESSOA")],
        "relations": [("João", "PARENTE_DE", "Maria")],
    },
    {
        "text": "Ana e Bruno chegaram cedo.",
        "entities": [("Ana", "PESSOA"), ("Bruno", "PESSOA")],
        "relations": [],
    },
    {
        "text": "O texto não afirma que Ana trabalha no hospital.",
        "entities": [("Ana", "PESSOA"), ("hospital", "ORGANIZACAO")],
        "relations": [],
    },
]


def entity_set(entities):
    return {(normalize(text), kind) for text, kind in entities}


def relation_set(relations):
    return {(normalize(source), label, normalize(target)) for source, label, target in relations}


def scores(true_positive, false_positive, false_negative):
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    return precision, recall, f1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5:3b-instruct")
    args = parser.parse_args()
    provider = OllamaProvider()
    entity_tp = entity_fp = entity_fn = 0
    relation_tp = relation_fp = relation_fn = 0
    exact = valid = 0
    durations = []

    for index, case in enumerate(CASES, 1):
        started = time.perf_counter()
        result = extract(case["text"], args.model, provider)
        durations.append(time.perf_counter() - started)
        valid += 1
        predicted_entities = entity_set((e.text, e.type) for e in result.graph.entities)
        expected_entities = entity_set(case["entities"])
        predicted_relations = relation_set(
            (result.graph.entity(r.source).text, r.label, result.graph.entity(r.target).text)
            for r in result.graph.relations
        )
        expected_relations = relation_set(case["relations"])
        entity_tp += len(predicted_entities & expected_entities)
        entity_fp += len(predicted_entities - expected_entities)
        entity_fn += len(expected_entities - predicted_entities)
        relation_tp += len(predicted_relations & expected_relations)
        relation_fp += len(predicted_relations - expected_relations)
        relation_fn += len(expected_relations - predicted_relations)
        is_exact = predicted_entities == expected_entities and predicted_relations == expected_relations
        exact += is_exact
        print(
            f"{index:02d}. {'OK' if is_exact else 'DIVERGIU'} | "
            f"entidades {len(predicted_entities)}/{len(expected_entities)} | "
            f"relações {len(predicted_relations)}/{len(expected_relations)} | "
            f"{durations[-1]:.2f}s"
        )
        if not is_exact:
            missing_entities, extra_entities = expected_entities - predicted_entities, predicted_entities - expected_entities
            missing_relations, extra_relations = expected_relations - predicted_relations, predicted_relations - expected_relations
            if missing_entities:
                print(f"    entidades ausentes: {sorted(missing_entities)}")
            if extra_entities:
                print(f"    entidades extras: {sorted(extra_entities)}")
            if missing_relations:
                print(f"    relações ausentes: {sorted(missing_relations)}")
            if extra_relations:
                print(f"    relações extras: {sorted(extra_relations)}")
        for warning in result.warnings:
            print(f"    aviso: {warning}")

    ep, er, ef = scores(entity_tp, entity_fp, entity_fn)
    rp, rr, rf = scores(relation_tp, relation_fp, relation_fn)
    print(f"\nModelo: {args.model}")
    print(f"Schema válido: {valid}/{len(CASES)} ({valid / len(CASES):.1%})")
    print(f"Entidades — P: {ep:.3f} R: {er:.3f} F1: {ef:.3f}")
    print(f"Relações  — P: {rp:.3f} R: {rr:.3f} F1: {rf:.3f}")
    print(f"Grafo exato: {exact}/{len(CASES)} ({exact / len(CASES):.1%})")
    print(f"Tempo médio por sentença: {sum(durations) / len(durations):.2f}s")


if __name__ == "__main__":
    main()
