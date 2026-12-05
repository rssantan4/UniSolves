# Parecer técnico de conformidade

Equipe 10 — Anti-team · Missão 4 — Loop Unrolling.

## Resultado algébrico

```text
f_Oficial = 15InK² + (122I+30)nK + (27I+61)n + 54IK + (27I+43)
f_Base    = 15InK² + (122I+30)nK + (27I+61)n + 54IK + (27I+46)
f_Missão  = 15InK² +  (70I+30)nK + (27I+61)n + 28IK + (27I+46)

ΔO = −8InK − 4IK
ΔC = −8InK − 4IK
ΔA = −36InK − 18IK
Δf = −52InK − 26IK
```

Cada expansão RGB remove o vetor de gestão `[4,4,18]` por ocorrência do laço. A memória de cálculo verifica os vetores dos numeradores, centroides e distâncias em ambas as versões e deriva os sete subtotais de forma independente. Os monômios modificados são `InK` e `IK`. O termo dominante do regime iterativo permanece `InK²` em ambos. [Memória de cálculo](memoria_calculo.md).

O baseline apresentado no template tem constante fixa 43. Pela regra de tupla dinâmica aplicada ao retorno `C, U, imagem_final`, o auditor contabiliza mais três atribuições e deriva a constante fixa 46. A diferença algébrica fica toda nessa parcela, comum ao baseline derivado e à missão. Ela se cancela no cálculo de `Δf`.

## Projeção e escalas em I1

A regra fixada antes da comparação usa a mediana das 15 contagens de I1, `I = 14`. Em I2 e I3 as medianas são 11 e 10. A projeção por mínimos quadrados nos três valores de K dá `K² ≈ 6K − 25/3`. Por isso `beta0 = 27I + 61` é positivo e `beta_proj = 61 − 98I` é negativo para todo I inteiro positivo. Em I1, o deslocamento do termo `nK²` reduz beta de 439 para −1.311 primitivas por unidade de `n`.

| I1 | α | β | γ | δ |
|---|---:|---:|---:|---:|
| Base v3 projetada | 2.998 | −1.311 | 756 | 424 |
| Missão v3 projetada | 2.270 | −1.311 | 392 | 424 |
| Puro medido, MQO em segundos | 2,528979 × 10⁻⁵ | −4,075010 × 10⁻⁵ | −4,725202 × 10⁻³ | 9,274627 × 10⁻³ |
| Unrolling medido, MQO em segundos | 2,301815 × 10⁻⁵ | −3,723881 × 10⁻⁵ | −4,298668 × 10⁻³ | 8,439859 × 10⁻³ |

A projeção incorpora parte da curvatura em beta e preserva gamma. O sinal negativo de gamma nos seis ajustes empíricos fica sem explicação por essa ponte. Os coeficientes brutos têm unidades distintas entre teoria e experimento. A [Tabela 3 completa](../resultados/tabela3_coeficientes.csv) também apresenta os coeficientes normalizados para as três imagens.

## Aderência e ganhos

Na variante de I1, as médias são 9.081.548,8 primitivas e 0,048077830 s. As superfícies normalizadas têm média 1. O tempo ajustado tem a mesma média, até a precisão numérica, porque o ajuste de mínimos quadrados inclui intercepto. As figuras usam as médias filtradas observadas em cada ponto.

Em I1, com I fixo, o desvio absoluto médio normalizado é 0,2567 na base e 0,2429 no Unrolling. A variante tem correlação 0,9608 e desvio máximo de 1,3936 em `n = 4096` e `K = 4`, onde o histórico registra 25 iterações. Há aderência na tendência e diferenças de magnitude relevantes na grade. Usar I efetivo diminui os desvios médios para 0,00586 e 0,00647, respectivamente. Essa análise consome a convergência histórica por configuração. O desvio é uma diferença adimensional entre normalizações pelas médias, e o erro relativo ao tempo medido tem outro denominador.

| I1 · comparação Base × Missão | Faixa dos 15 pares | Média das reduções | Redução pela razão das médias |
|---|---:|---:|---:|
| Primitivas, I = 14 | 27,09%–30,63% | 28,89% | 28,43% |
| Tempo histórico filtrado | 9,10%–10,39% | 9,68% | 9,44% |

Na campanha histórica completa, os ganhos de tempo foram de 9,03% a 10,39%, com os 45 pares favoráveis ao Unrolling. A expansão reduz a gestão interpretada de laços e aumenta o bytecode estático da função. A ponderação unitária das primitivas, o escopo da v3 e o custo de execução no CPython limitam a comparação direta. Cache de instruções e predição de desvios são mecanismos possíveis, sem medições específicas nesta campanha. A [descrição dos dois perímetros](convencoes.md) identifica exatamente onde RGB, guardas, convergência e colorização entram.

## Evidências de entrega

- A verificação histórica recompõe o filtro P5–P95, o CV, a comparação de pares, a convergência e a consistência dos seis ajustes a partir do snapshot publicado. São 2.700 tempos e 90/90 séries homologadas, com CV máximo 0,013946. A versão anterior registra 18 testes.
- O auditor valida a identidade entre contribuições, subtotais e polinômios. A suíte do Crédito 3 abrange as regras locais, os três laços RGB, a equivalência funcional e o vínculo entre os resultados históricos e os artefatos. A execução final está em [validacao_final.txt](validacao_final.txt).
- O PDF e o ZIP foram preparados para entrega. A compilação é validada após extração isolada do ZIP. A interface remota do Overleaf e a execução cronometrada da v3 ficam fora da validação local.
- Os [SHA-256 das fontes oficiais e da variante](fontes_sha256.txt) e o [manifesto do snapshot](../experimentos/evidencias_credito2/manifesto.json) permitem verificar os insumos. A [lista de publicação futura](../ARQUIVOS_PARA_VERSIONAR.txt) está restrita ao Crédito 3.

## Consolidação de 05/12/2026

A cópia do gerador do professor agora contém o dicionário `COEF_MANUAIS` preenchido, a grade, os tempos homologados e o ajuste de I1/Unrolling. A execução padrão usa 14 iterações. Sua Tabela 3 e os dados das três figuras foram comparados numericamente com a rotina automatizada, que continua sendo a fonte do relatório. [Gerador configurado](../experimentos/gerador_graficos_credito3_alunos.py).

A seção 2.1 explicita a igualdade entre os seis vetores manuais e os vetores obtidos pelo auditor. O confronto com a referência conserva 43 para a constante fixa oficial e 46 para a derivada. A nova execução do auditor reproduziu os quatro arquivos homologados byte a byte.

O ZIP de distribuição foi extraído em isolamento e conferido contra a lista de versionamento, com verificação dos nomes UTF-8, dos hashes e dos metadados públicos do Crédito 2. A validação reúne os testes do projeto e a compilação do pacote Overleaf. [Registro de validação](validacao_final.txt).
