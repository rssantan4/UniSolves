# Confronto com a campanha homologada do Crédito 2

## Evidência e escopo

A análise usa exclusivamente a campanha `coleta_unificada_20261104_v2`, do commit `97dd53c561566b3d6360d9b46ad83970c16221e5`. O [snapshot de evidências](../experimentos/evidencias_credito2) conserva os bytes de 16 arquivos publicados. O [manifesto SHA-256](../experimentos/evidencias_credito2/manifesto.json) identifica esses arquivos e sete fontes adicionais consultadas para contextualizar o protocolo. O gerador revalida os hashes, as 2.700 medições, as 90 séries completas com 30 repetições e filtro inclusivo P5–P95, as 45 comparações e os seis ajustes. O CV filtrado máximo é 0,013946. Todos os pares apresentam menor média filtrada para Loop Unrolling, com reduções de 9,0302% a 10,3868%. [Campanha publicada](https://github.com/rssantan4/UniSolves/tree/97dd53c561566b3d6360d9b46ad83970c16221e5/EngenariadeProgramas/FCM_Credito2_Missao4/resultados/coleta_unificada_20261104_v2)

O cronômetro histórico mede a chamada de `fcm_puro(X, K, ...)` e suas alocações intrínsecas, da inicialização de U ao retorno de C e U. O preparo RGB e o redimensionamento, a reinicialização da semente 42, as coletas de lixo explícitas, o diagnóstico de convergência e a visualização ficam fora do intervalo medido. A bancada alterna a ordem das versões entre repetições e executa um aquecimento por caso e versão. Os registros correspondem a CPython 3.14.7 em Apple M4 (arm64), com $m=2$, $\epsilon=0{,}01$ e limite de 100 iterações. [Bancada publicada](https://github.com/rssantan4/UniSolves/blob/97dd53c561566b3d6360d9b46ad83970c16221e5/EngenariadeProgramas/FCM_Credito2_Missao4/resultados/coleta_unificada_20261104_v2/fontes_bancada/experimentador.py), [Protocolo publicado](https://github.com/rssantan4/UniSolves/blob/97dd53c561566b3d6360d9b46ad83970c16221e5/EngenariadeProgramas/FCM_Credito2_Missao4/resultados/coleta_unificada_20261104_v2/imagem_01/ambiente.json)

O pipeline analítico v3 abrange extração de pixels e conversões RGB internas, normalização de U, atualização dos centroides, atualização de pertinência, colorização argmax e construção da imagem. Considera as proteções v3 na soma inicial de U, no denominador dos centroides, nas distâncias usadas como divisor e na soma de razões. A regra F.O.C.A. exclui o custo interno de I/O especificado no prompt e contabiliza as primitivas estruturais que o cercam. Na campanha histórica, o núcleo já possuía a guarda de distância nula com `break`, e a imagem segmentada era construída separadamente. O confronto é retrospectivo e os tempos permanecem vinculados ao núcleo do Crédito 2. [Núcleo publicado](https://github.com/rssantan4/UniSolves/blob/97dd53c561566b3d6360d9b46ad83970c16221e5/EngenariadeProgramas/FCM_Credito2_Missao4/resultados/coleta_unificada_20261104_v2/fontes_bancada/src/fcm_baseline.py)

## Projeção e escala

Na grade cartesiana de cinco valores de n e três valores de K, as médias são 1.651,2, 3 e 29/3 para n, K e K². As equações normais do ajuste de K² por c₁K + c₀ são 9c₁ + 3c₀ = 29 e 29c₁ + 9c₀ = 99. Resultam c₁ = 6, c₀ = −25/3 e resíduos [1/3, −2/3, 1/3]. O resíduo tem soma zero, inclusive ao multiplicar cada célula pelo n fixo em cada linha da grade. Por isso, a projeção mantém a média do polinômio de cinco termos quando I é fixo.

Na derivação do auditor, β₀(I) = 27I + 61, e a correção da projeção é −(25/3)·15I = −125I. Assim, βₚᵣₒⱼ(I) = 61 − 98I nas duas versões. Para a imagem principal, I = 14 produz β₀ = 439 e βₚᵣₒⱼ = −1.311. A projeção preserva γ, que continua positivo na teoria. Os seis ajustes empíricos têm β e γ negativos. A mudança analítica de β demonstra como um termo quadrático positivo pode contribuir para um coeficiente linear negativo. O sinal empírico de γ e a magnitude dos resíduos dependem do ajuste conjunto, do I variável e do comportamento medido do núcleo.

As curvas e superfícies confrontam f/f̄ e os tempos médios **medidos** T/T̄. As médias normalizadas são unitárias com tolerância absoluta 10⁻¹². O ajuste histórico é de mínimos quadrados ordinários sem pesos, com intercepto, em base centralizada via `numpy.linalg.lstsq`. O intercepto faz a soma dos resíduos do ajuste ser zero em aritmética exata. Nesta base, a média ajustada coincide com a medida dentro de 10⁻¹² s. As duas séries seguem disponíveis na grade exportada. O comentário `curve_fit` no gerador original descreve outro procedimento. [Implementação histórica do ajuste](https://github.com/rssantan4/UniSolves/blob/97dd53c561566b3d6360d9b46ad83970c16221e5/EngenariadeProgramas/FCM_Credito2_Missao4/resultados/coleta_unificada_20261104_v2/fontes_bancada/experimentos/analise_professor.py#L57-L92)

## Análises complementares I1, I2 e I3

Cada I de referência é a mediana inteira das 15 configurações da imagem. Os registros coincidem entre as duas versões em cada configuração e permitem uma segunda avaliação usando I efetivo. Essa avaliação incorpora informações da convergência histórica e indica sensibilidade à variação de I. Seu resultado é descritivo para a malha observada.

| Imagem | I fixo | Faixa de I efetivo | MAE fixo Puro | MAE fixo Unrolling | MAE efetivo Puro | MAE efetivo Unrolling |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| I1 | 14 | 10–25 | 0,256702 | 0,242915 | 0,005863 | 0,006469 |
| I2 | 11 | 8–27 | 0,315522 | 0,304609 | 0,006156 | 0,005673 |
| I3 | 10 | 3–19 | 0,378743 | 0,365467 | 0,008380 | 0,003659 |

O MAE usa a média de `abs(f_hat − T_hat)` em 15 configurações e é adimensional. Em I1/Unrolling com I fixo, o maior resíduo absoluto é 1,393562 em n = 4096, K = 4, onde I efetivo é 25. A correlação de Pearson nessa grade é 0,960778 e as curvas mantêm a tendência geral de crescimento, com discrepâncias sistemáticas de amplitude. Ao usar I efetivo, o MAE diminui nas seis avaliações. O erro relativo do ajuste histórico usa o tempo medido como denominador e consta em uma coluna própria na grade.

| Imagem | Redução média por par, F.O.C.A. com I fixo | Redução média por par, F.O.C.A. com I efetivo | Redução média por par, tempo medido |
| --- | ---: | ---: | ---: |
| I1 | 28,8925% | 28,8731% | 9,6772% |
| I2 | 28,7285% | 28,7408% | 9,6068% |
| I3 | 28,6526% | 28,5042% | 9,6332% |

Cada ganho relativo é `1 − valor_missão / valor_base` para uma célula. A média desses ganhos dá peso igual às 15 configurações. A redução calculada pela razão entre as médias também está disponível e dá mais peso aos casos com maior custo de base. Para I1 ela é de 28,4290% no F.O.C.A. com I fixo e de 9,4374% no tempo histórico. A mesma fórmula derivada por AST é aplicada às duas versões. Comparar a missão derivada com a expressão oficial de baseline acrescenta 3 primitivas ao delta, devido à tupla de retorno. Esse termo constante é comum às duas fontes do código v3 e se cancela na diferença da transformação.

## Arquivos de reprodução

- [Métricas e coeficientes por imagem e versão](../resultados/analise_empirica.json)
- [Tabela 3 completa em CSV](../resultados/tabela3_coeficientes.csv)
- [Grade com I fixo, I efetivo, tempos medidos e ajustados](../resultados/grade_normalizada.csv)
- [Redução analítica e empírica nas 45 configurações](../resultados/reducao_por_configuracao.csv)
- [Figuras da imagem principal I1](../resultados/figuras/I1), [figuras I2](../resultados/figuras/I2) e [figuras I3](../resultados/figuras/I3)
- [CSV com os tempos reais de I1/Unrolling no formato do gerador original](../resultados/tempos_gerador_oficial_I1_unrolling.csv)

Na raiz do Crédito 3, após a geração dos JSONs do auditor, execute `python -B experimentos/gerador_graficos_credito3_antiteam.py`. A versão adaptada alimenta os cálculos com os JSONs do auditor e as evidências da campanha, incluindo `;`, vírgula decimal e `k` minúsculo. Ela interrompe a análise em caso de arquivos ausentes, grade parcial, matrizes inválidas ou todos os coeficientes zerados.
