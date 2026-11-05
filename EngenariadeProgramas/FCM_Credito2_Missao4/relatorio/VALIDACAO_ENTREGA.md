# Validação da revisão definitiva — Crédito 2 / Anti-team

Revisão local de 4 de novembro de 2026. Não houve nova coleta, commit, push, upload no Overleaf nem envio ao Teams nesta etapa.

## Entregáveis

- `relatorio/Relatorio_FCM_AntiTeam.pdf`: 12 páginas, seis seções, seis figuras compostas, seis tabelas e 18 PNGs incorporados. Três integrantes atuais: Rafael, Felipe e Luiz Carlos.
- `relatorio/FCM_AntiTeam.tex`: documento principal, baseado no relatório anterior; fundamentação, fórmulas FCM e escopo cirúrgico mantidos.
- `relatorio/dados_unificada.tex`: tabelas derivadas dos CSVs/JSONs, com arredondamento apenas para exibição.
- `relatorio/figuras_unificada/`: 18 PNGs copiados sem alteração. A origem e os hashes constam de `relatorio/origem_figuras_unificada.json`.
- `submissao_overleaf_unificada_20261104.zip`: 20 dependências, com documento principal, tabelas e todos os PNGs. Não contém caches ou saídas de compilação.

A evidência principal é exclusivamente `resultados/coleta_unificada_20261104_v2/`: 2.700 tempos, 90/90 séries homologadas, CV filtrado máximo 0,0139460104077582 e 45/45 pares com menor tempo médio no Unrolling. As campanhas C/N aparecem somente como histórico metodológico; nenhuma média antiga foi reutilizada em figuras, tabelas ou ajustes. O piloto é identificado separadamente e não integra as médias principais.

## Parecer A–D

| Critério | Evidência no PDF | Parecer |
|---|---|---|
| A — Baseline e variante | Seções 3 e 4: núcleos preservados, três originais conferidos por SHA-256, mesmos pixels, parâmetros, aquecimento e memória; ordem 15/15. | Atendido para a campanha unificada. |
| B — Coerência | Tabelas geradas automaticamente; seis modelos da campanha U; PNGs idênticos à origem; equação oficial, previsões, resíduos e malha 3D auditados. Cortes 2D e superfícies das duas versões para I1/I2/I3 constam das Figuras 3–5. | Atendido. Valores impressos são arredondados; os CSVs/JSONs preservam a precisão completa. |
| C — Estabilidade e ajuste | Seção 4: 90/90 séries, filtro fixo e CV bruto/filtrado. Seção 5: ajuste apenas com malhas homologadas; sinais negativos mantidos; posto e condicionamento discutidos; erros relativos até 75,24%. | Homologação atendida. A adequação preditiva do modelo continua limitada e não é declarada resolvida por CV baixo ou R² alto. |
| D — Interpretação | Seções 2, 5 e 6: tempos, speedup, redução por imagem/n/K, iterações, custos dos laços RGB, operações preservadas e limites de inferência sobre I-Cache/pipeline. | Atendido como análise descritiva local; sem alegação de significância estatística ou causalidade microarquitetural. |

O modelo oficial permanece `T(n,K)=αnK+βn+γK+δ`. O modelo com nK² é somente diagnóstico complementar. A resolução por SVD em base centralizada preserva a família original; nenhum sinal foi forçado. A auditoria cruzada com a Pixely permanece uma atividade acadêmica distinta das verificações locais.

## Validação realizada

1. `../.venv/bin/python -B -m unittest discover -s tests -v`: 18 testes aprovados.
2. `../.venv/bin/python -B experimentos/verificar_campanha.py resultados/coleta_unificada_20261104_v2`: 2.700 tempos, 90 séries, 45 comparações; aprovado.
3. `experimentos/preparar_relatorio.py`: verifica a campanha antes de gerar tabelas e copiar imagens, sem chamar o FCM ou modificar resultados. Comparação SHA-256 dos 18 PNGs aprovada.
4. Compilação local com Tectonic 0.17.0, incluindo passagens para referências; sem overfull/underfull boxes, referências indefinidas ou arquivos ausentes. A advertência informativa de inputenc sob engine UTF-8 não afeta o PDF.
5. Extração do ZIP em diretório temporário isolado e nova compilação: 12 páginas com conteúdo e renderização idênticos ao PDF local. O pacote não depende dos diretórios de resultados ou de caminhos locais. A interface remota do Overleaf não foi testada; os pacotes utilizados são compatíveis com pdfLaTeX.
6. Inspeção visual das 12 páginas, incluindo a versão final das páginas 6/7 após ajuste da quebra de parágrafo. Numeração, legendas, equações, tabelas, referências e ausência de páginas vazias conferidas. O texto contém somente os três integrantes atuais e mantém o link público solicitado.
7. Conferência SHA-256 dos 675 arquivos protegidos (núcleos, campanhas, entradas) desde o início desta etapa: intactos. O relatório e o ZIP anteriores foram copiados para `historico/relatorio_pre_unificada_20261104/`, fora da seleção pública.
8. Teste da seleção em outra pasta: os 141 caminhos propostos, acrescidos das fontes originais e núcleos já rastreados, permitiram verificar a campanha e regenerar tabelas/figuras. Isso confirma que o subconjunto contém as dependências de dados necessárias.
9. `git diff --check`: sem erros. O índice Git não foi alterado nesta etapa; as alterações staged já existentes foram preservadas.

## Arquivos modificados nesta etapa

1. `README.md`: links atuais, resultados unificados, histórico, reprodução e compilação.
2. `empacotar.py`: dependências reais do documento atual, preservação das pastas e recusa de sobrescrever ZIP existente.
3. `experimentos/verificar_campanha.py`: leitura das fontes relativa ao checkout, preservando os metadados históricos e a validação por hash.
4. `relatorio/FCM_AntiTeam.tex`: atualização acadêmica do relatório.
5. `relatorio/Relatorio_FCM_AntiTeam.pdf`: PDF compilado atualizado.

`FCM_AntiTeam.tex` já existia localmente como arquivo não rastreado. O PDF já tinha alterações staged; a revisão atual acrescenta a atualização no working tree. A remoção staged de `relatorio/main.tex` e `relatorio/main.pdf` é anterior a esta etapa e não foi executada novamente.

## Novos arquivos produzidos nesta etapa

- `experimentos/preparar_relatorio.py`.
- `relatorio/dados_unificada.tex`.
- `relatorio/origem_figuras_unificada.json`.
- `relatorio/VALIDACAO_ENTREGA.md`.
- `relatorio/manifesto_versionamento.json`.
- `ARQUIVOS_PARA_VERSIONAR.txt`.
- `submissao_overleaf_unificada_20261104.zip`.
- Os 18 PNGs abaixo, em `relatorio/figuras_unificada/`:
  - `i1_entrada32.png`, `i1_baseline_segmentada32_k3.png`.
  - `i1_baseline_2d.png`, `i1_baseline_3d.png`, `i1_unrolling_2d.png`, `i1_unrolling_3d.png`.
  - `i2_baseline_2d.png`, `i2_baseline_3d.png`, `i2_unrolling_2d.png`, `i2_unrolling_3d.png`.
  - `i3_baseline_2d.png`, `i3_baseline_3d.png`, `i3_unrolling_2d.png`, `i3_unrolling_3d.png`.
  - `i1_comparacao.png`, `i2_comparacao.png`, `i3_comparacao.png`, `i2_baseline_residuos.png`.

## Seleção explícita proposta para GitHub

A lista exata é `ARQUIVOS_PARA_VERSIONAR.txt`: **141 caminhos**, relativos à raiz deste projeto, um por linha. Inclui os arquivos preparados nesta revisão, as correções da bancada já presentes no working tree e **107 arquivos da campanha** atualmente ignorada. O manifesto contém os hashes de todos os caminhos, exceto seu próprio arquivo para evitar autorreferência.

A seleção da campanha contém:

- Nove arquivos de raiz: protocolo, homologação, resumo de execução, relatório da execução e cinco CSVs consolidados.
- Oito arquivos por imagem: ambiente, cinco CSVs locais e dois PNGs comparativos.
- Onze arquivos por imagem/versão: cinco CSVs estatísticos/da superfície, ajuste JSON e cinco PNGs de gráficos/resíduos.
- Seis fontes capturadas durante a campanha, para conferir o código efetivamente usado.
- Duas imagens intermediárias necessárias à reprodução do exemplo visual do relatório.

As três fontes originais, os núcleos, as dependências e os manifestos de autorização já são rastreados e permanecem inalterados. Eles não precisam ser duplicados nesta seleção. O manifesto completo antigo da campanha, que referencia também arquivos não selecionados, permanece local; o manifesto específico desta entrega documenta o subconjunto proposto.

Foram excluídos caches, temporários, logs/auxiliares TeX, backup histórico, pacote antigo, piloto, segmentações redundantes e demais entradas derivadas. O piloto é citado somente como verificação metodológica; nenhuma conclusão quantitativa principal depende de publicar seus tempos.

O `.gitignore` não foi alterado. Após revisão e autorização, a lista permite inclusão explícita, por exemplo com `git add -f --pathspec-from-file=ARQUIVOS_PARA_VERSIONAR.txt`, executado na raiz deste projeto. Esse comando não foi executado. Como existem mudanças staged anteriores, revisar também o índice antes de qualquer commit.

## Pendências e limites

- Revisão do usuário, publicação da seleção e substituição no Teams ainda não ocorreram.
- O teste isolado do ZIP comprova a resolução local de dependências; não representa uma sessão remota no Overleaf.
- Permanecem as limitações científicas documentadas: modelo com erro relativo elevado, uma seed, uma máquina, ausência de teste de significância e de contadores microarquiteturais.
