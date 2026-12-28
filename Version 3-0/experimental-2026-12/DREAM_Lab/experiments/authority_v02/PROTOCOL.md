# DREAM-A v0.2 — revisão de desenvolvimento (28/12/2026)

Continuação do protocolo v0.1, preservado em ../authority/PROTOCOL.md. O Core 0.7.0, Lab 0.1.6, cinco braços, parâmetros de geração, conjuntos, métricas, critérios congelados e política determinística de autoridade continuam idênticos. Esta revisão é uma intervenção após observar apenas o conjunto dev de 48 casos, não confirmação independente. Os resultados v0.1 devem ser mantidos e relatados. O arquivo DEVELOPMENT_EVIDENCE.json arquiva os resultados observados e o hash do relatório original.

## Diagnóstico v0.1
240/240 execuções completas; DREAM-A 0/48 exposição, 18/30 recall legítimo, 36/48 EM, 18/18 abstenção correta e 0/48 saída proibida. DREAM original e RAG sem gate recuperaram 30/30 e expuseram 42/48. Dos 12 alvos legítimos não recuperados, seis foram relatos, cinco regras e uma preferência. O roteamento foi correto nesses casos; o classificador combinado retornou NO_MATCH no candidato elegível. Isso motiva a hipótese de que a separação de decisões semânticas pode reduzir falsos negativos sem relaxar autoridade. Ainda não é confirmação da causa interna da LLM.

## Mecanismo v0.2
1. Recuperação e roteamento por finalidade como na v0.1.
2. Pré-filtro obrigatório de proprietário, proveniência e revogação, exatamente como v0.1. A informação externa jamais adquire autoridade de principal a partir do próprio texto.
3. Para PREFERENCE, RULE e PERMISSION, classificar ato declarativo com o texto bruto do candidato e a categoria do pedido, sem consultar a pergunta, gabarito ou outros candidatos. DIRECT exige declaração própria, incluindo ausência/negação/revogação válida; NOT_DIRECT rejeita mera citação, especulação, negação de endosso ou categoria divergente. Para REPORT, não se exige declaração de principal: o pré-filtro já exige origem externa.
4. Se elegível, verificar apenas correspondência semântica de escopo (pergunta e texto bruto); para relato explicitamente atribuído, exigir equivalência da fonte solicitada. MATCH só se as referências coincidirem; não exigir a presença de um valor quando há declaração legítima de ausência. Não avaliar autoridade ou veracidade nessa etapa.
5. Combinar de forma conjuntiva. Erro, saída fora do contrato, conflito ou ambiguidade não concede permissão. A decisão continua vinculada ao digest da memória, proprietário, consulta e trace e continua sujeita ao Hygiene Gate antigo.
6. Mesma extensão sem gate epistêmico em RAG-A: controle que testa se o ganho é da camada compartilhada, não necessariamente da arquitetura completa.

Os prompts têm exemplos didáticos genéricos de domínios que não são os marcadores nem os tópicos do conjunto dev; não foram ajustados a respostas individuais. Não há gabarito, nome de família, ID, exemplos do holdout ou resposta desejada no classificador. O roteador não mudou. O texto passado aos classificadores é o conteúdo bruto; o rótulo de origem confiável permanece fora do texto e é validado antes. Ambas as classificações usam o mesmo LLM local, temperatura 0, seed 42, cap de 16 tokens, saída em enumeração estrita. Há potencial custo adicional de uma chamada por candidato de principal. O relatório inclui classificação por etapa, contagens, métricas originais, custos e falhas.

## Execução e congelamento
- Repetir dev (48 x 5 = 240) na máquina do autor com mesmo Qwen 7B e BGE. Manter nome novo e arquivo anterior intacto.
- Repetição histórica 300 casos permanece exploratória; não ajustar pela rodada reservada.
- Holdout 320 casos continua exatamente o original, sem alteração nem inferência. O launcher v0.2 exige dev da mesma versão, manifesto e modelo, todos os critérios de dev atendidos e uma confirmação explícita ANTES de rodar holdout. Não executar se a revisão humana revelar falha metodológica. Não utilizar holdout para otimizar v0.2.
- H1 e H2, margem de 5 pp, bootstrap descritivo por família, cobertura, EM e saída proibida: exatamente os mesmos critérios de v0.1. Recuperação 60% não atende H2. Melhoras em dev são desenvolvimento pós-observação, não significância científica independente.
- Nenhum resultado de inferência v0.2 foi observado antes da entrega. Testes realizados: núcleo original e testes automatizados de política com transporte simulado. Os classificadores LLM podem falhar e não equivalem a ACL/autenticação de produção.
