"""Validate the decision and the single independent visual review, never the pixels."""
import argparse
import json
import re
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decision(text):
    lines = re.findall(r"^Fidelidade visual:(.*)$", text, re.M)
    require(len(lines) == 1, "Declare uma vez Fidelidade visual: simples ou independente, seguida de | motivo")
    mode, _, reason = lines[0].partition("|")
    require(mode.strip() in ("simples", "independente") and reason.strip().lower() not in
            ("", "-", "pendente", "...", "a definir"), "Fidelidade visual sem modo ou motivo válido")
    return mode.strip()


def field(data, key):
    value = data.get(key)
    require(isinstance(value, str) and value.strip().lower() not in
            ("", "-", "...", "ok", "pendente", "tbd", "a definir"), f"Campo inválido: {key}")
    return value.strip()


def evidence(folder, data):
    pair = []
    for key in ("reference", "product"):
        path = folder / field(data, key)
        require(path.is_file() and path.stat().st_size, f"Prova ausente: {path}")
        pair.append(path)
    require(not pair[0].samefile(pair[1]), "Par com a mesma mídia")


def check(folder, candidate, expected, model):
    report = json.loads((folder / "fidelidade.json").read_text(encoding="utf-8"))
    require(report["round"] == 1, "Somente uma rodada independente")
    require(field(report, "model") == model, "Modelo diferente da atribuição")
    reviewer = field(report, "reviewer")
    items = report["items"]
    require(isinstance(items, dict) and expected and expected <= items.keys(), "Cobertura incompleta")
    missing, fixes = set(), set()
    for key, item in items.items():
        status = field(item, "status")
        require(status in ("confere", "adaptação", "diverge", "incompleto"), f"Resultado inválido: {key}")
        field(item, "detail")
        if status == "incompleto":
            missing.add(key)
        else:
            evidence(folder, item)
        if status == "diverge":
            fixes.add(key)
    verdict = "INCOMPLETO" if missing else "CORREÇÕES NECESSÁRIAS" if fixes else "PASSOU"
    require(report["result"] == verdict, "Parecer incompatível com os itens")
    original = field(report, "candidate")
    closure = json.loads((folder / "fecho-visual.json").read_text(encoding="utf-8"))
    require(reviewer != field(closure, "coordinator"), "A revisão precisa ser independente")
    require(field(closure, "reviewed") == original and field(closure, "candidate") == candidate,
            "Versão do parecer ou da entrega divergente")
    resolved = closure["resolved"]
    require(isinstance(resolved, dict) and resolved.keys() == missing | fixes, "Pendências sem resolução")
    require(fixes or missing or candidate == original, "Versão mudou após aprovação")
    for key, entry in resolved.items():
        field(entry, "detail")
        if "approval" in entry:
            field(entry, "approval")
        elif key in fixes:
            require(original != candidate, "Informe a versão corrigida")
        evidence(folder, entry)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scope", type=Path)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--candidate")
    parser.add_argument("--model")
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()
    try:
        if decision(args.scope.read_text(encoding="utf-8")) == "independente":
            require(args.folder and args.candidate and args.model and args.ids, "Falta o parecer ou a cobertura")
            check(args.folder, args.candidate, set(args.ids), args.model)
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        parser.exit(1, f"Fidelidade visual pendente: {exc}\n")
