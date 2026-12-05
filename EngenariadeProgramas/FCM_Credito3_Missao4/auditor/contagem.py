"""Contagem estática de primitivas F.O.C.A. a partir de uma AST Python."""

from __future__ import annotations

import ast
from collections.abc import Iterable
from dataclasses import dataclass, replace
from hashlib import sha256
from io import BytesIO
import operator
from pathlib import Path
import tokenize
from typing import NamedTuple

import sympy as sp


n, K, I = sp.symbols("n K I", integer=True, nonnegative=True)
ALIASES = {
    "N": n, "n": n, "num_pixels": n, "pixels_2d": n, "X": n,
    "K": K, "k": K, "num_clusters": K, "K_clusters": K,
    "max_iter": I, "I": I, "iteracoes_max": I,
}


class ErroAuditoria(ValueError):
    """Construção fora do subconjunto analisável."""


class Vetor(NamedTuple):
    O: sp.Expr = sp.Integer(0)
    C: sp.Expr = sp.Integer(0)
    A: sp.Expr = sp.Integer(0)

    def __add__(self, outro: Vetor) -> Vetor:
        return Vetor(*(a + b for a, b in zip(self, outro)))

    def __sub__(self, outro: Vetor) -> Vetor:
        return Vetor(*(sp.expand(a - b) for a, b in zip(self, outro)))

    def __mul__(self, fator: sp.Expr | int) -> Vetor:
        return Vetor(*(sp.expand(valor * fator) for valor in self))

    @property
    def f(self) -> sp.Expr:
        return sp.expand(sum(self))


ZERO = Vetor()
g1 = Vetor(A=2)
gr = Vetor(O=1, C=1, A=4)

BINARIAS = (
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Pow, ast.Mod,
    ast.RShift, ast.LShift, ast.BitAnd, ast.BitOr,
)
COMPARACOES = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.Gt: operator.gt, ast.LtE: operator.le, ast.GtE: operator.ge,
}
EXCLUIDAS = {
    "print", "len", "list", "Image.new", "Image.open", "open",
    "time.perf_counter", "time.process_time", "time.time",
}
Ambiente = dict[str, sp.Expr | None]
COLECOES_PIXELS = {"X", "pixels_2d"}


@dataclass(frozen=True)
class Linha:
    numero: int
    escopo: tuple[str, ...]
    grupo: str
    local: Vetor
    codigo: str
    frequencia: sp.Expr = sp.Integer(1)
    nota: str = ""

    @property
    def efetivo(self) -> Vetor:
        return self.local * self.frequencia


@dataclass
class Bloco:
    vetor: Vetor
    linhas: list[Linha]
    interrompe: bool = False

    def descartar(self, motivo: str) -> list[Linha]:
        return [
            replace(linha, frequencia=sp.Integer(0),
                    nota=f"{motivo} ({linha.nota})" if linha.nota else motivo)
            for linha in self.linhas
        ]


@dataclass(frozen=True)
class Auditoria:
    arquivo: str
    sha256: str
    funcao: str
    total: Vetor
    linhas: tuple[Linha, ...]


def somar(vetores: Iterable[Vetor]) -> Vetor:
    return sum(vetores, ZERO)


def literal(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return isinstance(node.operand, ast.Constant) and type(node.operand.value) in (
            int, float, complex,
        )
    return isinstance(node, (ast.Tuple, ast.List)) and all(map(literal, node.elts))


def teste_literal(node: ast.expr) -> bool | None:
    if literal(node):
        return bool(ast.literal_eval(node))
    if isinstance(node, ast.Compare):
        operandos = (node.left, *node.comparators)
        if all(map(literal, operandos)) and all(type(op) in COMPARACOES for op in node.ops):
            valores = list(map(ast.literal_eval, operandos))
            try:
                return all(COMPARACOES[type(op)](a, b)
                           for op, a, b in zip(node.ops, valores, valores[1:]))
            except TypeError:
                return None
    return None


def nome_qualificado(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{nome_qualificado(node.value)}.{node.attr}"
    return ""


def contem_append(node: ast.AST) -> bool:
    return any(
        isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute)
        and item.func.attr == "append"
        for item in ast.walk(node)
    )


def invalidar_comprimentos(ambiente: Ambiente) -> None:
    for nome in ambiente:
        if nome.startswith("len:") and nome[4:] not in COLECOES_PIXELS:
            ambiente[nome] = None


class Contador:
    def __init__(self, fonte: str, arquivo: str):
        self.codigo = fonte.splitlines()
        self.arquivo = arquivo
        self.escopos: list[str] = []
        self.nivel_condicional = 0

    def erro(self, node: ast.AST, mensagem: str) -> ErroAuditoria:
        return ErroAuditoria(f"{self.arquivo}:{node.lineno}: {mensagem}")

    def linha(self, node: ast.stmt, grupo: str, vetor: Vetor, nota: str = "",
              frequencia: sp.Expr = sp.Integer(1)) -> Linha:
        return Linha(node.lineno, tuple(self.escopos), grupo, vetor,
                     self.codigo[node.lineno - 1], frequencia, nota)

    def ramo_maximo(self, node: ast.AST, a: Vetor, b: Vetor) -> bool:
        """Compara o total de dois vetores e escolhe o primeiro em caso de empate."""
        diferenca = a.f - b.f
        if diferenca.is_nonnegative:
            return True
        if diferenca.is_nonpositive:
            return False
        raise self.erro(node, f"ramos sem ordem de custo demonstrável: {a.f} e {b.f}")

    def expressao(self, node: ast.expr) -> Vetor:
        match node:
            case ast.Constant() | ast.Name():
                return ZERO
            case ast.Attribute(value=valor):
                return self.expressao(valor)
            case ast.Subscript(value=valor, slice=indice):
                return self.expressao(valor) + self.expressao(indice)
            case ast.BinOp(left=esq, op=ast.Mult(), right=dir_) if (
                isinstance(esq, ast.List) and literal(esq)
            ):
                return Vetor(O=1) + self.expressao(dir_)
            case ast.BinOp(left=esq, op=operador, right=dir_) if isinstance(operador, BINARIAS):
                return Vetor(O=1) + self.expressao(esq) + self.expressao(dir_)
            case ast.UnaryOp(op=operador, operand=valor):
                if literal(node):
                    return ZERO
                if isinstance(operador, ast.Not):
                    return Vetor(C=1) + self.expressao(valor)
                return Vetor(O=1) + self.expressao(valor)
            case ast.Compare(left=esq, ops=operadores, comparators=valores) if all(
                type(op) in COMPARACOES for op in operadores
            ):
                return Vetor(C=len(operadores)) + self.expressao(esq) + somar(
                    self.expressao(valor) for valor in valores
                )
            case ast.BoolOp(values=valores):
                return Vetor(C=len(valores) - 1) + somar(map(self.expressao, valores))
            case ast.IfExp(test=teste, body=sim, orelse=nao):
                custo_teste = self.expressao(teste)
                fixo = teste_literal(teste)
                if fixo is not None:
                    return custo_teste + self.expressao(sim if fixo else nao)
                custo_sim, custo_nao = self.expressao(sim), self.expressao(nao)
                escolhido = custo_sim if self.ramo_maximo(node, custo_sim, custo_nao) else custo_nao
                return custo_teste + escolhido
            case ast.List(elts=elementos) | ast.Tuple(elts=elementos):
                if literal(node):
                    return ZERO
                alocacoes = len(elementos) + int(isinstance(node, ast.List))
                return Vetor(A=alocacoes) + somar(map(self.expressao, elementos))
            case ast.Call():
                return self.chamada(node)
            case _:
                raise self.erro(node, f"expressão AST sem regra: {type(node).__name__}")

    def chamada(self, node: ast.Call) -> Vetor:
        nome = nome_qualificado(node.func)
        if nome in EXCLUIDAS:
            return ZERO
        if isinstance(node.func, ast.Attribute):
            if node.func.attr == "getdata":
                return ZERO
            if node.func.attr == "putdata" and len(node.args) == 1 and not node.keywords:
                return Vetor(A=1)
            if node.func.attr == "append" and len(node.args) == 1 and not node.keywords:
                return Vetor(A=1) + self.expressao(node.func.value) + self.expressao(node.args[0])
        if nome == "random.random" and not node.args and not node.keywords:
            return Vetor(O=1, A=1)
        if nome in {"float", "int", "abs"} and len(node.args) == 1 and not node.keywords:
            return Vetor(O=1, C=int(nome == "abs")) + self.expressao(node.args[0])
        raise self.erro(node, f"chamada sem regra: {nome or ast.unparse(node.func)}")

    def alvo(self, node: ast.expr) -> Vetor:
        if isinstance(node, (ast.List, ast.Tuple)):
            return somar(map(self.alvo, node.elts))
        if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript)):
            return Vetor(A=1) + self.expressao(node)
        raise self.erro(node, f"alvo de atribuição sem regra: {type(node).__name__}")

    def valor(self, node: ast.expr | None, ambiente: Ambiente) -> sp.Expr | None:
        """Resolve inteiros e aliases sem executar nenhuma expressão do arquivo."""
        match node:
            case ast.Constant(value=valor) if type(valor) is int:
                return sp.Integer(valor)
            case ast.Name(id=nome):
                return ambiente.get(nome)
            case ast.UnaryOp(op=ast.USub(), operand=valor):
                nvalor = self.valor(valor, ambiente)
                return None if nvalor is None else -nvalor
            case ast.UnaryOp(op=ast.UAdd(), operand=valor):
                return self.valor(valor, ambiente)
            case ast.BinOp(left=esq, op=ast.Add() | ast.Sub() | ast.Mult() as op, right=dir_):
                a, b = self.valor(esq, ambiente), self.valor(dir_, ambiente)
                if a is None or b is None:
                    return None
                if isinstance(op, ast.Add):
                    return a + b
                return a - b if isinstance(op, ast.Sub) else a * b
            case ast.Call(func=ast.Name(id="len"), args=[iteravel], keywords=[]):
                return self.cardinalidade(iteravel, ambiente)
            case _:
                return None

    def cardinalidade(self, node: ast.expr | None, ambiente: Ambiente) -> sp.Expr | None:
        if isinstance(node, (ast.Tuple, ast.List)):
            return sp.Integer(len(node.elts))
        if isinstance(node, ast.Name):
            return ambiente.get(f"len:{node.id}")
        return None

    def limite(self, node: ast.For, ambiente: Ambiente) -> tuple[sp.Expr, Vetor]:
        iteravel = node.iter
        if isinstance(iteravel, ast.Call) and nome_qualificado(iteravel.func) == "range":
            args = iteravel.args
            if not 1 <= len(args) <= 3 or iteravel.keywords:
                raise self.erro(node, "range requer 1 a 3 argumentos posicionais")
            valores = [self.valor(arg, ambiente) for arg in args]
            if any(valor is None for valor in valores):
                raise self.erro(node, f"limite não resolvido: {ast.unparse(iteravel)}")
            inicio, fim = (sp.Integer(0), valores[0]) if len(args) == 1 else valores[:2]
            passo = valores[2] if len(args) == 3 else sp.Integer(1)
            if passo == 0:
                raise self.erro(node, "range com passo zero")
            if all(valor.is_Integer for valor in (inicio, fim, passo)):
                distancia = (fim - inicio) * sp.sign(passo)
                limite = max(sp.Integer(0), sp.ceiling(distancia / abs(passo)))
            elif passo in (1, -1) and ((fim - inicio) * passo).is_nonnegative:
                limite = sp.expand((fim - inicio) * passo)
            else:
                raise self.erro(node, f"cardinalidade simbólica não polinomial: {ast.unparse(iteravel)}")
            return limite, somar(map(self.expressao, args))
        tamanho = self.cardinalidade(iteravel, ambiente)
        if tamanho is None:
            raise self.erro(node, f"iterável sem cardinalidade conhecida: {ast.unparse(iteravel)}")
        return tamanho, self.expressao(iteravel)

    def vincular(self, alvo: ast.expr, valor: ast.expr | None, ambiente: Ambiente,
                 origem: Ambiente | None = None) -> None:
        if origem is None:
            origem = ambiente.copy()
        if isinstance(alvo, ast.Name):
            ambiente[alvo.id] = self.valor(valor, origem)
            comprimento = f"len:{alvo.id}"
            # As coleções reconhecidas pelo contrato têm n pixels em seus pontos de uso.
            if alvo.id in COLECOES_PIXELS and valor is not None:
                ambiente[comprimento] = n
            else:
                ambiente[comprimento] = self.cardinalidade(valor, origem)
        if isinstance(alvo, (ast.Tuple, ast.List)):
            valores = valor.elts if isinstance(valor, (ast.Tuple, ast.List)) else []
            if len(valores) != len(alvo.elts):
                valores = [None] * len(alvo.elts)
            for item, subvalor in zip(alvo.elts, valores):
                self.vincular(item, subvalor, ambiente, origem)

    def bloco(self, instrucoes: list[ast.stmt], ambiente: Ambiente, grupo: str,
              classificar_regime: bool = False) -> Bloco:
        vetor, linhas = ZERO, []
        for node in instrucoes:
            if isinstance(node, ast.For):
                passo = self.laco(node, ambiente, grupo, classificar_regime)
            else:
                passo = self.instrucao(node, ambiente, grupo)
            vetor += passo.vetor
            linhas.extend(passo.linhas)
            if passo.interrompe:
                return Bloco(vetor, linhas, True)
            if isinstance(node, ast.Return):
                break
        return Bloco(vetor, linhas)

    def laco(self, node: ast.For, ambiente: Ambiente, grupo: str,
             classificar_regime: bool) -> Bloco:
        if node.orelse:
            raise self.erro(node, "for/else sem regra F.O.C.A.")
        if not isinstance(node.target, ast.Name):
            raise self.erro(node, "alvo de for deve ser um índice simples")

        L, custo_limite = self.limite(node, ambiente)
        if classificar_regime and L.has(I):
            grupo = "B"
        linhas = [
            self.linha(node, grupo, g1 + custo_limite, "inicialização g1"),
            self.linha(node, grupo, gr, "controle gr com teste final", L + 1),
        ]
        self.escopos.append(f"{node.target.id}:{L}")
        interno = ambiente.copy()
        if L != 1:
            # Um limite interno não pode depender de valores carregados da volta anterior.
            for instrucao in node.body:
                if contem_append(instrucao):
                    invalidar_comprimentos(interno)
                for descendente in ast.walk(instrucao):
                    if isinstance(descendente, ast.Name) and isinstance(descendente.ctx, ast.Store):
                        interno[descendente.id] = None
                        interno[f"len:{descendente.id}"] = None
        self.vincular(node.target, None, interno)
        try:
            corpo = self.bloco(node.body, interno, grupo)
        finally:
            self.escopos.pop()

        if corpo.interrompe and L != 0:
            raise self.erro(node, "laço sem caminho completo no regime sem break")
        if L != 0:
            # Valores redefinidos no corpo podem variar de uma iteração para outra.
            for nome in ambiente.keys() | interno.keys():
                if ambiente.get(nome) != interno.get(nome):
                    ambiente[nome] = None
        linhas.extend(
            replace(linha, frequencia=sp.expand(L * linha.frequencia))
            for linha in corpo.linhas
        )
        return Bloco(g1 + custo_limite + gr * (L + 1) + corpo.vetor * L, linhas)

    def condicional(self, node: ast.If, ambiente: Ambiente, grupo: str) -> Bloco:
        teste = self.expressao(node.test)
        if contem_append(node.test):
            invalidar_comprimentos(ambiente)
        contexto_sim = ambiente.copy()
        contexto_nao = ambiente.copy()
        self.nivel_condicional += 1
        try:
            ramo = teste_literal(node.test)
            if ramo is not None:
                escolhido = self.bloco(node.body if ramo else node.orelse, ambiente, grupo)
                linha = self.linha(node, grupo, teste, f"teste literal; ramo {'if' if ramo else 'else'}")
                return Bloco(teste + escolhido.vetor, [linha, *escolhido.linhas],
                             escolhido.interrompe)
            sim = self.bloco(node.body, contexto_sim, grupo)
            nao = self.bloco(node.orelse, contexto_nao, grupo)
        finally:
            self.nivel_condicional -= 1
        if sim.interrompe != nao.interrompe:
            usar_sim = not sim.interrompe
            motivo = "guarda sem disparo; ramo com break fora do regime completo"
        else:
            usar_sim = self.ramo_maximo(node, sim.vetor, nao.vetor)
            motivo = "maior f local; ramo do if" if usar_sim else "maior f local; ramo do else"
        escolhido, descartado = (sim, nao) if usar_sim else (nao, sim)
        linhas = [self.linha(node, grupo, teste, motivo), *escolhido.linhas]
        linhas.extend(descartado.descartar("ramo excluído"))
        if sim.interrompe != nao.interrompe:
            ambiente.update(contexto_sim if usar_sim else contexto_nao)
        else:
            for nome in contexto_sim.keys() | contexto_nao.keys():
                a, b = contexto_sim.get(nome), contexto_nao.get(nome)
                ambiente[nome] = a if a == b else None
        return Bloco(teste + escolhido.vetor, linhas, escolhido.interrompe)

    def instrucao(self, node: ast.stmt, ambiente: Ambiente, grupo: str) -> Bloco:
        nota = ""
        if not isinstance(node, ast.If) and contem_append(node):
            invalidar_comprimentos(ambiente)
        match node:
            case ast.If():
                return self.condicional(node, ambiente, grupo)
            case ast.Assign(targets=alvos, value=valor):
                custo = somar(map(self.alvo, alvos)) + self.expressao(valor)
                origem = ambiente.copy()
                for alvo in alvos:
                    self.vincular(alvo, valor, ambiente, origem)
            case ast.AnnAssign(target=alvo, value=valor) if valor is not None:
                custo = self.alvo(alvo) + self.expressao(valor)
                self.vincular(alvo, valor, ambiente)
            case ast.AugAssign(target=alvo, op=op, value=valor) if isinstance(op, BINARIAS):
                custo = Vetor(O=1) + self.alvo(alvo) + self.expressao(valor)
                novo = self.valor(ast.BinOp(left=alvo, op=op, right=valor), ambiente)
                self.vincular(alvo, None, ambiente)
                if isinstance(alvo, ast.Name):
                    ambiente[alvo.id] = novo
            case ast.Return(value=valor):
                if self.escopos or self.nivel_condicional:
                    raise self.erro(node, "retorno antecipado sem regra de fluxo F.O.C.A.")
                custo = ZERO if valor is None else self.expressao(valor)
                nota = "avaliação da expressão de retorno"
            case ast.Expr(value=valor):
                custo = self.expressao(valor)
                if custo == ZERO:
                    nota = "literal ou chamada excluída pela convenção"
            case ast.Pass():
                custo = ZERO
            case ast.Break() if self.escopos:
                linha = self.linha(node, grupo, ZERO, "transferência de controle")
                return Bloco(ZERO, [linha], interrompe=True)
            case _:
                raise self.erro(node, f"instrução AST sem regra: {type(node).__name__}")
        return Bloco(custo, [self.linha(node, grupo, custo, nota)])

    def funcao(self, arvore: ast.Module, nome: str) -> Bloco:
        funcoes = [node for node in arvore.body if isinstance(node, ast.FunctionDef) and node.name == nome]
        if len(funcoes) != 1:
            raise ErroAuditoria(f"{self.arquivo}: esperada uma função de nível superior {nome!r}")
        ambiente = {**ALIASES, "len:X": n, "len:pixels_2d": n}
        return self.bloco(funcoes[0].body, ambiente, grupo="A", classificar_regime=True)


def auditar_fonte(fonte: bytes | str, arquivo: str = "<fonte>",
                  funcao: str = "fcm_processar_imagem") -> Auditoria:
    dados = fonte.encode("utf-8") if isinstance(fonte, str) else fonte
    encoding, _ = tokenize.detect_encoding(BytesIO(dados).readline)
    contador = Contador(dados.decode(encoding), arquivo)
    resultado = contador.funcao(ast.parse(dados, filename=arquivo), funcao)
    linhas = tuple(sorted(resultado.linhas, key=lambda linha: linha.numero))
    if somar(linha.efetivo for linha in linhas) != resultado.vetor:
        raise ErroAuditoria(f"{arquivo}: contribuições por linha divergem da expansão bottom-up")
    return Auditoria(arquivo, sha256(dados).hexdigest(), funcao, resultado.vetor, linhas)


def auditar_arquivo(caminho: Path, funcao: str = "fcm_processar_imagem") -> Auditoria:
    return auditar_fonte(caminho.read_bytes(), caminho.name, funcao)
