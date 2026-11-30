# LexGraph

Aplicativo desktop local que extrai entidades e relações de texto com modelos de IA locais ([Ollama](https://ollama.com)) e mostra o resultado como grafo. Escopo e decisões: [Planejamento.md](Planejamento.md).

> Estado atual: aplicativo desktop com extração via Ollama, visualização do grafo e scripts de linha de comando.

## Aplicativo desktop

Com o ambiente virtual e as dependências instaladas, inicie a interface com:

```bash
.venv/bin/python src/app.py
```

Na janela, atualize a lista de modelos do Ollama, selecione um modelo, digite um texto ou clique em **Abrir documento** para carregar `.docx` ou PDF e clique em **Analisar texto**. O texto extraído fica disponível para revisão antes da análise. PDFs precisam conter texto selecionável; OCR para PDFs escaneados não está incluído. A aba Grafo oferece zoom com a roda do mouse e movimentação com arraste; a aba Lista mostra os mesmos dados em formato textual. **Salvar grafo** exporta o resultado atual como JSON. Arquivos GGUF podem ser registrados no Ollama pela opção **Importar GGUF** (a pasta padrão é `Models/`).

## Instalação

```bash
# Ollama (Arch; use ollama-cuda/ollama-rocm para GPU). Outras distros: curl -fsSL https://ollama.com/install.sh | sh
sudo pacman -S ollama
sudo systemctl enable --now ollama

# Projeto
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Se o Ollama não estiver em `http://127.0.0.1:11434`, defina a variável `OLLAMA_HOST`.

## Adicionar modelos

O Ollama **não** detecta arquivos jogados nas pastas internas dele. Todo modelo precisa ser registrado, de uma destas formas:

1. **Baixar pelo Ollama (recomendado):** `ollama pull qwen2.5:7b-instruct`. Os modelos estão em https://ollama.com/library. Um modelo 7B em Q4 precisa de ~5 GB de RAM/VRAM.
2. **Arquivo `.gguf` com o script:** baixe um GGUF (no Hugging Face, repositórios `*-GGUF`, por exemplo na quantização `Q4_K_M`), coloque em `Models/` e rode o script (veja abaixo).
3. **Manual com `Modelfile`:** para personalizar template ou parâmetros:
   ```bash
   echo 'FROM ./Models/meu-modelo.gguf' > Modelfile
   ollama create meu-modelo -f Modelfile
   ```
   Pesos em Safetensors também podem ser importados assim. Veja https://docs.ollama.com/import.

## Script de modelos

```bash
scripts/models.py                  # lista o Ollama e importa todos os .gguf de Models/
scripts/models.py meu-modelo.gguf  # seleciona; se não estiver no Ollama, importa da pasta
scripts/models.py qwen2.5:7b       # nome do Ollama (com ou sem :tag) ou caminho para .gguf
```

- **Sem parâmetro:** importa os modelos da pasta um por vez. Se um falhar, mostra o erro e segue para o próximo. Os que já estão registrados são pulados.
- **Com parâmetro:** procura no Ollama e depois em `Models/`. O modelo escolhido fica salvo em `.lexgraph/config.json`.
- O nome registrado vem do arquivo: `Qwen2.5-7B.Q4_K_M.gguf` vira `qwen2.5-7b.q4_k_m`.
- Antes de importar, o script recusa arquivo vazio ou que não seja GGUF e modelo dividido (`-00001-of-00003`) com partes faltando. Arquivos `mmproj*` são ignorados.
- Use `--models-dir PASTA` para usar outra pasta.
- Códigos de saída: `0` ok, `1` erro, `3` lote com falhas.

**Importante:** registrar não garante que o modelo rode. O Ollama só valida a arquitetura ao carregar o modelo. Se um modelo importado falhar ao gerar texto, atualize o Ollama ou use outro arquivo. A importação copia o GGUF para o armazenamento do Ollama, então o original em `Models/` pode ser apagado depois.

## Extração (sem UI)

```bash
scripts/extract.py "Albert Einstein é um físico alemão."                 # usa o modelo selecionado
scripts/extract.py "Einstein nasceu em Ulm." --model qwen2.5:7b --graph .lexgraph/graph.json
```

Com `--graph`, o resultado é somado ao grafo salvo (entidades de mesmo texto viram o mesmo vértice). O modelo responde sob JSON Schema (`format` do Ollama), a resposta é validada com Pydantic e entidades cujo texto não aparece na sentença são descartadas com aviso.

Código: `src/domain/graph.py` (vocabulário, `Entity`, `Relation`, `Graph`), `src/domain/extraction.py` (formato preenchido pelo modelo), `src/services/extraction.py` (prompt e validação), `src/providers/ollama.py` (adaptador).

## Testes

```bash
.venv/bin/python -m unittest discover -s tests
```
