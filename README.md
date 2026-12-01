# LexGraph

Aplicativo desktop que extrai entidades e relações de textos usando modelos locais pelo [Ollama](https://ollama.com) e exibe o resultado em um grafo.

## Instalação no Arch Linux

Instale o Ollama. Para placas NVIDIA, use `ollama-cuda`; para AMD, `ollama-rocm`.

```bash
sudo pacman -S ollama-cuda
sudo systemctl enable --now ollama
```

Na pasta do projeto, instale as dependências e baixe um modelo:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
ollama pull qwen2.5:3b-instruct
```

Abra o aplicativo:

```bash
.venv/bin/python src/app.py
```

Para outras distribuições, veja a [página de instalação do Ollama](https://ollama.com/download).

## Usar o aplicativo

Escolha um modelo, digite um texto e clique em **Analisar texto**. Também é possível abrir arquivos `.docx` e PDFs com texto selecionável. PDFs escaneados precisam de OCR, que não está incluído.

A aba **Grafo** mostra as relações; **Lista** apresenta os mesmos dados em texto. Use **Salvar grafo** para exportar em JSON. A opção **Importar GGUF** registra um arquivo da pasta `Models/` no Ollama.

## Modelos

Para baixar um modelo pelo Ollama:

```bash
ollama pull qwen2.5:3b-instruct
```

Para importar um arquivo GGUF, coloque-o em `Models/` e use **Importar GGUF** no aplicativo. Também dá para usar o script:

```bash
scripts/models.py                 # lista modelos e importa GGUFs de Models/
scripts/models.py qwen2.5:3b      # seleciona um modelo do Ollama
scripts/models.py meu-modelo.gguf # importa e seleciona um GGUF
```

Importar um GGUF não garante que o modelo seja compatível. O teste de execução acontece quando o Ollama carrega o modelo.

## Linha de comando

Para extrair sem abrir a interface:

```bash
scripts/extract.py "Albert Einstein é um físico alemão."
```

O comando usa o modelo selecionado no app. Para escolher outro, passe `--model`. Para juntar o resultado a um grafo existente, use `--graph caminho.json`.

Para repetir a avaliação básica do modelo:

```bash
.venv/bin/python scripts/evaluate.py
```

O [relatório técnico em Markdown](RELATORIO.md) contém a metodologia, os resultados e as referências. O [PDF para entrega](RELATORIO.pdf) foi gerado a partir dele.
