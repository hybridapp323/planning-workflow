#!/usr/bin/env python3
"""spec-lint: verificação mecânica de uma spec do spec-interview.

Confere só o que se confere sem julgar o desenho: placeholders e termos vagos
fora de código, FR-n sem cenário executável, SC-n sem número/métrica,
[LIDO: arquivo:linha] inexistente ou fora do arquivo, spec com interface sem
condição explícita em §8.3, decisão marcada "assumida por mim" com impacto
visível/dado/custo, ausência de menção à convivência/legado/rollout, termos
aposentados e perfil do projeto (.claude/plan-profile.md + spec_lint).

Uso: spec-lint.py <spec.md> [--root RAIZ] [--retired termo1,termo2]
                  [--strict-convivencia] [--no-project-lint] [--json]
Saída: 0 sem erro, 1 com erro, 2 uso ou spec ilegível.
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
from pathlib import Path

ERRO = "erro"
AVISO = "aviso"

SEVERIDADE = {
    "placeholder": ERRO,
    "fr-sem-cenario": ERRO,
    "sc-sem-numero": ERRO,
    "caminho-inexistente": ERRO,
    "caminho-ambiguo": AVISO,
    "linha-fora-do-arquivo": ERRO,
    "tela-sem-referencia-8-3": ERRO,
    "prototipo-adiado": ERRO,
    "decisao-produto-assumida": AVISO,
    "matriz-convivencia-ausente": AVISO,
    "termo-aposentado": ERRO,
    "checkout-atrasado": ERRO,
    "project-lint": ERRO,
}

CERCA_RE = re.compile(r"^\s*(```|~~~)\s*([A-Za-z0-9_+-]*)")
TITULO_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
FR_TITULO_RE = re.compile(r"^(?:\*\*|`)?(FR-\d+[a-z]?)(?:\*\*|`)?\b")
SC_ID_RE = re.compile(r"^(?:[-*]\s+)?(?:\*\*|`)?(SC-\d+[a-z]?)(?:\*\*|`)?\b")
CRASE_RE = re.compile(r"`([^`]+)`")
LIDO_RE = re.compile(r"\[LIDO:\s*([^\]]*)\]")
LINHA_RE = re.compile(r"^(.+?)(?::(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*))?$")
EXT_RE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,9}$")
IGNORAR = {".git", "node_modules", ".venv", "__pycache__"}
PROJECT_LINT_TIMEOUT = 30

PLACEHOLDER_REGRAS = [
    (re.compile(r"\bTBD\b"), "TBD"),
    (re.compile(r"\bTODO\b"), "TODO"),
    (re.compile(r"\bFIXME\b"), "FIXME"),
    (re.compile(r"\ba definir\b", re.IGNORECASE), "'a definir'"),
    (re.compile(r"(?<!\w)etc\.(?!\w)", re.IGNORECASE), "'etc.'"),
    (re.compile(r"\be afins\b", re.IGNORECASE), "'e afins'"),
    (re.compile(r"\bprovavelmente\b", re.IGNORECASE), "'provavelmente'"),
    (re.compile(r"\balgo como\b", re.IGNORECASE), "'algo como'"),
]
META_PLACEHOLDER_RE = re.compile(
    r"\b(?:placeholder|placeholders|proibid[oa]s?|n[aã]o\s+usar|evitar|sem\s+termos?\s+vagos?|termo\s+vago|marcador(?:es)?\s+de\s+lacuna)\b",
    re.IGNORECASE,
)

UI_SINAL_RE = re.compile(
    r"\b(?:tela|telas|interface|bot[aã]o|bot[oõ]es|modal|modais|drawer|dialog|p[aá]gina|p[aá]ginas|"
    r"prot[oó]tipo|formul[aá]rio|formul[aá]rios|badge|selo|selos|toast|banner|sidebar|navbar|"
    r"folha\s+(?:de|alta|compacta|nativa)|aba\s+[A-ZÁÉÍÓÚÂÊÔÃÕ]|componente\s+visual|cards?\b|"
    r"rota\s+(?:web|do\s+app|de\s+tela|`/)|rotas?\s+(?:antigas?|legadas?|`/))\b",
    re.IGNORECASE,
)
UI_NEGACAO_RE = re.compile(
    r"\b(?:sem\s+(?:tela|telas|interface|mudan[cç]a\s+visual|impacto\s+(?:na\s+ux|visual)|altera[cç][aã]o\s+(?:de\s+|na\s+)?(?:tela|interface|visual))|"
    r"n[aã]o\s+(?:altera|muda|cria|afeta|toca|h[aá]|tem|inclui)\s+(?:nenhuma\s+|a\s+)?(?:tela|interface|visual|ui|ux|p[aá]gina|bot[aã]o|modal)|"
    r"n[aã]o\s+se\s+aplica|sem\s+interface\s+afetada|apenas\s+back-?end|somente\s+back-?end)\b",
    re.IGNORECASE,
)
REF_VISUAL_CONDICOES_RE = re.compile(
    r"(?:prot[oó]tipo|refer[eê]ncia(?:\s+visual)?)\s+(?:[^.\n]{0,30}\s+)?(?:aprovad[oa]|exercitad[oa])"
    r"|aprovad[oa]\s+e\s+exercitad[oa]"
    r"|exercitad[oa]\s+pel[oa]\s+(?:usu[aá]rio|dono)"
    r"|decis[oõ]es\s+visuais\s+fechadas"
    r"|(?:refer[eê]ncia(?:\s+visual)?|prot[oó]tipo)\s+(?:\([^)]*\)\s*)?dispensad[oa]"
    r"|dispensad[oa]\s+pel[oa]\s+(?:usu[aá]rio|dono)"
    r"|dispensa\s+(?:escrita|expl[ií]cita|de\s+prot[oó]tipo|de\s+refer[eê]ncia)",
    re.IGNORECASE,
)
META_PROTOTIPO_RE = re.compile(
    r"\b(?:nenhum\s+prot[oó]tipo|proibid[oa]s?|n[aã]o\s+(?:vai|pode|deve|adiar|fica|entrar|delegar|levar)|"
    r"nunca\s+(?:adie|adiar|vai|fica|delegue|empurre))\b",
    re.IGNORECASE,
)
PROTOTIPO_ADIADO_RE = re.compile(
    r"(?:"
    r"prot[oó]tipo\b[^.\n]{0,80}\b(?:ser[aá]|ficar[aá]|fica|vai|entrar[aá]|criad[oa]|constru[ií]d[oa]|desenhad[oa]|feito|aprovad[oa]|enviad[oa]|entregue)\b[^.\n]{0,60}\b(?:no\s+plano|na\s+execu[cç][aã]o|durante\s+a\s+execu[cç][aã]o|na\s+onda|na\s+tarefa|em\s+T\d+|na\s+implementa[cç][aã]o|ap[oó]s\s+a\s+spec|antes\s+de\s+T\d+)"
    r"|prot[oó]tipo\b[^.\n]{0,40}\b(?:pendente|a\s+criar|a\s+fazer|a\s+construir|a\s+desenhar|a\s+aprovar|ainda\s+n[aã]o\s+(?:criado|aprovado))"
    r"|condicionad[oa]s?\s+[àa]\s+(?:aprova[cç][aã]o|cria[cç][aã]o|valida[cç][aã]o)\s+d[eo]\s+prot[oó]tipo"
    r"|prot[oó]tipo\b[^.\n]{0,160}\baprovad[oa]\s+pel[oa]\s+(?:usu[aá]rio|dono)[^.\n]{0,60}\bantes\s+de\s+(?:qualquer\s+edi[cç][aã]o|editar|tocar|alterar|implementar|construir|codar)"
    r"|(?:criar|construir|desenhar|montar|aprovar|validar)\s+(?:o\s+|um\s+)?prot[oó]tipo\b[^.\n]{0,60}\b(?:no\s+plano|na\s+execu[cç][aã]o|durante\s+a\s+execu[cç][aã]o|na\s+onda|na\s+tarefa|em\s+T\d+|antes\s+da\s+tarefa|antes\s+de\s+T\d+|antes\s+de\s+(?:qualquer\s+edi[cç][aã]o|editar|tocar|implementar))"
    r"|(?:aprova[cç][aã]o|aval)\s+(?:d[eo]\s+|n[eo]\s+|d[eo]\s+(?:usu[aá]rio|dono)\s+(?:em|n[eo]|d[eo])\s+)?prot[oó]tipo\b[^.\n]{0,80}\b(?:no\s+plano|na\s+execu[cç][aã]o|durante\s+a\s+execu[cç][aã]o|na\s+onda|na\s+tarefa|em\s+T\d+|bloqueia\s+T\d+|antes\s+de\s+T\d+|antes\s+de\s+(?:qualquer\s+edi[cç][aã]o|editar|tocar|alterar|implementar))"
    r")",
    re.IGNORECASE,
)
IMPACTO_PRODUTO_RE = re.compile(
    r"\b(?:tela|telas|bot[aã]o|modal|mensagem|mensagens|texto|copy|notifica[cç][aã]o|push|e-?mail|"
    r"aviso|exibe|mostra|esconde|oculta|remove|fluxo|idioma|layout|cor|badge|selo|alerta|"
    r"dado|dados|tabela|coluna|migra[cç][aã]o|apaga|deleta|exclui|expira|reten[cç][aã]o|"
    r"permiss[aã]o|permiss[oõ]es|acesso|papel|role|bloquei\w*|privacidade|retrocompat\w*|legado|hist[oó]rico|"
    r"custo|pre[cç]o|valor|cobran[cç]a|fatura|plano|limite|teto|quota|cota|or[cç]amento|"
    r"token|tokens|modelo|llm|taxa|prazo|janela|dias|horas|minutos|segundos)\b",
    re.IGNORECASE,
)
CONVIVENCIA_RE = re.compile(
    r"\b(?:conviv[eê]ncia|convivem|conviver|legado|legados|legadas|retrocompat\w*|rollout|"
    r"zero\s+downtime|ordem\s+de\s+deploy|janela\s+de\s+transi[cç][aã]o|transi[cç][aã]o|"
    r"app\s+antigo|vers[aã]o\s+anterior|compatibilidade\s+de\s+rotas?|rotas?\s+antigas?|"
    r"feature\s+flag|chave\s+ligada|chave\s+desligada|sem\s+estado\s+anterior|"
    r"n[aã]o\s+h[aá]\s+estado\s+anterior|migra[cç][aã]o\s+de\s+dados?|dados?\s+existentes?)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------- YAML mínimo (stdlib)

class YamlError(Exception):
    def __init__(self, msg, linha=1):
        super().__init__(msg)
        self.msg = msg
        self.linha = linha


def _strip_yaml_comment(s):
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
        inner, out, i = s[1:-1], [], 0
        while i < len(inner):
            if inner[i] == "\\" and i + 1 < len(inner):
                nxt = inner[i + 1]
                out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt, nxt))
                i += 2
            else:
                if inner[i] == '"':
                    raise YamlError(f"aspas duplas inesperadas: {s}", linha)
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
    if quote or depth != 0:
        raise YamlError("coleção ou aspas não fechadas", linha)
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def _find_key_colon(s):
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
            raise YamlError(f"mapa inline não fechado: {s}", linha)
        inner = s[1:-1].strip()
        if not inner:
            return {}
        out = {}
        for part in _split_flow_items(inner, linha):
            idx = _find_key_colon(part)
            if idx < 0:
                raise YamlError(f"entrada sem ':' em mapa inline: {part}", linha)
            k = str(_parse_scalar(part[:idx], linha))
            v_raw = part[idx + 1:].strip()
            out[k] = _parse_inline_value(v_raw, linha) if v_raw else None
        return out
    if s[0] == "[":
        if not s.endswith("]"):
            raise YamlError(f"lista inline não fechada: {s}", linha)
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_inline_value(p, linha) for p in _split_flow_items(inner, linha)]
    return _parse_scalar(s, linha)


def parse_yaml_simples(texto):
    tokens = []
    for idx, ln in enumerate(texto.splitlines(), 1):
        if "\t" in ln[: len(ln) - len(ln.lstrip(" \t"))]:
            raise YamlError("tabulação na indentação não permitida", idx)
        limpa = _strip_yaml_comment(ln)
        if not limpa.strip():
            continue
        indent = len(limpa) - len(limpa.lstrip(" "))
        tokens.append((idx, indent, limpa.strip()))
    if not tokens:
        return {}

    def parse_block(pos, min_indent):
        _, indent, content = tokens[pos]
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
            cidx = _find_key_colon(content)
            if cidx < 0:
                raise YamlError(f"linha sem ':' em mapa YAML: {content}", linha)
            k = str(_parse_scalar(content[:cidx], linha))
            if k in out:
                raise YamlError(f"chave duplicada '{k}'", linha)
            v_raw = content[cidx + 1:].strip()
            pos += 1
            if v_raw:
                out[k] = _parse_inline_value(v_raw, linha)
            else:
                if pos < len(tokens):
                    _, nxt_ind, nxt_content = tokens[pos]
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
        raise YamlError(f"conteúdo inesperado: {tokens[pos][2]}", tokens[pos][0])
    return res


def ler_perfil(raiz):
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


# ---------------------------------------------------------------- texto, tabelas e repo

def split_row(linha):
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


class Spec:
    def __init__(self, texto):
        self.linhas = texto.splitlines()
        self.cercado = set()
        self.titulos = []      # (n, nivel, titulo, h2)
        self.tabelas = []      # dict(n, fim, cab, linhas=[(n, cels)], h2, h3)
        self.h2_linha = {}
        self.h3_linha = {}
        self._varre()

    def _varre(self):
        h2, h3, em_cerca, i, total = "", "", False, 0, len(self.linhas)
        while i < total:
            n, ln = i + 1, self.linhas[i]
            self.h2_linha[n] = h2
            self.h3_linha[n] = h3
            if CERCA_RE.match(ln):
                em_cerca = not em_cerca
                self.cercado.add(n)
                i += 1
                continue
            if em_cerca:
                self.cercado.add(n)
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
                self.tabelas.append({"n": n, "fim": j, "cab": cab, "linhas": linhas, "h2": h2, "h3": h3})
                i = j
                continue
            i += 1

    def prosa(self):
        return [(n, ln) for n, ln in enumerate(self.linhas, 1) if n not in self.cercado]

    def bloco_secao(self, idx_titulo):
        """Devolve [(n, ln)] do título em `self.titulos[idx_titulo]` até o próximo título de nível <= dele."""
        n, nivel, _, _ = self.titulos[idx_titulo]
        fim = len(self.linhas)
        for n2, nivel2, _, _ in self.titulos[idx_titulo + 1:]:
            if nivel2 <= nivel:
                fim = n2 - 1
                break
        return [(x, self.linhas[x - 1]) for x in range(n, fim + 1) if x not in self.cercado]


def parse_ref(token):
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


def _git_arquivos(raiz):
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
        norm = posixpath.normpath(rel)
        if norm in (".", "") or norm.startswith(".."):
            return [], False
        if self.existe(norm):
            return [norm], True
        if base:
            cand = posixpath.normpath(posixpath.join(base, norm))
            if not cand.startswith("..") and self.existe(cand):
                return [cand], True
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


# ---------------------------------------------------------------- relatório

class Relatorio:
    def __init__(self):
        self.achados = []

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
    return "\n".join(linhas)


# ---------------------------------------------------------------- checagens

def check_placeholders(spec, rel):
    """1. Placeholders e termos vagos fora de blocos de código e fora de regras que citam o padrão."""
    for n, ln in spec.prosa():
        if META_PLACEHOLDER_RE.search(ln):
            continue
        sem_crase = CRASE_RE.sub("", ln)
        for rx, rotulo in PLACEHOLDER_REGRAS:
            if rx.search(sem_crase):
                rel.add("placeholder", n, f"termo vago ou placeholder {rotulo}")


def _tabela_eh_casos(tab):
    if not tab["linhas"]:
        return False
    cab = [c.lower() for c in tab["cab"]]
    tem_entrada = any(
        re.search(r"entrada|caso|cen[aá]rio|passo|condi[cç][aã]o|a[cç][aã]o|input|estado|situa[cç][aã]o|gatilho|fala|evento", c)
        for c in cab
    )
    tem_esperado = any(
        re.search(r"esperad|resultado|sa[ií]da|efeito|comportamento|output|conta\s+como|o\s+que\s+acontece|decis[aã]o|resposta|valor|regra", c)
        for c in cab
    )
    return tem_entrada and tem_esperado


def check_fr_cenarios(spec, rel):
    """2. Todo FR-n precisa de cenário Dado/Quando/Então, Given/When/Then ou tabela de casos."""
    for idx, (n, nivel, titulo, h2) in enumerate(spec.titulos):
        m = FR_TITULO_RE.match(titulo)
        if not m:
            continue
        fid = m.group(1)
        if re.search(r"\bremov", titulo, re.IGNORECASE):
            continue
        bloco = spec.bloco_secao(idx)
        corpo = "\n".join(ln for _, ln in bloco[1:])
        if re.match(r"^\s*\*?remov", corpo, re.IGNORECASE):
            continue
        tem_pt = re.search(r"\bdado\b", corpo, re.IGNORECASE) and re.search(r"\b(?:quando|ent[aã]o)\b", corpo, re.IGNORECASE)
        tem_en = re.search(r"\bgiven\b", corpo, re.IGNORECASE) and re.search(r"\b(?:when|then)\b", corpo, re.IGNORECASE)
        ini_b, fim_b = n, (bloco[-1][0] if bloco else n)
        tem_tab = any(
            ini_b <= tab["n"] <= fim_b and _tabela_eh_casos(tab)
            for tab in spec.tabelas
        )
        if not (tem_pt or tem_en or tem_tab):
            rel.add("fr-sem-cenario", n,
                    f"{fid} sem cenário executável (Dado/Quando/Então, Given/When/Then ou tabela de casos)")


def _tem_numero_metrica(texto):
    # Remove referências de IDs/seções (SC-1, FR-2, D3, §4.1) para não mascarar falta de métrica.
    limpo = re.sub(r"§\s*\d+(?:\.\d+)*", "", texto)
    limpo = re.sub(r"(?<![A-Za-z0-9])(?:SC|FR|D|T|C|S|W)-?\d+[a-z]?(?![A-Za-z0-9])", "", limpo)
    return re.search(r"\d+", limpo) is not None


def check_sc_numeros(spec, rel):
    """3. Todo SC-n precisa conter número, percentual ou métrica verificável."""
    vistos = set()
    # Em tabelas de critérios de sucesso (considera Critério e Como se mede/Meta/Alvo; exclui ID e Baseline).
    for tab in spec.tabelas:
        cab = [c.lower() for c in tab["cab"]]
        id_idx = next((i for i, c in enumerate(cab) if re.fullmatch(r"id|#|sc", c)), 0)
        crit_idx = next((i for i, c in enumerate(cab) if re.search(r"crit[eé]rio|m[eé]trica|alvo|meta", c)), None)
        base_idxs = {i for i, c in enumerate(cab) if "baseline" in c}
        for n, cels in tab["linhas"]:
            if len(cels) <= id_idx:
                continue
            m = SC_ID_RE.match(cels[id_idx].strip())
            if not m:
                continue
            sc_id = m.group(1)
            vistos.add((n, sc_id))
            texto_alvo = " ".join(
                c for i, c in enumerate(cels) if i != id_idx and i not in base_idxs
            )
            resumo_crit = cels[crit_idx] if (crit_idx is not None and crit_idx < len(cels)) else texto_alvo
            if not _tem_numero_metrica(texto_alvo):
                rel.add("sc-sem-numero", n, f"{sc_id} sem número, percentual ou métrica: «{resumo_crit[:80]}»")

    # Em headings ou bullets fora de tabela
    for n, ln in spec.prosa():
        if ln.lstrip().startswith("|"):
            continue
        s = re.sub(r"^#{1,6}\s+", "", ln).strip()
        m = SC_ID_RE.match(s)
        if not m:
            continue
        sc_id = m.group(1)
        if (n, sc_id) in vistos:
            continue
        resto = s[m.end():].strip()
        if not resto:
            continue
        if not _tem_numero_metrica(resto):
            rel.add("sc-sem-numero", n, f"{sc_id} sem número, percentual ou métrica: «{resto[:80]}»")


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


def check_lido(spec, repo, rel, ignore_paths=()):
    """4. Confere todo `[LIDO: arquivo:linha]` contra o repositório."""
    vistos = set()
    for n, ln in spec.prosa():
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


def _secao_ignora_ui(h2):
    hl = h2.lower()
    return any(k in hl for k in ("como ler", "fora de escopo", "alternativas descartadas", "estado anterior"))


def check_tela_referencia_8_3(spec, rel):
    """5. Spec com interface afetada exige condição explícita de referência visual em §8.3."""
    # Localiza seção §8.3 (ou seção de referência visual).
    sec_83_idx = None
    for idx, (n, nivel, titulo, h2) in enumerate(spec.titulos):
        if re.search(r"8\.3\b|refer[eê]ncia.*visual|comportamento\s+visual", titulo, re.IGNORECASE):
            sec_83_idx = idx
            break

    texto_83 = ""
    linha_83 = 0
    if sec_83_idx is not None:
        linha_83 = spec.titulos[sec_83_idx][0]
        bloco_83 = spec.bloco_secao(sec_83_idx)
        texto_83 = "\n".join(ln for _, ln in bloco_83)
        if REF_VISUAL_CONDICOES_RE.search(texto_83):
            return  # já tem condição explícita válida

    # Verifica se há menção positiva a interface em requisitos/design/problema.
    linha_ui = None
    for n, ln in spec.prosa():
        h2 = spec.h2_linha.get(n, "")
        h3 = spec.h3_linha.get(n, "")
        if _secao_ignora_ui(h2):
            continue
        if re.search(r"8\.3\b|refer[eê]ncia.*visual|comportamento\s+visual", h3, re.IGNORECASE):
            continue
        if UI_NEGACAO_RE.search(ln):
            continue
        if UI_SINAL_RE.search(ln):
            linha_ui = n
            break

    if linha_ui is None:
        return  # spec sem interface afetada

    # Se §8.3 existe e diz explicitamente "não se aplica" mas há menção de UI em §4/§8, ainda verifica:
    # só isenta se a menção não estava em Requisitos (§4).
    if sec_83_idx is not None and re.search(r"n[aã]o\s+se\s+aplica|sem\s+interface\s+afetada", texto_83, re.IGNORECASE):
        tem_ui_em_req = False
        for n, ln in spec.prosa():
            h2 = spec.h2_linha.get(n, "")
            if not (re.match(r"4(\.\d+)?\b", h2) or "requisito" in h2.lower()):
                continue
            if UI_NEGACAO_RE.search(ln):
                continue
            if UI_SINAL_RE.search(ln):
                tem_ui_em_req = True
                break
        if not tem_ui_em_req:
            return

    if sec_83_idx is None:
        rel.add("tela-sem-referencia-8-3", linha_ui,
                "spec menciona interface/tela sem seção §8.3 declarando referência visual (aprovada/exercitada, decisões visuais fechadas ou dispensa escrita)")
    else:
        rel.add("tela-sem-referencia-8-3", linha_83,
                "seção §8.3 sem nenhuma das 3 condições explícitas (referência aprovada/exercitada, decisões visuais fechadas ou dispensa escrita)")


def check_prototipo_adiado(spec, rel):
    """5b. Nenhum protótipo pode ser adiado para criação ou aprovação no plano/execução."""
    for n, ln in spec.prosa():
        h2 = spec.h2_linha.get(n, "")
        if _secao_ignora_ui(h2):
            continue
        if META_PROTOTIPO_RE.search(ln):
            continue
        sem_crase = CRASE_RE.sub("", ln)
        if PROTOTIPO_ADIADO_RE.search(sem_crase):
            rel.add(
                "prototipo-adiado",
                n,
                "spec adia criação ou aprovação de protótipo para o plano/execução: protótipo deve ser aprovado ainda na spec-interview",
            )


def check_decisoes_assumidas(spec, rel):
    """6. Sinaliza decisões 'assumida por mim' com impacto visível, de dado ou de custo."""
    for tab in spec.tabelas:
        cab = [c.lower() for c in tab["cab"]]
        dec_idx = next((i for i, c in enumerate(cab) if "decis" in c), None)
        aut_idx = next((i for i, c in enumerate(cab) if "autoria" in c or "autor" in c or "decidido por" in c), None)
        if dec_idx is None or aut_idx is None:
            continue
        id_idx = next((i for i, c in enumerate(cab) if re.fullmatch(r"#|id", c)), None)
        for n, cels in tab["linhas"]:
            if len(cels) <= max(dec_idx, aut_idx):
                continue
            autoria = cels[aut_idx]
            if not re.search(r"\bassumid[ao]\b", autoria, re.IGNORECASE):
                continue
            texto_dec = cels[dec_idx]
            m = IMPACTO_PRODUTO_RE.search(texto_dec)
            if m:
                did = cels[id_idx] if (id_idx is not None and id_idx < len(cels)) else f"linha {n}"
                rel.add("decisao-produto-assumida", n,
                        f"decisão {did} marcada '{autoria}' menciona impacto de produto/dado/custo ('{m.group(0)}'): revisar com o usuário")


def check_convivencia(spec, rel, strict=False):
    """7. Verifica menção explícita à convivência/legado/rollout/rotas ou 'não se aplica'."""
    sev = ERRO if strict else AVISO
    # Se há seção explícita de Estado anterior / Convivência com conteúdo não vazio, ok.
    for idx, (n, nivel, titulo, h2) in enumerate(spec.titulos):
        if re.search(r"estado\s+anterior|conviv[eê]ncia|legado|rollout|retrocompat|transi[cç][aã]o", titulo, re.IGNORECASE):
            bloco = spec.bloco_secao(idx)
            corpo = "\n".join(ln.strip() for _, ln in bloco[1:] if ln.strip())
            if corpo:
                return

    # Caso contrário, procura menção explícita em prosa (fora de §0 "Como ler").
    for n, ln in spec.prosa():
        h2 = spec.h2_linha.get(n, "")
        if "como ler" in h2.lower():
            continue
        if CONVIVENCIA_RE.search(ln):
            return
        if re.search(r"n[aã]o\s+se\s+aplica", ln, re.IGNORECASE) and re.search(
            r"estado\s+anterior|conviv|legado|rollout|migra|rota", ln, re.IGNORECASE
        ):
            return

    rel.add("matriz-convivencia-ausente", 0,
            "spec sem seção de estado anterior nem menção explícita a convivência/legado/rollout/rotas (ou 'não se aplica')",
            severidade=sev)


def check_termos(spec, termos, rel):
    for t in termos:
        rx = re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", re.IGNORECASE)
        for n, ln in enumerate(spec.linhas, 1):
            k = len(rx.findall(ln))
            if k:
                rel.add("termo-aposentado", n, f"'{t}' aparece {k}x")


def check_spec_lint_hook(cmd_spec, caminho, raiz, rel):
    if isinstance(cmd_spec, list):
        partes = [str(x) for x in cmd_spec if str(x)]
    elif isinstance(cmd_spec, str) and cmd_spec.strip():
        try:
            partes = shlex.split(cmd_spec)
        except ValueError as exc:
            rel.add("project-lint", 0, f"comando spec_lint malformado: {exc}")
            return
    else:
        return
    if not partes:
        return
    argv = [*partes, "--spec", str(caminho), "--root", str(raiz)]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, cwd=str(raiz), timeout=PROJECT_LINT_TIMEOUT)
    except FileNotFoundError:
        rel.add("project-lint", 0, f"comando spec_lint não encontrado: {partes[0]}")
        return
    except subprocess.TimeoutExpired:
        rel.add("project-lint", 0, f"spec_lint excedeu timeout de {PROJECT_LINT_TIMEOUT}s: {cmd_spec}")
        return
    except OSError as exc:
        rel.add("project-lint", 0, f"erro ao executar spec_lint ({cmd_spec}): {exc}")
        return
    if r.returncode != 0:
        linhas = [ln.strip() for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.strip()]
        if not linhas:
            rel.add("project-lint", 0, f"spec_lint falhou com código {r.returncode}")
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


def lint(caminho, raiz, termos, *, strict_convivencia=False, no_project_lint=False, allow_behind=False):
    spec = Spec(caminho.read_text(encoding="utf-8", errors="replace"))
    rel, repo = Relatorio(), Repo(raiz)

    if not allow_behind:
        check_checkout_atrasado(raiz, rel)

    perfil, err_perfil = ler_perfil(raiz)
    if err_perfil:
        rel.add("project-lint", 0, err_perfil)
    termos_todos = list(dict.fromkeys([*termos, *_lista_str(perfil.get("retired_terms"))]))
    ignore_paths = _lista_str(perfil.get("ignore_paths"))
    strict_conv = strict_convivencia or bool(perfil.get("strict_convivencia"))

    check_placeholders(spec, rel)
    check_fr_cenarios(spec, rel)
    check_sc_numeros(spec, rel)
    check_lido(spec, repo, rel, ignore_paths=ignore_paths)
    check_tela_referencia_8_3(spec, rel)
    check_prototipo_adiado(spec, rel)
    check_decisoes_assumidas(spec, rel)
    check_convivencia(spec, rel, strict=strict_conv)
    check_termos(spec, termos_todos, rel)

    if not no_project_lint and perfil.get("spec_lint"):
        check_spec_lint_hook(perfil["spec_lint"], caminho, raiz, rel)

    return rel


def git_topo(pasta):
    try:
        r = subprocess.run(["git", "-C", str(pasta), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
    except OSError:
        return None
    return Path(r.stdout.strip()) if r.returncode == 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(description="verificação mecânica de uma spec do spec-interview")
    ap.add_argument("spec", help="arquivo .md da spec")
    ap.add_argument("--root", help="raiz do projeto (padrão: raiz git da spec; sem git, a pasta atual)")
    ap.add_argument("--retired", default="", help="termos aposentados, separados por vírgula")
    ap.add_argument("--strict-convivencia", action="store_true",
                    help="eleva matriz-convivencia-ausente para erro")
    ap.add_argument("--no-project-lint", action="store_true",
                    help="não executa o gancho spec_lint de .claude/plan-profile.md")
    ap.add_argument("--allow-behind", action="store_true",
                    help="ignora checagem de checkout atrás da ref remota local")
    ap.add_argument("--json", action="store_true", help="saída estruturada")
    a = ap.parse_args(argv)

    caminho = Path(a.spec)
    if not caminho.is_file():
        print(f"spec-lint: spec não encontrada: {a.spec}", file=sys.stderr)
        return 2
    caminho = caminho.resolve()
    raiz = Path(a.root).resolve() if a.root else (git_topo(caminho.parent) or Path.cwd())
    if not raiz.is_dir():
        print(f"spec-lint: raiz não é pasta: {raiz}", file=sys.stderr)
        return 2
    termos = [t.strip() for t in a.retired.split(",") if t.strip()]

    rel = lint(
        caminho,
        raiz,
        termos,
        strict_convivencia=a.strict_convivencia,
        no_project_lint=a.no_project_lint,
        allow_behind=a.allow_behind,
    )
    erros = sum(1 for x in rel.achados if x["severidade"] == ERRO)
    if a.json:
        saida = {"spec": a.spec, "raiz": str(raiz),
                 "erros": erros, "avisos": len(rel.achados) - erros,
                 "por_checagem": rel.por_checagem(),
                 "achados": rel.achados}
        print(json.dumps(saida, ensure_ascii=False, indent=2))
    else:
        print(formata(rel, a.spec))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
