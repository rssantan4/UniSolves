# Convenções, divergências e escopo da comparação

Os cinco [materiais oficiais do Crédito 3](../originais/) foram lidos e preservados. O [prompt oficial](../originais/INSTRUÇOES_E_PROMPT_CREDITO3.txt) governa as regras de contagem. O template fornece a organização acadêmica, as cores e uma expressão de referência independente. Os exemplos do gerador orientam o formato das análises.

| Tema | Interpretação nesta análise |
|---|---|
| Gestão de laços | A apostila `contagem_primitivas_em_loops.pdf`, pp. 1–3, e a questão 5 de `lista_exercicios_EP_c1.pdf` corroboram `g_1=[0,0,2]` e `g_r=[1,1,4]` aplicado `L+1` vezes. O quarto componente (F) do template é aberto nas três primitivas do prompt. O auditor implementa os limites dedutíveis de `for`; um `while` sem regra de limite fica fora do subconjunto suportado. |
| Acessos a dados | A lista do Crédito 1, questões 2 e 9, cobra leituras de células e de variáveis. O Crédito 3 especifica as atribuições e o custo das expressões dos índices. Um índice simples tem custo zero e um índice calculado cobra suas operações. A leitura de um nome ou célula não recebe uma alocação independente. |
| `+=`, conectivos e listas | A questão 10 do Crédito 1 usa 2A no gabarito de `contador += 1`, enquanto o prompt do Crédito 3 usa `1O+1A` mais os custos internos. Na questão 4, o Crédito 1 cobra os testes relacionais; para expressões booleanas no Crédito 3, contabilizamos também cada conectivo avaliado em pior caso. As questões 6 e 8 discutem funções escuras. O Crédito 3 abre `.append` em 1A mais o argumento. |
| `random.random()` | A chamada é `[1,0,1]` conforme o prompt. A instrução `val = random.random()` é `[1,0,2]`, o vetor mostrado no template. Cobrar 2A dentro da chamada faria a instrução custar 3A e acrescentaria indevidamente `nK` à inicialização. |
| Retorno e I/O | A formação da tupla dinâmica na linha 169 custa 3A. O comando de retorno tem custo de controle nulo. Permanece uma diferença de `+3` na constante derivada frente à referência. Foram excluídos o MAIN, os metadados de bancada e as chamadas indicadas pelo prompt. As atribuições externas e a chamada `.putdata` permanecem na contagem. |
| Condicionais | Condição mais um ramo inteiro, selecionado pelo custo total dominante, com controle de continuidade em guardas com `break`. A [memória de cálculo](memoria_calculo.md) mostra as trajetórias de distância regular e nula. O modelo é uma expansão estrutural de pior caso e sua trajetória analítica não impõe que todos os ramos caros ocorram simultaneamente em um RGB concreto. |
| Grade e projeção | Há cinco tamanhos de entrada e três valores de `K`. Usa-se a reta de mínimos quadrados especificada pelo prompt, com `c_1=6`, `c_0=-25/3`. A expressão “reta secante” na conclusão do template é imprecisa para essa projeção. A secante de `K^2` nos extremos 2 e 4 teria intercepto -8. |
| Dados do gerador | Os exemplos do gerador oficial são ilustrativos. Os CSVs de origem usam `;`, coluna `k` e vírgula decimal nas médias filtradas. O ajuste publicado usa mínimos quadrados com base centralizada, conforme o código de bancada do Crédito 2. O comentário sobre `curve_fit` no gerador do Crédito 3 não descreve o ajuste histórico. |

SHA-256 dos materiais consultados do Crédito 1, que foram usados como referência e lidos no ambiente original:

```text
beebad9dc402e78d19c5c064483fdfe5a91fd6e92e213a3a24c0b4c23b1eacde  contagem_primitivas_em_loops.pdf
3a531f8049bcc93db3b7f6b8122e885d71cc80f910a99e34d6d46666a33b4a06  lista_exercicios_EP_c1.pdf
```

## O que estava no cronômetro

Na campanha do Crédito 2, `preparar_rgb` convertia e organizava a imagem como `X` antes da chamada. O intervalo entre as duas leituras de `perf_counter` cercava `fcm_puro(X, K, **params)`. Semente, coleta deliberada de lixo e desalocação do retorno estavam fora do intervalo. O GC automático permanecia ativo. Os diagnósticos de convergência, a visualização por pertinência máxima com cor do centroide e a gravação das imagens eram feitos à parte.

A v3 extrai RGB dentro de `fcm_processar_imagem`, acrescenta guardas para soma inicial, denominador e razão de distâncias, testa a soma da pertinência, aplica argmax com paleta fixa e constrói a imagem PIL final. As regras F.O.C.A. contabilizam o trabalho explícito do pipeline, com exclusão das chamadas indicadas pelo professor. O efeito da convergência histórica é testado nas superfícies com `I` fixo e com `I` efetivo. Esse `I` é uma entrada de comparação e não foi medido na v3.

## Evidência funcional

A validação da Missão 4 testa a AST completa, a sequência dos sorteios, os centroides, a matriz U, os bytes finais da imagem e o registro de convergência. Os casos controlados atingem soma nula na inicialização, denominador nulo por canal, distância nula com parada, substituição de `d_k` e acesso modular à paleta. O caso finito de `soma_dist` é analisado na memória de cálculo.

Em CPython 3.14.7, a inspeção estática com `dis.get_instructions` registra 17 → 14 instruções `FOR_ITER` e 538 → 617 instruções da função. O tamanho de `co_code` passa de 2.374 a 2.864 bytes. O bytecode explicita a troca entre gestão repetida e duplicação do corpo. O custo em ciclos, as faltas de cache e a predição de desvios não foram amostrados.
