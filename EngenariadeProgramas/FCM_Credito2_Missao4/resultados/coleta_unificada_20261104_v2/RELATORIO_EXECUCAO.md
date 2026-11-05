# Crédito 2 — Equipe 10 / Anti-team — execução unificada

Campanha `coleta_unificada_20261104_v2`, precedida por `../piloto_unificado_20261104_v2/`. Nenhum resultado anterior foi substituído. Este documento não altera o relatório LaTeX/PDF final.

## Resultado e protocolo

- 2700 tempos; 90 séries; 90 aprovadas e zero reprovadas; 45 pares comparáveis.
- CV filtrado máximo: 0.013946010408; limite estrito 0,15.
- Três fontes originais conferidas por SHA-256: 480×640, 597×335 e 385×519. Nenhuma imagem 512×512 foi usada.
- RGB/LANCZOS diretamente das fontes para lados 16/24/32/48/64; n=256/576/1024/2304/4096; K=2/3/4; R=30; m=2; epsilon=0,01; max_iter=100; seed=42.
- Mesmo objeto de entrada para ambas as versões; uma chamada de aquecimento por caso/versão; 15 repetições em cada ordem.
- `gc.collect()` e seed antes do timer; resultado da chamada atual mantido até t1 e liberado depois. Não há resultado anterior no frame cronometrado. GC automático e alocações intrínsecas do FCM permanecem ativos.
- Contadores de GC lidos antes/depois, sem callbacks dentro do FCM. Gráficos, convergência e análise somente após terminar toda a coleta.
- P5–P95 inclusivo fixo, 26/30 amostras retidas por série; desvio amostral (ddof=1). Tempos originais preservados. Nenhuma repetição ou tentativa foi escolhida para melhorar CV.
- Ajuste oficial bloqueado para toda malha imagem/versão caso uma série reprove. Piloto e smoke não recebem homologação oficial.

## Estabilidade

| Fonte | Versão | Aprovadas | CV filtrado máximo | CV bruto máximo | Iterações |
|---|---|---:|---:|---:|---|
| imagem_01 | baseline | 15/15 | 0.009154 | 0.075383 | 10–25 |
| imagem_01 | unrolling | 15/15 | 0.011467 | 0.187237 | 10–25 |
| imagem_02 | baseline | 15/15 | 0.013946 | 0.163051 | 8–27 |
| imagem_02 | unrolling | 15/15 | 0.012050 | 0.173857 | 8–27 |
| imagem_03 | baseline | 15/15 | 0.008220 | 0.027336 | 3–19 |
| imagem_03 | unrolling | 15/15 | 0.009791 | 0.048457 | 3–19 |

Três séries têm CV bruto ≥0,15; são aprovadas pelo critério filtrado previamente fixado, sem descarte adicional:

| Fonte/versão | n | K | CV bruto | CV filtrado |
|---|---:|---:|---:|---:|
| imagem_01/unrolling | 1024 | 2 | 0.187237 | 0.005386 |
| imagem_02/baseline | 576 | 4 | 0.163051 | 0.013946 |
| imagem_02/unrolling | 576 | 2 | 0.173857 | 0.007673 |

O piloto mediu 180 tempos em seis séries (n=2304/K=2). As seis passaram no critério de estabilidade, com CV filtrado máximo 0,026003; são 0 homologações oficiais por serem piloto. O padrão antigo de picos a cada seis repetições não reapareceu. Houve picos isolados em I2/Puro (repetição 18) e I3/Puro (25 e 28), usando somente como diagnóstico tempo >1,3×mediana. I3/Puro teve CV bruto 0,241445. Esse limiar diagnóstico não participa do filtro. Os contadores do piloto mostram coletas de geração 0 e nenhuma de gerações 1/2 durante o intervalo observado. A correção remove a contaminação identificada pela vida útil dos resultados; não demonstra retrospectivamente a causa exclusiva dos picos históricos.

## Modelo exigido e limites

Em segundos: **T(n,K)=αnK+βn+γK+δ**. Cada modelo usa as 15 médias homologadas de sua própria imagem/versão.

| Fonte/versão | α | β | γ | δ | R² | Erro relativo absoluto máximo |
|---|---:|---:|---:|---:|---:|---:|
| imagem_01/baseline | 2.528978590e-05 | -4.075010083e-05 | -4.725201524e-03 | 9.274626610e-03 | 0.968494 | 41.71% |
| imagem_01/unrolling | 2.301814864e-05 | -3.723881269e-05 | -4.298667656e-03 | 8.439859182e-03 | 0.968244 | 41.98% |
| imagem_02/baseline | 2.187225324e-05 | -3.422299431e-05 | -2.341215464e-03 | 2.809901008e-03 | 0.936422 | 75.24% |
| imagem_02/unrolling | 1.990329062e-05 | -3.128910639e-05 | -2.142888143e-03 | 2.615794785e-03 | 0.935952 | 75.16% |
| imagem_03/baseline | 2.028264152e-05 | -3.617325990e-05 | -5.040792430e-04 | 6.960103039e-04 | 0.949003 | 67.39% |
| imagem_03/unrolling | 1.847733955e-05 | -3.304961999e-05 | -5.048580309e-04 | 7.350545160e-04 | 0.948420 | 67.94% |

Os coeficientes completos estão nos respectivos `ajuste.json`. β e γ continuam negativos em seis malhas inteiramente homologadas. Não houve restrição de sinais. O ajuste é linear nos coeficientes: mínimos quadrados por SVD na base [xz,x,z,1], com x=(n−média(n))/desvio(n) e z=(K−média(K))/desvio(K), seguido de transformação algébrica exata para [nK,n,K,1]. A família matemática exigida é preservada; somente o método de resolução e a base numérica mudam.

A matriz original tem condição ≈43.438,19, posto 4; a centralizada tem condição ≈1. Isso reduz o problema de escala/correlação da parametrização. Não remove inadequação do modelo: R² de 0,935952 a 0,968494 convive com erros relativos máximos de 41,71% a 75,24%. Os resíduos são estruturados; estabilidade das medições não implica previsões precisas.

β e γ são coeficientes conjuntos de uma superfície, não custos físicos de etapas isoladas. O modelo omite o número efetivo I de iterações e a estrutura nK² da atualização de pertinências. Não extrapolar, não interpretar R² como prova de complexidade O(nK). O núcleo mantém O(I·n·K²) com RGB fixo.

O diagnóstico com termo adicional nK² está separado em `diagnostico_nk2` dos JSONs. R² sobe aproximadamente para 0,981 (I1), 0,964 (I2) e 0,994 (I3). Como acrescenta um parâmetro e usa os mesmos dados, a melhora dentro da amostra não prova superioridade preditiva; nenhum modelo alternativo substituiu o oficial.

## Efeito do Loop Unrolling

| Fonte | Pares com redução | Redução mínima | Redução máxima | Média descritiva das reduções |
|---|---:|---:|---:|---:|
| imagem_01 | 15/15 | 9.1000% | 10.3868% | 9.6772% |
| imagem_02 | 15/15 | 9.0302% | 9.9379% | 9.6068% |
| imagem_03 | 15/15 | 9.0855% | 10.1785% | 9.6332% |

Nenhuma perda de tempo médio nos 45 pares. Speedup entre 1.099266 e 1.115907. Ganhos são razões de médias filtradas independentes; não confundir com média das razões dos pares brutos. Os pares originais são exportados separadamente.

Por K, a média descritiva das reduções foi 9,9283% (K=2), 9,7586% (K=3) e 9,2303% (K=4). A redução menor em K=4 é compatível com a maior participação do trabalho K² não desenrolado, mas não identifica causalidade de hardware. Por n, as médias ficam entre 9,5325% e 9,7998%, sem tendência monotônica evidente. Essas médias dão peso igual às configurações; não estimam uma carga de produção.

Os três laços RGB correspondem a I·n·K, I·K e I·n·K entradas; o total é I(2nK+K), com três execuções de corpo por entrada. O unrolling elimina controle do pequeno laço, preservando cálculos dos corpos e demais laços. Não foram medidos contadores de I-Cache, branch prediction ou pipeline. Tempo de parede em CPython não permite atribuição causal exclusiva a esses componentes.

## Convergência e conteúdo

Convergência auditada em execução separada, com seed idêntica e rastreamento fora da medição. C, U e trajetórias coincidiram exatamente entre versões para os 45 casos; todos atingiram epsilon. O CSV de convergência não é telemetria instrumentada de cada uma das 2.700 chamadas.

- I1: 10–25 iterações; I2: 8–27; I3: 3–19. O número de iterações depende do conteúdo e dos parâmetros, não somente de n.
- I2/K=4: 14 iterações em n=1024, 27 em n=2304 e 20 em n=4096. Isso explica uma mudança de inclinação importante nos gráficos.
- I3/K=2: n=1024 usa 8 iterações e n=2304 usa 3. O tempo Puro cai de cerca de 0,009311 s para 0,008151 s apesar de mais pixels. Não é inversão de eixos nem consequência de CV alto.

## Validação, preservação e limitações

- 18 testes aprovados: núcleo/escopo, imagens, campanhas históricas e novas regras. `286` arquivos preexistentes conferidos por SHA-256, sem alterações; ver `preservacao.json`.
- Auditor independente `experimentos/verificar_campanha.py`: contagem, cobertura, ordem exata, fontes, bruto→filtro→estatísticas, previsões, resíduos, erro relativo, R², malha 3D, convergência e comparações aprovados. Piloto também conferido.
- Gráficos 2D/3D vêm do mesmo resumo e coeficientes exportados. A malha contínua da superfície também foi salva em CSV para auditoria numérica. Inspeção visual dos seis gráficos 2D e seis superfícies realizada.
- Uma única campanha principal e um piloto, sem retentativas automáticas. Energia/estado térmico consultados via pmset e ambiente registrado por imagem; não houve isolamento completo de processos ou controle térmico contínuo.
- Sem teste de significância, intervalos de confiança, múltiplas sementes ou generalização para outras máquinas. Persistem singularidades herdadas do baseline, fora do escopo da missão.
- Notebook histórico, campanhas C/N, fontes originais, núcleos e LaTeX/PDF final preservados. A reprodução da campanha nova usa o CLI corrigido; o notebook histórico continua documentando N.
- As novas pastas de resultados permanecem locais/ignoradas pela política existente do Git; nenhum commit ou push realizado.

## Critérios A–D

| Critério | Situação nesta campanha |
|---|---|
| A | Atendido: três fontes originais e duas versões sob o mesmo protocolo. |
| B | Atendido nos novos artefatos: tabelas, equações, pontos e superfície coerentes e verificáveis. O PDF final antigo ainda não foi atualizado. |
| C | Atendido em estabilidade e exclusão de séries inválidas: 90/90 homologadas. Adequação preditiva do modelo continua limitada e explicitada; coeficientes negativos não foram manipulados. |
| D | Atendido neste resumo: comparação quantitativa e interpretação por imagem/n/K/I, sem inferência microarquitetural não medida. Consolidação no LaTeX permanece pendente. |

## Arquivos e reprodução

- Raiz desta campanha: `resultados/coleta_unificada_20261104_v2/`.
- `protocolo.json`, `homologacao.json`, `resumo_execucao.json`, `preservacao.json`, `manifesto_sha256.json` e `fontes_bancada/`.
- Consolidados: `tempos_brutos.csv`, `resultados_foca_aluno.csv`, `comparacao.csv`, `comparacao_pares_brutos.csv`, `convergencia.csv`.
- Por `imagem_01`, `imagem_02`, `imagem_03`: `ambiente.json`, entradas PNG, CSVs locais, `comparacao.png` e `comparacao_tempos_reducao.png`.
- Em cada `imagem_XX/baseline/` e `imagem_XX/unrolling/`: `validacao_cv.csv`, `tempos_filtrados.csv`, `resultados_foca_aluno.csv`, `ajuste.json`, `residuos.csv`, `residuos.png`, `tempo_vs_n.png`, `tempo_vs_k.png`, `relatorio_complexidade.png`, `superficie_3d_foca.png`, `malha_superficie.csv`, além das segmentações funcionais.
- Piloto: `resultados/piloto_unificado_20261104_v2/`, incluindo `diagnostico_picos.json`; não integrar seus tempos à campanha principal.

```sh
../.venv/bin/python -B -m unittest discover -s tests -v
../.venv/bin/python -B experimentos/verificar_campanha.py resultados/coleta_unificada_20261104_v2
# Para uma futura coleta autorizada, escolher sempre outra pasta:
../.venv/bin/python -B experimentador.py --modo piloto --saida resultados/NOVO_PILOTO
../.venv/bin/python -B experimentador.py --modo coleta --saida resultados/NOVA_COLETA
```
