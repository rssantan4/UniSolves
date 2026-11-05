"""Auditoria somente de leitura: bruto -> filtro -> tabelas -> equações/superfície."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experimentos.analise_professor import validar_series, modelo


def verificar(base):
    protocolo=json.loads((base/'protocolo.json').read_text())
    raw=pd.read_csv(base/'tempos_brutos.csv',sep=';')
    resumo=pd.read_csv(base/'resultados_foca_aluno.csv',sep=';',decimal=',')
    assert len(raw)==len(protocolo['imagens'])*2*len(protocolo['lados'])*len(protocolo['K'])*protocolo['R']
    assert not raw.duplicated(['imagem_id','variante','n','k','repeticao']).any()
    for fonte in protocolo['imagens']:
        # Origem absoluta permanece no metadado; leitura é relativa ao checkout atual.
        source=ROOT/'minhas_imagens_fcm_puro'/fonte['arquivo']
        assert hashlib.sha256(source.read_bytes()).hexdigest()==fonte['sha256']
        folder=base/fonte['id']
        local=pd.read_csv(folder/'tempos_brutos.csv',sep=';')
        g=raw[raw.imagem_id==fonte['id']].drop(columns=['imagem_id','imagem_fonte']).reset_index(drop=True)
        pd.testing.assert_frame_equal(local,g)
        env=json.loads((folder/'ambiente.json').read_text())
        for name,digest in env['fontes_sha256'].items():
            assert hashlib.sha256((ROOT/'src'/name).read_bytes()).hexdigest()==digest
        for version in ['baseline','unrolling']:
            dest=folder/version
            observed=local[local.variante==version]
            expected_order=observed.repeticao%2 if version=='baseline' else 1-observed.repeticao%2
            assert (observed.ordem==expected_order).all()
            calc,filtered=validar_series(observed,[s*s for s in protocolo['lados']],protocolo['K'],protocolo['R'],protocolo['modo'])
            saved=pd.read_csv(dest/'validacao_cv.csv',sep=';',decimal=',')
            pd.testing.assert_frame_equal(calc,saved,atol=1e-12,rtol=1e-10)
            ff=pd.read_csv(dest/'tempos_filtrados.csv',sep=';',decimal=',')
            pd.testing.assert_frame_equal(filtered,ff,atol=1e-12,rtol=1e-10)
            fit=pd.read_csv(dest/'resultados_foca_aluno.csv',sep=';',decimal=',')
            pd.testing.assert_frame_equal(fit[saved.columns],saved)
            top=resumo[(resumo.imagem_id==fonte['id'])&(resumo.variante==version)].reset_index(drop=True)
            pd.testing.assert_frame_equal(top[fit.columns],fit)
            meta=json.loads((dest/'ajuste.json').read_text())
            if meta['coeficientes']:
                assert saved.homologada.all() and meta['series_ajuste']==len(saved)
                coef=list(meta['coeficientes'].values())
                pred=modelo(fit.n,fit.k,coef)
                np.testing.assert_allclose(pred,fit.tempo_predito,atol=1e-12)
                np.testing.assert_allclose(fit.residuo,fit.tempo_medio-pred,atol=1e-12)
                np.testing.assert_allclose(fit.erro_relativo,(fit.tempo_medio-pred)/fit.tempo_medio,atol=1e-12)
                r2=1-sum(fit.residuo**2)/sum((fit.tempo_medio-fit.tempo_medio.mean())**2)
                assert abs(r2-meta['r2'])<1e-12
                mesh=pd.read_csv(dest/'malha_superficie.csv',sep=';',decimal=',')
                np.testing.assert_allclose(mesh.tempo_predito,modelo(mesh.n,mesh.k,coef),atol=1e-12)
            else:
                assert fit.tempo_predito.isna().all()
    conv=pd.read_csv(base/'convergencia.csv',sep=';')
    a=conv[conv.variante=='baseline'].drop(columns='variante').reset_index(drop=True)
    b=conv[conv.variante=='unrolling'].drop(columns='variante').reset_index(drop=True)
    pd.testing.assert_frame_equal(a,b)
    assert conv.convergiu.all()
    comp=pd.read_csv(base/'comparacao.csv',sep=';',decimal=',')
    np.testing.assert_allclose(comp.speedup,comp.tempo_medio_baseline/comp.tempo_medio_unrolling)
    np.testing.assert_allclose(comp.reducao_percentual,100*(1-comp.tempo_medio_unrolling/comp.tempo_medio_baseline))
    assert (comp.comparacao_homologada==(comp.homologada_baseline&comp.homologada_unrolling)).all()
    pairs=pd.read_csv(base/'comparacao_pares_brutos.csv',sep=';')
    np.testing.assert_allclose(pairs.speedup_par,pairs.baseline/pairs.unrolling)
    print(json.dumps(dict(pasta=str(base),tempos=len(raw),series=len(resumo),aprovadas=int(resumo.homologada.sum()),
        CV_maximo=float(resumo.CV.max()),comparacoes=len(comp),verificacao='APROVADA'),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pasta',type=Path)
    verificar(p.parse_args().pasta)
