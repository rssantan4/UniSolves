"""Regras de aceitação e isolamento do intervalo de medição."""
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from experimentos.analise_professor import validar_series, ajustar, modelo
from experimentador import medir_chamada


def amostras():
    return pd.DataFrame([dict(n=n,k=k,repeticao=r,ordem=r%2,
        tempo=(2e-5*n*k-1e-5*n-.001*k+.01)*(1+.001*(r%3-1)))
        for n in [256,576,1024] for k in [2,3,4] for r in range(30)])


class TestProtocolo(unittest.TestCase):
    def validar(self, raw, **kwargs):
        return validar_series(raw,[256,576,1024],[2,3,4],**kwargs)

    def test_estatistica_bruta_filtrada_e_equacao(self):
        raw=amostras();summary,filtered=self.validar(raw)
        self.assertTrue(summary.homologada.all())
        for row in summary.itertuples():
            g=raw[(raw.n==row.n)&(raw.k==row.k)].tempo
            q=g.quantile([.05,.95]); f=g[g.between(*q)]
            self.assertAlmostEqual(row.CV_bruto,g.std(ddof=1)/g.mean())
            self.assertAlmostEqual(row.CV,f.std(ddof=1)/f.mean())
        fit,meta=ajustar(summary)
        coef=list(meta['coeficientes'].values())
        np.testing.assert_allclose(fit.tempo_predito,modelo(fit.n,fit.k,coef))
        self.assertLess(meta['coeficientes']['beta'],0)
        self.assertLess(meta['coeficientes']['gamma'],0)
        self.assertLess(meta['condicao_centralizada'],meta['condicao'])

    def test_integridade_rejeita_falta_duplicata_invalido_malha_ordem(self):
        raw=amostras()
        bad=[raw.iloc[:-1],pd.concat([raw.iloc[:-1],raw.iloc[[0]]]),raw[raw.n!=256]]
        for value in [0,-1,np.nan,np.inf]:
            d=raw.copy();d.loc[0,'tempo']=value;bad.append(d)
        d=raw.copy();d['ordem']=0;bad.append(d)
        for d in bad:
            with self.subTest(rows=len(d)),self.assertRaises(ValueError):self.validar(d)

    def test_instabilidade_bloqueia_toda_malha_sem_apagar_serie(self):
        raw=amostras();mask=(raw.n==256)&(raw.k==2)
        raw.loc[mask,'tempo']=np.tile([.01,.1],15)
        summary,_=self.validar(raw)
        self.assertEqual(int(summary.homologada.sum()),8)
        out,meta=ajustar(summary)
        self.assertEqual(len(out),9)
        self.assertIsNone(meta['coeficientes'])
        self.assertTrue(out.tempo_predito.isna().all())
        self.assertEqual(meta['series_ajuste'],0)

    def test_piloto_e_smoke_nao_homologam(self):
        for mode in ['piloto','smoke']:
            summary,_=self.validar(amostras(),modo=mode)
            self.assertFalse(summary.homologada.any())
            self.assertIsNone(ajustar(summary)[1]['coeficientes'])

    def test_limite_estrito(self):
        # Limiar também verificado por inspeção da condição real de homologação.
        raw=amostras()
        with patch('pandas.core.series.Series.std',return_value=.15), patch('pandas.core.series.Series.mean',return_value=1.):
            summary,_=self.validar(raw)
        self.assertTrue((summary.CV==.15).all())
        self.assertFalse(summary.homologada.any())

    def test_resultado_liberado_depois_do_timer(self):
        events=[]
        class Resultado:
            def __del__(self):events.append('liberar')
        def func(*args,**kwargs):events.append('fcm');return Resultado()
        def tick():events.append('timer');return len(events)
        with patch('experimentador.gc.collect',side_effect=lambda:events.append('gc')),patch('experimentador.time.perf_counter',side_effect=tick),patch('experimentador.random.seed',side_effect=lambda _:events.append('seed')):
            medir_chamada(func,[],2,{})
            medir_chamada(func,[],2,{})
        self.assertEqual(events,['gc','seed','timer','fcm','timer','liberar']*2)
