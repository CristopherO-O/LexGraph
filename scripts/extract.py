#!/usr/bin/env python3
"""Extrai entidades e relações de uma sentença com o modelo selecionado (teste sem UI).

  python scripts/extract.py "Albert Einstein é um físico alemão."
  python scripts/extract.py "..." --model qwen2.5:7b --graph .lexgraph/graph.json

Com --graph, junta o resultado ao grafo salvo no arquivo (cria se não existir).
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

try:
    import ollama  # noqa: F401
    import pydantic  # noqa: F401
except ModuleNotFoundError:
    venv_python = ROOT / ".venv" / "bin" / "python"
    if venv_python.exists() and Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        os.execv(venv_python, [str(venv_python), __file__, *sys.argv[1:]])  # reexecuta no .venv
    sys.exit("ERRO: dependências ausentes. Rode: python -m venv .venv && .venv/bin/pip install -r requirements.txt")

from domain.errors import AppError  # noqa: E402
from domain.graph import Graph  # noqa: E402
from providers.ollama import OllamaProvider  # noqa: E402
from services.extraction import extract  # noqa: E402

CONFIG = ROOT / ".lexgraph" / "config.json"


def selected_model() -> str:
    try:
        return json.loads(CONFIG.read_text())["selected_model"]
    except (OSError, ValueError, KeyError):
        raise AppError("Nenhum modelo selecionado. Use --model ou 'scripts/models.py <modelo>'.") from None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sentence")
    parser.add_argument("--model")
    parser.add_argument("--graph", type=Path, help="arquivo JSON do grafo acumulado")
    args = parser.parse_args()
    try:
        model = args.model or selected_model()
        print(f"Extraindo com {model}…", file=sys.stderr)
        result = extract(args.sentence, model, OllamaProvider())
        for w in result.warnings:
            print(f"AVISO: {w}", file=sys.stderr)
        graph = result.graph
        if args.graph:
            graph = Graph.load(args.graph) if args.graph.exists() else Graph()
            graph.merge(result.graph)
            graph.save(args.graph)
        print(graph.to_text())
        return 0
    except AppError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrompido.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
