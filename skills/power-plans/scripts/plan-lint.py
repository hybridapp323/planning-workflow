#!/usr/bin/env python3
"""plan-lint: pré-voo mecânico de um plano do power-plans.

Confere só o que se confere sem ler o sentido: FR da spec coberto nas tarefas,
caminhos e linhas citados que existem, cruzamento Arquivos x Ownership, donos
fantasmas, tabelas obrigatórias e qualidade mecânica de §0.1 e §3.1, bloco
Registro do ciclo (YAML), tarefas (blocos e tabela compacta), comandos de §5/§6
e package.json, ausência de S0 no grafo e de modelos concretos, checkout sujo
(--check-dirty), perfil do projeto (.claude/plan-profile.md) e project_lint.
Se a tarefa está certa continua sendo julgamento de quem revisa.

Uso: plan-lint.py <plano.md | pasta-do-plano> [--spec SPEC] [--root RAIZ]
                  [--retired termo1,termo2] [--check-dirty]
                  [--no-project-lint] [--json]
Saída: 0 sem erro, 1 com erro, 2 uso ou plano ilegível.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import posixpath
import re
import runpy
import shlex
import subprocess
import sys
from pathlib import Path

ERRO = "erro"
AVISO = "aviso"

# Severidade fixa padrão por checagem. Erro reprova; aviso não.
# Algumas checagens (ex.: spec-nao-encontrada sem cabeçalho em escala mínima,
# dono-inexistente não-T\d+) podem informar severidade explícita em rel.add().
SEVERIDADE = {
    "fr-sem-tarefa": ERRO,
    "caminho-inexistente": ERRO,
    "caminho-ambiguo": AVISO,
    "linha-fora-do-arquivo": ERRO,
    "suposto-sustenta-tarefa": ERRO,
    "tarefa-incompleta": ERRO,
    "celula-vazia": ERRO,
    "arquivo-dois-donos": ERRO,
    "arquivo-compartilhado-declarado": AVISO,
    "arquivo-linha-repetida": AVISO,
    "tarefa-arquivo-fora-ownership": ERRO,
    "dono-inexistente": ERRO,
    "novo-sem-irmao": AVISO,
    "afirmacao-sem-contagem": ERRO,
    "tracado-sem-arquivo": AVISO,
    "registro-invalido": ERRO,
    "excecao-sem-decisao": ERRO,
    "revisao-no-grafo": ERRO,
    "frase-aprovacao-gate": ERRO,
    "prototipo-no-plano": ERRO,
    "modelo-nomeado": ERRO,
    "checkout-sujo-em-ownership": ERRO,
    "checkout-atrasado": ERRO,
    "secao-obrigatoria-perfil": ERRO,
    "project-lint": ERRO,
    "comando-inexistente": ERRO,
    "placeholder": ERRO,
    "termo-aposentado": ERRO,
    "tabela-malformada": ERRO,
    "secao-nao-encontrada": AVISO,
    "spec-nao-encontrada": ERRO,
}

CERCA_RE = re.compile(r"^\s*(```|~~~)\s*([A-Za-z0-9_+-]*)")
TITULO_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
SPEC_CAB_RE = re.compile(r"\*\*Spec:\*\*\s*`([^`]+)`")
ESCALA_CAB_RE = re.compile(r"\*\*Escala(?:\s+escolhida)?:\*\*\s*(.+)", re.IGNORECASE)
ASSUME_RE = re.compile(r"\*\*\s*Assume que", re.IGNORECASE)
NAO_FACA_RE = re.compile(r"^\s*(?:-\s*)?\*\*\s*N[aã]o\s+fa[cç]a", re.IGNORECASE)
COBRE_CAMPO_RE = re.compile(r"^\s*(?:-\s*)?\*\*\s*(?:Cobre|FRs?)\s*:?\s*\*\*:?", re.IGNORECASE)
ARQUIVOS_CAMPO_RE = re.compile(r"^\s*(?:-\s*)?\*\*\s*Arquivos?(?:\s*\([^)]*\))?\s*:?\s*\*\*:?\s*(.*)", re.IGNORECASE)
MODELO_CAMPO_RE = re.compile(
    r"^\s*(?:-\s*)?(?:\*\*\s*Modelo(?:\s+(?:atribu[ií]do|do\s+worker))?\s*:?\s*\*\*:?|Modelo\s*:)\s*(.+)",
    re.IGNORECASE,
)
ROTULO_RE = re.compile(r"^\s*(?:-\s*)?\*\*[^*]{2,60}:\*\*|^\s*(?:-\s*)?\*\*[^*]{2,60}\*\*:")
TAREFA_ID_RE = re.compile(r"^(?:`|\*\*)?([A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*)(?:`|\*\*)?")
FR_TITULO_RE = re.compile(r"^#{1,6}\s+\**\s*(FR-\d+[a-z]?)\b")
FR_RANGE_RE = re.compile(
    r"(?<![A-Za-z0-9])FR-(\d+)\s*(?:\.\.|[–—]|\ba\b)\s*(?:FR-)?(\d+)(?![A-Za-z0-9])"
)
FR_RE = re.compile(r"(?<![A-Za-z0-9])FR-\d+[a-z]?(?:\s*[/,]\s*\d+[a-z]?)*(?![A-Za-z0-9])")
CRASE_RE = re.compile(r"`([^`]+)`")
LIDO_RE = re.compile(r"\[LIDO:\s*([^\]]*)\]")
SUPOSTO_RE = re.compile(r"\[SUPOSTO\b")
LINHA_RE = re.compile(r"^(.+?)(?::(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*))?$")
EXT_RE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,9}$")
DONO_ID_RE = re.compile(r"\b[A-Z]{1,3}(?:-[A-Z]{0,2})?\d+[a-z]?\b")
ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
MODELO_CONCRETO_RE = re.compile(
    r"(?:claude|gpt|gemini|muse)-[A-Za-z0-9._-]+"
    r"|\b(?:claude|gpt|gemini|muse)\s+\d"
    r"|\bmuse[\s-]spark\b"
    r"|\b(?:opus|sonnet|haiku|astra|fable|neon)\b",
    re.IGNORECASE,
)
SECAO_COMPARTILHADA_RE = re.compile(
    r"compartilhad|worktree|n[aã]o\s+roda\s+junto|arquivos?\s+dividid|entre\s+ondas",
    re.IGNORECASE,
)
SOMENTE_LEITURA_RE = re.compile(
    r"\b(?:somente\s+leitura|apenas\s+leitura|s[oó]\s+leitura|read[- ]?only|para\s+leitura|leitura\s+apenas)\b",
    re.IGNORECASE,
)
META_PROTOTIPO_PLANO_RE = re.compile(
    r"\b(?:nenhum\s+prot[oó]tipo|proibid[oa]s?|n[aã]o\s+(?:cria|aprova|entra|vai|pode|deve|editar)|"
    r"nunca\s+(?:cria|aprova|entra)|sem\s+criar\s+prot[oó]tipo)\b",
    re.IGNORECASE,
)
PROTOTIPO_PATH_RE = re.compile(r"(?:^|/)prot[oó]tipos?(?:/|$|[._-])", re.IGNORECASE)
PROTOTIPO_CONSUMO_TITULO_RE = re.compile(
    r"\b(?:compar\w*|captur\w*|seguir|segue|fiel\s+ao|basead[oa]\s+no|contra\s+o|aprovad[oa])\b",
    re.IGNORECASE,
)
FRASE_APROVACAO_GATE_RE = re.compile(
    r"(?:"
    r"\b(?:n[aã]o|nunca|jamais)\s+(?:acontece|avan[cç]a|segue|publica|roda|deploya|executa|sobe|inicia)\s+sem\s+(?:a\s+)?aprova[cç][aã]o\s+do\s+gate\b"
    r"|\b(?:bloquead[oa]|travad[oa]|aguarda(?:ndo)?|depende(?:ndo)?)\s+(?:at[eé]\s+(?:a\s+)?|d?a\s+|de\s+)?aprova[cç][aã]o\s+do\s+gate\b"
    r"|\b(?:s[oó]|apenas|somente)\s+(?:acontece|avan[cç]a|segue|publica|roda|deploya|sobe|ap[oó]s|depois\s+d[ae]|com)\s+(?:(?:ap[oó]s|depois\s+d[ae]|com)\s+)?(?:a\s+)?aprova[cç][aã]o\s+do\s+gate\b"
    r"|\b(?:exige|requer|aguarda)\s+(?:novo\s+)?(?:veredito\s+|carimbo\s+)?(?:PASSA|APROVA(?:_PR)?)\s+do\s+gate\b"
    r")",
    re.IGNORECASE,
)
META_FRASE_GATE_RE = re.compile(
    r"\b(?:jamais|nunca|n[aã]o|proibid[oa]|evite)\s+(?:escreva|escrever|use|usar|coloque|colocar)\b",
    re.IGNORECASE,
)
PROTOTIPO_ACAO_RE = re.compile(
    r"(?:"
    r"\b(?:criar|cria|cria[cç][aã]o|construir|constr[oó]i|desenhar|desenha|montar|monta|gerar|gera|elaborar|submeter|aprovar|aprova)\s+(?:o\s+|um\s+|novo\s+)?prot[oó]tipo\b"
    r"|\b(?:aprova[cç][aã]o|aval)\s+(?:d[eo]\s+|n[eo]\s+|d[eo]\s+(?:usu[aá]rio|dono)\s+(?:em|n[eo]|d[eo])\s+)?prot[oó]tipo\b"
    r"|\[\s*(?:aprova[cç][aã]o|aval)[^\]\n]{0,40}prot[oó]tipo"
    r")",
    re.IGNORECASE,
)
COMANDO_LANGS = {"", "bash", "sh", "zsh", "shell", "console"}
PKG_RUNNERS = {"npm", "pnpm", "bun"}
INTERPRETADORES = {"node", "bash", "sh", "python", "python3", "deno", "bun", "tsx", "ts-node"}
EXT_SCRIPT = (".sh", ".mjs", ".cjs", ".js", ".ts", ".tsx", ".py")
EXT_ARQUIVO_CONHECIDO = {
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".go", ".sql", ".md",
    ".json", ".yaml", ".yml", ".toml", ".sh", ".bash", ".zsh", ".css", ".scss",
    ".html", ".htm", ".rs", ".rb", ".java", ".kt", ".swift", ".c", ".h", ".cpp",
    ".hpp", ".env", ".xml", ".txt", ".vue", ".svelte", ".dart", ".php", ".ex",
    ".exs", ".graphql", ".gql", ".proto", ".tf", ".dockerfile", ".csv",
}
ESTADOS = ("a-fazer", "em-validacao", "feito")
IGNORAR = {".git", "node_modules", ".venv", "__pycache__"}
PROJECT_LINT_TIMEOUT = 30

# Esquema canônico do bloco `## Registro do ciclo` (registro-do-ciclo.md).
REGISTRO_RAIZ_PERMITIDAS = {
    "plugin", "plugin_versao", "escala", "tem_tela",
    "spec", "plano", "execucao", "depois_de_entregue",
}
REGISTRO_RAIZ_OBRIGATORIAS = ("escala", "spec", "plano", "execucao", "depois_de_entregue")
REGISTRO_ENUMS = {
    "escala": {"minima", "parcial", "completa", "nd"},
    "tem_tela": {"sim", "nao", "nd"},
    "spec.referencia_visual": {"exercitada", "aprovada", "dispensada", "nao_se_aplica", "nd"},
    "execucao.gate.veredito": {"passa", "bloqueia", "sem_gate", "nd"},
    "execucao.tela_comparada_com_referencia": {
        "sim", "parcial", "nao", "nao_se_aplica", "pendente", "nd",
    },
    "execucao.sonda_externa": {"antes_do_codigo", "adiada", "nao_se_aplica", "nd"},
}


# ---------------------------------------------------------------- YAML mínimo (stdlib)

class YamlError(Exception):
    def __init__(self, msg, linha=1):
        super().__init__(msg)
        self.msg = msg
        self.linha = linha


def _strip_yaml_comment(s):
    """Remove comentário `# ...` fora de aspas; `#` só inicia comentário no início ou após espaço."""
    quote = None
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if quote:
            if c == "\\" and quote == '"' and i + 1 < n:
                i += 2
                continue
            if c == quote:
                quote = None
        else:
            if c in ("'", '"'):
                quote = c
            elif c == "#" and (i == 0 or s[i - 1] in (" ", "\t")):
                return s[:i].rstrip()
        i += 1
    return s.rstrip()


def _parse_scalar(raw, linha):
    s = raw.strip()
    if not s:
        return ""
    if s[0] == '"':
        if len(s) < 2 or s[-1] != '"':
            raise YamlError(f"aspas duplas não fechadas: {s}", linha)
        inner = s[1:-1]
        out, i = [], 0
        while i < len(inner):
            if inner[i] == "\\" and i + 1 < len(inner):
                nxt = inner[i + 1]
                out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt, nxt))
                i += 2
            else:
                if inner[i] == '"':
                    raise YamlError(f"aspas duplas inesperadas em escalar: {s}", linha)
                out.append(inner[i])
                i += 1
        return "".join(out)
    if s[0] == "'":
        if len(s) < 2 or s[-1] != "'":
            raise YamlError(f"aspas simples não fechadas: {s}", linha)
        return s[1:-1].replace("''", "'")
    if s in ("null", "Null", "NULL", "~"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def _split_flow_items(inner, linha):
    """Divide elementos de `{...}` ou `[...]` por vírgula no nível 0, respeitando aspas e aninhamento."""
    items, buf, depth, quote = [], [], 0, None
    i, n = 0, len(inner)
    while i < n:
        c = inner[i]
        if quote:
            buf.append(c)
            if c == "\\" and quote == '"' and i + 1 < n:
                buf.append(inner[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
        else:
            if c in ("'", '"'):
                quote = c
                buf.append(c)
            elif c in ("{", "["):
                depth += 1
                buf.append(c)
            elif c in ("}", "]"):
                depth -= 1
                if depth < 0:
                    raise YamlError(f"fechamento '{c}' sem abertura", linha)
                buf.append(c)
            elif c == "," and depth == 0:
                items.append("".join(buf).strip())
                buf = []
            else:
                buf.append(c)
        i += 1
    if quote:
        raise YamlError("aspas não fechadas em coleção inline", linha)
    if depth != 0:
        raise YamlError("delimitador '{' ou '[' não fechado", linha)
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def _find_key_colon(s):
    """Retorna índice do primeiro `:` que separa chave de valor (fora de aspas/coleções), ou -1."""
    quote, depth = None, 0
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if quote:
            if c == "\\" and quote == '"' and i + 1 < n:
                i += 2
                continue
            if c == quote:
                quote = None
        else:
            if c in ("'", '"'):
                quote = c
            elif c in ("{", "["):
                depth += 1
            elif c in ("}", "]"):
                depth -= 1
            elif c == ":" and depth == 0 and (i + 1 == n or s[i + 1] in (" ", "\t")):
                return i
        i += 1
    return -1


def _parse_inline_value(raw, linha):
    s = raw.strip()
    if not s:
        return None
    if s[0] == "{":
        if not s.endswith("}"):
            raise YamlError(f"mapa inline '{{' não fechado: {s}", linha)
        inner = s[1:-1].strip()
        if not inner:
            return {}
        out = {}
        for part in _split_flow_items(inner, linha):
            idx = _find_key_colon(part)
            if idx < 0:
                raise YamlError(f"entrada sem ':' em mapa inline: {part}", linha)
            k = str(_parse_scalar(part[:idx], linha))
            if not k:
                raise YamlError(f"chave vazia em mapa inline: {part}", linha)
            if k in out:
                raise YamlError(f"chave duplicada '{k}' em mapa inline", linha)
            v_raw = part[idx + 1:].strip()
            out[k] = _parse_inline_value(v_raw, linha) if v_raw else None
        return out
    if s[0] == "[":
        if not s.endswith("]"):
            raise YamlError(f"lista inline '[' não fechada: {s}", linha)
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_inline_value(p, linha) for p in _split_flow_items(inner, linha)]
    return _parse_scalar(s, linha)


def parse_yaml_simples(texto):
    """Parser de subconjunto YAML em stdlib (mapas aninhados, listas, `{}`/`[]`, comentários)."""
    tokens = []
    for idx, ln in enumerate(texto.splitlines(), 1):
        if "\t" in ln[: len(ln) - len(ln.lstrip(" \t"))]:
            raise YamlError("tabulação na indentação não permitida em YAML", idx)
        limpa = _strip_yaml_comment(ln)
        if not limpa.strip():
            continue
        indent = len(limpa) - len(limpa.lstrip(" "))
        tokens.append((idx, indent, limpa.strip()))
    if not tokens:
        return {}

    def parse_block(pos, min_indent):
        linha, indent, content = tokens[pos]
        if content == "-" or content.startswith("- "):
            return parse_seq(pos, indent)
        return parse_map(pos, indent)

    def parse_seq(pos, base_indent):
        out = []
        while pos < len(tokens):
            linha, indent, content = tokens[pos]
            if indent < base_indent:
                break
            if indent > base_indent:
                raise YamlError(f"indentação inesperada em lista: {content}", linha)
            if not (content == "-" or content.startswith("- ")):
                break
            resto = content[1:].strip()
            pos += 1
            if not resto:
                if pos < len(tokens) and tokens[pos][1] > base_indent:
                    val, pos = parse_block(pos, tokens[pos][1])
                    out.append(val)
                else:
                    out.append(None)
            else:
                out.append(_parse_inline_value(resto, linha))
        return out, pos

    def parse_map(pos, base_indent):
        out = {}
        while pos < len(tokens):
            linha, indent, content = tokens[pos]
            if indent < base_indent:
                break
            if indent > base_indent:
                raise YamlError(f"indentação inesperada em mapa: {content}", linha)
            if content == "-" or content.startswith("- "):
                raise YamlError(f"item de lista inesperado dentro de mapa: {content}", linha)
            cidx = _find_key_colon(content)
            if cidx < 0:
                raise YamlError(f"linha sem ':' em mapa YAML: {content}", linha)
            k = str(_parse_scalar(content[:cidx], linha))
            if not k:
                raise YamlError(f"chave vazia em mapa YAML: {content}", linha)
            if k in out:
                raise YamlError(f"chave duplicada '{k}'", linha)
            v_raw = content[cidx + 1:].strip()
            pos += 1
            if v_raw:
                out[k] = _parse_inline_value(v_raw, linha)
            else:
                if pos < len(tokens):
                    nxt_linha, nxt_ind, nxt_content = tokens[pos]
                    if nxt_ind > base_indent:
                        val, pos = parse_block(pos, nxt_ind)
                        out[k] = val
                    elif nxt_ind == base_indent and (nxt_content == "-" or nxt_content.startswith("- ")):
                        val, pos = parse_seq(pos, nxt_ind)
                        out[k] = val
                    else:
                        out[k] = None
                else:
                    out[k] = None
        return out, pos

    res, pos = parse_block(0, tokens[0][1])
    if pos < len(tokens):
        raise YamlError(f"conteúdo inesperado após o bloco raiz: {tokens[pos][2]}", tokens[pos][0])
    return res


def ler_perfil(raiz):
    """Lê frontmatter YAML de `<raiz>/.claude/plan-profile.md`, se existir. Devolve (dict, erro_str)."""
    arq = raiz / ".claude" / "plan-profile.md"
    if not arq.is_file():
        return {}, None
    linhas = arq.read_text(encoding="utf-8", errors="replace").splitlines()
    if not linhas or linhas[0].strip() != "---":
        return {}, None
    fim = None
    for i in range(1, len(linhas)):
        if linhas[i].strip() == "---":
            fim = i
            break
    if fim is None:
        return {}, "frontmatter '---' não fechado em .claude/plan-profile.md"
    try:
        data = parse_yaml_simples("\n".join(linhas[1:fim]))
    except YamlError as exc:
        return {}, f"frontmatter inválido em .claude/plan-profile.md (linha {exc.linha + 1}): {exc.msg}"
    if not isinstance(data, dict):
        return {}, "frontmatter de .claude/plan-profile.md deve ser um mapa YAML"
    return data, None


def _lista_str(val):
    if val is None:
        return []
    if isinstance(val, str):
        return [x.strip() for x in val.split(",") if x.strip()]
    if isinstance(val, list):
        return [str(x).strip() for x in val if x is not None and str(x).strip()]
    return []


def ignorado(caminho, ignore_paths):
    """True se `caminho` cai sob algum prefixo de `ignore_paths` do perfil."""
    if not ignore_paths:
        return False
    norm = caminho.lstrip("./")
    for pref in ignore_paths:
        p = pref.lstrip("./")
        if not p:
            continue
        if p.endswith("/"):
            if norm.startswith(p) or norm == p.rstrip("/"):
                return True
        elif norm == p or norm.startswith(p + "/"):
            return True
    return False


# ---------------------------------------------------------------- texto e tabelas

def split_row(linha):
    """Quebra uma linha de tabela em células. `|` dentro de crase não quebra; `\\|` é pipe literal."""
    s = linha.strip()
    if s.startswith("|"):
        s = s[1:]
    s = s.rstrip()
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cels, atual, crase, i = [], [], False, 0
    while i < len(s):
        c = s[i]
        if c == "\\" and s[i + 1:i + 2] == "|":
            atual.append("|")
            i += 2
            continue
        if c == "`":
            crase = not crase
        if c == "|" and not crase:
            cels.append("".join(atual).strip())
            atual = []
        else:
            atual.append(c)
        i += 1
    cels.append("".join(atual).strip())
    return cels


def e_separador(linha):
    s = linha.strip()
    return s.startswith("|") and "-" in s and re.fullmatch(r"[\s|:\-]+", s) is not None


def zona_tarefas(h2):
    hl = h2.lower()
    if "rastreab" in hl:
        return False
    return re.match(r"5(\.\d+)?\b", h2) is not None or "tarefa" in hl


def zona_coordenador(h2):
    return "coordenador" in h2.lower() or re.match(r"6(\.\d+)?\b", h2) is not None


def zona_grafo(h2):
    return "grafo" in h2.lower() or re.match(r"2(\.\d+)?\b", h2) is not None


def tipo_tabela(tab):
    cab = [c.lower() for c in tab["cab"]]
    if not cab:
        return None
    if cab[0] in ("arquivo", "arquivos") and len(cab) >= 2 and cab[1].startswith("dono"):
        return "ownership"
    if cab[0] in ("#", "id") and len(cab) >= 2 and "afirma" in cab[1]:
        return "afirmacoes"
    if cab[0] == "fr" and any(re.search(r"nasce|transporta|decide|emite|efeito", c) for c in cab[1:]):
        return "tracado"
    if cab[0] == "fr" and cab[-1].startswith("tarefa"):
        return "rastreabilidade"
    if any(c.startswith(("nível", "nivel")) for c in cab) and "modelo" in cab:
        return "niveis"
    if zona_tarefas(tab.get("h2", "")):
        tem_id = any(re.fullmatch(r"id|tarefa|task|#", c) or c.startswith("id ") for c in cab)
        tem_alvo = any(
            re.search(r"\bpronto\s+quando\b|\bfr\b|\bfrs\b|\bcobre\b|\barquivos?\b", c)
            for c in cab
        )
        if tem_id and tem_alvo:
            return "tarefas_compacta"
    return None


def _eh_titulo_gate_ou_coord(tid, titulo):
    if re.match(r"^(?:S|C|G)\d|ADV|PV\b", tid):
        return True
    if re.search(r"\b(?:gate|advisor|coordenador|passo\s+do|passo\s+manual)\b", titulo, re.IGNORECASE):
        return True
    return False


class Plano:
    def __init__(self, texto):
        self.linhas = texto.splitlines()
        self.cercado = set()   # números de linha dentro de cerca de código
        self.titulos = []      # (n, nivel, titulo, h2)
        self.tabelas = []      # dict(n, cab, linhas=[(n, celulas)], h2, h3)
        self.blocos = []       # dict(n, h2, h3, lang, linhas=[(n, texto)])
        self.h2_linha = {}     # n -> título do ## mais recente
        self.h3_linha = {}     # n -> título do ### mais recente sob o ## atual
        self._varre()

    def _varre(self):
        h2, h3, bloco, i, total = "", "", None, 0, len(self.linhas)
        while i < total:
            n, ln = i + 1, self.linhas[i]
            self.h2_linha[n] = h2
            self.h3_linha[n] = h3
            mc = CERCA_RE.match(ln)
            if mc:
                if bloco is None:
                    bloco = {"n": n, "h2": h2, "h3": h3, "lang": mc.group(2).lower(), "linhas": []}
                else:
                    self.blocos.append(bloco)
                    bloco = None
                self.cercado.add(n)
                i += 1
                continue
            if bloco is not None:
                self.cercado.add(n)
                bloco["linhas"].append((n, ln))
                i += 1
                continue
            m = TITULO_RE.match(ln)
            if m:
                nivel, titulo = len(m.group(1)), m.group(2)
                if nivel == 2:
                    h2, h3 = titulo, ""
                    self.h2_linha[n] = h2
                    self.h3_linha[n] = h3
                elif nivel == 3:
                    h3 = titulo
                    self.h3_linha[n] = h3
                self.titulos.append((n, nivel, titulo, h2))
                i += 1
                continue
            if ln.lstrip().startswith("|") and i + 1 < total and e_separador(self.linhas[i + 1]):
                self.h2_linha[i + 2] = h2
                self.h3_linha[i + 2] = h3
                cab = split_row(ln)
                linhas, j = [], i + 2
                while j < total and self.linhas[j].lstrip().startswith("|") and not CERCA_RE.match(self.linhas[j]):
                    self.h2_linha[j + 1] = h2
                    self.h3_linha[j + 1] = h3
                    linhas.append((j + 1, split_row(self.linhas[j])))
                    j += 1
                self.tabelas.append({"n": n, "cab": cab, "linhas": linhas, "h2": h2, "h3": h3})
                i = j
                continue
            i += 1
        if bloco is not None:
            self.blocos.append(bloco)

    def prosa(self):
        return [(n, ln) for n, ln in enumerate(self.linhas, 1) if n not in self.cercado]

    def tabelas_do_tipo(self, tipo):
        return [t for t in self.tabelas if tipo_tabela(t) == tipo]

    def escala(self):
        for ln in self.linhas[:40]:
            m = ESCALA_CAB_RE.search(ln)
            if m:
                val = m.group(1).strip().lower()
                if re.match(r"m[ií]nima\b", val):
                    return "minima"
                if re.match(r"parcial\b", val):
                    return "parcial"
                if re.match(r"completa\b", val):
                    return "completa"
        return None

    def _blocos_tarefa(self):
        out, total = [], len(self.linhas)
        for k, (n, nivel, titulo, h2) in enumerate(self.titulos):
            if nivel not in (3, 4) or not zona_tarefas(h2):
                continue
            m = TAREFA_ID_RE.match(titulo)
            if not m:
                continue
            tid = m.group(1)
            if not re.search(r"\d", tid) or _eh_titulo_gate_ou_coord(tid, titulo):
                continue
            fim = total
            for n2, nivel2, _, _ in self.titulos[k + 1:]:
                if nivel2 <= nivel:
                    fim = n2 - 1
                    break
            texto = [(x, self.linhas[x - 1]) for x in range(n, fim + 1)]
            out.append({"id": tid, "n": n, "fim": fim, "titulo": titulo,
                        "texto": texto, "origem": "bloco", "colunas": None})
        return out

    def _tarefas_de_tabela(self, intervalos_bloco):
        out = []
        for tab in self.tabelas_do_tipo("tarefas_compacta"):
            # Ignora tabela auxiliar dentro de um bloco ### T<n> já reconhecido.
            if any(a <= tab["n"] <= b for a, b in intervalos_bloco):
                continue
            cab = [c.lower() for c in tab["cab"]]
            id_idx = next((i for i, c in enumerate(cab) if re.fullmatch(r"id|#", c)), None)
            tarefa_idx = next((i for i, c in enumerate(cab) if c.startswith(("tarefa", "task"))), None)
            if id_idx is None:
                id_idx = tarefa_idx
            if id_idx is None:
                continue
            fr_idx = next((i for i, c in enumerate(cab) if re.search(r"\b(?:fr|frs|cobre)\b", c)), None)
            pronto_idx = next((i for i, c in enumerate(cab) if re.search(r"pronto\s+quando|^pronto$", c)), None)
            arq_idx = next((i for i, c in enumerate(cab) if re.search(r"\barquivos?\b", c)), None)
            assume_idx = next((i for i, c in enumerate(cab) if re.search(r"assume|premissa|suposto", c)), None)
            mod_idx = next((i for i, c in enumerate(cab) if "modelo" in c), None)

            for n, cels in tab["linhas"]:
                if len(cels) != len(tab["cab"]):
                    continue
                bruto = cels[id_idx].strip()
                m = TAREFA_ID_RE.match(bruto)
                if not m:
                    continue
                tid = m.group(1)
                titulo = cels[tarefa_idx] if tarefa_idx is not None else bruto
                if not re.search(r"\d", tid) or _eh_titulo_gate_ou_coord(tid, f"{bruto} {titulo}"):
                    continue
                cols = {
                    "id": tid,
                    "titulo": titulo,
                    "fr": cels[fr_idx] if fr_idx is not None else None,
                    "pronto": cels[pronto_idx] if pronto_idx is not None else None,
                    "arquivos": cels[arq_idx] if arq_idx is not None else None,
                    "assume": cels[assume_idx] if assume_idx is not None else None,
                    "modelo": cels[mod_idx] if mod_idx is not None else None,
                    "linha": " | ".join(cels),
                }
                out.append({"id": tid, "n": n, "fim": n, "titulo": titulo,
                            "texto": [(n, " | ".join(cels))], "origem": "tabela", "colunas": cols})
        return out

    def tarefas(self):
        """Blocos ### (ou ####) e linhas de tabela compacta de tarefa em §5."""
        blocos = self._blocos_tarefa()
        intervalos = [(t["n"], t["fim"]) for t in blocos]
        return blocos + self._tarefas_de_tabela(intervalos)


# ---------------------------------------------------------------- referências a arquivo

def parse_ref(token):
    """Caminho de arquivo (com linha opcional) ou None se o token não parece caminho."""
    t = token.strip().strip("`").strip().rstrip(".,;:")
    if not t or re.search(r"[\s*<>{}\[\]$|\\\"'…]", t) or "..." in t or "://" in t or t[0] in "/~@#-(":
        return None
    m = LINHA_RE.match(t)
    caminho, linhas_spec = m.group(1), m.group(2)
    a, b = None, None
    if linhas_spec:
        nums = [int(x) for x in re.findall(r"\d+", linhas_spec)]
        if nums:
            a = nums[0]
            b = max(nums) if len(nums) > 1 else None
    diretorio = caminho.endswith("/")
    caminho = caminho.rstrip("/")
    if caminho.startswith("./"):
        caminho = caminho[2:]
    if not caminho or ".." in caminho.split("/"):
        return None
    if not (EXT_RE.search(caminho.split("/")[-1]) or diretorio):
        return None
    return {"caminho": caminho, "a": a, "b": b}


def _parece_arquivo_citado(token):
    """True se o token tem cara de caminho real (tem `/` ou extensão conhecida de arquivo)."""
    ref = parse_ref(token)
    if ref is None:
        return None
    cam = ref["caminho"]
    if "/" in cam:
        return ref
    ext = posixpath.splitext(cam)[1].lower()
    if ext in EXT_ARQUIVO_CONHECIDO:
        return ref
    return None


def ids_fr(texto):
    out = []
    # Expande faixas explícitas como `FR-8..FR-14`, `FR-8–14`, `FR-8 a FR-14`.
    for m in FR_RANGE_RE.finditer(texto):
        ini, fim = int(m.group(1)), int(m.group(2))
        if ini <= fim and (fim - ini) <= 60:
            for k in range(ini, fim + 1):
                fid = f"FR-{k}"
                if fid not in out:
                    out.append(fid)
    for m in FR_RE.finditer(texto):
        for num in re.findall(r"\d+[a-z]?", m.group(0)[3:]):
            fid = "FR-" + num
            if fid not in out:
                out.append(fid)
    return out


def _git_arquivos(raiz):
    """Arquivos rastreados ou não ignorados, se raiz for a raiz do repositório; senão None."""
    try:
        topo = subprocess.run(["git", "-C", str(raiz), "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True)
        if topo.returncode != 0 or Path(topo.stdout.strip()).resolve() != raiz.resolve():
            return None
        r = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "-co", "--exclude-standard"],
                           capture_output=True)
    except OSError:
        return None
    if r.returncode != 0:
        return None
    return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]


def _walk_arquivos(raiz):
    out = []
    for dp, dns, fns in os.walk(raiz):
        dns[:] = [d for d in dns if d not in IGNORAR]
        for f in fns:
            out.append(os.path.relpath(os.path.join(dp, f), raiz).replace(os.sep, "/"))
    return out


class Repo:
    def __init__(self, raiz):
        self.raiz = raiz
        self._idx = None
        self._linhas = {}
        self._pkg_scripts = {}

    def existe(self, rel):
        return (self.raiz / rel).exists()

    def _indice(self):
        if self._idx is None:
            arquivos = _git_arquivos(self.raiz)
            if arquivos is None:
                arquivos = _walk_arquivos(self.raiz)
            idx = set(arquivos)
            for f in arquivos:
                partes = f.split("/")
                for k in range(1, len(partes)):
                    idx.add("/".join(partes[:k]))
            self._idx = idx
        return self._idx

    def resolve(self, rel, base=None):
        """(casamentos, exato). Ordem: caminho exato, relativo a base, sufixo de segmento exato."""
        norm = posixpath.normpath(rel)
        if norm in (".", "") or norm.startswith(".."):
            return [], False
        if self.existe(norm):
            return [norm], True
        if base:
            cand = posixpath.normpath(posixpath.join(base, norm))
            if not cand.startswith("..") and self.existe(cand):
                return [cand], True
        # Só casa por sufixo real de caminho (`/dir/sub/arq.ts` ou `/arq.ts`), nunca trocando diretório.
        suf = "/" + norm
        return sorted(f for f in self._indice() if f.endswith(suf)), False

    def linhas(self, rel):
        if rel not in self._linhas:
            alvo = self.raiz / rel
            if alvo.is_file():
                self._linhas[rel] = len(alvo.read_text(encoding="utf-8", errors="replace").splitlines())
            else:
                self._linhas[rel] = None
        return self._linhas[rel]

    def pkg_scripts(self, subdir=""):
        """Devolve dict de scripts do package.json em `subdir`, ou None se não existir."""
        chave = posixpath.normpath(subdir) if subdir else ""
        if chave == ".":
            chave = ""
        if chave not in self._pkg_scripts:
            alvo = (self.raiz / chave / "package.json") if chave else (self.raiz / "package.json")
            if not alvo.is_file():
                self._pkg_scripts[chave] = None
            else:
                try:
                    data = json.loads(alvo.read_text(encoding="utf-8", errors="replace"))
                    scripts = data.get("scripts")
                    self._pkg_scripts[chave] = scripts if isinstance(scripts, dict) else {}
                except (OSError, json.JSONDecodeError):
                    self._pkg_scripts[chave] = None
        return self._pkg_scripts[chave]


# ---------------------------------------------------------------- relatório

class Relatorio:
    def __init__(self):
        self.achados = []
        self.nao_conferidos = 0

    def add(self, checagem, linha, msg, severidade=None):
        sev = severidade if severidade is not None else SEVERIDADE[checagem]
        self.achados.append({"checagem": checagem, "severidade": sev,
                             "linha": linha, "mensagem": msg})

    def por_checagem(self):
        out = {}
        for a in self.achados:
            c = out.setdefault(a["checagem"], {"erro": 0, "aviso": 0})
            c["erro" if a["severidade"] == ERRO else "aviso"] += 1
        return out


def formata(rel, rotulo):
    linhas = []
    for a in rel.achados:
        sev = "ERRO " if a["severidade"] == ERRO else "AVISO"
        linhas.append(f"{sev} {rotulo}:{a['linha']} {a['checagem']}: {a['mensagem']}")
    erros = sum(1 for a in rel.achados if a["severidade"] == ERRO)
    linhas.append(f"Resumo: {erros} erro(s), {len(rel.achados) - erros} aviso(s).")
    if rel.nao_conferidos:
        linhas.append(f"Comandos não conferidos (cd não resolvido): {rel.nao_conferidos}")
    return "\n".join(linhas)


# ---------------------------------------------------------------- checagens

def cabecalho_spec(plano):
    for ln in plano.linhas[:40]:
        m = SPEC_CAB_RE.search(ln)
        if m:
            return m.group(1).strip()
    return None


def resolve_spec(ref, pasta_plano, raiz):
    """Caminho da spec: relativo ao cwd, à raiz ou ao plano. Se mudou de pasta de estado, tenta as irmãs."""
    base = [Path(ref)] if Path(ref).is_absolute() else [Path.cwd() / ref, raiz / ref, pasta_plano / ref]
    partes = ref.split("/")
    for i, p in enumerate(partes):
        if p in ESTADOS:
            for est in ESTADOS:
                nova = partes[:]
                nova[i] = est
                base.append(raiz / "/".join(nova))
    for c in base:
        if c.is_file() or (c.is_dir() and any(c.glob("*.md"))):
            return c
    return None


def ler_spec(caminho):
    if caminho.is_file():
        return caminho.read_text(encoding="utf-8", errors="replace")
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(caminho.glob("*.md")))


def frs_da_spec(texto):
    """(ids exigidos, veio_de_titulo). Requisito marcado removido não é exigido."""
    ids, removidos = [], set()
    for ln in texto.splitlines():
        m = FR_TITULO_RE.match(ln)
        if m:
            fid = m.group(1)
            if re.search(r"remov", ln, re.IGNORECASE):
                removidos.add(fid)
            elif fid not in ids:
                ids.append(fid)
    if ids:
        return [i for i in ids if i not in removidos], True
    por_mencao = []
    for ln in texto.splitlines():
        if re.search(r"remov", ln, re.IGNORECASE):
            continue
        for fid in ids_fr(ln):
            if fid not in por_mencao:
                por_mencao.append(fid)
    return por_mencao, False


def _frs_cobertos_nas_tarefas(plano):
    """Extrai FR-n cobertos especificamente dentro das tarefas de §5 (blocos e tabela compacta)."""
    cobertos = set()
    for t in plano.tarefas():
        if t["origem"] == "tabela":
            cols = t["colunas"]
            cobertos.update(ids_fr(cols.get("titulo") or ""))
            if cols.get("fr"):
                cobertos.update(ids_fr(cols["fr"]))
            continue
        # Bloco ### <id>: título + campo Cobre/FR; se não houver campo explícito, corpo fora de "Não faça"/"Assume que".
        cobertos.update(ids_fr(t["titulo"]))
        em_cobre, tem_cobre = False, False
        for _, ln in t["texto"][1:]:
            if COBRE_CAMPO_RE.match(ln):
                em_cobre, tem_cobre = True, True
                cobertos.update(ids_fr(ln))
            elif ROTULO_RE.match(ln):
                em_cobre = False
            elif em_cobre:
                cobertos.update(ids_fr(ln))
        if not tem_cobre:
            ignorar_campo = False
            for _, ln in t["texto"][1:]:
                if NAO_FACA_RE.match(ln) or ASSUME_RE.search(ln):
                    ignorar_campo = True
                elif ROTULO_RE.match(ln):
                    ignorar_campo = False
                if not ignorar_campo:
                    cobertos.update(ids_fr(ln))
    return cobertos


def check_fr(plano, texto_spec, rel):
    exigidos, por_titulo = frs_da_spec(texto_spec)
    if not exigidos:
        rel.add("secao-nao-encontrada", 0, "spec sem requisitos FR-n: nada a conferir no plano")
        return
    if not por_titulo:
        rel.add("secao-nao-encontrada", 0, "spec sem títulos FR-n: ids tirados de menções no texto")
    cobertos = _frs_cobertos_nas_tarefas(plano)
    for fid in exigidos:
        if fid not in cobertos:
            rel.add("fr-sem-tarefa", 0, f"{fid} da spec não é coberto por nenhuma tarefa de §5")


def check_tabelas(plano, rel):
    nomes = {"afirmacoes": "tabela de afirmações de carga (§0.1)",
             "ownership": "tabela de ownership (Arquivo | Dono)",
             "tracado": "traçado por requisito (§3.1)",
             "rastreabilidade": "rastreabilidade (§5.1)",
             "niveis": "níveis de complexidade (§1)"}
    for tipo, nome in nomes.items():
        if not plano.tabelas_do_tipo(tipo):
            rel.add("secao-nao-encontrada", 0, f"{nome} não encontrada")
    for tab in plano.tabelas:
        tipo = tipo_tabela(tab)
        if tipo not in ("afirmacoes", "ownership", "tracado", "rastreabilidade", "niveis", "tarefas_compacta"):
            continue
        for n, cels in tab["linhas"]:
            if len(cels) != len(tab["cab"]):
                rel.add("tabela-malformada", n, f"{len(cels)} células, cabeçalho tem {len(tab['cab'])}")
                continue
            if tipo in ("afirmacoes", "ownership", "tracado", "rastreabilidade"):
                for cab, val in zip(tab["cab"], cels):
                    if not val:
                        rel.add("celula-vazia", n, f"coluna '{cab}' vazia")


def check_afirmacoes(plano, rel):
    """§0.1: coluna de contagem/resultado precisa conter número ou [MEDIDO: ... com número]."""
    for tab in plano.tabelas_do_tipo("afirmacoes"):
        cab = [c.lower() for c in tab["cab"]]
        idx = next((i for i, c in enumerate(cab) if re.search(r"contagem|resultado|medi[cç][aã]o", c)), None)
        if idx is None and len(cab) <= 4:
            idx = next((i for i, c in enumerate(cab) if "falsificador" in c), None)
        if idx is None:
            continue
        for n, cels in tab["linhas"]:
            if len(cels) != len(tab["cab"]):
                continue
            val = cels[idx].strip()
            if not val:
                continue  # celula-vazia já reporta
            # Remove referências de seção (§4.1) para não confundir com contagem medida.
            limpo = re.sub(r"§\s*\d+(?:\.\d+)*", "", val)
            tem_medido_num = re.search(r"\[MEDIDO:[^\]]*\d+", val) is not None
            tem_numero = re.search(r"\d+", limpo) is not None
            if not (tem_medido_num or tem_numero):
                rel.add("afirmacao-sem-contagem", n,
                        f"coluna '{tab['cab'][idx]}' sem número ou medição: «{val[:80]}»")


BRACE_RE = re.compile(r"^(.*)\{([^{}]+)\}(.*)$")


def _expand_token(tok):
    """Expande chaves `{a,b}` e globs de pasta `dir/*` ou `dir/**` em caminhos verificáveis."""
    t = tok.strip().strip("`").strip()
    if t.endswith("/**"):
        t = t[:-2]
    elif t.endswith("/*"):
        t = t[:-1]
    m = BRACE_RE.match(t)
    if m and "," in m.group(2):
        pre, mid, suf = m.group(1), m.group(2), m.group(3)
        return [f"{pre}{p.strip()}{suf}" for p in mid.split(",") if p.strip()]
    return [t]


def caminhos_da_celula(tokens, repo):
    """Refs de uma célula de ownership ou Arquivos. Nome nu depois de um caminho é resolvido nesta ordem:
    sufixo do anterior (`x.ts` + `_test.ts`), pasta do anterior (lista `a/x.ts`, `y.ts`), raiz exata
    (`AGENTS.md`), arquivo único de mesmo nome no repositório. Sem achado, vale o composto, para o
    erro citar o caminho mais provável. Dois ou mais homônimos: `ambiguo`, que vira aviso."""
    out, anterior = [], None
    expandidos = [e for tok in tokens for e in _expand_token(tok)]
    for tok in expandidos:
        ref = parse_ref(tok)
        if ref is None:
            continue
        cam, cands, ambiguo = ref["caminho"], [ref["caminho"]], False
        if anterior and "/" not in cam:
            stem = posixpath.splitext(anterior)[0]
            cands = ([stem + cam] if cam[0] in "_." else []) + [posixpath.join(posixpath.dirname(anterior), cam)]
            best = next((c for c in cands if repo.existe(c)), None)
            if best is None and repo.existe(cam):
                best = cam
            if best is None:
                casa, _ = repo.resolve(cam)
                best = casa[0] if len(casa) == 1 else None
                ambiguo = len(casa) > 1
            cam = best or cands[0]
        out.append(dict(ref, caminho=cam, candidatos=cands, ambiguo=ambiguo))
        anterior = cam
    return out


def compartilhado_declarado(caminho, plano):
    """True somente se o arquivo aparece numa seção/tabela explícita de arquivos compartilhados
    entre ondas (título com `compartilhad`/`worktree`/`não roda junto`/`entre ondas`)."""
    base = posixpath.basename(caminho)
    base_rx = re.compile(r"(?<![A-Za-z0-9_./-])" + re.escape(base) + r"(?![A-Za-z0-9_-])")
    for n, ln in plano.prosa():
        h2 = plano.h2_linha.get(n, "")
        h3 = plano.h3_linha.get(n, "")
        titulo_sec = f"{h2} {h3}"
        if not SECAO_COMPARTILHADA_RE.search(titulo_sec):
            continue
        # Exige estar em linha de tabela ou lista dentro da seção explícita.
        s = ln.lstrip()
        if not (s.startswith("|") or s.startswith("-") or s.startswith("*")):
            continue
        if caminho in ln:
            achou_arq = True
        elif base_rx.search(ln):
            # Evita casar `outro/dir/base` quando o caminho é `src/dir/base`.
            if "/" in caminho:
                caminhos_na_linha = [r["caminho"] for c in CRASE_RE.findall(ln) for r in [parse_ref(c)] if r]
                if any("/" in c and c.endswith("/" + base) and c != caminho and not c.endswith("/" + caminho)
                       for c in caminhos_na_linha):
                    continue
            achou_arq = True
        else:
            continue
        if achou_arq:
            if re.search(r"compartilhad|dividid", titulo_sec, re.IGNORECASE):
                return True
            if re.search(r"concilia|rebase|trecho|onda|worktree|compartilh|\bW\d+\b|aditiv|sequen", ln, re.IGNORECASE):
                return True
    return False


def _extrair_donos_celula(dono_str):
    """Devolve (lista_de_ids, eh_somente_leitura) da célula Dono de §3."""
    if SOMENTE_LEITURA_RE.search(dono_str):
        return [], True
    limpo = dono_str.replace("`", "").replace("*", "")
    sem_paren = re.sub(r"\([^)]*\)", " ", limpo)
    ids = DONO_ID_RE.findall(sem_paren)
    if not ids:
        ids = DONO_ID_RE.findall(limpo)
    # Remove referências a FR-n / SC-n que eventualmente caiam no texto.
    ids = [i for i in ids if not re.match(r"^(?:FR|SC)-\d", i)]
    return sorted(set(ids)), False


def _extrair_somente_leitura_s3(plano, repo):
    """Coleta arquivos declarados em linhas `**Somente leitura...**` na seção §3."""
    out = set()
    capturando = False
    for n, ln in plano.prosa():
        h2 = plano.h2_linha.get(n, "")
        if not (re.match(r"3(\.\d+)?\b", h2) or "ownership" in h2.lower()):
            capturando = False
            continue
        if SOMENTE_LEITURA_RE.search(ln) and not ln.lstrip().startswith("|"):
            capturando = True
        elif not ln.strip() or ROTULO_RE.match(ln) or ln.lstrip().startswith("|"):
            capturando = False
        if capturando:
            for tok in CRASE_RE.findall(ln):
                ref = _parece_arquivo_citado(tok)
                if ref:
                    out.add(ref["caminho"])
                    ach, _ = repo.resolve(ref["caminho"])
                    if len(ach) == 1:
                        out.add(ach[0])
    return out


def check_ownership(plano, repo, rel, ignore_paths=()):
    """Confere §3 Ownership. Devolve dict com `planejados`, `ownership_map`, `somente_leitura`,
    `conflitos`, `donos_s3` e `linhas_por_arquivo`."""
    tabs = plano.tabelas_do_tipo("ownership")
    somente_leitura = _extrair_somente_leitura_s3(plano, repo)
    info = {
        "tem_tabela": bool(tabs),
        "planejados": set(),
        "ownership_map": {},     # caminho -> set(donos)
        "somente_leitura": somente_leitura,
        "conflitos": set(),      # caminhos já reportados como dois donos em §3
        "donos_s3": [],          # [(linha, dono_id)]
        "linhas_por_arquivo": {},  # caminho -> primeira linha em §3
    }
    if not tabs:
        return info  # o aviso de seção ausente sai em check_tabelas
    vistos = {}
    for tab in tabs:
        for n, cels in tab["linhas"]:
            if len(cels) != len(tab["cab"]):
                continue
            arq, dono = cels[0], cels[1]
            novo = re.search(r"\bNOVO\b", arq) is not None
            principal = re.sub(r"\([^)]*\)", " ", arq)
            tokens = CRASE_RE.findall(principal) or re.findall(r"[^\s,;]+", principal)
            refs = caminhos_da_celula(tokens, repo)
            irmao = None
            m = re.search(r"irm[ãa]o\b", arq, re.IGNORECASE)
            if m:
                cand = CRASE_RE.findall(arq[m.end():])
                irmao = parse_ref(cand[0]) if cand else None
            ids_dono, eh_ro = _extrair_donos_celula(dono)
            chave = tuple(ids_dono) if ids_dono else (dono.strip(),)
            if not eh_ro:
                for did in ids_dono:
                    info["donos_s3"].append((n, did))
            for ref in refs:
                caminho = ref["caminho"]
                info["planejados"].add(caminho)
                if novo:
                    info["planejados"].update(ref["candidatos"])
                achados, exato = repo.resolve(caminho)
                canon = achados[0] if len(achados) == 1 else caminho
                if eh_ro:
                    info["somente_leitura"].add(caminho)
                    info["somente_leitura"].add(canon)
                    continue
                if novo:
                    if irmao is None:
                        rel.add("novo-sem-irmao", n, f"linha NOVO de `{caminho}` sem irmão citado")
                    elif not ignorado(irmao["caminho"], ignore_paths):
                        ach_i, exato_i = repo.resolve(irmao["caminho"], base=posixpath.dirname(caminho))
                        if not ach_i:
                            rel.add("caminho-inexistente", n, f"irmão `{irmao['caminho']}` de linha NOVO não existe")
                        elif len(ach_i) > 1 and not exato_i:
                            rel.add("caminho-ambiguo", n, f"irmão `{irmao['caminho']}` casa com {len(ach_i)} arquivos")
                elif ref["ambiguo"]:
                    rel.add("caminho-ambiguo", n, f"`{ref['candidatos'][0]}` casa com mais de um arquivo do repositório")
                elif not achados:
                    if not ignorado(caminho, ignore_paths):
                        rel.add("caminho-inexistente", n, caminho)
                elif len(achados) > 1 and not exato:
                    rel.add("caminho-ambiguo", n, f"`{caminho}` casa com {len(achados)} arquivos")

                for ch in {caminho, canon} | (set(ref["candidatos"]) if novo else set()):
                    info["ownership_map"].setdefault(ch, set()).update(ids_dono or [dono.strip()])
                    info["linhas_por_arquivo"].setdefault(ch, n)
                vistos.setdefault(canon, []).append((n, chave))

    for caminho, lst in vistos.items():
        if len(lst) < 2:
            continue
        linhas = ", ".join(str(n) for n, _ in lst)
        if len({c for _, c in lst}) > 1:
            info["conflitos"].add(caminho)
            if compartilhado_declarado(caminho, plano):
                rel.add("arquivo-compartilhado-declarado", lst[1][0],
                        f"`{caminho}` nas linhas {linhas}: dividido entre donos com conciliação escrita")
            else:
                rel.add("arquivo-dois-donos", lst[1][0], f"`{caminho}` nas linhas {linhas} com donos diferentes")
        else:
            rel.add("arquivo-linha-repetida", lst[1][0], f"`{caminho}` repetido nas linhas {linhas}")
    return info


def _resolve_em_conjunto(caminho, conjunto):
    """Casa `caminho` contra um conjunto de caminhos planejados sem trocar diretório."""
    if caminho in conjunto:
        return [caminho]
    suf = "/" + caminho
    return sorted(p for p in conjunto if p.endswith(suf))


def check_tracado(plano, repo, own_info, rel, vistos_linhas, ignore_paths=()):
    """§3.1: confere caminhos citados nas células e alerta célula de salto só com prosa."""
    planejados = own_info["planejados"]
    for tab in plano.tabelas_do_tipo("tracado"):
        cab = tab["cab"]
        for n, cels in tab["linhas"]:
            if len(cels) != len(cab):
                continue
            for idx, (col_nome, val) in enumerate(zip(cab, cels)):
                if idx == 0 or not val:
                    continue
                eh_efeito = "efeito" in col_nome.lower()
                # Valida caminhos citados entre crases em todas as colunas (exceto FR).
                crases = CRASE_RE.findall(val)
                tem_sinal_codigo = bool(crases)
                for tok in crases:
                    if tok.startswith("[LIDO:") or tok.startswith("LIDO:"):
                        continue  # check_lido_e_linhas já confere [LIDO: ...]
                    ref = _parece_arquivo_citado(tok)
                    if ref is None:
                        continue
                    tem_sinal_codigo = True
                    cam = ref["caminho"]
                    if ignorado(cam, ignore_paths):
                        continue
                    if _resolve_em_conjunto(cam, planejados):
                        # Se o arquivo já existe no disco e citou linha, ainda checamos o intervalo.
                        ach, _ = repo.resolve(cam)
                        if len(ach) == 1 and ref["a"] is not None:
                            checa_linha(repo, ach[0], ref, n, rel, vistos_linhas)
                        continue
                    achados, exato = repo.resolve(cam)
                    if not achados:
                        rel.add("caminho-inexistente", n, f"traçado cita `{cam}`, que não existe")
                    elif len(achados) > 1 and not exato:
                        rel.add("caminho-ambiguo", n, f"traçado `{cam}` casa com {len(achados)} arquivos")
                    else:
                        checa_linha(repo, achados[0], ref, n, rel, vistos_linhas)

                if not eh_efeito and not tem_sinal_codigo:
                    if not re.fullmatch(
                        r"(?:n/?a|—|–|-|idem|nenhum(?:a)?|n[aã]o\s+se\s+aplica|igual\s+acima)",
                        val.strip(),
                        re.IGNORECASE,
                    ):
                        rel.add("tracado-sem-arquivo", n,
                                f"coluna '{col_nome}' sem caminho ou símbolo entre crases: «{val[:60]}»")


def checa_linha(repo, arq, ref, n, rel, vistos):
    chave = (n, ref["caminho"], ref["a"], ref["b"])
    if ref["a"] is None or chave in vistos:
        return
    vistos.add(chave)
    total = repo.linhas(arq)
    if total is None:
        return
    for v in (ref["a"], ref["b"]):
        if v is not None and v > total:
            rel.add("linha-fora-do-arquivo", n, f"{arq} tem {total} linhas, citada linha {v}")
            return


def check_lido_e_linhas(plano, repo, rel, vistos=None, ignore_paths=()):
    if vistos is None:
        vistos = set()
    for n, ln in plano.prosa():
        for m in LIDO_RE.finditer(ln):
            for seg in re.split(r"[;,]", m.group(1)):
                partes = seg.replace("`", " ").split()
                ref = parse_ref(partes[0]) if partes else None
                if ref is None:
                    continue
                if ignorado(ref["caminho"], ignore_paths):
                    continue
                achados, exato = repo.resolve(ref["caminho"])
                if not achados:
                    rel.add("caminho-inexistente", n, f"LIDO cita `{ref['caminho']}`, que não existe")
                elif len(achados) > 1 and not exato:
                    rel.add("caminho-ambiguo", n, f"LIDO `{ref['caminho']}` casa com {len(achados)} arquivos")
                else:
                    checa_linha(repo, achados[0], ref, n, rel, vistos)
        for crase in CRASE_RE.findall(ln):
            ref = parse_ref(crase)
            if ref is None or ref["a"] is None:
                continue
            if ignorado(ref["caminho"], ignore_paths):
                continue
            achados, _ = repo.resolve(ref["caminho"])
            if len(achados) == 1:
                checa_linha(repo, achados[0], ref, n, rel, vistos)


def _split_fora_paren(texto):
    """Divide `texto` por `,` ou `;` fora de crases e parênteses."""
    partes, buf, crase, depth = [], [], False, 0
    for c in texto:
        if c == "`":
            crase = not crase
            buf.append(c)
        elif not crase and c == "(":
            depth += 1
            buf.append(c)
        elif not crase and c == ")" and depth > 0:
            depth -= 1
            buf.append(c)
        elif not crase and depth == 0 and c in (",", ";"):
            partes.append("".join(buf).strip())
            buf = []
        else:
            buf.append(c)
    tail = "".join(buf).strip()
    if tail:
        partes.append(tail)
    return partes


def _extrair_arquivos_de_texto(linhas_arq, repo, ownership_map):
    """Extrai [(linha, caminho_canon)] de linhas `**Arquivos:**` ignorando somente leitura e parênteses."""
    out = []
    anterior = None
    for n, bruto in linhas_arq:
        if re.match(r"^\s*(?:-\s*)?(?:\*\*)?(?:somente\s+leitura|apenas\s+leitura|s[oó]\s+leitura|read[- ]?only|leitura|consulta)\b",
                    bruto, re.IGNORECASE):
            continue
        for seg in _split_fora_paren(bruto):
            if not seg or SOMENTE_LEITURA_RE.search(seg):
                continue
            # Remove parênteses explicativos (ex.: `(irmão: ...)`, `(consome ...)`).
            principal = re.sub(r"\([^)]*\)", " ", seg)
            tokens = CRASE_RE.findall(principal)
            if not tokens:
                tokens = [t for t in re.findall(r"[^\s,;+]+", principal) if _parece_arquivo_citado(t)]
            # Mantém só tokens que parecem arquivo ou sufixo de teste após anterior.
            filtrados = []
            for tok in tokens:
                ref = parse_ref(tok)
                if ref is None:
                    continue
                if anterior and "/" not in ref["caminho"] and ref["caminho"][0] in "_.":
                    filtrados.append(tok)
                elif _parece_arquivo_citado(tok) or ref["caminho"] in ownership_map:
                    filtrados.append(tok)
            if not filtrados:
                continue
            # Usa caminhos_da_celula preservando anterior entre segmentos da mesma lista.
            seq = ([anterior] if anterior else []) + filtrados
            refs = caminhos_da_celula(seq, repo)
            if anterior:
                refs = refs[1:]
            for ref in refs:
                cam = ref["caminho"]
                anterior = cam
                ach, _ = repo.resolve(cam)
                if len(ach) == 1:
                    canon = ach[0]
                else:
                    # Tenta casar contra chaves da ownership (para arquivos NOVO citados pelo nome curto).
                    em_own = _resolve_em_conjunto(cam, ownership_map)
                    canon = em_own[0] if len(em_own) == 1 else cam
                out.append((n, canon))
    return out


def _extrair_linhas_arquivos_tarefa(t):
    if t["origem"] == "tabela":
        val = (t["colunas"] or {}).get("arquivos")
        return [(t["n"], val)] if val else []
    linhas_arq, em_arq = [], False
    for n, ln in t["texto"][1:]:
        m = ARQUIVOS_CAMPO_RE.match(ln)
        if m:
            em_arq = True
            resto = m.group(1).strip()
            if resto:
                linhas_arq.append((n, resto))
            continue
        if em_arq:
            if not ln.strip() or ROTULO_RE.match(ln) or TITULO_RE.match(ln):
                em_arq = False
                continue
            if re.match(r"^\s*[-*]\s+", ln):
                linhas_arq.append((n, re.sub(r"^\s*[-*]\s+", "", ln)))
            else:
                em_arq = False
    return linhas_arq


def _dono_cobre_arquivo(tid, caminho, ownership_map):
    if caminho in ownership_map and tid in ownership_map[caminho]:
        return True
    # Diretório dono em §3 (ex.: `docs/fichas/` atribuído a T1 cobre `docs/fichas/a.md`).
    for own_path, donos in ownership_map.items():
        if tid not in donos:
            continue
        pref = own_path.rstrip("/") + "/"
        if caminho.startswith(pref):
            return True
    return False


def check_tarefas_e_donos(plano, repo, own_info, rel):
    """Valida tarefas de §5 (blocos + tabelas compactas), cruza Arquivos x §3 e caça donos fantasmas."""
    tarefas = plano.tarefas()
    if not tarefas:
        rel.add("secao-nao-encontrada", 0, "seção de tarefas (### <id> ou tabela em '## 5' / 'Tarefas') não encontrada")
        return {}

    tids_s5 = {t["id"] for t in tarefas}
    arquivos_tarefas = {}  # caminho -> [(linha, tid)]

    for t in tarefas:
        if t["origem"] == "tabela":
            cols = t["colunas"]
            if not cols.get("pronto") or not cols["pronto"].strip():
                rel.add("tarefa-incompleta", t["n"], f"{t['id']} sem 'Pronto quando'")
            fr_val = cols.get("fr") or ""
            cobre = bool(ids_fr(fr_val) or ids_fr(t["titulo"]) or re.search(r"sem\s+FR|\binfra\b", fr_val, re.IGNORECASE))
            if not cobre:
                rel.add("tarefa-incompleta", t["n"], f"{t['id']} sem 'Cobre' / 'FR'")
            linha_txt = cols.get("linha", "")
            if SUPOSTO_RE.search(linha_txt) and not re.search(
                r"\bpare\b|\bescal(?:e|ar|ado|ada)\b|\bvolta ao\b", linha_txt, re.IGNORECASE
            ):
                rel.add("suposto-sustenta-tarefa", t["n"], f"{t['id']}: [SUPOSTO] na tarefa sem PARE")
        else:
            texto = "\n".join(ln for _, ln in t["texto"])
            if not re.search(r"Pronto quando", texto, re.IGNORECASE):
                rel.add("tarefa-incompleta", t["n"], f"{t['id']} sem 'Pronto quando'")
            cobre = (re.search(r"\bCobre\b", texto) or re.search(r"\*\*\s*FRs?\s*:", texto)
                     or ids_fr(t["texto"][0][1]) or re.search(r"sem FR", texto))
            if not cobre:
                rel.add("tarefa-incompleta", t["n"], f"{t['id']} sem 'Cobre'")
            hits, assume = [], False
            for n, ln in t["texto"]:
                if ASSUME_RE.search(ln):
                    assume = True
                elif ROTULO_RE.match(ln):
                    assume = False
                if assume and SUPOSTO_RE.search(ln):
                    hits.append(n)
            if hits and not re.search(r"\bpare\b|\bescal(?:e|ar|ado|ada)\b|\bvolta ao\b", texto, re.IGNORECASE):
                rel.add("suposto-sustenta-tarefa", hits[0], f"{t['id']}: [SUPOSTO] em 'Assume que' e sem PARE na tarefa")

        # Cruzamento **Arquivos:** da tarefa x Matriz de Ownership §3.
        linhas_arq = _extrair_linhas_arquivos_tarefa(t)
        arqs = _extrair_arquivos_de_texto(linhas_arq, repo, own_info["ownership_map"])
        vistos_na_tarefa = set()
        for n_arq, cam in arqs:
            if cam in own_info["somente_leitura"] or cam in vistos_na_tarefa:
                continue
            vistos_na_tarefa.add(cam)
            arquivos_tarefas.setdefault(cam, []).append((n_arq, t["id"]))
            if own_info["tem_tabela"] and not _dono_cobre_arquivo(t["id"], cam, own_info["ownership_map"]):
                rel.add("tarefa-arquivo-fora-ownership", n_arq,
                        f"{t['id']} lista `{cam}` em Arquivos, mas a Matriz §3 não atribui esse arquivo a {t['id']}")

    # Dois donos em **Arquivos:** de tarefas distintas de §5.
    for cam, lst in arquivos_tarefas.items():
        donos = sorted({tid for _, tid in lst})
        if len(donos) < 2 or cam in own_info["conflitos"]:
            continue
        if compartilhado_declarado(cam, plano):
            rel.add("arquivo-compartilhado-declarado", lst[1][0],
                    f"`{cam}` em Arquivos de {', '.join(donos)}: dividido com conciliação escrita")
        else:
            rel.add("arquivo-dois-donos", lst[1][0],
                    f"`{cam}` listado em Arquivos por tarefas distintas: {', '.join(donos)}")

    # Donos fantasmas em §3 (excluindo coordenador C\d+, gate S\d+/G\d+, integração I\d+, sonda E\d+, ADV, PV).
    ondas_s2 = set()
    for n, ln in plano.prosa():
        if zona_grafo(plano.h2_linha.get(n, "")):
            ondas_s2.update(re.findall(r"\bW\d+[a-z]?\b", ln))
    tids_prefixos = {re.match(r"^[A-Z]+", tid).group(0) for tid in tids_s5 if re.match(r"^[A-Z]+", tid)}
    reportados_fantasma = set()
    for n_own, did in own_info["donos_s3"]:
        if re.match(r"^(?:C|S|G|I|E)\d|ADV|PV\b", did):
            continue
        if did in tids_s5:
            continue
        # Se for nome de onda (W1, W2) declarada em §2 e o plano não usa W\d+ como ID de tarefa, ignora.
        if re.match(r"^W\d+[a-z]?$", did) and did in ondas_s2 and "W" not in tids_prefixos:
            continue
        if (n_own, did) in reportados_fantasma:
            continue
        reportados_fantasma.add((n_own, did))
        eh_tid = re.match(r"^T\d+[a-z]?$", did) is not None or (
            re.match(r"^[A-Z]+", did).group(0) in tids_prefixos
        )
        rel.add("dono-inexistente", n_own,
                f"dono `{did}` citado na Matriz §3 não existe nas tarefas de §5",
                severidade=ERRO if eh_tid else AVISO)

    return arquivos_tarefas


def check_s0_e_modelos(plano, rel):
    """Proíbe S0 no grafo/tarefas e modelo concreto no campo de modelo (§1 e §5)."""
    # 1. S0 em tarefas §5 (títulos e tabelas compactas) e no grafo §2.
    for n, nivel, titulo, h2 in plano.titulos:
        if nivel in (3, 4) and zona_tarefas(h2):
            m = TAREFA_ID_RE.match(titulo)
            if m and m.group(1) == "S0":
                rel.add("revisao-no-grafo", n, "S0 (revisão de spec/plano) não pode existir como tarefa em §5")
            # No título da tarefa, só checa metadados após `·` (ou parênteses se não houver `·`),
            # evitando falso positivo quando o título funcional da feature cita o nome de um LLM do produto.
            if "·" in titulo:
                meta_titulo = titulo.split("·", 1)[1]
            else:
                meta_titulo = " ".join(re.findall(r"\(([^)]+)\)", titulo))
            if meta_titulo and MODELO_CONCRETO_RE.search(meta_titulo):
                m_mod = MODELO_CONCRETO_RE.search(meta_titulo)
                rel.add("modelo-nomeado", n,
                        f"título da tarefa nomeia modelo concreto «{m_mod.group(0)}» em vez de <MODELO_…>")
    for tab in plano.tabelas_do_tipo("tarefas_compacta"):
        cab = [c.lower() for c in tab["cab"]]
        id_idx = next((i for i, c in enumerate(cab) if re.fullmatch(r"id|#|tarefa|task", c)), 0)
        mod_idx = next((i for i, c in enumerate(cab) if "modelo" in c), None)
        for n, cels in tab["linhas"]:
            if len(cels) != len(tab["cab"]):
                continue
            m = TAREFA_ID_RE.match(cels[id_idx].strip())
            if m and m.group(1) == "S0":
                rel.add("revisao-no-grafo", n, "S0 (revisão de spec/plano) não pode existir na tabela de tarefas §5")
            if mod_idx is not None and MODELO_CONCRETO_RE.search(cels[mod_idx]):
                m_mod = MODELO_CONCRETO_RE.search(cels[mod_idx])
                rel.add("modelo-nomeado", n,
                        f"coluna Modelo da tarefa nomeia modelo concreto «{m_mod.group(0)}»")

    # S0 em §2 (blocos de código do grafo, linhas indentadas de diagrama, Caminho crítico, tabelas 2.1/2.2).
    s0_rx = re.compile(r"\bS0\b")
    neg_s0_rx = re.compile(r"n[aã]o\s+existe|sem\s+`?S0`?|nunca\s+.*S0|proibid", re.IGNORECASE)
    for b in plano.blocos:
        if not zona_grafo(b["h2"]):
            continue
        for n, ln in b["linhas"]:
            if s0_rx.search(ln) and not neg_s0_rx.search(ln):
                rel.add("revisao-no-grafo", n, "S0 aparece no grafo de execução (§2)")
    for n, ln in plano.prosa():
        if not zona_grafo(plano.h2_linha.get(n, "")):
            continue
        if not s0_rx.search(ln) or neg_s0_rx.search(ln):
            continue
        if ln.startswith("    ") or ln.lstrip().startswith("|") or re.search(r"caminho\s+cr[ií]tico", ln, re.IGNORECASE):
            rel.add("revisao-no-grafo", n, "S0 aparece no grafo de execução (§2)")

    # 2. Campo explícito **Modelo:** dentro das tarefas de §5.
    for t in plano.tarefas():
        if t["origem"] != "bloco":
            continue
        for n, ln in t["texto"][1:]:
            mm = MODELO_CAMPO_RE.match(ln)
            if mm and MODELO_CONCRETO_RE.search(mm.group(1)):
                hit = MODELO_CONCRETO_RE.search(mm.group(1))
                rel.add("modelo-nomeado", n,
                        f"{t['id']} nomeia modelo concreto «{hit.group(0)}» no campo Modelo em vez de <MODELO_…>")


def check_prototipo_no_plano(plano, own_info, rel):
    """Proíbe criar ou aprovar protótipo durante o plano/execução (pertence à spec-interview)."""
    # 1. Arquivo NOVO de protótipo na matriz de ownership (§3).
    reportados_arq = set()
    for cam in sorted(own_info["planejados"]):
        if PROTOTIPO_PATH_RE.search(cam) and cam not in reportados_arq:
            reportados_arq.add(cam)
            ln = own_info["linhas_por_arquivo"].get(cam, 0)
            rel.add(
                "prototipo-no-plano",
                ln,
                f"arquivo NOVO de protótipo no plano (`{cam}`): protótipo deve ser criado e aprovado na spec-interview, nunca na execução",
            )

    # 2. Títulos e corpos sob §5 (tarefas e passos manuais como PV).
    linhas_reportadas = set()
    total = len(plano.linhas)
    for k, (n, nivel, titulo, h2) in enumerate(plano.titulos):
        if nivel not in (3, 4) or not zona_tarefas(h2):
            continue
        if not META_PROTOTIPO_PLANO_RE.search(titulo):
            sem_crase_t = CRASE_RE.sub("", titulo)
            if PROTOTIPO_ACAO_RE.search(sem_crase_t) or (
                re.search(r"\bprot[oó]tipo\b", sem_crase_t, re.IGNORECASE)
                and not PROTOTIPO_CONSUMO_TITULO_RE.search(sem_crase_t)
            ):
                linhas_reportadas.add(n)
                rel.add(
                    "prototipo-no-plano",
                    n,
                    f"tarefa/passo de protótipo em §5 («{titulo[:80]}»): protótipo deve ser aprovado na spec-interview, nunca na execução",
                )
        fim = total
        for n2, nivel2, _, _ in plano.titulos[k + 1:]:
            if nivel2 <= nivel:
                fim = n2 - 1
                break
        for x in range(n + 1, fim + 1):
            if x in plano.cercado or x in linhas_reportadas:
                continue
            ln = plano.linhas[x - 1]
            if NAO_FACA_RE.match(ln) or META_PROTOTIPO_PLANO_RE.search(ln):
                continue
            sem_crase = CRASE_RE.sub("", ln)
            if PROTOTIPO_ACAO_RE.search(sem_crase):
                linhas_reportadas.add(x)
                rel.add(
                    "prototipo-no-plano",
                    x,
                    "tarefa/passo de §5 cria ou aprova protótipo na execução: protótipo deve ser aprovado na spec-interview",
                )

    for tab in plano.tabelas_do_tipo("tarefas_compacta"):
        for n, cels in tab["linhas"]:
            linha_txt = " | ".join(cels)
            if META_PROTOTIPO_PLANO_RE.search(linha_txt) or n in linhas_reportadas:
                continue
            sem_crase = CRASE_RE.sub("", linha_txt)
            if PROTOTIPO_ACAO_RE.search(sem_crase):
                linhas_reportadas.add(n)
                rel.add(
                    "prototipo-no-plano",
                    n,
                    "tabela de tarefas §5 inclui criação ou aprovação de protótipo na execução: protótipo pertence à spec-interview",
                )

    # 3. Grafo (§2 / §2.1 / §2.2, inclusive blocos ASCII): portão de aprovação de protótipo.
    for b in plano.blocos:
        if not zona_grafo(b["h2"]):
            continue
        for n, ln in b["linhas"]:
            if n in linhas_reportadas or META_PROTOTIPO_PLANO_RE.search(ln):
                continue
            if PROTOTIPO_ACAO_RE.search(ln):
                linhas_reportadas.add(n)
                rel.add(
                    "prototipo-no-plano",
                    n,
                    "grafo §2 contém criação ou portão de aprovação de protótipo na execução: protótipo pertence à spec-interview",
                )
    for n, ln in plano.prosa():
        if n in linhas_reportadas or not zona_grafo(plano.h2_linha.get(n, "")):
            continue
        if META_PROTOTIPO_PLANO_RE.search(ln):
            continue
        sem_crase = CRASE_RE.sub("", ln)
        if PROTOTIPO_ACAO_RE.search(sem_crase):
            linhas_reportadas.add(n)
            rel.add(
                "prototipo-no-plano",
                n,
                "grafo §2 contém criação ou portão de aprovação de protótipo na execução: protótipo pertence à spec-interview",
            )


def check_excecoes(plano, spec, rel):
    """Só marcadores explícitos. Identificar efeitos não declarados cabe ao pré-voo."""
    for tabela in plano.tabelas:
        if not re.search(r"desligad[ao]|\boff\b", " ".join(tabela["cab"]), re.I):
            continue
        for n, celulas in tabela["linhas"]:
            texto = " | ".join(celulas)
            if not re.search(r"\[exce[cç][aã]o\b", texto, re.I):
                continue
            refs = re.findall(r"\[exce[cç][aã]o\s+([\w.-]+)\]", texto, re.I)
            falha = re.search(r"\bfalha\s*=\s*([^|]+)", texto, re.I)
            if (len(refs) != 1 or refs[0].lower() in ("id", "nd", "pendente")
                    or not re.search(r"(?<![\w-])" + re.escape(refs[0]) + r"(?![\w-])", spec)
                    or not falha or falha[1].strip(" .—-").lower() in ("", "nd", "pendente", "a decidir")):
                rel.add("excecao-sem-decisao", n,
                        "exceção à chave desligada exige [Exceção ID] com ID da spec e Falha = conduta definida")


def _num_ou_nd(val):
    if val == "nd":
        return True
    return type(val) is int and val >= 0


def ler_registro_ciclo(texto):
    """Para leitores do histórico. Retorna (mapa, problemas) sem exigir registro em planos antigos."""
    rel = Relatorio()
    doc = check_registro_ciclo(Plano(texto), rel, exigir=False)
    return doc, [a["mensagem"] for a in rel.achados]


def check_registro_ciclo(plano, rel, *, exigir=True):
    """Valida presença e esquema YAML canônico do bloco `## Registro do ciclo`."""
    reg_titulo = None
    for n, nivel, titulo, _ in plano.titulos:
        if nivel == 2 and re.match(r"registro\s+do\s+ciclo\b", titulo, re.IGNORECASE):
            reg_titulo = (n, titulo)
            break
    if reg_titulo is None:
        if exigir and plano.escala() != "minima":
            rel.add("registro-invalido", 0, "seção '## Registro do ciclo' ausente (obrigatória fora da escala mínima)")
        return

    n_sec, h2_sec = reg_titulo
    blocos = [b for b in plano.blocos if b["h2"] == h2_sec and b["lang"] in ("yaml", "yml", "")]
    if not blocos:
        rel.add("registro-invalido", n_sec, "seção '## Registro do ciclo' sem bloco ```yaml")
        return

    bloco = blocos[0]
    yaml_txt = "\n".join(ln for _, ln in bloco["linhas"])
    try:
        parsed = parse_yaml_simples(yaml_txt)
    except YamlError as exc:
        rel.add("registro-invalido", bloco["n"] + exc.linha, f"YAML malformado no Registro do ciclo: {exc.msg}")
        return

    if not isinstance(parsed, dict) or not parsed:
        rel.add("registro-invalido", bloco["n"], "Registro do ciclo vazio ou não é um mapa YAML")
        return

    if "registro_do_ciclo" in parsed:
        for k in parsed:
            if k != "registro_do_ciclo":
                rel.add("registro-invalido", bloco["n"], f"chave de topo inventada no Registro do ciclo: '{k}'")
        doc = parsed["registro_do_ciclo"]
        if not isinstance(doc, dict):
            rel.add("registro-invalido", bloco["n"], "'registro_do_ciclo' deve ser um mapa YAML")
            return
    else:
        doc = parsed

    for k in doc:
        if k not in REGISTRO_RAIZ_PERMITIDAS:
            rel.add("registro-invalido", bloco["n"], f"chave de topo não canônica no Registro do ciclo: '{k}'")

    if "plugin" not in doc and "plugin_versao" not in doc:
        rel.add("registro-invalido", bloco["n"], "chave obrigatória ausente no Registro do ciclo: 'plugin' (ou 'plugin_versao')")
    for req in REGISTRO_RAIZ_OBRIGATORIAS:
        if req not in doc:
            rel.add("registro-invalido", bloco["n"], f"chave obrigatória ausente no Registro do ciclo: '{req}'")

    # Enums de topo
    if "escala" in doc:
        v = str(doc["escala"]).lower() if doc["escala"] is not None else ""
        if v not in REGISTRO_ENUMS["escala"]:
            rel.add("registro-invalido", bloco["n"], f"escala inválida no Registro do ciclo: '{doc['escala']}'")
    if "tem_tela" in doc:
        v = str(doc["tem_tela"]).lower() if doc["tem_tela"] is not None else ""
        if v not in REGISTRO_ENUMS["tem_tela"]:
            rel.add("registro-invalido", bloco["n"], f"tem_tela inválido no Registro do ciclo: '{doc['tem_tela']}'")

    def _checa_mapa(nome, campos_num=(), submapas_num=None, enums=None):
        sub = doc.get(nome)
        if nome not in doc:
            return
        if not isinstance(sub, dict):
            rel.add("registro-invalido", bloco["n"], f"'{nome}' no Registro do ciclo deve ser um mapa")
            return
        for c in campos_num:
            if c in sub and not _num_ou_nd(sub[c]):
                rel.add("registro-invalido", bloco["n"],
                        f"'{nome}.{c}' deve ser contagem inteira não negativa ou 'nd', encontrado: {sub[c]!r}")
        for subk, subfields in (submapas_num or {}).items():
            if subk not in sub:
                continue
            sm = sub[subk]
            if not isinstance(sm, dict):
                rel.add("registro-invalido", bloco["n"], f"'{nome}.{subk}' deve ser um mapa")
                continue
            for sf in subfields:
                if sf in sm and not _num_ou_nd(sm[sf]):
                    rel.add("registro-invalido", bloco["n"],
                            f"'{nome}.{subk}.{sf}' deve ser contagem inteira não negativa ou 'nd', encontrado: {sm[sf]!r}")
        for ek, permitidos in (enums or {}).items():
            if "." in ek:
                p1, p2 = ek.split(".", 1)
                alvo = sub.get(p1) if isinstance(sub.get(p1), dict) else None
                if alvo is not None and p2 in alvo:
                    val = str(alvo[p2]).lower() if alvo[p2] is not None else ""
                    if val not in permitidos:
                        rel.add("registro-invalido", bloco["n"],
                                f"'{nome}.{ek}' inválido: '{alvo[p2]}' (permitidos: {', '.join(sorted(permitidos))})")
            elif ek in sub:
                val = str(sub[ek]).lower() if sub[ek] is not None else ""
                if val not in permitidos:
                    rel.add("registro-invalido", bloco["n"],
                            f"'{nome}.{ek}' inválido: '{sub[ek]}' (permitidos: {', '.join(sorted(permitidos))})")

    execucao = doc.get("execucao")
    if isinstance(execucao, dict):
        for k in ("gate_veredito", "gate_bloqueadores", "gate_s1"):
            if k in execucao:
                rel.add("registro-invalido", bloco["n"], f"use o mapa execucao.gate em vez de execucao.{k}")
        entrega = execucao.get("entregue", "nd")
        if entrega != "nd":
            try:
                datetime.fromisoformat(str(entrega))
            except ValueError:
                rel.add("registro-invalido", bloco["n"],
                        "execucao.entregue exige data ISO ou nd. Anote a abertura do PR à parte.")

    _checa_mapa(
        "spec",
        campos_num=("rodadas_de_perguntas", "decisoes_do_usuario", "decisoes_assumidas"),
        submapas_num={"conferencia": ("perguntas", "de_produto")},
        enums={"referencia_visual": REGISTRO_ENUMS["spec.referencia_visual"]},
    )
    _checa_mapa(
        "plano",
        campos_num=("linhas", "tarefas", "prevoo_lint_erros", "prevoo_verificador_achados"),
        submapas_num={"bloqueadores": ("total", "documental", "decisao", "redesenho", "recusados")},
    )
    _checa_mapa(
        "execucao",
        campos_num=("emendas_de_contrato",),
        submapas_num={
            "escalacoes": ("total", "que_o_plano_respondia"),
            "gate": ("achados",),
            "tokens": ("total", "saida"),
        },
        enums={
            "gate.veredito": REGISTRO_ENUMS["execucao.gate.veredito"],
            "tela_comparada_com_referencia": REGISTRO_ENUMS["execucao.tela_comparada_com_referencia"],
            "sonda_externa": REGISTRO_ENUMS["execucao.sonda_externa"],
        },
    )
    _checa_mapa(
        "depois_de_entregue",
        campos_num=("rodadas_do_usuario", "commits_de_correcao"),
    )
    return doc


def e_script(t):
    if "$" in t or re.search(r"[<*…]", t):
        return False
    return t.startswith("./") or ("/" in t and t.endswith(EXT_SCRIPT))


def script_de(toks):
    """Caminho do script que o comando executa, ou None se a linha não roda script do projeto."""
    primeiro = toks[0]
    if primeiro in INTERPRETADORES:
        resto = toks[1:]
        if primeiro == "deno":
            if not resto or resto[0] != "run":
                return None
            resto = resto[1:]
        for t in resto:
            if t.startswith("-"):
                continue
            return t if e_script(t) else None
        return None
    if primeiro.startswith("./") and "$" not in primeiro:
        return primeiro
    if "/" in primeiro and e_script(primeiro):
        return primeiro
    return None


def _pkg_script_de(toks):
    """Para `npm/pnpm/bun [--prefix/--dir/--cwd <dir>] run <script>`, devolve (subdir, script_name) ou None."""
    if not toks or toks[0] not in PKG_RUNNERS:
        return None
    runner = toks[0]
    subdir, i = "", 1
    while i < len(toks):
        t = toks[i]
        if t in ("--prefix", "--dir", "--cwd", "-C") and i + 1 < len(toks):
            subdir = toks[i + 1]
            i += 2
            continue
        if t.startswith(("--prefix=", "--dir=", "--cwd=")):
            subdir = t.split("=", 1)[1]
            i += 1
            continue
        if t.startswith("-"):
            i += 1
            continue
        if t == "run":
            j = i + 1
            while j < len(toks) and toks[j].startswith("-"):
                j += 1
            if j < len(toks):
                nome = toks[j]
                if not re.search(r"[<$*…{}()]", nome) and nome != "--":
                    return subdir, nome
            return None
        return None
    return None


def _checa_tokens_comando(toks, cwd, n, repo, planejados, rel, ignore_paths):
    # 1. npm/pnpm/bun run <script> contra package.json
    pkg_info = _pkg_script_de(toks)
    if pkg_info is not None:
        sub_flag, script_name = pkg_info
        if cwd is None and not sub_flag:
            rel.nao_conferidos += 1
            return
        alvo_dir = sub_flag if sub_flag else (cwd or "")
        if cwd and sub_flag and not sub_flag.startswith("/"):
            alvo_dir = posixpath.normpath(posixpath.join(cwd, sub_flag))
        if re.search(r"[$~]", alvo_dir) or alvo_dir.startswith(".."):
            rel.nao_conferidos += 1
            return
        scripts = repo.pkg_scripts(alvo_dir)
        if scripts is not None and script_name not in scripts:
            onde = f"{alvo_dir}/package.json" if alvo_dir else "package.json"
            rel.add("comando-inexistente", n, f"script `{script_name}` não existe em `{onde}`")
        return

    # 2. Script de arquivo executado por interpretador ou ./script
    roteiro = script_de(toks)
    if roteiro is None:
        return
    if cwd is None:
        rel.nao_conferidos += 1
        return
    alvo = posixpath.normpath(posixpath.join(cwd, roteiro)) if cwd else posixpath.normpath(roteiro)
    if alvo in planejados or alvo.startswith("..") or ignorado(alvo, ignore_paths):
        return
    achados, exato = repo.resolve(alvo)
    if not achados:
        rel.add("comando-inexistente", n, f"script `{alvo}` não existe e o plano não o cria")
    elif len(achados) > 1 and not exato:
        rel.add("caminho-ambiguo", n, f"script `{alvo}` casa com {len(achados)} arquivos")


def check_comandos(plano, repo, planejados, rel, ignore_paths=()):
    blocos_s6 = [b for b in plano.blocos if zona_coordenador(b["h2"]) and b["lang"] in COMANDO_LANGS]
    inline_s6 = [(n, c) for n, ln in plano.prosa() if zona_coordenador(plano.h2_linha.get(n, ""))
                 for c in CRASE_RE.findall(ln)]
    if not blocos_s6 and not inline_s6:
        rel.add("secao-nao-encontrada", 0, "passos do coordenador sem bloco de código nem comando em crase")

    blocos_s5 = [b for b in plano.blocos if zona_tarefas(b["h2"]) and b["lang"] in COMANDO_LANGS]
    inline_s5 = [(n, c) for n, ln in plano.prosa() if zona_tarefas(plano.h2_linha.get(n, ""))
                 for c in CRASE_RE.findall(ln)]

    for n, cmd in inline_s6 + inline_s5:
        for parte in re.split(r"&&|\|\||;", cmd):
            try:
                toks = shlex.split(parte)
            except ValueError:
                continue
            while toks and ENV_RE.match(toks[0]):
                toks = toks[1:]
            if not toks:
                continue
            if toks[0] in PKG_RUNNERS or toks[0] in INTERPRETADORES or toks[0].startswith(("./", "scripts/")):
                _checa_tokens_comando(toks, "", n, repo, planejados, rel, ignore_paths)

    for b in blocos_s6 + blocos_s5:
        cwd = ""
        for n, ln in b["linhas"]:
            s = re.sub(r"^\s*\$\s+", "", ln).strip()
            if not s or s.startswith("#"):
                continue
            for parte in re.split(r"&&|\|\||;", s):
                try:
                    toks = shlex.split(parte, comments=True)
                except ValueError:
                    continue
                while toks and ENV_RE.match(toks[0]):
                    toks = toks[1:]
                if not toks:
                    continue
                if toks[0] == "cd":
                    alvo = toks[1] if len(toks) > 1 else ""
                    if cwd is None or not alvo or re.search(r"[$~]", alvo):
                        cwd = None
                        continue
                    nova = posixpath.normpath(posixpath.join(cwd, alvo.rstrip("/") or "."))
                    cwd = nova if not nova.startswith("..") and repo.existe(nova) else None
                    continue
                _checa_tokens_comando(toks, cwd, n, repo, planejados, rel, ignore_paths)


def check_frase_aprovacao_gate(plano, rel):
    """Bloqueia prosa que condiciona avanço/deploy a novo carimbo PASSA/aprovação do gate."""
    for n, ln in plano.prosa():
        if META_FRASE_GATE_RE.search(ln):
            continue
        m = FRASE_APROVACAO_GATE_RE.search(ln)
        if m:
            rel.add(
                "frase-aprovacao-gate",
                n,
                f"não condicione avanço/deploy à aprovação do gate («{m.group(0)}»); "
                "escreva que o gate roda uma vez e as correções são aprovadas na suíte e em laboratório/homologação",
            )


def check_placeholders(plano, rel):
    for n, ln in plano.prosa():
        sem_crase = CRASE_RE.sub("", ln)
        if re.search(r"\bTBD\b", sem_crase):
            rel.add("placeholder", n, "TBD")
        if re.search(r"\ba definir\b", sem_crase, re.IGNORECASE):
            rel.add("placeholder", n, "'a definir'")
        if re.search(r"\bTODO\b", sem_crase):
            rel.add("placeholder", n, "TODO")
    for tab in plano.tabelas_do_tipo("niveis"):
        idx = [i for i, c in enumerate(tab["cab"]) if c.lower() == "modelo"][0]
        for n, cels in tab["linhas"]:
            if len(cels) > idx and "<MODELO_" not in cels[idx]:
                if MODELO_CONCRETO_RE.search(cels[idx]):
                    rel.add("modelo-nomeado", n, f"coluna Modelo nomeia modelo concreto em vez de <MODELO_…>: «{cels[idx]}»")
                else:
                    rel.add("placeholder", n, f"coluna Modelo sem <MODELO_…>: «{cels[idx]}»")


def check_termos(plano, termos, rel):
    for t in termos:
        rx = re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", re.IGNORECASE)
        for n, ln in enumerate(plano.linhas, 1):
            k = len(rx.findall(ln))
            if k:
                rel.add("termo-aposentado", n, f"'{t}' aparece {k}x")


def check_secoes_perfil(plano, required_sections, rel):
    titulos_lower = [titulo.lower() for _, _, titulo, _ in plano.titulos]
    for sub in required_sections:
        alvo = sub.lower()
        if not any(alvo in t for t in titulos_lower):
            rel.add("secao-obrigatoria-perfil", 0, f"seção obrigatória do perfil ausente: '{sub}'")


def _parse_porcelain_paths(stdout_text):
    out = []
    for ln in stdout_text.splitlines():
        if len(ln) < 4:
            continue
        resto = ln[3:].strip()
        if " -> " in resto:
            antigo, novo = resto.split(" -> ", 1)
            for p in (antigo, novo):
                out.append(p.strip().strip('"').replace("\\", "/"))
        else:
            out.append(resto.strip('"').replace("\\", "/"))
    return out


def check_dirty(raiz, own_info, arquivos_tarefas, rel):
    """Flag --check-dirty: reprova se arquivo sujo no checkout intersecta Ownership §3 ou Arquivos §5."""
    try:
        r = subprocess.run(["git", "-C", str(raiz), "status", "--porcelain", "-uall"],
                           capture_output=True, text=True)
        pref_r = subprocess.run(["git", "-C", str(raiz), "rev-parse", "--show-prefix"],
                                capture_output=True, text=True)
    except OSError as exc:
        rel.add("checkout-sujo-em-ownership", 0, f"falha ao executar git status: {exc}")
        return
    if r.returncode != 0:
        rel.add("checkout-sujo-em-ownership", 0, f"git status falhou em {raiz}: {r.stderr.strip()}")
        return

    prefixo = pref_r.stdout.strip() if pref_r.returncode == 0 else ""
    sujos = []
    for p in _parse_porcelain_paths(r.stdout):
        if prefixo and p.startswith(prefixo):
            p = p[len(prefixo):]
        sujos.append(p.lstrip("./"))

    # Mapa de todos os caminhos mutáveis do plano -> linha onde aparecem.
    posse = dict(own_info["linhas_por_arquivo"])
    for cam, lst in (arquivos_tarefas or {}).items():
        posse.setdefault(cam, lst[0][0])

    reportados = set()
    for p in sujos:
        if p in reportados:
            continue
        linha_hit = None
        if p in posse:
            linha_hit = posse[p]
        else:
            for own_path, ln_own in posse.items():
                if p.startswith(own_path.rstrip("/") + "/"):
                    linha_hit = ln_own
                    break
        if linha_hit is not None:
            reportados.add(p)
            rel.add("checkout-sujo-em-ownership", linha_hit,
                    f"arquivo `{p}` está modificado/não-rastreado no checkout e pertence ao plano")


def check_project_lint(cmd_spec, caminho, spec_path, raiz, rel):
    """Executa gancho `project_lint` declarado em `.claude/plan-profile.md`."""
    if isinstance(cmd_spec, list):
        partes = [str(x) for x in cmd_spec if str(x)]
    elif isinstance(cmd_spec, str) and cmd_spec.strip():
        try:
            partes = shlex.split(cmd_spec)
        except ValueError as exc:
            rel.add("project-lint", 0, f"comando project_lint malformado: {exc}")
            return
    else:
        return
    if not partes:
        return
    argv = [*partes, "--plan", str(caminho)]
    if spec_path:
        argv.extend(["--spec", str(spec_path)])
    argv.extend(["--root", str(raiz)])
    try:
        r = subprocess.run(argv, capture_output=True, text=True, cwd=str(raiz), timeout=PROJECT_LINT_TIMEOUT)
    except FileNotFoundError:
        rel.add("project-lint", 0, f"comando project_lint não encontrado: {partes[0]}")
        return
    except subprocess.TimeoutExpired:
        rel.add("project-lint", 0, f"project_lint excedeu timeout de {PROJECT_LINT_TIMEOUT}s: {cmd_spec}")
        return
    except OSError as exc:
        rel.add("project-lint", 0, f"erro ao executar project_lint ({cmd_spec}): {exc}")
        return
    if r.returncode != 0:
        linhas = [ln.strip() for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.strip()]
        if not linhas:
            rel.add("project-lint", 0, f"project_lint falhou com código {r.returncode}")
        else:
            for ln in linhas[:50]:
                rel.add("project-lint", 0, ln)


def _refs_remotas_referencia(raiz):
    """Retorna refs remotas locais de referência (sem rede) para detectar checkout atrasado."""
    refs = []
    for cmd in (
        ["git", "-C", str(raiz), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
        ["git", "-C", str(raiz), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
    ):
        r = subprocess.run(cmd, capture_output=True, text=True)
        val = r.stdout.strip()
        if r.returncode == 0 and val and val not in refs:
            refs.append(val)
    for cand in ("origin/main", "origin/master"):
        if cand in refs:
            continue
        r = subprocess.run(
            ["git", "-C", str(raiz), "rev-parse", "--verify", "--quiet", f"refs/remotes/{cand}"],
            capture_output=True, text=True,
        )
        if r.returncode == 0:
            refs.append(cand)
    return refs


def check_checkout_atrasado(raiz, rel):
    """Reprova quando a raiz git está atrás da ref remota local (upstream ou branch principal)."""
    try:
        topo = git_topo(raiz)
    except OSError:
        return
    if topo is None or topo.resolve() != Path(raiz).resolve():
        return
    try:
        refs = _refs_remotas_referencia(raiz)
    except OSError:
        return
    pior_ref, pior_atraso = None, 0
    for ref in refs:
        try:
            r = subprocess.run(
                ["git", "-C", str(raiz), "rev-list", "--count", f"HEAD..{ref}"],
                capture_output=True, text=True,
            )
        except OSError:
            continue
        if r.returncode != 0:
            continue
        try:
            atraso = int(r.stdout.strip())
        except ValueError:
            continue
        if atraso > pior_atraso:
            pior_ref, pior_atraso = ref, atraso
    if not pior_ref or pior_atraso <= 0:
        return
    extra = ""
    if not (Path(raiz) / ".claude" / "plan-profile.md").is_file():
        rp = subprocess.run(
            ["git", "-C", str(raiz), "cat-file", "-e", f"{pior_ref}:.claude/plan-profile.md"],
            capture_output=True, text=True,
        )
        if rp.returncode == 0:
            extra = f"; `.claude/plan-profile.md` existe em `{pior_ref}` e está ausente neste checkout"
    rel.add(
        "checkout-atrasado",
        0,
        f"checkout está {pior_atraso} commit(s) atrás de `{pior_ref}`{extra} — atualize a base ou trabalhe em worktree limpa de `{pior_ref}` (ou passe --allow-behind)",
    )


def lint(caminho, spec_arg, raiz, termos, *, check_dirty_flag=False, no_project_lint=False, allow_behind=False):
    plano = Plano(caminho.read_text(encoding="utf-8", errors="replace"))
    rel, repo = Relatorio(), Repo(raiz)

    if not allow_behind:
        check_checkout_atrasado(raiz, rel)

    perfil, err_perfil = ler_perfil(raiz)
    if err_perfil:
        rel.add("project-lint", 0, err_perfil)
    termos_todos = list(dict.fromkeys([*termos, *_lista_str(perfil.get("retired_terms"))]))
    ignore_paths = _lista_str(perfil.get("ignore_paths"))
    required_sections = _lista_str(perfil.get("required_sections"))

    spec_info = None
    texto_spec = ""
    ref = spec_arg or cabecalho_spec(plano)
    if ref is None:
        sev = AVISO if plano.escala() == "minima" else ERRO
        rel.add("spec-nao-encontrada", 0,
                "sem --spec e sem cabeçalho **Spec:**: FR não conferidos", severidade=sev)
    else:
        sp = resolve_spec(ref, caminho.parent, raiz)
        if sp is None:
            rel.add("spec-nao-encontrada", 0, f"spec não encontrada: {ref}", severidade=ERRO)
        else:
            spec_info = str(sp)
            texto_spec = ler_spec(sp)
            check_fr(plano, texto_spec, rel)

    visual = "\n".join(line for n, line in enumerate(plano.linhas, 1) if n not in plano.cercado)
    if re.search(r"(?im)^Fidelidade visual:|\[Mapa visual\]\(|protótipo aprovado|referência visual aprovada", visual + "\n" + texto_spec):
        try:
            runpy.run_path(str(Path(__file__).with_name("visual_review.py")))["decision"](visual)
        except ValueError as exc:
            rel.add("fidelidade-visual", 0, str(exc), severidade=ERRO)

    check_excecoes(plano, texto_spec, rel)

    check_tabelas(plano, rel)
    check_afirmacoes(plano, rel)
    own_info = check_ownership(plano, repo, rel, ignore_paths=ignore_paths)
    vistos_linhas = set()
    check_tracado(plano, repo, own_info, rel, vistos_linhas, ignore_paths=ignore_paths)
    check_lido_e_linhas(plano, repo, rel, vistos=vistos_linhas, ignore_paths=ignore_paths)
    arquivos_tarefas = check_tarefas_e_donos(plano, repo, own_info, rel)
    check_s0_e_modelos(plano, rel)
    check_frase_aprovacao_gate(plano, rel)
    check_prototipo_no_plano(plano, own_info, rel)
    check_registro_ciclo(plano, rel)
    check_comandos(plano, repo, own_info["planejados"], rel, ignore_paths=ignore_paths)
    check_placeholders(plano, rel)
    check_termos(plano, termos_todos, rel)
    if required_sections:
        check_secoes_perfil(plano, required_sections, rel)
    if check_dirty_flag:
        check_dirty(raiz, own_info, arquivos_tarefas, rel)
    if not no_project_lint and perfil.get("project_lint"):
        check_project_lint(perfil["project_lint"], caminho, spec_info, raiz, rel)

    return rel, spec_info


def git_topo(pasta):
    try:
        r = subprocess.run(["git", "-C", str(pasta), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
    except OSError:
        return None
    return Path(r.stdout.strip()) if r.returncode == 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(description="pré-voo mecânico de um plano do power-plans")
    ap.add_argument("plano", help="arquivo .md do plano, ou pasta com plan.md")
    ap.add_argument("--spec", help="spec (senão, o cabeçalho **Spec:** do plano)")
    ap.add_argument("--root", help="raiz do projeto (padrão: raiz git do plano; sem git, a pasta atual)")
    ap.add_argument("--retired", default="", help="termos aposentados, separados por vírgula")
    ap.add_argument("--check-dirty", action="store_true",
                    help="reprova se git status tiver arquivo sujo que intersecta Ownership §3 ou Arquivos §5")
    ap.add_argument("--no-project-lint", action="store_true",
                    help="não executa o gancho project_lint de .claude/plan-profile.md")
    ap.add_argument("--allow-behind", action="store_true",
                    help="ignora checagem de checkout atrás da ref remota local")
    ap.add_argument("--json", action="store_true", help="saída estruturada")
    a = ap.parse_args(argv)

    caminho = Path(a.plano)
    if caminho.is_dir():
        caminho = caminho / "plan.md"
    if not caminho.is_file():
        print(f"plan-lint: plano não encontrado: {a.plano}", file=sys.stderr)
        return 2
    caminho = caminho.resolve()
    raiz = Path(a.root).resolve() if a.root else (git_topo(caminho.parent) or Path.cwd())
    if not raiz.is_dir():
        print(f"plan-lint: raiz não é pasta: {raiz}", file=sys.stderr)
        return 2
    termos = [t.strip() for t in a.retired.split(",") if t.strip()]
    if a.spec and resolve_spec(a.spec, caminho.parent, raiz) is None:
        # --spec é a invocação escolhida: spec que não existe é erro de uso, não aviso.
        print(f"plan-lint: --spec não encontrado: {a.spec}", file=sys.stderr)
        return 2

    rel, spec_info = lint(
        caminho,
        a.spec,
        raiz,
        termos,
        check_dirty_flag=a.check_dirty,
        no_project_lint=a.no_project_lint,
        allow_behind=a.allow_behind,
    )
    erros = sum(1 for x in rel.achados if x["severidade"] == ERRO)
    if a.json:
        saida = {"plano": a.plano, "raiz": str(raiz), "spec": spec_info,
                 "erros": erros, "avisos": len(rel.achados) - erros,
                 "por_checagem": rel.por_checagem(), "comandos_nao_conferidos": rel.nao_conferidos,
                 "achados": rel.achados}
        print(json.dumps(saida, ensure_ascii=False, indent=2))
    else:
        print(formata(rel, a.plano))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
