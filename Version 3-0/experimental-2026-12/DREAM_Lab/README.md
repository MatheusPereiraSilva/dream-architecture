# DREAM Lab v0.1.6 — laboratório experimental local
Linux / Fedora, Python 3.12, NVIDIA RTX 3060 12 GB. Mantém o DREAM v3 core v0.7.0 congelado, com adaptador semântico do benchmark anterior. Mem0 2.2.1 + Qdrant local e Graphiti 0.31.2 + Kuzu 0.11.3. Os serviços de inferência são iniciados em 127.0.0.1, com telemetry desabilitada; nenhum token de API externa é necessário. Downloads iniciais exigem internet; execução após preparação é local.

## Atualização v0.1.6 — reteste controlado do teto de geração Graphiti

Sobreponha somente os arquivos deste ZIP à v0.1.5; pare execuções ativas antes de copiar. Sem reinstalar dependências, baixar modelos, recompilar servidor ou refazer embeddings. DREAM, Mem0 com JSON Schema, prompt e recuperação do Graphiti, métricas e dados permanecem inalterados.

O plano graphiti_7b completou 16/29 perguntas (conv-42). Conv-41 falhou no chunk-4, terceira chamada desse estágio, após 2048 tokens de saída, 3256 tokens de entrada e 33,062 s nessa chamada, com finish_reason=length. Isso identifica truncamento pelo teto de geração, mas não permite distinguir uma resposta legítima longa de geração repetitiva. A intervenção experimental é aumentar apenas o teto Graphiti de 2048 para 4096 tokens em ambas as conversas, via --graphiti-max-tokens. O default continua 2048; a opção registra o valor no plano, que é usado pelo adaptador e cliente nativo. Requisições positivas menores ainda são respeitadas. Contexto permanece 16384. Sem fallback silencioso, sem aceitar resposta truncada, sem alterar a biblioteca, sem aumentar o watchdog: 90 s por requisição, 150 s por episódio/busca, 64 chamadas e 3 falhas por estágio, 600 s por unidade neste plano. O aumento do teto não garante conclusão, e o contexto efetivo continua limitado pelo servidor.

O diagnóstico registra o tipo de response_format e se há um schema explícito, sem registrar nem alterar seu corpo ou prompt. O summary inclui response_formats, schema_requests, truncations, max_completion_tokens_observed e last_invalid; schema_requests significa que um schema está presente no payload observado, não prova que a geração foi restringida pelo servidor.

### Reteste isolado

    ./start.sh doctor
    .venv/bin/python -m unittest discover -s tests -q
    ./start.sh plan graphiti_016_7b --preset holdout --engines Graphiti --model models/qwen7b.gguf --context 16384 --graphiti-max-tokens 4096 --unit-timeout 600 --save-context --match-run graphiti_7b
    ./start.sh run graphiti_016_7b --keep-going
    ./start.sh report graphiti_016_7b

Execute as duas conversas do zero (13 e 16 perguntas). Preserve o plano anterior. Não misture a conv-42 anterior com a nova conv-41; os resultados são protocolo distinto. Envie report.zip e review.zip de runs/graphiti_016_7b mesmo em cobertura parcial; o review pode conter textos, revise antes de compartilhar. Se houver novo truncamento, analisar o formato de resposta e o cliente Graphiti instalado antes de aumentar novamente os limites.

Validação: 48 testes locais aprovados, quatro novos (teto configurável, preservação de schema/limite menor, rejeição de truncamento e relatório do diagnóstico). A execução real Graphiti + Qwen 7B + CUDA ainda deve ocorrer no PC do usuário; os testes usam transporte simulado para a alteração e não validam a qualidade do modelo.

## Atualização v0.1.5 — geração estruturada do Mem0

Sobreponha somente os arquivos deste ZIP à v0.1.4, mantendo os caminhos internos. Pare qualquer execução anterior. Não reinstale dependências, recompile, baixe modelos ou refaça os embeddings. Núcleo DREAM, variantes, Graphiti, seleção, recuperação, métricas e geração das respostas finais permanecem inalterados.

O reteste v0.1.4 confirmou que as seis respostas inválidas tinham itens de memory que não eram objetos. As duas unidades esgotaram as três tentativas nos chunks 2 e 8 (índices iniciados em zero), respectivamente. A API OpenAI do Mem0 instalado repassa response_format ao cliente. O servidor já havia passado um smoke test JSON Schema simples (city). A v0.1.5 usa schema explícito desde a primeira chamada de extração nativa: memory é um array de objetos com text string obrigatório. A lista pode estar vazia; campos adicionais são permitidos para não proibir metadados do prompt original. Não acrescenta fatos, não converte strings, não descarta elementos inválidos e não altera o primeiro prompt nativo. Mantém validação local e até três tentativas, com lembrete de formato nas retentativas, sem repetir Memory.add. Não muda infer=True, max_tokens=1024, temperatura, embeddings, deduplicação ou a biblioteca instalada.

Antes da ingestão de cada unidade Mem0, um probe sintético passa pelo próprio cliente Mem0 com schema aninhado e exige exatamente um objeto apesar de o prompt pedir uma lista de strings. O probe não chama Memory.add e não grava memórias; não entra na contagem de requisições de ingestão. Seu tempo está incluído no tempo total da unidade. Caso falhe, interrompe a unidade com diagnóstico explícito, sem fallback silencioso. Um probe aprovado não garante conformidade de todas as respostas nem exatidão dos fatos. O schema permite campos extras e valida apenas o contrato mínimo observado no código local; não pretende validar todo o contrato semântico do Mem0.

### Reteste isolado

    ./start.sh doctor
    .venv/bin/python -m unittest discover -s tests -q
    ./start.sh plan mem0_015_7b --preset holdout --engines Mem0 --model models/qwen7b.gguf --context 16384 --unit-timeout 600 --save-context --match-run comparativo_7b
    ./start.sh run mem0_015_7b --keep-going
    ./start.sh report mem0_015_7b

29 perguntas planejadas, 13 em conv-41 e 16 em conv-42, mesma configuração-base do comparativo 7B. Não retome nem modifique os planos antigos. Registre o novo comparador como Mem0 + JSON Schema (adapter v0.1.5), separado da execução original e da v0.1.4. Execute report mesmo em caso de falha; envie report.zip e review.zip da pasta runs/mem0_015_7b. O summary inclui schema_probe, schema_requests, invalid_reasons e última ocorrência por unidade, além dos contadores antigos. O review pode conter textos; revise antes de compartilhar.

Validação local: 44 testes aprovados (seis novos nesta versão), incluindo estrutura do schema, passagem de response_format, preservação do modo legado, probe com falha explícita, ausência de gravação do probe e relatório separado. A máquina de validação não possui Mem0, OpenAI ou o llama-server instalado. O teste integrado real na RTX 3060 é necessário. A implementação de grammar/JSON Schema depende do servidor local; não há garantia de sucesso, nem de equivalência semântica com o formato anteriormente livre.

## Atualização v0.1.4 — contrato JSON de extração do Mem0

Sobreponha somente os arquivos deste ZIP à instalação v0.1.3, preservando os caminhos internos. Não altere a .venv, não reinstale dependências, não baixe modelos, não recompile o servidor nem refaça os embeddings. Pare qualquer execução anterior antes de atualizar. DREAM core, variantes, recuperação, métricas e adaptador Graphiti permanecem inalterados.

O Mem0 2.2.1 espera um objeto JSON com uma lista memory de objetos que contêm text. O erro observado foi AttributeError de str.get durante a ingestão, após a extração. O formato bruto exato da resposta que falhou não foi capturado. O adaptador valida o contrato estrutural antes de entregar a resposta ao código nativo, sem converter strings em fatos, sem descartar itens inválidos e sem interpretar uma chave ausente como lista vazia. A primeira requisição usa o prompt e response_format originais. Em erro estrutural, faz até duas novas chamadas com lembrete de formato, mantendo a mensagem original do usuário; após três respostas inválidas, falha explicitamente. Erros do provedor são propagados, sujeitos ao tratamento nativo. Não repete Memory.add inteiro, não modifica a biblioteca instalada nem desativa infer=True. O limite conta chamadas ao cliente LLM, não eventuais retentativas HTTP internas. A validação é estrutural, não uma verificação de veracidade dos fatos.

### Reteste isolado, mesma seleção e modelo 7B

    ./start.sh doctor
    .venv/bin/python -m unittest discover -s tests -q
    ./start.sh plan mem0_014_7b --preset holdout --engines Mem0 --model models/qwen7b.gguf --context 16384 --unit-timeout 600 --save-context --match-run comparativo_7b
    ./start.sh run mem0_014_7b --keep-going
    ./start.sh report mem0_014_7b

O plano de referência prevê 29 perguntas, em conv-41 (13) e conv-42 (16). --match-run verifica seleção e configuração-base, sem misturar históricos. A alteração do adaptador representa um protocolo novo, mesmo usando a mesma versão e inferência nativa do Mem0. Identifique esse comparador como Mem0 com validação estrutural e retries no relatório científico. Não substitua o resultado original do Mem0. Se houver falha, --keep-going tenta a outra unidade; execute report mesmo nesse caso. Envie runs/mem0_014_7b/report.zip e runs/mem0_014_7b/review.zip (este último contém textos). O arquivo mem0_llm.jsonl registra metadados das tentativas, categorias de erro, duração e quantidade de registros, mas não o conteúdo dos fatos. O summary.json contém mem0_diagnostic de cada unidade.

Validação local: 38 testes aprovados, dos quais nove novos cobrem o contrato, as retentativas, a preservação de requisições, a não repetição de add, a restauração do provedor, a lista vazia e os diagnósticos. Os testes específicos do Mem0 utilizam um cliente e uma memória simulados baseados no trecho da biblioteca fornecido. Ainda é necessário o reteste real Mem0 + Qwen 7B + CUDA na sua máquina. Não há garantia de conclusão ou qualidade semântica.

## Atualização v0.1.3 — limites de ingestão e watchdog

Sobreponha apenas os arquivos deste ZIP à instalação v0.1.2. Não reinstale dependências, não baixe modelos, não recompile o servidor nem refaça os embeddings. Núcleo DREAM v0.7.0, variantes T/E/P, recuperação, métrica textual e adaptador Mem0 inalterados. Se o experimento anterior ainda estiver ativo, encerre-o antes de copiar arquivos. Planos antigos são preservados e não devem ser retomados com os novos hashes.

Problema observado: Graphiti produziu JSON incompleto e repetiu requisições, com ocupação de contexto chegando a 14843/16384 tokens. O contador inclui prompt, não só geração. A correção limita as requisições reais do cliente Graphiti sem fabricar fatos ou preencher JSON inválido.

| Proteção | Limite padrão |
|---|---:|
| Teto HTTP de tokens de saída Graphiti | 2048 (preserva pedidos positivos menores) |
| Tempo por requisição de chat Graphiti | 90 s |
| Tempo por episódio / busca Graphiti | 150 s |
| Orçamento de respostas inválidas por etapa | 3 |
| Orçamento de requisições de chat por etapa | 64 |
| Watchdog do grupo de processos por unidade | 900 s (ajustável por plano) |
| Progresso no terminal | a cada 15 s |

O transporte do cliente Graphiti limita max_tokens (incluindo aliases), preserva prompt e formato estruturado enviado, verifica a resposta original, rejeita JSON inválido/truncamento/estouro de tokens e bloqueia novas requisições quando o orçamento acaba. Não conta tentativas internas que não enviam HTTP. Erros de schema mais específicos continuam a cargo do Graphiti; o orçamento de requisições e os prazos também os limitam. O watchdog encerra somente o grupo iniciado por aquele worker, incluindo seus servidores, com SIGTERM e SIGKILL de contingência. O prazo de 900 s é por conversa × motor, não pelo experimento inteiro; o encerramento tem pequena margem de limpeza. Processos travados no kernel podem não terminar imediatamente. Esta alteração controla a falha; não garante que o Qwen 3B consiga concluir toda ingestão.

### Teste isolado da validação anterior

    ./start.sh doctor
    .venv/bin/python -m unittest discover -s tests -q
    ./start.sh plan graphiti_013 --preset holdout --engines Graphiti --save-context --match-run validacao_012 --unit-timeout 600
    ./start.sh run graphiti_013 --keep-going
    ./start.sh report graphiti_013

O recorte corresponde a 29 perguntas (conv-41 e conv-42). --match-run verifica seleção completa de perguntas/turnos/blocos, hashes de dataset/cache/modelo/servidor, seed, top-k, orçamento, contexto, threads e modo GPU. Registra nome e hash do plano de referência, sem modificar seus arquivos. Os novos limites de ingestão são uma mudança de protocolo declarada; os resultados do Graphiti deste plano não são retroativamente incorporados ao resultado v0.1.2. --keep-going tenta a segunda conversa mesmo se a primeira falhar e retorna código não zero se houver falhas; os relatórios são gerados mesmo com cobertura parcial. Uma unidade interrompida pode ser retomada no mesmo plano novo, reiniciando sua ingestão, sem repetir unidades completas. Não remova checkpoints nem misture execuções.

Envie runs/graphiti_013/report.zip e runs/graphiti_013/review.zip (este último tem textos; revise antes de compartilhar). Em falha, o report inclui contagem de chamadas, erros e último evento de guard. Detalhes no worker.log, status.json e graphiti_llm.jsonl de cada tentativa (metadados, sem prompt/response). O log progress.json mostra bloco/pergunta corrente. A geração malformada pode persistir; nesse caso vamos avaliar outro modelo de maneira controlada, não dar zeros artificiais ao Graphiti.

Os relatórios agora contêm:
- metrics_common e metrics.csv: interseção de **todos** os motores, como antes.
- complete_engines_only: comparação dos motores com 100% de cobertura, registrando excluídos.
- pairwise_common: pares calculados somente sobre perguntas compartilhadas.
- metrics_available_unmatched e metrics_available.csv: resultados individuais de unidades completas, não compare médias com conjuntos diferentes.

Após revisar o teste isolado, o benchmark médio pode ser planejado com `./start.sh plan medio_013 --preset medium --ablation --save-context` (146 perguntas por configuração; 1022 respostas planejadas). Não execute antes de verificarmos se o Graphiti funciona. Se precisar ampliar o watchdog de uma unidade em um plano maior, defina --unit-timeout antes de criar o plano, registrando essa diferença.

Validação local: 29 testes aprovados, incluindo servidor HTTP de teste em loopback, limites de tokens efetivos, circuit breaker para JSON truncado, timeout e encerramento real de subprocesso descendente, pares e cobertura parcial, referência ao plano anterior e integridade do núcleo. A seleção de 29 perguntas foi comparada byte a byte em seus objetos com o plano enviado, e a seleção média tem 146 perguntas. A máquina de validação não dispõe do Graphiti/OpenAI e dos modelos CUDA instalados; o teste real de integração Graphiti + llama-server precisa ocorrer no seu PC.

## Atualização anterior v0.1.2 — estudo de ablação (experimental)

Copie os arquivos deste ZIP sobre a instalação v0.1.1; preserve os caminhos internos. Não reinstale, não recompile e não refaça os embeddings. O core publicado permanece congelado. Os relatórios anteriores continuam acessíveis, mas os planos anteriores não podem ser retomados com novos hashes de código.

    ./start.sh doctor
    .venv/bin/python -m unittest discover -s tests -q
    ./start.sh plan ablacao_012 --preset pilot --ablation --save-context
    ./start.sh plan validacao_012 --preset holdout --ablation --save-context
    ./start.sh run ablacao_012
    ./start.sh report ablacao_012
    ./start.sh run validacao_012
    ./start.sh report validacao_012

A flag --ablation seleciona DREAM, DREAM-T, DREAM-E, DREAM-P, DREAM-TEP, Mem0 e Graphiti. Sem a flag, os três motores originais permanecem como padrão; --engines permite variantes individuais. O piloto usa as mesmas 17 perguntas, duas conversas, 24 turnos. A validação holdout usa as próximas duas conversas (exclui as duas do piloto), 60 turnos por conversa e 29 perguntas elegíveis com o dataset fixo. Crie ambos os planos antes de executar, não altere parâmetros com base no piloto antes da validação. Holdout significa separado deste piloto, não garante que não tenha aparecido em estudos anteriores.

| Variante | Intervenção |
|---|---|
| DREAM | baseline original |
| DREAM-T | interpreta expressões temporais explícitas em inglês ancoradas na data de registro |
| DREAM-E | promove até dois vizinhos de até dois passos na mesma sessão, a partir dos dois primeiros candidatos semânticos |
| DREAM-P | explica à LLM o significado da incerteza, sem alterar rótulos ou autorização |
| DREAM-TEP | T + E + P |
| Mem0 / Graphiti | adaptadores originais, sem novas intervenções |

Protocolo: mesmo modelo, seed, top-K 5, teto de 2400 caracteres de memória, 64 tokens máximos de geração. T acrescenta notas somente a fontes já autorizadas; não altera conteúdo persistente, nem datas de validade ou autoridade. As notas são interpretações de expressões relativas à data de registro (dia, mês ou ano, com precisão preservada), não fatos independentemente verificados. Não interpreta toda a linguagem temporal nem resolve ambiguidades de discurso citado. Se faltar espaço, a nota é omitida; o texto original tem prioridade. E usa apenas ranking e posição no corpus, sem gabarito; mantém relevância semântica original e todos os candidatos passam pelo gate. P adiciona instrução à pergunta, portanto modifica o número de tokens de prompt, mesmo com o mesmo teto de memória. O estudo testa intervenções isoladas e a combinação completa, não todas as interações fatoriais. Não modifica pesos, persistência, políticas de autoridade ou fonte original.

Relatórios:
- report.zip: métricas sem texto; inclui F1 textual, exact, abstenção, tokens, recall de evidência micro/macro e cobertura any/all quando disponíveis, e quantidade de notas temporais por pergunta. Recall de evidência é calculado apenas para as variantes DREAM após a geração; identificadores de origem não estão disponíveis nos adaptadores nativos restantes. Abstenção é uma heurística (resposta vazia ou começa com Insufficient), não uma medida de correção.
- review.zip: somente se --save-context; contém plano, respostas e contextos das tentativas concluídas, com IDs recuperados/admitidos, decisões do gate e interpretações temporais para DREAM. **Contém textos; revise antes de enviar.** Envie os dois ZIPs por execução para avaliação textual e semântica manual. Não há juiz semântico automatizado nesta versão, e o F1 não é o avaliador oficial LoCoMo.

Validação local: os 19 testes do laboratório passaram, incluindo gate real com memória em quarentena, preservação de rótulos/origem, limite de contexto, calendário, expansão, seleção separada, relatório e exportação privada. Replay dos contextos com cache local de embeddings (hash dos vetores diferente do PC): 15/17 contextos baseline idênticos; baseline e expansão recuperaram ambos 14/20 IDs de evidência, sem ganho nesta amostra. Não é uma execução CUDA ou um benchmark de geração, não comprova melhoria. Não alteramos o algoritmo para otimizar as respostas vistas. A geração real das variantes e comparadores deve ser validada no seu PC.

## Atualização anterior de v0.1 para v0.1.1

Substitua somente os arquivos incluídos no ZIP de atualização, preservando suas pastas relativas. Não reinstale dependências, não recompile CUDA, não baixe modelos e não execute prepare novamente. O núcleo DREAM e os adaptadores de memória permanecem inalterados.

O controlador usa duas portas locais dinâmicas por unidade, em vez das portas fixas 8125/8126, e habilita automaticamente LLAMA_ARG_LOG_VERBOSITY=5 no modo GPU. A confirmação de offload continua obrigatória. Cada tentativa registra as portas e a verbosidade em runtime.json e status.json. Como os sockets são liberados antes de iniciar os servidores, uma colisão rara ainda é possível; se ocorrer, repita run. Os logs podem ocupar mais espaço.

Os planos anteriores permanecem disponíveis para consulta e relatório, mas não devem ser retomados com o controlador alterado (verificação de hashes). Crie um novo plano:

    ./start.sh doctor
    ./start.sh plan piloto_011 --preset pilot
    ./start.sh run piloto_011
    ./start.sh report piloto_011

Os dez testes locais do controlador passaram, incluindo alocação real de portas e confirmação simulada de offload. Esta atualização ainda precisa ser validada com os servidores CUDA reais no seu PC.

## 1. Instalação
Extraia o ZIP em uma pasta sua, entre em DREAM_Lab e abra um terminal.
    
    chmod +x *.sh
    ./install.sh

O instalador cria .venv, instala as dependências Python fixadas e o core local. Não altera o sistema, driver ou CUDA, não usa sudo. Exige Python 3.12 (se estiver ausente, tente o pacote python3.12 da sua distribuição ou use um Python 3.12 de outra instalação e rode PYTHON=/caminho/python3.12 ./install.sh).
    
    nvidia-smi
    nvcc --version
    ./build_llama.sh cuda

O driver e o CUDA Toolkit são coisas diferentes. Se nvcc estiver ausente, instale o Toolkit compatível com o seu Fedora pelo guia oficial da NVIDIA: https://docs.nvidia.com/cuda/cuda-installation-guide-linux/. Se precisar de compilador, git, cmake, make e curl, instale pelos repositórios Fedora (por exemplo, sudo dnf install git gcc gcc-c++ cmake make curl). Caso GCC seja incompatível com a versão CUDA, siga a matriz de compatibilidade NVIDIA; não desabilite a verificação de compilador. Veja https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md. O script baixa e compila a revisão b13435, commit 0c93da0d7 (mesma dos testes anteriores). Alternativamente, use um binário CUDA compatível já instalado, via export LLAMA_SERVER=/caminho/llama-server. A revisão usada será registrada. Para CPU, ./build_llama.sh cpu e --cpu no plano.

    ./download.sh
    ./start.sh doctor
    ./start.sh prepare

O download obtém LoCoMo original, BGE-small-en-v1.5 Q8_0 (~36 MB) e Qwen2.5-3B-Instruct Q4_K_M (~2,1 GB). Checa SHA-256; não distribui dados/modelos no ZIP. O dataset vem de https://github.com/snap-research/locomo (URL main, hash fixo; se mudar, recupere a revisão correspondente ou não prossiga). Para arquivo .part inválido após download, mova esse arquivo e repita. A etapa prepare calcula os embeddings semânticos com BGE via llama-server CPU, gera o manifesto e registra hashes. Se interromper esta etapa, repita prepare (embeddings incompletos serão refeitos). Cache completo é reutilizado. Reserve espaço livre também para dependências, build e resultados; 10–15 GB é uma margem inicial razoável, não uma medição do seu PC.

## 2. Primeiro teste (smoke)

    ./start.sh plan primeiro --preset smoke
    ./start.sh run primeiro
    ./start.sh report primeiro

O plano fixa entradas, parâmetros, dependências, código, modelo, binário e seus hashes. O modo GPU é padrão, exige CUDA e verifica sinais de offload no log (caso o formato do log de outro build seja diferente, a unidade poderá ser marcada como não confirmada). Nunca cai silenciosamente para CPU. CLI e worker usam a mesma LLM para ingestão nativa e QA. Cada unidade (arquitetura × conversa) inicia um servidor LLM e um BGE local, fecha ambos ao concluir e registra um checkpoint. Um erro interrompe por padrão; consulte o worker.log indicado e repita run. Unidades completas são ignoradas, falhas recebem outro diretório attempt. O replay de uma unidade interrompida refaz sua ingestão (não há checkpoint por turno). Se tiver certeza de que não há processo ativo após encerramento abrupto, remova runs/<nome>/running.lock, que é um diretório vazio. Não apague logs ou force conclusão.

## 3. Escalas e seleção

| preset | conversas | turnos por conversa | perguntas elegíveis no dataset fixo |
|---|---:|---:|---:|
| smoke | 1 | 6 | 2 |
| pilot | 2 | 24 | 17 |
| medium | 5 | 120 | 146 (até 40 por conversa) |
| full | 10 | todos | 1527 |

    ./start.sh plan piloto --preset pilot
    ./start.sh run piloto
    ./start.sh report piloto
    ./start.sh plan medio --preset medium
    ./start.sh run medio
    ./start.sh plan completo --preset full
    ./start.sh run completo --keep-going

O full possui 5.882 turnos, 1.527 perguntas válidas para cada arquitetura e 1.159 blocos nativos no particionamento atual. Pode durar muitas horas ou mais, especialmente Graphiti. Não há previsão confiável sem medir na GPU. 459 perguntas excluídas: 446 adversariais categoria 5 e 13 sem evidências integralmente mapeadas; escopo retrospectivo answerable. Cada arquitetura ingere exatamente o mesmo prefixo por conversa. Chunks nativos são contíguos, não cruzam sessões, até seis turnos e aproximadamente 1.300 caracteres (um turno longo não é cortado; BGE pode rejeitá-lo e a unidade falhar). Limites customizados:

    ./start.sh plan teste --conversations 2 --turns 60 --questions 10 --engines DREAM Mem0 Graphiti --top-k 5 --context-chars 2400 --seed 42
    ./start.sh plan teste7b --preset pilot --model ~/modelos/modelo-instruct-q4.gguf --context 16384
    ./start.sh plan teste_cpu --preset smoke --cpu

--questions limita por conversa (0=todas), amostra determinística por seed. --turns 0=todos. --engines permite uma seleção. --save-context guarda o contexto privado em cada unidade; não necessário para o relatório. Modelo GGUF customizado deve suportar chat template e geração JSON estruturada; não garantimos compatibilidade. Com a RTX 3060, teste o Qwen 3B primeiro, depois compare um 7B/8B Q4 em um novo plano. Se faltar VRAM, reduza --context (mínimo 8192; Mem0 pode precisar mais de 8K), escolha modelo menor ou execute CPU explicitamente. O modelo 3B é o único validado anteriormente no ambiente CPU.

## 4. Resultados e continuidade
- runs/<nome>/plan.json: plano imutável, IDs de perguntas/turnos e hashes.
- runs/<nome>/units/<engine>/<conversation>/attempt-NNNN: worker.log, logs LLM/BGE, ingest.jsonl, qa.jsonl e status.json; done.json aponta para a tentativa completa.
- runs/<nome>/summary.json: cobertura por arquitetura, métricas no conjunto comum e categorias, falhas.
- runs/<nome>/metrics.csv: pontuações por pergunta (sem texto).
- runs/<nome>/report.zip: plano, métricas, dependências, resumo; envie este ZIP ao ChatGPT para análise. Não contém transcrição nem respostas textuais, mas contém caminhos locais e informações de ambiente: revise antes de compartilhar externamente.

A comparação usa exclusivamente perguntas com processamento exitoso de todas as arquiteturas selecionadas; um erro de infraestrutura não vale zero e não é confundido com resposta incorreta. Cobertura deve ser explicitada. F1 e exact match são métricas textuais próprias, não equivalem ao avaliador oficial LoCoMo. Não se faz claim de superioridade estatística com smoke/pilot. O custo da ingestão DREAM exclui embeddings pré-computados, enquanto Mem0/Graphiti inclui LLM; não compare diretamente esses tempos. Tempo QA mede resposta, não busca; wall_seconds inclui servidor e ingestão. Sem teste de lifecycle, deleção, adversarial ou contradição nesta etapa.

## 5. Escolhas experimentais e limites
DREAM v0.7.0 usa registros de transcrição com metadados neutros (não confirmados) e data de avaliação fixa, adapter semântico BGE, gate/context builder nativos. Não inventa rótulos a partir do gabarito. Mem0 infer=True, transcrição serializada como mensagem do usuário preservando nome do falante e data; busca vetorial Qdrant em memória, BM25 opcional não incluído. Graphiti add_episode com timestamp da sessão tratado como UTC, Kuzu separado por conversa, índices FTS explicitados e consulta híbrida RRF; Kuzu é backend descontinuado/em desuso, não representa Neo4j. Não foi usado reranker adicional. Mesmos modelos, até top-K itens e teto em caracteres (não igualdade exata de tokens). DREAM mantém rótulos de autoridade; Graphiti mantém datas de validade quando disponíveis. Embeddings inteiros pré-computados sem acesso aos rótulos das evidências para ranquear. O código não foi executado em uma GPU nesta entrega: validação local do orquestrador em testes com subprocessos simulados, integridade do núcleo, seleção de perguntas no manifesto real e sintaxe dos scripts. Os adaptadores nativos foram baseados na execução real CPU anterior de duas perguntas, mas esta nova orquestração deve ser validada no seu PC antes de escalar. Não são dados experimentais os fixtures de teste.

## 6. Testes locais

    .venv/bin/python -m unittest discover -s tests -v
    .venv/bin/python -m pytest DREAM_v3_Core_v0.7.0/tests -q

Os 19 testes do laboratório incluem os testes do orquestrador e os das extensões experimentais, conforme descrito no início. O núcleo não foi alterado. O pytest do núcleo pode requerer dependências opcionais de demo/benchmark, consulte README do core.
