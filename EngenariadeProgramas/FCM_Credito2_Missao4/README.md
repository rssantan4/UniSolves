# Crédito 2 — Equipe 10, Anti-team

**Missão 4 — Loop Unrolling:** expansão dos três pequenos laços RGB. Os núcleos Puro e Unrolling permanecem preservados. Integrantes: Rafael Souza Santana, Felipe dos Santos e Luiz Carlos dos Santos Ferreira Sacramento. Auditoria cruzada: Equipe 2 — Pixely.

Repositório público: [rssantan4/UniSolves — FCM Crédito 2](https://github.com/rssantan4/UniSolves/tree/main/EngenariadeProgramas/FCM_Credito2_Missao4).

## Relatório e resultados principais

- [PDF revisado](relatorio/Relatorio_FCM_AntiTeam.pdf) e [LaTeX editável](relatorio/FCM_AntiTeam.tex).
- [Campanha unificada](resultados/coleta_unificada_20261104_v2/): três fontes originais, duas implementações, **2.700 tempos e 90/90 séries homologadas**; CV filtrado máximo **0,013946**.
- **45/45 pares** com menor tempo médio no Unrolling; redução de **9,03% a 10,39%**. Os 18 testes foram aprovados.
- [Resumo da execução](resultados/coleta_unificada_20261104_v2/RELATORIO_EXECUCAO.md), [comparação completa](resultados/coleta_unificada_20261104_v2/comparacao.csv) e [protocolo](resultados/coleta_unificada_20261104_v2/protocolo.json).

A nova entrega foi preparada localmente e aguarda revisão antes de commit, push ou envio ao Teams. O endereço público acima identifica o projeto; não comprova que esta revisão já esteja publicada.

O modelo exigido é `T(n,K)=αnK+βn+γK+δ`. Os seis modelos usam exclusivamente médias homologadas. β e γ continuam negativos; R² entre aproximadamente 0,936 e 0,968 convive com erro relativo absoluto máximo de até 75,24%. Homologação temporal não significa adequação preditiva. O núcleo contém custo `O(I·n·K²)` para RGB fixo.

## Protocolo e fontes

O comparador atual lê `minhas_imagens_fcm_puro/`: `images.jpeg`, `images (1).jpeg` e `images (2).jpeg`, com dimensões originais 480×640, 597×335 e 385×519. A identidade é conferida pelo [manifesto de fontes](documentacao/fcm_puro_notebook/imagens_autorizadas.json). Não foram usadas imagens previamente alteradas para 512×512.

Cada original é convertido diretamente para RGB e redimensionado com LANCZOS para lados 16/24/32/48/64. Parâmetros: n=256/576/1024/2304/4096; K=2/3/4; R=30; seed=42; m=2; epsilon=0,01; máximo de 100 iterações.

A ordem alterna entre versões, com 15 repetições em cada posição. Liberação dos resultados anteriores, coleta deliberada de lixo e seed ficam fora do timer. O intervalo inclui o FCM completo e suas alocações intrínsecas, mantendo GC automático ativo. Gráficos e convergência são processados após a coleta.

A análise exige séries completas e tempos positivos/finitos; aplica P5–P95 inclusivo fixo, desvio amostral e CV filtrado estritamente menor que 0,15. CV bruto também é publicado. Qualquer série reprovada bloqueia o ajuste oficial da malha imagem/versão inteira. Não há retentativa automática ou restrição de sinais nos coeficientes.

## Conferir sem coletar novamente

Na pasta do projeto, use Python 3.14; a campanha foi medida em CPython 3.14.7. As versões exatas estão em [requirements.txt](requirements.txt) e nos metadados por imagem.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
python -B experimentos/verificar_campanha.py resultados/coleta_unificada_20261104_v2
```

Nesta máquina, o ambiente já existente é `../.venv/bin/python`. A verificação usa caminhos relativos ao checkout e os hashes das fontes; os caminhos absolutos registrados no protocolo representam a procedência histórica.

Para atualizar as tabelas e copiar as figuras do relatório a partir dos dados existentes:

```sh
python -B experimentos/preparar_relatorio.py
```

Esse comando não executa FCM, não coleta tempos e não altera a campanha. Ele gera `relatorio/dados_unificada.tex`, copia 18 PNGs sem alterações para `relatorio/figuras_unificada/` e registra sua origem em `relatorio/origem_figuras_unificada.json`.

Uma futura campanha, quando autorizada, exige pasta nova:

```sh
python -B experimentador.py --modo piloto --saida resultados/NOVO_PILOTO
python -B experimentador.py --modo coleta --saida resultados/NOVA_COLETA
```

## Compilar e importar no Overleaf

O arquivo principal atual é **`relatorio/FCM_AntiTeam.tex`**. Compile duas vezes com pdfLaTeX para resolver referências:

```sh
cd relatorio
pdflatex -interaction=nonstopmode -halt-on-error FCM_AntiTeam.tex
pdflatex -interaction=nonstopmode -halt-on-error FCM_AntiTeam.tex
```

O resultado nativo é `FCM_AntiTeam.pdf`; a cópia de entrega usa o nome `Relatorio_FCM_AntiTeam.pdf`. Também é possível compilar com Tectonic, que resolve automaticamente as passagens necessárias. A revisão local foi compilada com Tectonic 0.17.0.

Para preparar um pacote novo:

```sh
python -B empacotar.py
```

O destino padrão é `submissao_overleaf_unificada_20261104.zip`. O empacotador recusa sobrescrever pacotes e inclui somente o LaTeX principal, os inputs e todas as figuras efetivamente referenciadas. Para outra revisão, use `--saida OUTRO_NOME.zip`.

No Overleaf, importe o ZIP, selecione `FCM_AntiTeam.tex` como documento principal e use pdfLaTeX. O pacote é autossuficiente para a compilação: não depende dos CSVs nem dos scripts Python. Sua compilação também foi testada localmente após extração em uma pasta temporária isolada; a interface remota do Overleaf não foi operada nesta revisão.

## Histórico e seleção para GitHub

As campanhas [C](resultados/coleta_duas_imagens_R30/) e [N](resultados/fcm_puro_notebook/coleta_20261027_083247_010287/) permanecem intactas. C continha 58/60 séries aprovadas; N, 45/45, apenas Puro. Seus tempos não entram nos novos ajustes nem nas figuras do relatório. O [notebook histórico](experimentador_EP_2026_2_FCM_PURO.ipynb) continua documentando N, e não a campanha comparativa atual.

A versão anterior do relatório e o ZIP antigo foram preservados localmente em `historico/relatorio_pre_unificada_20261104/`. As singularidades herdadas do FCM permanecem documentadas e testadas.

A seleção proposta para a próxima revisão está em [ARQUIVOS_PARA_VERSIONAR.txt](ARQUIVOS_PARA_VERSIONAR.txt), com hashes em [relatorio/manifesto_versionamento.json](relatorio/manifesto_versionamento.json). A justificativa e o parecer A–D estão em [relatorio/VALIDACAO_ENTREGA.md](relatorio/VALIDACAO_ENTREGA.md). O `.gitignore` foi preservado: os caminhos ignorados da lista deverão ser incluídos explicitamente somente após aprovação. Nenhum cache, arquivo temporário, log de compilação ou cópia histórica do relatório entra na seleção.

Para o Teams, o documento preparado para revisão é `relatorio/Relatorio_FCM_AntiTeam.pdf`. O ZIP pode acompanhar a entrega como fonte editável. Não houve envio, commit ou push nesta etapa.
