# Crédito 3 — Anti-team

Equipe 10 · Missão 4 — Loop Unrolling (Força Bruta) · Engenharia de Programas, UNEB/DCET. Integrantes: Rafael Souza Santana, Felipe dos Santos e Luiz Carlos dos Santos Ferreira Sacramento. Entrega em 07/12/2026 às 23h59.

A análise F.O.C.A. abre o pipeline de `fcm_processar_imagem` em primitivas de operações, comparações e atribuições/alocações. A variante expande, na ordem RGB, apenas a acumulação do numerador, a montagem do centroide e a distância. Cada canal preserva sua própria guarda de denominador zero.

- [Relatório em PDF](relatorio/Relatorio_Credito3_FOCA_AntiTeam.pdf) e [pacote para Overleaf](relatorio/Relatorio_Credito3_FOCA_AntiTeam_Overleaf.zip).
- [Log de auditoria](resultados/auditoria_foca_log.txt), [JSON oficial](resultados/foca_audit_resultado.json), [detalhes algébricos e de escopo](resultados/foca_audit_detalhes.json) e [auditoria em CSV](resultados/auditoria_foca_linhas.csv).
- [Tabela de projeção](resultados/tabela3_coeficientes.csv), [superfícies e resíduos](resultados/grade_normalizada.csv), [reduções por configuração](resultados/reducao_por_configuracao.csv) e [18 figuras](resultados/figuras/).
- [Memória de cálculo independente](documentacao/memoria_calculo.md), [convenções e escopo](documentacao/convencoes.md) e [parecer técnico](documentacao/PARECER_FINAL.md).
- [Projeção e confronto complementar em I1, I2 e I3](documentacao/confronto_credito2.md).
- [Baseline](src/FCM_PURO_v3.py), [variante](src/fcm_missao.py), [diff](documentacao/diff_baseline_missao.patch) e [SHA-256 das fontes](documentacao/fontes_sha256.txt).
- [Crédito 2 publicado, commit da campanha homologada](https://github.com/rssantan4/UniSolves/tree/97dd53c561566b3d6360d9b46ad83970c16221e5/EngenariadeProgramas/FCM_Credito2_Missao4).

Os dados reutilizados são da campanha `coleta_unificada_20261104_v2` desse commit. O snapshot em `experimentos/evidencias_credito2/` permite reproduzir a análise com este diretório sozinho e inclui o manifesto das fontes. A normalização confronta o custo estático da v3 com tempos filtrados do núcleo anterior. A comparação principal usa I1 e a mediana de 14 iterações. I2, I3 e o uso de `I` por configuração estão nos resultados complementares.

## Reproduzir localmente

Use CPython 3.14.7, a partir deste diretório. A compilação usa XeLaTeX ou Tectonic disponível no PATH. Os arquivos de fonte necessários ao LaTeX acompanham o relatório.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
shasum -a 256 -c documentacao/fontes_sha256.txt

python -B auditor_foca.py --base src/FCM_PURO_v3.py --missao src/fcm_missao.py --saida resultados
python -B experimentos/gerador_graficos_credito3_antiteam.py
python -B relatorio/gerar_relatorio.py
python -B -m pytest -q -p no:cacheprovider
```

Sem `--saida`, o auditor grava no diretório atual, conforme a interface do professor. A tabela do terminal e o log são gerados a partir da mesma saída. O auditor lê a sintaxe dos arquivos externos e opera sem executar o código auditado. A regeneração das figuras usa os CSVs históricos e o resultado do auditor. A suíte usa imagens pequenas, sementes e sorteios controlados para testar a equivalência da v3.

O mapeamento fino A0–B2 é associado aos hashes das duas versões nesta entrega. Outros arquivos compatíveis recebem os grupos temporais A/B e o detalhamento de escopos simbólicos. A exportação recusa construções sem uma contagem sustentada pelas regras ou polinômios fora da família de cinco termos.

No Overleaf, importe o ZIP, selecione `main.tex` como documento principal e escolha XeLaTeX. O pacote inclui as tabelas LaTeX, as três figuras e as fontes licenciadas. A compilação independe do ambiente Python.

## Gerador configurado para o professor

A cópia configurada do gerador oficial declara `COEF_MANUAIS` literalmente e traz as 15 médias homologadas e os quatro coeficientes experimentais de I1/Unrolling, com `I = 14`. A execução padrão usa esses valores e imprime a Tabela 3. O comando abaixo grava as três figuras em uma pasta temporária. [Gerador configurado](experimentos/gerador_graficos_credito3_alunos.py).

```sh
saida_manual=$(mktemp -d)
python -B experimentos/gerador_graficos_credito3_alunos.py --prefixo "$saida_manual/"
```

O gerador automatizado acima continua sendo o fluxo de reprodução das figuras e tabelas do relatório. A suíte confere a configuração manual com o JSON do auditor e compara numericamente os coeficientes, os pontos das curvas, as superfícies e os resíduos nas duas rotinas.

## Destino do projeto

O projeto está disponível em [Crédito 3 — Anti-team](https://github.com/rssantan4/UniSolves/tree/main/EngenariadeProgramas/FCM_Credito3_Missao4). O ZIP de distribuição usa a lista de versionamento como inventário e preserva os nomes acentuados em UTF-8 e os bytes das fontes oficiais. [Arquivos para versionar](ARQUIVOS_PARA_VERSIONAR.txt).
