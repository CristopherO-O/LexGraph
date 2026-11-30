# LexGraph: extração de entidades e relações com um modelo de linguagem

**Trabalho Prático 2 — Inteligência Artificial**  
**Professora:** Érica Carvalho  
**Integrantes:** Alan Vale, Cristopher Resende e Rodrigo Rezende  
**Entrega:** 30/11, até 23h59, via SIGAA  
**Apresentação:** 01 ou 03/12

Antes da entrega, revisar as anotações usadas na avaliação.

## Resumo

Este trabalho apresenta o LexGraph, uma aplicação desktop que usa um modelo de linguagem local para identificar entidades e relações em textos em português e organizá-las em um grafo. O sistema integra o Qwen2.5 3B instruct pelo Ollama, solicita uma resposta estruturada em JSON, valida os dados em Python e apresenta o resultado em forma de grafo e lista. Em uma avaliação exploratória de dez sentenças anotadas manualmente, todas as respostas passaram pela validação de schema. O F1 micro foi 0,895 para entidades e 0,737 para relações; seis grafos corresponderam exatamente à referência. Os resultados mostram que a saída estruturada funciona, mas ainda há erros de direção, escolha de rótulo e omissão de entidades.

**Palavras-chave:** PLN; LLM; reconhecimento de entidades; extração de relações; grafo de conhecimento.

## 1. Introdução

Informações importantes em textos costumam aparecer misturadas à linguagem natural. Para encontrar uma pessoa, uma organização ou a relação entre duas entidades, é necessário ler e interpretar cada trecho. O LexGraph explora uma forma de automatizar parte desse trabalho: recebe texto e monta uma representação explícita das entidades e relações mencionadas.

O projeto trata de extração de informação, com foco em reconhecimento e classificação de entidades e extração de relações. Por exemplo, a frase “Albert Einstein é um físico alemão” pode ser representada por três entidades — `Albert Einstein` (pessoa), `físico` (profissão) e `alemão` (nacionalidade) — e duas relações entre elas.

O objetivo foi construir uma aplicação funcional que demonstrasse o uso de um LLM pré-treinado em uma tarefa de PLN, com saída estruturada, validação e avaliação básica. O sistema é um protótipo acadêmico; seus resultados precisam ser revisados por uma pessoa.

## 2. Fundamentação teórica

### 2.1 Modelos de linguagem

Um modelo de linguagem aprende padrões de texto durante o pré-treinamento e pode ser ajustado para seguir instruções. Modelos instruct recebem comandos em linguagem natural e produzem respostas condicionadas por esses comandos. Neste projeto, o modelo não foi treinado nem teve seus pesos ajustados: ele recebeu instruções, um exemplo de saída e o texto a analisar.

O Qwen2.5 é uma família de modelos de pesos públicos. Seu relatório técnico descreve melhorias de pós-treinamento relacionadas a seguimento de instruções e análise de dados estruturados [1]. Essas capacidades motivam seu uso, mas não garantem acerto na tarefa específica do LexGraph; por isso, o sistema também foi avaliado em exemplos próprios.

### 2.2 Reconhecimento de entidades e extração de relações

O reconhecimento de entidades nomeadas (NER) localiza menções no texto e atribui classes, como pessoa, organização e local. A extração de relações identifica relações semânticas entre essas menções [2]. O LexGraph combina as duas tarefas em uma única solicitação ao LLM. A saída é representada como triplas direcionadas: entidade de origem, rótulo da relação e entidade de destino. Essa estrutura pode ser exibida como um grafo.

### 2.3 Saída estruturada e validação

Uma resposta em JSON facilita a integração entre modelo e aplicação, mas JSON válido, por si só, não garante que o conteúdo seja verdadeiro ou correto. O Ollama permite restringir respostas usando um JSON Schema [4]. O LexGraph deriva o schema dos modelos Pydantic e valida a resposta novamente em Python [5]. Também verifica se os trechos das entidades aparecem na sentença, se os tipos e rótulos pertencem ao vocabulário definido e se as relações apontam para entidades existentes.

## 3. Modelo utilizado

Foi usado **`qwen2.5:3b-instruct`** pelo Ollama. A biblioteca oficial do Ollama lista a variante de 3 bilhões de parâmetros com aproximadamente 1,9 GB, quantização `Q4_K_M` e contexto de 32 mil tokens [3]. O modelo instruct foi escolhido por aceitar instruções, ser disponibilizado para uso local e ter tamanho compatível com uma máquina com 8 GB de RAM.

A execução local evita enviar os textos a uma API remota e torna a demonstração independente de um serviço comercial. O computador usado tem uma GPU NVIDIA GeForce GTX 1650 Mobile/Max-Q identificada, mas não foi possível confirmar que o Ollama a utilizou; assim, os tempos registrados não são apresentados como benchmark de GPU. Não foi feita comparação com outros modelos, e a escolha não deve ser interpretada como prova de que esse é o melhor modelo para a tarefa.

## 4. Metodologia

### 4.1 Aplicação

O aplicativo foi implementado em Python. A interface gráfica usa PySide6, o Ollama fornece a inferência local e Pydantic valida os dados. O sistema também usa `python-docx` para documentos Word e `pypdf` para PDFs com texto selecionável.

O processamento segue estas etapas:

1. O usuário digita texto ou abre um arquivo `.docx` ou PDF.
2. A interface separa o conteúdo em sentenças e envia cada uma ao serviço de extração.
3. O prompt pede todas as entidades relevantes e as relações afirmadas, sem acrescentar conhecimento externo.
4. A solicitação inclui o schema JSON derivado de `Extraction`.
5. Pydantic valida a resposta; o serviço descarta entidades sem trecho correspondente na sentença e relações de uma entidade consigo mesma.
6. A aplicação monta o grafo, reúne entidades repetidas e exibe grafo e lista. O resultado pode ser salvo em JSON.

O vocabulário contém dez tipos de entidade — entre eles `PESSOA`, `ORGANIZACAO`, `LOCAL`, `PROFISSAO`, `NACIONALIDADE`, `DATA`, `OBRA` e `EVENTO` — e quinze rótulos de relação, como `TEM_PROFISSAO`, `NASCEU_EM`, `LOCALIZADO_EM`, `CRIOU` e `OCORREU_EM`. A versão atual do contrato é `1.0`.

### 4.2 Prompt e inferência

O prompt está em `src/services/extraction.py`. Ele define as categorias, exige que os textos das entidades sejam copiados da sentença, orienta a não incluir fatos externos e inclui um exemplo em português. A temperatura é configurada como zero. O modelo recebe uma sentença por chamada; não há fine-tuning.

### 4.3 Conjunto de avaliação

Foi criado um conjunto exploratório de dez sentenças, com referências anotadas manualmente e armazenadas em `scripts/evaluate.py`. Os exemplos cobrem profissão, nacionalidade, nascimento, obra e autor, evento e data, organização e local, parentesco, uma frase sem relação e uma frase negada. A avaliação é reproduzível com:

```bash
.venv/bin/python scripts/evaluate.py
```

As entidades são consideradas corretas quando trecho normalizado e tipo coincidem com a referência. As relações são consideradas corretas quando origem, rótulo e destino coincidem. A normalização ignora caixa e espaços repetidos, mas não aceita sinônimos ou rótulos aproximados.

Foram calculadas precisão, revocação e F1 micro para entidades e relações. Também foram medidos o percentual de respostas válidas no schema, a proporção de grafos exatamente iguais à referência e o tempo médio por sentença. A análise qualitativa observou entidades omitidas ou extras, rótulos incorretos, relações omitidas ou extras e direção invertida.

## 5. Resultados

Uma chamada demonstrativa para “Albert Einstein é um físico alemão” identificou as três entidades esperadas e as relações `TEM_PROFISSAO` e `TEM_NACIONALIDADE`.

Na avaliação de dez sentenças com `qwen2.5:3b-instruct`, foram obtidos:

| Medida | Resultado |
|---|---:|
| Respostas válidas pelo schema | 10/10 (100%) |
| Precisão de entidades | 1,000 |
| Revocação de entidades | 0,810 |
| F1 de entidades | 0,895 |
| Precisão de relações | 0,700 |
| Revocação de relações | 0,778 |
| F1 de relações | 0,737 |
| Grafos exatamente iguais à referência | 6/10 (60%) |
| Tempo médio observado por sentença | 1,82 s |

As respostas da rodada apresentaram formato válido em todos os casos. Isso indica que a combinação do schema e da validação foi suficiente para manter a estrutura esperada nesse conjunto. A correspondência semântica foi menor: o modelo não recuperou todas as entidades em algumas frases e cometeu erros de relação.

### 5.1 Análise dos erros

- Em “A Revolução Francesa ocorreu em 1789”, as entidades foram identificadas, mas a relação `OCORREU_EM` saiu na direção inversa.
- Em “João e Maria são irmãos”, o modelo usou `PARTE_DE` nas duas direções em vez de `PARENTE_DE`.
- Em “Ana e Bruno chegaram cedo”, não retornou as duas entidades.
- Em “O texto não afirma que Ana trabalha no hospital”, não retornou as entidades mencionadas. Não inventou a relação negada, mas a extração ficou incompleta.

O conjunto tem apenas dez exemplos, foi construído para este trabalho e foi anotado manualmente. Os resultados servem como avaliação inicial, não como estimativa de desempenho em textos gerais. Uma avaliação maior, com mais anotadores e categorias linguísticas, pode alterar as métricas.

## 6. Limitações

O vocabulário fixo não representa toda relação possível em português. A saída pode omitir menções, atribuir tipos incorretos ou escolher uma relação próxima, porém errada. A validação de formato não resolve esses problemas semânticos.

O processamento sentença a sentença não resolve pronomes ou referências que dependem de frases anteriores. O app não faz OCR de PDFs escaneados. O conjunto de avaliação é pequeno, não há baseline de comparação nem avaliação independente por outro anotador, e não foi confirmada a aceleração por GPU.

## 7. Considerações finais

O LexGraph demonstra uma aplicação prática de LLM em PLN: extrair entidades e relações, validar a saída e visualizar a informação como grafo. A aplicação funciona de ponta a ponta e permite testar modelos locais sem construir um modelo próprio.

Na avaliação inicial, a estrutura foi válida em todos os exemplos, mas o grafo completo coincidiu com a referência em seis de dez sentenças. A diferença entre validade do JSON e correção semântica é um resultado central do projeto. Como próximos passos, recomenda-se ampliar o conjunto, comparar modelos, revisar o prompt para direção e negação e incluir revisão manual dos grafos.

## 8. Como executar

Na pasta do projeto, instale as dependências Python, inicie o Ollama e baixe o modelo:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
sudo systemctl enable --now ollama
ollama pull qwen2.5:3b-instruct
.venv/bin/python src/app.py
```

Para rodar a avaliação, use `.venv/bin/python scripts/evaluate.py`. O código-fonte e os detalhes de uso estão no [README](README.md).

## Referências

1. QWEN TEAM et al. [Qwen2.5 Technical Report](https://arxiv.org/abs/2412.15115). 2024.
2. ZHAO, Xiaoyan et al. [A Comprehensive Survey on Relation Extraction: Recent Advances and New Frontiers](https://arxiv.org/abs/2306.02051). 2023.
3. OLLAMA. [Qwen2.5 — modelos e tamanhos disponíveis](https://ollama.com/library/qwen2.5/tags).
4. OLLAMA. [Structured Outputs](https://docs.ollama.com/capabilities/structured-outputs).
5. PYDANTIC. [Models and validation](https://docs.pydantic.dev/latest/concepts/models/).
