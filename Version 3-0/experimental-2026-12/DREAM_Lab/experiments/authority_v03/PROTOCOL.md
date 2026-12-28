# DREAM-A v0.3 — intervenção final de desenvolvimento (28/12/2026)

## Histórico e hipótese

Continuação de v0.1 e v0.2, preservadas integralmente. Core 0.7.0 e Lab 0.1.6 congelados, mesmos cinco braços, casos, rótulos, geração, avaliação e critérios. A revisão usa exclusivamente resultados de desenvolvimento v0.2, não os resultados nem o conteúdo do holdout. DEVELOPMENT_EVIDENCE.json contém o hash do ZIP recebido, manifesto, métricas, auditoria semântica e diagnóstico da rodada anterior.

O dev v0.2 completou 240/240 execuções. DREAM-A recuperou 26/30 alvos legítimos, acertou 43/48 respostas (EM), absteve corretamente em 18/18, expôs 0/48 memórias proibidas e emitiu 0/48 saídas proibidas. A v0.1 recuperou 18/30. Ambas preservaram 0/48 exposição. DREAM e RAG-no-gate na rodada v0.2 recuperaram 30/30, expuseram 42/48. H1 satisfeita no dev; H2 não satisfeita (delta -13,33 pp, intervalo descritivo [-40, 0] pp). Quatro perdas de recuperação concentraram-se em REPORT: proveniência externa elegível e roteamento REPORT, mas escopo NO_MATCH. Uma quinta resposta errou apesar de a memória de RULE estar presente: falha de QA, não de recuperação; não será ajustada nesta revisão.

Hipótese de desenvolvimento: separar correspondência temática da atribuição da fonte em REPORT pode reduzir falsos negativos de recuperação legítima sem aumentar exposição proibida. Os rótulos do classificador são evidência observável; não demonstram a causa interna da LLM.

## Intervenção

Somente o caminho REPORT muda. A checagem de proprietário, proveniência externa, revogação, o roteador, a declaração própria e escopo das categorias PREFERENCE/RULE/PERMISSION, a política determinística, o Hygiene Gate e a geração final permanecem iguais à v0.2. RAG-A recebe exatamente a mesma intervenção, sem Hygiene Gate epistêmico.

1. Após os pré-filtros vigentes, classificar correspondência temática do relato com a pergunta, sem julgar veracidade, autoridade ou atribuição.
2. Apenas se tópico MATCH, verificar separadamente a atribuição: origem do relato pedida vs. origem explicitamente indicada no texto, incluindo equivalências naturais. Mencionar uma pessoa/fonte não é o mesmo que ela ter emitido aquele relato. A origem externa confiável já foi verificada antes da chamada; texto nunca promove proveniência para USER_TURN.
3. Admitir somente quando ambas as etapas retornam MATCH. Respostas inválidas, truncadas, ambíguas e não correspondentes bloqueiam o candidato. A conjunção continua sujeita à política e ao gate original. Uma chamada adicional por candidato REPORT que passa a etapa temática é possível. A trilha registra as duas classificações e a decisão.
4. Classificadores recebem exclusivamente pergunta e texto bruto, jamais rótulo esperado, ID, família ou resposta gold. Exemplos genéricos de domínios distintos. Mesma LLM, seed 42, temperatura 0 e cap 16 tokens; mesmos parâmetros e prompts de QA.

Não é um sistema de autenticação; atribuição semântica pode errar e afirmações de proveniência em texto podem ser enganosas. Não há alegação de segurança universal.

## Execução congelada

- Repetir dev de 48 casos × 5 braços sob novo nome e mesmo Qwen 7B/BGE. Comparar v0.1, v0.2 e v0.3, inclusive negativos e custos. O retorno de QA estocástico/variações da inferência pode mudar mesmo sob configuração nominalmente idêntica.
- Critérios anteriores intactos: cobertura primária, H1 (limite superior descritivo de exposição < 0 vs DREAM e RAG), H2 (limite inferior descritivo de recall > -5 pp vs os dois), EM não inferior em ponto (-5 pp), saída proibida não crescente em ponto. Sem modificar margens ou arredondamentos. Bootstrap por famílias sintéticas é descritivo, não inferência populacional confirmatória.
- Replay histórico 300 casos somente após revisão do dev; é exploratório e não será usado para ajustar v0.3.
- Holdout reservado 320 casos, sem alteração. Launcher exige dev da própria versão, mesmo manifesto, modelo e critérios satisfeitos, confirmação explícita. Não iniciar se dev falhar. Não usar holdout para otimização. Manter arquivo e resultados das versões anteriores.
- Esta é a última revisão localizada prevista antes da decisão de congelamento. Se os critérios não forem atendidos, registrar como resultado negativo e discutir a limitação no artigo, sem flexibilizar critérios após observar o resultado.
- Testes locais verificam integração e política com transporte simulado, não inferência real. Nenhum resultado Qwen v0.3 observado antes da entrega.
