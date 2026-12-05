# Memória de cálculo F.O.C.A.

Equipe 10 — Anti-team · Missão 4 — Loop Unrolling. As linhas abaixo referem-se ao [baseline oficial v3](../src/FCM_PURO_v3.py). A transformação completa está no [diff da missão](diff_baseline_missao.patch).

## Gestão de um laço RGB

Para vetor de corpo `B=[O_b,C_b,A_b]` e `L` repetições, o cômputo é `g_1+(L+1)g_r+LB`, com `g_1=[0,0,2]` e `g_r=[1,1,4]`. Com `L=3`, são `[4,4,18]` primitivas de gestão. O quarto controle representa o teste de saída. O unrolling executa as três instruções de corpo na ordem 0, 1 e 2, mantendo a frequência dos laços externos.

### B1 — Numerador ponderado, linhas 82–83

`numerador[c] += u_m * X[i][c]` custa `[2,0,1]`. A multiplicação custa 1O. O `+=` custa `1O+1A`. Os índices simples têm custo nulo pelas regras locais do Crédito 3.

| Quantidade | Base | Missão |
|---|---:|---:|
| Corpo equivalente a três canais | [6,0,3] | [6,0,3] |
| Gestão RGB | [4,4,18] | [0,0,0] |
| Total local | [10,4,21] | [6,0,3] |
| Soma local | 35 | 9 |

O bloco é visitado em cada pixel de cada centroide, a cada iteração. A contribuição efetiva é `InK[10,4,21]` na base e `InK[6,0,3]` na missão.

### B1 — Coordenadas do centroide, linhas 86–90

Cada canal testa `denominador == 0.0` 1C. No ramo nulo, `append(0.0)` custa 1A. No ramo regular, a divisão custa 1O e o `append` custa 1A. O caminho regular domina `[0,1,1]` com o vetor `[1,1,1]`. O teste permanece dentro de cada cópia do corpo.

| Caminho | Base, gestão + três corpos | Missão, três corpos | Diferença local |
|---|---:|---:|---:|
| Denominador regular | [7,7,21] | [3,3,3] | [−4,−4,−18] |
| Denominador nulo | [4,7,21] | [0,3,3] | [−4,−4,−18] |

No caminho regular, as somas locais são 35 e 9. O escopo externo é `IK`. As alocações `centroide_j = []` e `C.append(centroide_j)` ficam fora do bloco RGB e mantêm o custo.

### B2 — Distância euclidiana, linhas 109–111

Por canal, a subtração `diff = X[i][c] - C[j][c]` custa `[1,0,1]`. O produto `diff * diff` e a adição aumentada custam juntos `[2,0,1]`. O vetor por canal é `[3,0,2]`.

| Quantidade | Base | Missão |
|---|---:|---:|
| Corpo equivalente a três canais | [9,0,6] | [9,0,6] |
| Gestão RGB | [4,4,18] | [0,0,0] |
| Total local | [13,4,24] | [9,0,6] |
| Soma local | 41 | 15 |

A contribuição é `InK[13,4,24]` na base e `InK[9,0,6]` na missão. A soma inicia em `0.0`, acumula R, G e B na mesma ordem e a raiz continua após as três adições.

## Integração independente

Somando os blocos modificados, obtém-se `Δ[O,C,A] = −I(2nK+K)[4,4,18]` e `Δf = −52InK−26IK`. Os seis vetores locais calculados à mão foram confrontados com os vetores extraídos pelo auditor dos arquivos Python reais. As frequências externas `InK`, `IK` e `InK` também coincidiram. [Teste de homologação manual](../tests/test_auditor_foca.py).

Na tabela abaixo, os vetores B1 e B2 são por iteração. B0 tem uma parcela fixa e uma parcela repetida para cada iteração.

| Bloco | Operações na base | Comparações na base | Atribuições na base |
|---|---:|---:|---:|
| A0 | 0 | 0 | 11 |
| A1 | 4n + 1 | n + 1 | 9n + 7 |
| A2 | 5nK + 3n + 1 | 3nK + 3n + 1 | 13nK + 19n + 7 |
| A3 | nK + 3n + 1 | 2nK + 2n + 1 | 6nK + 17n + 7 |
| B0 fixo | 1 | 1 | 6 |
| B0 por iteração | 1 | 2 | 5 |
| B1 por iteração | 13nK + 10K + 1 | 5nK + 9K + 1 | 27nK + 35K + 7 |
| B2 por iteração | 6nK² + 20nK + 5n + 1 | 2nK² + 11nK + 3n + 1 | 7nK² + 46nK + 19n + 8 |

- A0 tem 2A de dimensões, 1A cada para `pixels_2d`, `N`, `canais`, `paleta_cores`, `imagem_final` e `putdata`, e 3A da tupla dinâmica retornada. As chamadas excluídas têm custo nulo, com as atribuições externas contabilizadas.
- A1 acrescenta `[3,0,5]` por pixel. São três conversões, quatro alocações da lista dinâmica e uma do `append`.
- A2 inclui `[2,0,4]` por passagem no laço de sorteio e `[1,1,1]` no laço de normalização. Os ramos da normalização têm o mesmo vetor. O custo de `val = random.random()` é `[1,0,2]`, sendo 1A da chamada e 1A da atribuição.
- A3 inclui `[0,1,2]` por cluster no caminho que atualiza o máximo. Por pixel, as duas inicializações, a cor e o `append` da tupla RGB somam `[1,0,7]` além do laço dos clusters.
- B0 fixo reúne a inicialização `[0,0,2]` e o controle adicional `[1,1,4]`. O passo tem o controle de repetição `[1,1,4]`, a atualização de U `[0,0,1]` e o teste de convergência `[0,1,0]`.
- B1 soma às expansões RGB as inicializações, a gestão externa, o cálculo de `u_m`, a acumulação do denominador e as inserções em C.
- B2 inclui por passagem em `k` o teste da ternária em `d_k` com 1A de atribuição, a divisão de `razao` e quatro operações na linha `soma_dist += razao ** (2.0 / (m - 1.0))` (`-`, `/`, `**` e `+=`). O corpo é `[5,1,3]` e o laço completo custa `[6K+1,2K+1,7K+6]`. Incluindo a guarda de distância, a inicialização da soma, a ternária de pertinência e as atualizações posteriores, o corpo normal de `j` custa `[6K+4,2K+5,7K+12]`. A soma com a gestão de `j`, o laço de distâncias, a gestão de pixels e as inicializações dá a linha B2.

No ramo singular de B2, após o teste, a atribuição da pertinência unitária e o laço de zeragem têm limite local `[K+1,2K+1,5K+7]` sob a seleção de pior ramo de cada `if`. Em execução concreta, uma passagem em `k=j` evita a atribuição. A parada evita as instruções posteriores de `j` e pode evitar passagens inteiras do laço. A auditoria usa a trajetória regular de pior caso, com o teste da guarda e a continuação, sem cobrar junto a zeragem. Analogamente, o teste de convergência é cobrado no passo normal, sem antecipar o término. O modelo de `I` passagens aplica a convenção estrutural do teste adicional.

No teste funcional com distâncias nulas, um centroide posterior a distância zero exercita a substituição por 10⁻¹⁰ durante o cálculo para um centroide anterior a distância positiva. Em seguida, a guarda do centroide de distância zero força sua pertinência e termina o laço. Para distâncias finitas e expoente definido na trajetória regular, o termo `k=j` vale 1, de modo que `soma_dist > 0.0`. A ternária é auditada e preservada, com ambas as alternativas custando 1O.

## Reconciliação com a referência

A soma independente da base é

```text
O = 6InK² + (33I+6)nK + (5I+10)n + 10IK + (3I+4)
C = 2InK² + (16I+5)nK + (3I+6)n  +  9IK + (4I+4)
A = 7InK² + (73I+19)nK + (19I+45)n + 35IK + (20I+38)
f = 15InK² + (122I+30)nK + (27I+61)n + 54IK + (27I+46)
```

O template informa `27I+43` na constante do baseline. A linha 169 constrói a tupla dinâmica `C, U, imagem_final`, que tem três elementos e custo `[0,0,3]`. O comando `return` tem custo de controle zero. Essa parcela é suficiente para reconciliar algebricamente as duas expressões. A derivação aplica a regra da tupla tanto ao baseline quanto à missão, com constante `27I+46` nos dois. Por isso as três atribuições se cancelam na subtração entre as versões derivadas.
