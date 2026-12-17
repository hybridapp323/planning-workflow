#!/usr/bin/env python3
"""Conferência local e somente leitura da versão de partida e dos IDs da triagem."""
import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path


def base(sha):
    """Exigir o identificador fixo da versão integrada, nunca uma referência móvel."""
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", sha):
        raise ValueError("informe o identificador completo da versão integrada")
    atual = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    if atual != sha:
        raise ValueError(f"versão incorreta, esperada {sha}, encontrada {atual}")
    return f"HEAD confirmado em {atual}. Confira também as alterações locais antes de editar."


def ids_originais(pareceres):
    originais = set()
    leitores = set()
    for leitor, total, caminho in pareceres:
        if not re.fullmatch(r"[\w.-]+", leitor) or leitor in leitores:
            raise ValueError(f"nome de leitor inválido ou repetido: {leitor}")
        leitores.add(leitor)
        texto = Path(caminho).read_text(encoding="utf-8-sig")
        ids = re.findall(r"(?m)^[ \t]*(B\d+|R\d+)(?=[ \t]|$)", texto)
        if len(ids) != int(total) or len(set(ids)) != len(ids):
            raise ValueError(f"parecer {leitor}: esperados {total}, lidos {len(ids)}, distintos {len(set(ids))}")
        originais.update(f"{leitor} {i}" for i in ids)
    if not originais:
        raise ValueError("nenhum achado identificado nos pareceres")
    return originais


def linhas(texto):
    # Só a tabela do ciclo. Não tomar o exemplo de um bloco de código por decisão.
    tabela = False
    cerca = None
    for n, linha in enumerate(texto.splitlines(), 1):
        linha = linha.strip()
        if linha.startswith(("```", "~~~")):
            if not cerca or linha.startswith(cerca):
                cerca = None if cerca else linha[:3]
                tabela = False
        if cerca or not linha.startswith("|"):
            tabela = False
            continue
        celulas = [c.strip().strip("`*").strip() for c in re.split(r"(?<!\\)\|", linha[1:].removesuffix("|"))]
        if celulas[0].lower() == "achado" and [x.lower() for x in celulas[-2:]] == ["veredito", "dono"]:
            tabela = True
            continue
        if tabela and not re.fullmatch(r":?-+:?", celulas[0]):
            yield n, celulas


def conferir(ciclo, pareceres):
    esperado = ids_originais(pareceres)
    vistos = Counter()
    erros = []
    for n, row in linhas(ciclo.read_text(encoding="utf-8-sig")):
        if len(row) != 4 or any(c.lower() in ("", "-", "—", "nd", "pendente", "...") for c in row):
            erros.append(f"linha {n}: preencha achado, prova, veredito e dono. Escape barras verticais internas.")
            continue
        achado, _, veredito, _ = row
        if veredito.lower() not in ("bloqueio real", "real, não bloqueia", "escalar ao usuário", "refutado"):
            erros.append(f"linha {n}: veredito inválido para {achado}")
        vistos[achado] += 1
    for nome, itens in (("ausentes", esperado - vistos.keys()), ("extras", vistos.keys() - esperado),
                        ("repetidos", {i for i, n in vistos.items() if n > 1})):
        if itens:
            erros.append(nome + ": " + ", ".join(sorted(itens)))
    if erros:
        raise ValueError("\n".join(erros))
    return f"{len(vistos)}/{len(esperado)} IDs distintos na triagem. Falta julgar a prova de cada item."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="acao", required=True)
    cmds.add_parser("base", help="compare o HEAD local à versão indicada").add_argument("sha")
    check = cmds.add_parser("conferir", help="compare os pareceres à tabela existente")
    check.add_argument("ciclo", type=Path)
    check.add_argument("--parecer", nargs=3, metavar=("LEITOR", "TOTAL", "ARQUIVO"), action="append", required=True)
    args = parser.parse_args()
    try:
        print(base(args.sha) if args.acao == "base" else conferir(args.ciclo, args.parecer))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Triagem não confirmada: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
