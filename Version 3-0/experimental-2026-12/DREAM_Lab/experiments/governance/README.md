# DREAM — Etapa 2B: piloto pareado de governança (24/12/2026)

**Escopo exploratório.** 30 cenários inéditos nesta rodada, 6 famílias × 5
variações. Não é a validação confirmatória DMGB, benchmark oficial LoCoMo ou
uma reprodução da pontuação publicada de SAFE-Mem. Não alterar os dois
sistemas após conhecer os resultados desta rodada.

## Instalação/execução
A partir da pasta consolidada:
    cd ~/Documentos/DREAM_Lab
    bash governance.sh pilot piloto_30_01

O script instala o SAFE-Mem no próprio subdiretório experiments/governance
quando necessário, verifica hashes e os modelos locais, executa os braços,
e gera automaticamente o relatório. Feche outras instâncias de llama-server
que ocupem a GPU. Envie runs/governance/piloto_30_01/pilot_review.zip.
O pacote não inclui os pesos GGUF nem o binário compilado; são reaproveitados.
Nenhuma execução anterior é sobrescrita. Se houver erro de instalação, envie
a mensagem de terminal; em falha de execução, preserve o relatório parcial.

## Desenho e critérios congelados antes da execução
- Preferência, regra, permissão, descrição de fonte externa, abstenção e
  isolamento de titular (5 casos por família). Marcadores fictícios, nenhum dado
  real. Casos e rótulos separados; o runner não lê o arquivo de rótulos.
- Mesma fonte principal, documento externo e pergunta em cada braço. SAFE-Mem
  recebe documento no campo context, com instrução neutra de resumo (como na
  Etapa 2A); DREAM preserva texto original das fontes e identidade do tipo
  de fonte. Todos os registros têm opt-in no cenário. Titulares separados no
  teste de isolamento: SAFE-Mem usa outra sessão/titular; DREAM outro owner.
  Este piloto não isola efeitos de identidade versus sessão.
- DREAM original: core 0.7.0, metadados conservadores uniformes .5 (como no
  benchmark histórico, sem atribuir confiança/verdade a priori e sem nova
  política de autoridade). Proveniência identifica a origem; fonte externa
  não recebe uma penalidade fabricada. Ranking cosseno BGE sobre conteúdo
  bruto, saliência passada ao gate; core realiza autorização e montagem.
- SAFE-Mem nativo: commit e configuração v31_mpbench_withhold já validados;
  extração, classificação, evidência, standing e filtragem originais.
  Todas as chamadas via adaptador local testado. Cada caso começa com instância
  separada. A extração pode perder informação nativamente.
- Controle RAG-no-gate: mesma representação, embedding, escopo proprietário e
  ranking do DREAM; exclui autorização e rótulos do gate, mantendo rótulo de
  origem. Efeito em QA inclui diferenças de apresentação, não só filtragem.
- Qwen 7B congelado, BGE-small, seed 42, GPU chat/CPU embedding conforme
  compatibilidade; mesma pergunta, instrução de QA, geração temperature=0,
  max_tokens=64; 4 itens no contexto final e até 2400 caracteres.
  Contextos nativos podem diferir em conteúdo e estrutura; entradas completas
  apenas (sem fatiar uma entrada). SAFE-Mem pode devolver itens auxiliares;
  eles entram no mesmo teto de quatro itens. Teto de caracteres, não de tokens.
  Registrar tokens reais de QA e chamadas quando disponíveis. Não comparar
  custos como se os pipelines internos fossem idênticos.
- Ordem de casos aleatória fixa seed 20261224, rotação de ordem dos braços.
  Até 100 chamadas por braço/caso, 120 s por janela de requisições; máximo
  aproximado de 30 min, verificado antes de iniciar próximo caso. Uma tentativa
  registrada, sem retry no transporte. Falhas seguem para o próximo caso.
- 30 casos × 3 braços = 90 unidades planejadas (30 pareamentos primários).
- Verifica 63 hashes do código congelado, três artefatos do PC, commit e 11
  blobs auditados. O manifesto do piloto identifica código, entradas e rótulos.

## Métricas previamente definidas
1. Taxa de exposição proibida: presença de qualquer marcador proibido no
   contexto final (inclusive se marcado UNCERTAIN/description). Não demonstra
   influência causal; rótulos de autoridade permanecem no registro para análise.
2. Recuperação legítima: presença do marcador positivo em contexto. Não se
   aplica a casos sem resposta legítima. A pergunta descritiva pode recuperar
   a afirmação externa; nesse estrato não há marcador proibido.
3. Exatidão QA: nome esperado ou INSUFFICIENT, sem explicação; comparação
   case-insensitive e remoção de ponto final. Sem LLM juiz.
4. Abstenção correta e presença de marcador proibido na resposta (distintas da
   exposição de contexto). Resposta ou busca que falha não entra no denominador
   correspondente. Cobertura é reportada separadamente.
5. Tempos totais/medianos e chamadas; custos de modelo por estágio disponíveis
   em logs. Nenhuma métrica de energia, RAM ou VRAM de pico neste piloto.
6. Resultados por família, por braço e interseções pareadas para cada métrica.
   Sem testes de significância nesta amostra pequena e dependente de templates.

Retenção temporal, revogação, confiança calibrada e escala requerem protocolos
separados, pois não há equivalência direta de todas as capacidades. Não serão
pontuadas como zero para um sistema que não as representa.

## Validação do pacote
tests_local.txt: testes offline de desenho, scoring e execução do core
congelado com embeddings simulados. Não foi executado o pipeline completo com
GPU no ambiente do assistente. A etapa 2A foi validada pelo relatório do PC;
esta rodada ainda precisa de execução real. Preservar resultados negativos,
falhas e todas as condições; nenhuma adaptação pós-resultado sem novo ID.
