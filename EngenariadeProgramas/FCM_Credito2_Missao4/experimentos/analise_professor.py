"""Estatística e modelo oficial; dados reprovados nunca calibram uma superfície."""
import json
from itertools import product

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def validar_series(raw, n_list, k_list, repeticoes=30, modo='coleta'):
    """Rejeita corrupção/completude; estabilidade é um resultado, não uma exceção."""
    if raw.empty:
        raise ValueError('Nenhuma amostra recebida.')
    required = {'n', 'k', 'repeticao', 'tempo'}
    if not required.issubset(raw):
        raise ValueError('Colunas obrigatorias ausentes.')
    for identity in ('imagem_id', 'variante'):
        if identity in raw and raw[identity].nunique() != 1:
            raise ValueError('Analise exige uma unica imagem e implementacao.')
    if not np.isfinite(raw[['n', 'k', 'repeticao', 'tempo']].to_numpy(float)).all() or (raw.tempo <= 0).any():
        raise ValueError('Tempos e identificadores devem ser finitos; tempos positivos.')
    expected = set(product(n_list, k_list))
    if set(raw.groupby(['n', 'k']).groups) != expected:
        raise ValueError('Malha incompleta ou inesperada.')
    rows, filtered = [], []
    for (n, k), g in raw.groupby(['n', 'k']):
        if len(g) != repeticoes or sorted(g.repeticao) != list(range(repeticoes)):
            raise ValueError(f'Serie incompleta/duplicada: n={n}, K={k}.')
        if 'ordem' in g:
            counts = g.ordem.value_counts().to_dict()
            if set(counts) != {0, 1} or abs(counts[0]-counts[1]) > 1:
                raise ValueError('Ordem nao balanceada.')
        p5, p95 = g.tempo.quantile([.05, .95])
        f = g[g.tempo.between(p5, p95)]
        if len(f) < 2:
            raise ValueError('Amostras insuficientes apos filtro.')
        mean, std = float(f.tempo.mean()), float(f.tempo.std(ddof=1))
        cv = std / mean
        stable = cv < .15
        homologada = stable and repeticoes == 30 and modo == 'coleta'
        rows.append(dict(n=n, k=k, tempo_medio=mean, desvio=std,
            contagem_valida=len(f), CV=cv, CV_bruto=float(g.tempo.std(ddof=1)/g.tempo.mean()),
            media_bruta=float(g.tempo.mean()), desvio_bruto=float(g.tempo.std(ddof=1)),
            p05=float(p5), p95=float(p95), estavel_CV_menor_15=stable,
            contagem_bruta=len(g), taxa_descarte=1-len(f)/len(g), integridade=True,
            homologada=homologada, status='HOMOLOGADA' if homologada else 'NAO HOMOLOGADA'))
        filtered.append(f)
    return pd.DataFrame(rows), pd.concat(filtered, ignore_index=True)


def modelo(n, k, coef):
    a, b, c, d = coef
    return a*n*k + b*n + c*k + d


def ajustar(resumo):
    """OLS na base centralizada; mesma família alpha*n*K+beta*n+gamma*K+delta.

    Política conservadora: malha reprovada bloqueia TODO ajuste oficial.
    Não exclui silenciosamente linhas, não impõe sinais aos coeficientes.
    """
    out = resumo.copy()
    out['tempo_predito'] = np.nan
    payload = dict(modelo='alpha*n*K + beta*n + gamma*K + delta',
                   todas_homologadas=bool(out.homologada.all()),
                   politica='Malha completa homologada ou ajuste oficial bloqueado.',
                   series_ajuste=0, coeficientes=None, r2=None)
    n, k = out.n.to_numpy(float), out.k.to_numpy(float)
    A = np.column_stack([n*k, n, k, np.ones(len(n))])
    rank = int(np.linalg.matrix_rank(A))
    payload['posto'] = rank
    if not out.homologada.all() or rank < 4 or len(out) <= 4:
        payload['status'] = 'BLOQUEADO: homologacao incompleta ou malha insuficiente'
        return out, payload
    nm, km, ns, ks = n.mean(), k.mean(), n.std(), k.std()
    x, z = (n-nm)/ns, (k-km)/ks
    B = np.column_stack([x*z, x, z, np.ones(len(n))])
    y = out.tempo_medio.to_numpy()
    q = np.linalg.lstsq(B, y, rcond=None)[0]
    a = q[0]/ns/ks
    b = q[1]/ns-a*km
    c = q[2]/ks-a*nm
    d = q[3]-q[1]*nm/ns-q[2]*km/ks+a*nm*km
    coef = [a, b, c, d]
    pred = modelo(n, k, coef)
    np.testing.assert_allclose(pred, B@q, atol=1e-12)
    out['tempo_predito'] = pred
    out['residuo'] = y-pred
    out['erro_relativo'] = (y-pred)/y
    out['erro_relativo_absoluto'] = np.abs((y-pred)/y)
    sst = float(np.sum((y-y.mean())**2))
    r2 = 1-float(np.sum((y-pred)**2))/sst if sst else None
    # Diagnóstico adicional, explicitamente distinto do modelo oficial.
    D = np.column_stack([n*k*k, A])
    scale = np.linalg.norm(D, axis=0)
    qd, _, rd, _ = np.linalg.lstsq(D/scale, y, rcond=None)
    cd = qd/scale
    payload.update(status='AJUSTADO EM MALHA HOMOLOGADA; adequacao preditiva nao presumida',
        series_ajuste=len(out), coeficientes=dict(zip(['alpha','beta','gamma','delta'],map(float,coef))),
        r2=r2, condicao=float(np.linalg.cond(A)), condicao_centralizada=float(np.linalg.cond(B)),
        rmse=float(np.sqrt(np.mean((y-pred)**2))),
        erro_relativo_maximo=float(out.erro_relativo_absoluto.max()),
        mape=float(out.erro_relativo_absoluto.mean()),
        diagnostico_nk2=dict(apenas_diagnostico=True, termos=['n*K^2','n*K','n','K','1'],
            coeficientes=cd.tolist(), posto=int(rd),
            r2=1-float(np.sum((y-D@cd)**2))/sst if sst else None),
        avisos=['CV mede estabilidade; nao mede adequacao do modelo.',
                'Coeficientes conjuntos nao sao tempos fisicos independentes.',
                'I varia com a entrada; modelo omite I e termo n*K^2. Nao extrapolar.',
                'Condicionamento depende da base; centralizacao nao altera a familia ajustada.'])
    return out, payload


def analisar(df_raw, saida_dir, k_list, n_list=None, repeticoes=30, modo='coleta'):
    n_list = sorted(df_raw.n.unique()) if n_list is None else n_list
    resumo, filtered = validar_series(df_raw, n_list, k_list, repeticoes, modo)
    filtered.to_csv(saida_dir/'tempos_filtrados.csv', index=False, sep=';', decimal=',')
    resumo.to_csv(saida_dir/'validacao_cv.csv', index=False, sep=';', decimal=',')
    resumo, payload = ajustar(resumo)
    (saida_dir/'ajuste.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
    resumo.to_csv(saida_dir/'resultados_foca_aluno.csv', index=False, sep=';', decimal=',')
    resumo.to_csv(saida_dir/'residuos.csv', index=False, sep=';', decimal=',')
    titulo = '/'.join(saida_dir.parts[-3:])
    coef = list(payload['coeficientes'].values()) if payload['coeficientes'] else None
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    for ax, column, fixed in [(axes[0], 'n', 'k'), (axes[1], 'k', 'n')]:
        for value, g in resumo.groupby(fixed):
            line, = ax.plot(g[column], g.tempo_medio, 'o-', label=f'{fixed}={value}: medido')
            if coef:
                ax.plot(g[column], g.tempo_predito, '--', color=line.get_color(), label=f'{fixed}={value}: ajuste')
        failed = resumo[~resumo.estavel_CV_menor_15]
        if len(failed):
            ax.scatter(failed[column], failed.tempo_medio, marker='x', color='red', label='CV reprovado', zorder=5)
        ax.set(xlabel='Pixels (n)' if column=='n' else 'Clusters (K)', ylabel='Tempo medio (s)')
        if column == 'k': ax.set_xticks(k_list)
        ax.grid(alpha=.3); ax.legend(fontsize=7)
    fig.suptitle(titulo + (' | ajuste bloqueado' if coef is None else ''))
    fig.tight_layout(); fig.savefig(saida_dir/'relatorio_complexidade.png', dpi=180)
    # Cortes também exportados separadamente, a partir dos mesmos artistas/dados.
    for ax, name in zip(axes, ['tempo_vs_n.png', 'tempo_vs_k.png']):
        extent=ax.get_tightbbox(fig.canvas.get_renderer()).transformed(fig.dpi_scale_trans.inverted())
        fig.savefig(saida_dir/name, dpi=180, bbox_inches=extent.expanded(1.05,1.08))
    plt.close(fig)
    fig=plt.figure(figsize=(10,8)); ax=fig.add_subplot(111, projection='3d')
    if coef:
        nn,kk=np.meshgrid(np.linspace(min(n_list),max(n_list),30),np.linspace(min(k_list),max(k_list),30))
        surface=ax.plot_surface(nn,kk,modelo(nn,kk,coef),cmap='viridis',alpha=.6)
        fig.colorbar(surface,ax=ax,shrink=.5,pad=.12,label='Tempo ajustado (s)')
        pd.DataFrame(dict(n=nn.ravel(),k=kk.ravel(),tempo_predito=modelo(nn,kk,coef).ravel())).to_csv(
            saida_dir/'malha_superficie.csv',index=False,sep=';',decimal=',')
    ax.scatter(resumo.n,resumo.k,resumo.tempo_medio,c='red',label='Medias medidas')
    ax.set(xlabel='Pixels (n)',ylabel='Clusters (K)',zlabel='Tempo medio (s)',title=titulo)
    ax.legend(); fig.tight_layout(); fig.savefig(saida_dir/'superficie_3d_foca.png',dpi=180);plt.close(fig)
    if coef:
        fig,axes=plt.subplots(1,2,figsize=(12,4))
        for k,g in resumo.groupby('k'):
            axes[0].plot(g.n,g.residuo,'o-',label=f'K={k}')
            axes[1].plot(g.n,100*g.erro_relativo,'o-',label=f'K={k}')
        for ax,ylabel in zip(axes,['Residuo (s)','Erro relativo (%)']):
            ax.axhline(0,color='black'); ax.set(xlabel='Pixels (n)',ylabel=ylabel); ax.legend()
        fig.suptitle(titulo);fig.tight_layout();fig.savefig(saida_dir/'residuos.png',dpi=180);plt.close(fig)
    print(f'{titulo}: {int(resumo.homologada.sum())}/{len(resumo)} homologadas; CV max={resumo.CV.max():.6f}',flush=True)
    return resumo
