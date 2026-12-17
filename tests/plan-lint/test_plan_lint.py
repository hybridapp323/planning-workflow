"""Testes do plan-lint.

O caso limpo (fixtures/plano-limpo.md, sobre fixtures/repo) tem que passar sem achado.
Cada teste de defeito injeta UM defeito nele e exige que a checagem certa dispare.
Rodar: python3 -m unittest discover -s tests/plan-lint
   ou: python3 -m unittest discover -s tests -v
Para testar uma cópia alterada do script (prova de que o teste pega a regressão):
PLAN_LINT=<caminho do script> python3 -m unittest discover -s tests/plan-lint
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

AQUI = Path(__file__).resolve().parent
LINT = Path(os.environ.get("PLAN_LINT") or AQUI.parents[1] / "skills/power-plans/scripts/plan-lint.py")
REPO = AQUI / "fixtures" / "repo"
LIMPO = (AQUI / "fixtures" / "plano-limpo.md").read_text(encoding="utf-8")

REGISTRO_VALIDO = """
## Registro do ciclo

```yaml
registro_do_ciclo:
  plugin: abc1234
  escala: completa
  tem_tela: nao
  spec:
    rodadas_de_perguntas: 2
    decisoes_do_usuario: 5
    decisoes_assumidas: 1
    conferencia: {perguntas: 2, de_produto: 0}
    referencia_visual: nao_se_aplica
  plano:
    linhas: 120
    tarefas: 3
    prevoo_lint_erros: 0
    prevoo_verificador_achados: 1
    revisao_externa: nao_solicitada
    bloqueadores: {total: 0, documental: 0, decisao: 0, redesenho: 0, recusados: 0}
  execucao:
    inicio: 2026-11-10
    entregue: nd
    emendas_de_contrato: 0
    escalacoes: {total: 0, que_o_plano_respondia: 0}
    gate: {veredito: sem_gate, achados: 0}
    tela_comparada_com_referencia: nao_se_aplica
    sonda_externa: nao_se_aplica
    tokens: {total: nd, saida: nd}
  depois_de_entregue:
    rodadas_do_usuario: 0
    commits_de_correcao: 0
```
"""


def _carrega_script():
    spec = importlib.util.spec_from_file_location("plan_lint", LINT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PL = _carrega_script()


def sub(texto, antigo, novo):
    """Troca um trecho do plano limpo. Falha se o trecho não existir, para o teste não passar em silêncio."""
    assert antigo in texto, f"trecho não achado no plano limpo: {antigo!r}"
    return texto.replace(antigo, novo)


def rodar(texto, *extra, cwd=None, root=None):
    """Roda o CLI num plano temporário, com a raiz de fixture (ou `root`). Devolve (código, saída JSON)."""
    raiz = Path(root) if root is not None else REPO
    with tempfile.TemporaryDirectory() as tmp:
        plano = Path(tmp) / "plano.md"
        plano.write_text(texto, encoding="utf-8")
        r = subprocess.run([sys.executable, str(LINT), str(plano), "--root", str(raiz), "--json", *extra],
                           capture_output=True, text=True, cwd=cwd)
    if r.returncode not in (0, 1):
        raise AssertionError(f"CLI saiu com {r.returncode}: {r.stderr}")
    return r.returncode, json.loads(r.stdout)


class Asserts(unittest.TestCase):
    def achados(self, d, checagem, sev=None, trecho=None):
        return [a for a in d["achados"]
                if a["checagem"] == checagem
                and (sev is None or a["severidade"] == sev)
                and (trecho is None or trecho in a["mensagem"])]

    def assertAchou(self, d, checagem, sev="erro", trecho=None):
        hits = self.achados(d, checagem, sev, trecho)
        self.assertTrue(hits, f"faltou {sev} {checagem} ({trecho!r}); achados: {d['achados']}")

    def assertSem(self, d, checagem, trecho=None):
        hits = self.achados(d, checagem, None, trecho)
        self.assertFalse(hits, f"não devia haver {checagem} ({trecho!r}): {hits}")


class Unitarios(unittest.TestCase):
    def test_leitura_reutiliza_o_validador_do_plano(self):
        reg, erros = PL.ler_registro_ciclo(REGISTRO_VALIDO)
        self.assertEqual(reg["execucao"]["gate"]["achados"], 0)
        self.assertEqual(erros, [])
        self.assertEqual(PL.ler_registro_ciclo("# Legado"), (None, []))
        for bad in ("veredito: azul", "achados: -1", "achados: 1.5"):
            campo = "veredito: sem_gate" if bad.startswith("veredito") else "achados: 0"
            src = sub(REGISTRO_VALIDO, campo, bad)
            rel = PL.Relatorio()
            PL.check_registro_ciclo(PL.Plano(src), rel)
            self.assertTrue(rel.achados)
            self.assertEqual(PL.ler_registro_ciclo(src)[1], [a["mensagem"] for a in rel.achados])

    def test_pr_aberto_nao_fecha_entrega_e_gate_usa_mapa(self):
        for ok in ("2026-12-01", "2026-12-01T08:00:00-04:00", "nd"):
            self.assertFalse(PL.ler_registro_ciclo(REGISTRO_VALIDO.replace("entregue: nd", "entregue: " + ok))[1])
        for old, new in (("entregue: nd", "entregue: 2026-12-01 (PR aberto)"),
                         ("entregue: nd", "entregue: 2026-02-30"),
                         ("gate: {veredito: sem_gate, achados: 0}", "gate_veredito: passa")):
            _, erros = PL.ler_registro_ciclo(sub(REGISTRO_VALIDO, old, new))
            self.assertTrue(erros, new)

    def test_excecao_desligada_exige_decisao_na_spec_e_conduta_na_falha(self):
        modelo = "| Superfície | Chave desligada | Prova |\n|---|---|---|\n| Fila | {} | T3 |"
        for celula, falha in [
            ("Fluxo anterior", False),
            ("[Exceção D7] mantém consulta. Falha = retomar depois", False),
            ("[Exceção D70] mantém consulta. Falha = retomar depois", True),
            ("[Exceção D7] mantém consulta", True),
            ("[Exceção] mantém consulta. Falha = retomar depois", True),
            ("[Exceção D7] mantém consulta. Falha = pendente", True),
        ]:
            with self.subTest(celula=celula):
                rel = PL.Relatorio()
                PL.check_excecoes(PL.Plano(modelo.format(celula)), "| D7 | Decisão confirmada |", rel)
                self.assertEqual(bool(rel.achados), falha)
        rel = PL.Relatorio()
        outra = modelo.replace("Chave desligada", "Tratamento").format("[Exceção] de cálculo")
        PL.check_excecoes(PL.Plano(outra), "", rel)
        self.assertFalse(rel.achados)
        code, dados = rodar(LIMPO + "\n" + modelo.format("[Exceção D87] mantém consulta"))
        self.assertEqual(code, 1)
        self.assertIn("excecao-sem-decisao", [a["checagem"] for a in dados["achados"]])

    def test_split_row_respeita_crase_e_pipe_escapado(self):
        self.assertEqual(PL.split_row("| a | `x|y` | b |"), ["a", "`x|y`", "b"])
        self.assertEqual(PL.split_row("| a \\| b | c |"), ["a | b", "c"])

    def test_split_row_mantem_celula_vazia_no_fim(self):
        self.assertEqual(PL.split_row("| a | |"), ["a", ""])

    def test_ids_fr_nao_casam_prefixo_e_expandem_barra(self):
        self.assertEqual(PL.ids_fr("FR-10"), ["FR-10"])
        self.assertEqual(PL.ids_fr("cobre FR-1/2 e FR-3a"), ["FR-1", "FR-2", "FR-3a"])
        self.assertNotIn("FR-1", PL.ids_fr("só FR-10 aqui"))

    def test_ids_fr_expande_faixas(self):
        self.assertEqual(PL.ids_fr("FR-8..FR-10"), ["FR-8", "FR-9", "FR-10"])
        self.assertEqual(PL.ids_fr("FR-1–3"), ["FR-1", "FR-2", "FR-3"])

    def test_parse_ref(self):
        self.assertEqual(PL.parse_ref("`x/y.ts:3-5`"), {"caminho": "x/y.ts", "a": 3, "b": 5})
        self.assertIsNone(PL.parse_ref("v1.2"))
        self.assertIsNone(PL.parse_ref("GET/POST"))
        self.assertIsNone(PL.parse_ref("src/*.ts"))
        self.assertIsNone(PL.parse_ref("`.../historico.ts:448-458`"))
        self.assertEqual(PL.parse_ref("docs/fichas/")["caminho"], "docs/fichas")

    def test_frs_da_spec_pula_requisito_removido(self):
        texto = (REPO / "docs/specs/feito/exemplo-design.md").read_text(encoding="utf-8")
        ids, por_titulo = PL.frs_da_spec(texto)
        self.assertEqual(ids, ["FR-1", "FR-2", "FR-10"])
        self.assertTrue(por_titulo)

    def test_repo_resolve_nao_aceita_diretorio_errado_por_basename(self):
        repo = PL.Repo(REPO)
        # alpha.ts existe só em app/functions/motor/_lib/alpha.ts; caminho com barra errada não pode casar.
        achados, exato = repo.resolve("dir/errado/alpha.ts")
        self.assertEqual(achados, [])
        self.assertFalse(exato)
        # Sufixo real de caminho continua casando.
        achados2, exato2 = repo.resolve("_lib/alpha.ts")
        self.assertEqual(achados2, ["app/functions/motor/_lib/alpha.ts"])
        self.assertFalse(exato2)

    def test_yaml_simples_valido_e_comentarios(self):
        txt = (
            "a: 1  # comentario\n"
            "b: \"valor # nao comentario\" # real\n"
            "c:\n"
            "  lista:\n"
            "    - item1\n"
            "    - item2\n"
            "  mapa: {x: 10, y: nd, z: [1, 2]}\n"
            "  vazio: []\n"
        )
        d = PL.parse_yaml_simples(txt)
        self.assertEqual(d["a"], 1)
        self.assertEqual(d["b"], "valor # nao comentario")
        self.assertEqual(d["c"]["lista"], ["item1", "item2"])
        self.assertEqual(d["c"]["mapa"], {"x": 10, "y": "nd", "z": [1, 2]})
        self.assertEqual(d["c"]["vazio"], [])

    def test_yaml_simples_rejeita_malformado(self):
        for ruim in (
            "\ta: 1\n",
            "a: \"nao fechou\n",
            "a: {x: 1, sem_dois_pontos}\n",
            "a: {x: 1\n",
            "linha sem dois pontos\n",
            "a: 1\na: 2\n",
        ):
            with self.assertRaises(PL.YamlError, msg=f"deveria falhar: {ruim!r}"):
                PL.parse_yaml_simples(ruim)


class PlanoLimpo(Asserts):
    def test_plano_limpo_passa_sem_achado(self):
        code, d = rodar(LIMPO)
        self.assertEqual(code, 0, d["achados"])
        self.assertEqual(d["achados"], [])


class Defeitos(Asserts):
    def test_visual_decision(self):
        text = LIMPO + "\nProtótipo aprovado.\n"
        self.assertAchou(rodar(text)[1], "fidelidade-visual")
        self.assertSem(rodar(text + "Fidelidade visual: simples | ajuste de cor")[1], "fidelidade-visual")

    def test_fr_ausente_nao_casa_em_fr10(self):
        code, d = rodar(re.sub(r"\bFR-1\b", "FR-9", LIMPO))
        self.assertEqual(code, 1)
        self.assertAchou(d, "fr-sem-tarefa", trecho="FR-1 da spec")
        self.assertSem(d, "fr-sem-tarefa", trecho="FR-10")

    def test_caminho_inexistente_na_ownership(self):
        texto = sub(LIMPO, "| `app/functions/motor/_lib/alpha.ts` + `_test.ts` | T1 |",
                    "| `app/functions/motor/_lib/alfa.ts` + `_test.ts` | T1 |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "caminho-inexistente", trecho="alfa.ts")
        self.assertAchou(d, "caminho-inexistente", trecho="alfa_test.ts")

    def test_sufixo_de_teste_resolve_contra_o_arquivo_anterior(self):
        code, d = rodar(LIMPO)
        self.assertSem(d, "caminho-inexistente", trecho="_test.ts")

    def test_irmao_de_linha_novo_inexistente(self):
        texto = sub(LIMPO, "(irmão: `_lib/beta.ts`", "(irmão: `_lib/nao-existe.ts`")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "caminho-inexistente", trecho="nao-existe")
        self.assertSem(d, "caminho-inexistente", trecho="gamma")

    def test_nome_nu_em_lista_da_mesma_pasta_conta_como_planejado(self):
        # Lista de NOVO com nome nu (`novo-cmd-2.mjs`) é da pasta do primeiro; o comando que o usa não erra.
        texto = sub(LIMPO, "| NOVO `scripts/novo-cmd.mjs` (irmão: `scripts/run-check.mjs`) | T3 |",
                    "| NOVO `scripts/novo-cmd.mjs`, `novo-cmd-2.mjs` (irmão: `scripts/run-check.mjs`) | T3 |")
        texto = sub(texto, "bash scripts/deploy.sh\n```", "bash scripts/deploy.sh\nnode scripts/novo-cmd-2.mjs\n```")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "comando-inexistente")

    def test_novo_sem_irmao_e_aviso(self):
        texto = sub(LIMPO, "| NOVO `scripts/novo-cmd.mjs` (irmão: `scripts/run-check.mjs`) | T3 |",
                    "| NOVO `scripts/novo-cmd.mjs` | T3 |")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "novo-sem-irmao", sev="aviso")

    def test_lido_inexistente(self):
        code, d = rodar(sub(LIMPO, "[LIDO: src/modulo.ts:4]", "[LIDO: src/nao.ts:4]"))
        self.assertEqual(code, 1)
        self.assertAchou(d, "caminho-inexistente", trecho="src/nao.ts")

    def test_linha_fora_do_arquivo(self):
        texto = sub(LIMPO, "[LIDO: app/functions/motor/_lib/alpha.ts:3-5]",
                    "[LIDO: app/functions/motor/_lib/alpha.ts:3-99]")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "linha-fora-do-arquivo", trecho="linha 99")

    def test_suposto_sem_pare_sustenta_tarefa_e_erro(self):
        code, d = rodar(sub(LIMPO, "Se der diferente, PARE e escale.", "Se der diferente, siga."))
        self.assertEqual(code, 1)
        self.assertAchou(d, "suposto-sustenta-tarefa", trecho="T2")

    def test_suposto_com_escale_conta_como_parada(self):
        code, d = rodar(sub(LIMPO, "Se der diferente, PARE e escale.", "Se der diferente, escale para o responsável."))
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "suposto-sustenta-tarefa")

    def test_tarefa_sem_cobre_e_erro(self):
        code, d = rodar(sub(LIMPO, "**Cobre:** FR-10.\n", ""))
        self.assertEqual(code, 1)
        self.assertAchou(d, "tarefa-incompleta", trecho="T2 sem 'Cobre'")

    def test_cobre_por_fr_no_titulo_e_aceito(self):
        texto = sub(LIMPO, "**Cobre:** FR-10.\n", "")
        texto = sub(texto, "### T2 — gama · **Média** · depende de T1", "### T2 — gama (FR-10) · **Média** · depende de T1")
        code, d = rodar(texto)
        self.assertSem(d, "tarefa-incompleta", trecho="T2 sem 'Cobre'")

    def test_tarefa_sem_pronto_quando_e_erro(self):
        texto = sub(LIMPO, "**Pronto quando:** **Dado** um lead, **quando** o alfa roda, **então** a coisa um acontece.\n", "")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "tarefa-incompleta", trecho="T1 sem 'Pronto quando'")

    def test_celula_vazia_na_rastreabilidade(self):
        texto = sub(LIMPO, "| FR-2 | dado um lead, quando o alfa roda, então a coisa dois | T1 |",
                    "| FR-2 | dado um lead, quando o alfa roda, então a coisa dois |  |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "celula-vazia", trecho="'Tarefa' vazia")

    def test_celula_vazia_no_tracado(self):
        texto = sub(LIMPO, "| o usuário vê a coisa dez |", "|  |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "celula-vazia", trecho="Efeito observável")

    def test_celula_extra_e_erro_de_tabela_malformada(self):
        # Endurecido na v2: tabela-malformada passou de aviso para erro.
        texto = sub(LIMPO, "| o usuário vê a coisa dois |", "| o usuário vê a coisa dois | extra |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "tabela-malformada", sev="erro")

    def test_dono_duplicado_com_donos_diferentes_e_erro(self):
        texto = sub(LIMPO, "| `src/modulo.ts` | T3 |", "| `src/modulo.ts` | T3 |\n| `src/modulo.ts` | T2 |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "arquivo-dois-donos", trecho="src/modulo.ts")

    def test_linha_repetida_com_mesmo_dono_e_aviso(self):
        texto = sub(LIMPO, "| `src/modulo.ts` | T3 |", "| `src/modulo.ts` | T3 |\n| `src/modulo.ts` | T3 |")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "arquivo-linha-repetida", sev="aviso")

    def test_arquivo_dividido_com_conciliacao_em_secao_explicita_e_aviso(self):
        # Endurecido na v2: só rebaixa para aviso quando o arquivo está listado em seção/tabela
        # explícita de arquivos compartilhados / "não roda junto", com donos reais de §5.
        texto = sub(
            LIMPO,
            "Ondas: W1 e W2 não rodam juntas, porque mexem no mesmo módulo.",
            "Ondas: W1 e W2 em worktrees.\n\n### 2.2 O que NÃO roda junto\n\n| Par | Razão |\n| --- | --- |\n"
            "| `src/modulo.ts` em W1 e W2 | W1 muda trecho A, W2 muda trecho B e concilia no rebase |",
        )
        texto = sub(texto, "| `src/modulo.ts` | T3 |", "| `src/modulo.ts` | T3 (W1) |\n| `src/modulo.ts` | T2 (W2) |")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "arquivo-compartilhado-declarado", sev="aviso")

    def test_comando_de_bloco_inexistente(self):
        code, d = rodar(sub(LIMPO, "bash scripts/deploy.sh\n```", "bash scripts/deploy.sh\nnode scripts/nao-existe.mjs\n```"))
        self.assertEqual(code, 1)
        self.assertAchou(d, "comando-inexistente", trecho="nao-existe")

    def test_comando_em_crase_inexistente(self):
        texto = sub(LIMPO, "confira `scripts/novo-cmd.mjs`, que o T3 cria.", "confira `scripts/sumiu.mjs`, que o T3 cria.")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "comando-inexistente", trecho="sumiu")

    def test_script_planejado_pelo_plano_nao_erra(self):
        code, d = rodar(LIMPO)
        self.assertSem(d, "comando-inexistente")

    def test_cd_muda_a_pasta_de_onde_o_script_e_lido(self):
        texto = sub(LIMPO, "FOO=1 node scripts/run-check.mjs\n", "cd app/functions/motor\nnode scripts/run-check.mjs\n")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "comando-inexistente", trecho="app/functions/motor/scripts/run-check.mjs")

    def test_placeholder_tbd_e_erro(self):
        # Endurecido na v2: placeholder passou de aviso para erro.
        code, d = rodar(sub(LIMPO, "Ondas: W1", "TBD Ondas: W1"))
        self.assertEqual(code, 1)
        self.assertAchou(d, "placeholder", sev="erro")

    def test_termo_aposentado_e_erro(self):
        texto = sub(LIMPO, "Ondas: W1", "Ondas: papel_antigo W1")
        code, d = rodar(texto, "--retired", "papel_antigo")
        self.assertEqual(code, 1)
        self.assertAchou(d, "termo-aposentado", trecho="papel_antigo")

    def test_secao_ausente_vira_aviso_e_nao_erro(self):
        i, j = LIMPO.index("## 0.1 Afirmações"), LIMPO.index("## 1. Níveis")
        code, d = rodar(LIMPO[:i] + LIMPO[j:])
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "secao-nao-encontrada", sev="aviso", trecho="afirmações de carga")

    def test_spec_que_mudou_de_pasta_de_estado_e_achada(self):
        texto = sub(LIMPO, "`docs/specs/feito/exemplo-design.md`", "`docs/specs/a-fazer/exemplo-design.md`")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "spec-nao-encontrada")

    def test_spec_inexistente_no_cabecalho_e_erro(self):
        # Endurecido na v2: **Spec:** apontando para arquivo inexistente é erro (aviso só se omitido em escala mínima).
        texto = sub(LIMPO, "`docs/specs/feito/exemplo-design.md`", "`docs/specs/feito/nao-existe.md`")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "spec-nao-encontrada", sev="erro")

    def test_json_conta_por_checagem(self):
        # Endurecido na v2: TBD agora conta como erro; usamos novo-sem-irmao para conferir aviso junto.
        texto = sub(LIMPO, "Se der diferente, PARE e escale.", "Se der diferente, siga.")
        texto = sub(texto, "Ondas: W1", "TBD Ondas: W1")
        texto = sub(texto, "| NOVO `scripts/novo-cmd.mjs` (irmão: `scripts/run-check.mjs`) | T3 |",
                    "| NOVO `scripts/novo-cmd.mjs` | T3 |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertEqual(d["erros"], 2)
        self.assertEqual(d["avisos"], 1)
        self.assertEqual(d["por_checagem"]["suposto-sustenta-tarefa"], {"erro": 1, "aviso": 0})
        self.assertEqual(d["por_checagem"]["placeholder"], {"erro": 1, "aviso": 0})
        self.assertEqual(d["por_checagem"]["novo-sem-irmao"], {"erro": 0, "aviso": 1})

    def test_spec_por_flag_sem_cabecalho_roda_a_checagem_de_fr(self):
        sem_cabecalho = sub(LIMPO, "**Spec:** `docs/specs/feito/exemplo-design.md`\n", "")
        code, d = rodar(sem_cabecalho, "--spec", "docs/specs/feito/exemplo-design.md")
        self.assertEqual(code, 0, d["achados"])
        self.assertEqual(d["spec"], str(REPO / "docs/specs/feito/exemplo-design.md"))
        code, d = rodar(sub(sem_cabecalho, "FR-2", "FR-7"), "--spec", "docs/specs/feito/exemplo-design.md")
        self.assertEqual(code, 1)
        self.assertAchou(d, "fr-sem-tarefa", trecho="FR-2 da spec")

    def test_spec_relativa_ao_cwd_e_aceita(self):
        sem_cabecalho = sub(LIMPO, "**Spec:** `docs/specs/feito/exemplo-design.md`\n", "")
        with tempfile.TemporaryDirectory() as vazia, tempfile.TemporaryDirectory() as tmp:
            plano = Path(tmp) / "plano.md"
            plano.write_text(sem_cabecalho, encoding="utf-8")
            r = subprocess.run([sys.executable, str(LINT), str(plano), "--root", vazia, "--json",
                                "--spec", "docs/specs/feito/exemplo-design.md"],
                               capture_output=True, text=True, cwd=REPO)
        d = json.loads(r.stdout)
        self.assertEqual(d["spec"], str(REPO / "docs/specs/feito/exemplo-design.md"))
        self.assertSem(d, "spec-nao-encontrada")

    def test_spec_passada_inexistente_sai_com_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            plano = Path(tmp) / "plano.md"
            plano.write_text(LIMPO, encoding="utf-8")
            r = subprocess.run([sys.executable, str(LINT), str(plano), "--root", str(REPO),
                                "--spec", "docs/specs/feito/nao-existe.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("--spec não encontrado", r.stderr)

    def test_plano_ilegivel_sai_com_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(LINT), str(Path(tmp) / "nao-existe.md")],
                               capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class AprimoramentosV2(Asserts):
    # ---- 1. fr-sem-tarefa dentro das tarefas (não em prosa solta) ----
    def test_1_fr_citado_so_em_prosa_fora_de_tarefas_nao_cobre(self):
        texto = sub(LIMPO, "**Cobre:** FR-1, FR-2.", "**Cobre:** FR-1.")
        # FR-2 ainda existe no traçado (§3.1) e na rastreabilidade (§5.1), além de prosa em §2.
        texto = sub(texto, "Ondas: W1", "Fora de escopo: FR-2. Ondas: W1")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "fr-sem-tarefa", trecho="FR-2 da spec")
        self.assertSem(d, "fr-sem-tarefa", trecho="FR-1 da spec")

    def test_1_fr_citado_so_em_nao_faca_nao_cobre(self):
        texto = sub(LIMPO, "**Cobre:** FR-1, FR-2.", "**Cobre:** FR-1.")
        texto = sub(texto, "**Não faça:** mexer no beta.", "**Não faça:** mexer no FR-2.")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "fr-sem-tarefa", trecho="FR-2 da spec")

    # ---- 2. Cruzamento **Arquivos:** × Ownership §3 ----
    def test_2_tarefa_arquivo_fora_ownership_e_erro(self):
        texto = sub(LIMPO, "**Arquivos:** `alpha.ts`, `alpha_test.ts`.",
                    "**Arquivos:** `alpha.ts`, `alpha_test.ts`, `src/modulo.ts`.")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "tarefa-arquivo-fora-ownership", trecho="src/modulo.ts")

    def test_2_arquivo_somente_leitura_em_tarefa_nao_erra(self):
        texto = sub(LIMPO, "**Arquivos:** `alpha.ts`, `alpha_test.ts`.",
                    "**Arquivos:** `alpha.ts`, `alpha_test.ts`, `src/modulo.ts` (somente leitura).")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "tarefa-arquivo-fora-ownership")

    def test_2_somente_leitura_global_s3_isenta_tarefa(self):
        texto = sub(LIMPO, "## 3.1 Traçado", "**Somente leitura para todos:** `app/functions/motor/_lib/beta.ts`.\n\n## 3.1 Traçado")
        texto = sub(texto, "**Arquivos:** `alpha.ts`, `alpha_test.ts`.",
                    "**Arquivos:** `alpha.ts`, `alpha_test.ts`, `app/functions/motor/_lib/beta.ts`.")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "tarefa-arquivo-fora-ownership")

    def test_2_dois_donos_em_arquivos_de_tarefas_distintas_e_erro(self):
        texto = sub(LIMPO, "**Cobre:** FR-10.", "**Arquivos:** `alpha.ts`.\n**Cobre:** FR-10.")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "arquivo-dois-donos", trecho="alpha.ts")
        self.assertAchou(d, "tarefa-arquivo-fora-ownership", trecho="alpha.ts")

    def test_2_chaves_brace_em_ownership_cobrem_arquivos_da_tarefa(self):
        texto = sub(LIMPO, "| `app/functions/motor/_lib/alpha.ts` + `_test.ts` | T1 |",
                    "| `app/functions/motor/_lib/{alpha.ts,alpha_test.ts}` | T1 |")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])

    # ---- 3. Donos fantasmas & tarefas em tabela compacta ----
    def test_3_dono_fantasma_tid_e_erro(self):
        texto = sub(LIMPO, "| `src/modulo.ts` | T3 |",
                    "| `src/modulo.ts` | T3 |\n| `app/functions/motor/_lib/beta.ts` | T99 |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "dono-inexistente", sev="erro", trecho="T99")

    def test_3_coordenador_e_gate_em_ownership_nao_sao_fantasmas(self):
        texto = sub(LIMPO, "| `src/modulo.ts` | T3 |",
                    "| `src/modulo.ts` | C0 |\n| `app/functions/motor/_lib/beta.ts` | S1 |")
        code, d = rodar(texto)
        self.assertSem(d, "dono-inexistente")

    def test_3_titulo_com_gateway_nao_e_pulado_como_gate(self):
        texto = sub(LIMPO, "### T2 — gama · **Média** · depende de T1",
                    "### T2 — Gateway de eventos · **Média** · depende de T1")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "dono-inexistente")
        self.assertSem(d, "fr-sem-tarefa")

    def test_3_tabela_compacta_valida_passa_e_defeito_falha(self):
        i, j = LIMPO.index("## 5. Tarefas"), LIMPO.index("## 5.1 Rastreabilidade")
        tabela_ok = (
            "## 5. Tarefas\n\n"
            "| ID | Tarefa | FR | Arquivos | Assume que | Pronto quando |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| T1 | alfa | FR-1, FR-2 | `alpha.ts`, `alpha_test.ts` | `[LIDO: app/functions/motor/_lib/alpha.ts:3-5]` | Dado evento, quando roda, então entrega um e dois |\n"
            "| T2 | gama | FR-10 | `gamma.ts` | `[SUPOSTO: assinatura]` PARE se mudar | Dado evento, quando gama roda, então entrega dez |\n"
            "| T3 | comando | infra, sem FR | `src/modulo.ts`, `scripts/novo-cmd.mjs` | `[LIDO: src/modulo.ts:4]` | Comando roda sem erro |\n\n"
        )
        base = LIMPO[:i] + tabela_ok + LIMPO[j:]
        code, d = rodar(base)
        self.assertEqual(code, 0, d["achados"])

        # Neutralização: remove Pronto quando, remove PARE de [SUPOSTO], põe arquivo fora da ownership
        quebrado = sub(base, "Dado evento, quando roda, então entrega um e dois", "")
        quebrado = sub(quebrado, "PARE se mudar", "segue normal")
        quebrado = sub(quebrado, "| `gamma.ts` |", "| `gamma.ts`, `src/modulo.ts` |")
        code2, d2 = rodar(quebrado)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "tarefa-incompleta", trecho="T1 sem 'Pronto quando'")
        self.assertAchou(d2, "suposto-sustenta-tarefa", trecho="T2")
        self.assertAchou(d2, "tarefa-arquivo-fora-ownership", trecho="src/modulo.ts")
        self.assertAchou(d2, "arquivo-dois-donos", trecho="src/modulo.ts")

    # ---- 4. Qualidade de §0.1 e §3.1 ----
    def test_4_afirmacao_sem_contagem_e_erro(self):
        texto = sub(LIMPO, "| 0 | redesenho |", "| nenhum encontrado (ver §4.1) | redesenho |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "afirmacao-sem-contagem", sev="erro")

    def test_4_afirmacao_com_medido_numerico_passa(self):
        texto = sub(LIMPO, "| 0 | redesenho |", "| `[MEDIDO: grep -c -> 0]` | redesenho |")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "afirmacao-sem-contagem")

    def test_4_tracado_caminho_inexistente_e_erro_e_prosa_pura_e_aviso(self):
        texto = sub(LIMPO, "| `beta.ts:2` |", "| `src/fantasma.ts:2` |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "caminho-inexistente", trecho="src/fantasma.ts")

        texto2 = sub(LIMPO, "| `beta.ts:2` |", "| o módulo central transporta o dado |")
        code2, d2 = rodar(texto2)
        self.assertEqual(code2, 0, d2["achados"])
        self.assertAchou(d2, "tracado-sem-arquivo", sev="aviso", trecho="Quem transporta")

    # ---- 5. Validação completa de ## Registro do ciclo (YAML) ----
    def test_5_registro_obrigatorio_em_escala_completa_e_valido_passa(self):
        completa_sem_reg = sub(LIMPO, "**Escala escolhida:** mínima, porque é um exemplo de teste",
                               "**Escala escolhida:** completa, multi-onda")
        code, d = rodar(completa_sem_reg)
        self.assertEqual(code, 1)
        self.assertAchou(d, "registro-invalido", trecho="ausente")

        completa_com_reg = completa_sem_reg + "\n" + REGISTRO_VALIDO
        code2, d2 = rodar(completa_com_reg)
        self.assertEqual(code2, 0, d2["achados"])

    def test_5_registro_yaml_malformado_enum_e_chave_inventada_falham(self):
        base = sub(LIMPO, "**Escala escolhida:** mínima, porque é um exemplo de teste",
                   "**Escala escolhida:** completa") + "\n" + REGISTRO_VALIDO

        # Chave de topo inventada
        inv = sub(base, "  depois_de_entregue:", "  gate_s1: passou\n  depois_de_entregue:")
        code, d = rodar(inv)
        self.assertEqual(code, 1)
        self.assertAchou(d, "registro-invalido", trecho="gate_s1")

        # Enum inválido
        enum_ruim = sub(base, "veredito: sem_gate", "veredito: bloqueia_corrigido")
        enum_ruim = sub(enum_ruim, "sonda_externa: nao_se_aplica", "sonda_externa: feita_no_final")
        enum_ruim = sub(enum_ruim, "tokens: {total: nd, saida: nd}", "tokens: {total: indisponivel, saida: nd}")
        code2, d2 = rodar(enum_ruim)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "registro-invalido", trecho="gate.veredito")
        self.assertAchou(d2, "registro-invalido", trecho="sonda_externa")
        self.assertAchou(d2, "registro-invalido", trecho="tokens.total")

        # YAML malformado
        mal = sub(base, "conferencia: {perguntas: 2, de_produto: 0}", "conferencia: {perguntas: 2, quebrado")
        code3, d3 = rodar(mal)
        self.assertEqual(code3, 1)
        self.assertAchou(d3, "registro-invalido", trecho="YAML malformado")

    # ---- 6. Severidades endurecidas + compartilhado_declarado() ----
    def test_6_todo_fora_de_codigo_e_erro_mas_dentro_de_codigo_passa(self):
        code, d = rodar(sub(LIMPO, "Ondas: W1", "TODO definir ondas: W1"))
        self.assertEqual(code, 1)
        self.assertAchou(d, "placeholder", sev="erro", trecho="TODO")

        # Dentro de crase ou bloco de código não dispara
        texto_ok = sub(LIMPO, "bash scripts/deploy.sh", "bash scripts/deploy.sh\n# grep TODO")
        texto_ok = sub(texto_ok, "cria o alfa.", "cria o alfa e limpa marcador `TODO`.")
        code2, d2 = rodar(texto_ok)
        self.assertEqual(code2, 0, d2["achados"])
        self.assertSem(d2, "placeholder")

    def test_6_sem_cabecalho_spec_aviso_em_minima_e_erro_em_completa(self):
        sem_spec_min = sub(LIMPO, "**Spec:** `docs/specs/feito/exemplo-design.md`\n", "")
        code, d = rodar(sem_spec_min)
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "spec-nao-encontrada", sev="aviso")

        sem_spec_comp = sub(sem_spec_min, "**Escala escolhida:** mínima, porque é um exemplo de teste",
                            "**Escala escolhida:** completa") + "\n" + REGISTRO_VALIDO
        code2, d2 = rodar(sem_spec_comp)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "spec-nao-encontrada", sev="erro")

    def test_6_prosa_solta_com_concilia_nao_rebaixa_arquivo_dois_donos(self):
        texto = sub(LIMPO, "Ondas: W1 e W2 não rodam juntas, porque mexem no mesmo módulo.",
                    "Nota geral: modulo.ts concilia respostas no fim.")
        texto = sub(texto, "| `src/modulo.ts` | T3 |", "| `src/modulo.ts` | T3 |\n| `src/modulo.ts` | T2 |")
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "arquivo-dois-donos", sev="erro", trecho="src/modulo.ts")
        self.assertSem(d, "arquivo-compartilhado-declarado")

    # ---- 7. Comandos em §5 + package.json + Repo.resolve ----
    def test_7_comando_inexistente_em_s5_e_package_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            (raiz / "package.json").write_text(
                json.dumps({"name": "demo", "scripts": {"build": "echo ok", "test": "echo ok"}}),
                encoding="utf-8",
            )
            # Script válido em §5 passa
            ok_txt = sub(LIMPO, "**Camada de prova:** unitário.",
                         "**Camada de prova:** `npm run test` e `node scripts/run-check.mjs`.")
            code, d = rodar(ok_txt, root=raiz)
            self.assertEqual(code, 0, d["achados"])

            # Script inexistente em package.json e arquivo inexistente em §5 falham
            ruim = sub(LIMPO, "**Camada de prova:** unitário.",
                       "**Camada de prova:** `npm run nao-existe` e `bun run fantasma`.\n\n```bash\nbash scripts/sumiu.sh\n```")
            code2, d2 = rodar(ruim, root=raiz)
            self.assertEqual(code2, 1)
            self.assertAchou(d2, "comando-inexistente", trecho="nao-existe")
            self.assertAchou(d2, "comando-inexistente", trecho="fantasma")
            self.assertAchou(d2, "comando-inexistente", trecho="scripts/sumiu.sh")

    # ---- 8. Proibir S0 no grafo e modelo concreto ----
    def test_8_s0_no_grafo_ou_tarefas_e_erro_mas_regra_explicativa_passa(self):
        em_s5 = sub(LIMPO, "### T1:", "### S0 — Revisão da spec · **Gate**\n\n**Mandato:** revisar.\n\n### T1:")
        code, d = rodar(em_s5)
        self.assertEqual(code, 1)
        self.assertAchou(d, "revisao-no-grafo", trecho="§5")

        em_s2 = sub(LIMPO, "Ondas: W1", "**Caminho crítico:** S0 → C0 → T1 → S1\n\nOndas: W1")
        code2, d2 = rodar(em_s2)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "revisao-no-grafo", trecho="§2")

        explicacao = sub(LIMPO, "Ondas: W1", "Não existe S0 no grafo.\n\nOndas: W1")
        code3, d3 = rodar(explicacao)
        self.assertEqual(code3, 0, d3["achados"])
        self.assertSem(d3, "revisao-no-grafo")

    def test_8_modelo_concreto_em_tabela_ou_tarefa_e_erro(self):
        tab_ruim = sub(LIMPO, "| Complexa | <MODELO_COMPLEXA> | erro caro |",
                       "| Complexa | gpt-6.2-sol | erro caro |")
        code, d = rodar(tab_ruim)
        self.assertEqual(code, 1)
        self.assertAchou(d, "modelo-nomeado", trecho="gpt-6.2-sol")

        gate_ruim = sub(LIMPO, "(` <MODELO_GATE> `)".replace(" ", ""), "(`claude-opus`)")
        code2, d2 = rodar(gate_ruim)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "modelo-nomeado", trecho="claude-opus")

        campo_ruim = sub(LIMPO, "**O que fazer:** cria o alfa.",
                         "**Modelo:** gemini-4-neon\n**O que fazer:** cria o alfa.")
        code3, d3 = rodar(campo_ruim)
        self.assertEqual(code3, 1)
        self.assertAchou(d3, "modelo-nomeado", trecho="gemini-4-neon")

        # Título funcional mencionando LLM do produto (antes de `·`) NÃO dispara falso positivo.
        titulo_func = sub(LIMPO, "### T3 — módulo e comando · **Baixa** · sem dependência",
                          "### T3 — tabela de preço do haiku · **Baixa** · sem dependência")
        code4, d4 = rodar(titulo_func)
        self.assertEqual(code4, 0, d4["achados"])
        self.assertSem(d4, "modelo-nomeado")

    # ---- 9. Flag --check-dirty ----
    def test_9_check_dirty_detecta_intersecao_com_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            subprocess.run(["git", "-C", str(raiz), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(raiz), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(raiz), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(raiz), "add", "."], check=True)
            subprocess.run(["git", "-C", str(raiz), "commit", "-qm", "init"], check=True)

            # Checkout limpo passa
            code, d = rodar(LIMPO, "--check-dirty", root=raiz)
            self.assertEqual(code, 0, d["achados"])

            # Arquivo sujo fora da ownership continua passando
            (raiz / "docs/alheio.md").write_text("fora\n", encoding="utf-8")
            code2, d2 = rodar(LIMPO, "--check-dirty", root=raiz)
            self.assertEqual(code2, 0, d2["achados"])

            # Arquivo modificado dentro da ownership reprova
            (raiz / "src/modulo.ts").write_text("// sujo\n", encoding="utf-8")
            code3, d3 = rodar(LIMPO, "--check-dirty", root=raiz)
            self.assertEqual(code3, 1)
            self.assertAchou(d3, "checkout-sujo-em-ownership", trecho="src/modulo.ts")

    # ---- 10. .claude/plan-profile.md frontmatter + project_lint ----
    def test_10_perfil_retired_ignore_paths_e_required_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            (raiz / ".claude").mkdir(parents=True)
            (raiz / ".claude" / "plan-profile.md").write_text(
                "---\n"
                "retired_terms:\n"
                "  - termo_banido\n"
                "ignore_paths:\n"
                "  - externo/\n"
                "required_sections:\n"
                "  - Orçamento de carga\n"
                "---\n\n# Perfil do projeto\n",
                encoding="utf-8",
            )
            # Sem a seção obrigatória e com termo aposentado do perfil -> ambos falham; caminho em ignore_paths passa.
            texto = sub(LIMPO, "Ondas: W1", "Ondas: termo_banido W1")
            texto = sub(texto, "| `src/modulo.ts` | T3 |", "| `src/modulo.ts` | T3 |\n| `externo/item.md` | T3 |")
            texto = sub(texto, "bash scripts/deploy.sh", "bash scripts/deploy.sh\nnode externo/sync.mjs")
            code, d = rodar(texto, root=raiz)
            self.assertEqual(code, 1)
            self.assertAchou(d, "termo-aposentado", trecho="termo_banido")
            self.assertAchou(d, "secao-obrigatoria-perfil", trecho="Orçamento de carga")
            self.assertSem(d, "caminho-inexistente", trecho="externo/item.md")
            self.assertSem(d, "comando-inexistente", trecho="externo/sync.mjs")

            # Neutralização: adiciona seção e remove termo banido -> passa!
            ok_txt = sub(texto, "termo_banido ", "") + "\n\n## Orçamento de carga\n\nLimite: 5.\n"
            code2, d2 = rodar(ok_txt, root=raiz)
            self.assertEqual(code2, 0, d2["achados"])

    def test_10_project_lint_hook_e_bypass_no_project_lint(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            hook = raiz / "scripts" / "meu-lint.py"
            hook.write_text(
                "import sys\n"
                "assert '--plan' in sys.argv and '--root' in sys.argv and '--spec' in sys.argv\n"
                "print('regra-local: falhou contrato X')\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )
            (raiz / ".claude").mkdir(parents=True)
            (raiz / ".claude" / "plan-profile.md").write_text(
                f"---\nproject_lint: \"{sys.executable} scripts/meu-lint.py\"\n---\n",
                encoding="utf-8",
            )
            code, d = rodar(LIMPO, root=raiz)
            self.assertEqual(code, 1)
            self.assertAchou(d, "project-lint", trecho="regra-local: falhou contrato X")

            # --no-project-lint ignora o gancho
            code2, d2 = rodar(LIMPO, "--no-project-lint", root=raiz)
            self.assertEqual(code2, 0, d2["achados"])
            self.assertSem(d2, "project-lint")

            # Hook retornando 0 passa
            hook.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            code3, d3 = rodar(LIMPO, root=raiz)
            self.assertEqual(code3, 0, d3["achados"])

            # Comando inexistente reporta erro explícito
            (raiz / ".claude" / "plan-profile.md").write_text(
                "---\nproject_lint: comando-que-nao-existe-xyz\n---\n",
                encoding="utf-8",
            )
            code4, d4 = rodar(LIMPO, root=raiz)
            self.assertEqual(code4, 1)
            self.assertAchou(d4, "project-lint", trecho="não encontrado")

    def test_10_project_lint_timeout_reporta_erro(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            lento = raiz / "scripts" / "lento.py"
            lento.write_text("import time; time.sleep(5)\n", encoding="utf-8")
            rel = PL.Relatorio()
            antigo = PL.PROJECT_LINT_TIMEOUT
            try:
                PL.PROJECT_LINT_TIMEOUT = 0.2
                PL.check_project_lint(f"{sys.executable} scripts/lento.py", raiz / "plano.md", None, raiz, rel)
            finally:
                PL.PROJECT_LINT_TIMEOUT = antigo
            self.assertTrue(any(a["checagem"] == "project-lint" and "timeout" in a["mensagem"] for a in rel.achados),
                            rel.achados)

    # ---- 11. checkout-atrasado ----
    def test_11_checkout_atrasado_detecta_base_velha_perfil_remoto_e_allow_behind(self):
        with tempfile.TemporaryDirectory() as tmp:
            remoto = Path(tmp) / "remoto.git"
            outro = Path(tmp) / "outro"
            raiz = Path(tmp) / "local"
            subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(remoto)], check=True)
            shutil.copytree(REPO, raiz)
            subprocess.run(["git", "-C", str(raiz), "init", "-q", "-b", "main"], check=True)
            subprocess.run(["git", "-C", str(raiz), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(raiz), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(raiz), "add", "."], check=True)
            subprocess.run(["git", "-C", str(raiz), "commit", "-qm", "init"], check=True)
            subprocess.run(["git", "-C", str(raiz), "remote", "add", "origin", str(remoto)], check=True)
            subprocess.run(["git", "-C", str(raiz), "push", "-q", "-u", "origin", "main"], check=True)

            # Em dia com origin/main passa
            code, d = rodar(LIMPO, root=raiz)
            self.assertEqual(code, 0, d["achados"])
            self.assertSem(d, "checkout-atrasado")

            # Outro clone avança origin/main adicionando .claude/plan-profile.md
            subprocess.run(["git", "clone", "-q", str(remoto), str(outro)], check=True)
            subprocess.run(["git", "-C", str(outro), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(outro), "config", "user.name", "Test"], check=True)
            (outro / ".claude").mkdir(parents=True, exist_ok=True)
            (outro / ".claude" / "plan-profile.md").write_text("---\n---\n# perfil\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(outro), "add", ".claude/plan-profile.md"], check=True)
            subprocess.run(["git", "-C", str(outro), "commit", "-qm", "add profile"], check=True)
            subprocess.run(["git", "-C", str(outro), "push", "-q", "origin", "main"], check=True)

            # Local faz fetch sem atualizar HEAD -> reprova com checkout-atrasado e avisa do perfil
            subprocess.run(["git", "-C", str(raiz), "fetch", "-q", "origin"], check=True)
            code2, d2 = rodar(LIMPO, root=raiz)
            self.assertEqual(code2, 1)
            self.assertAchou(d2, "checkout-atrasado", trecho="1 commit(s) atrás de `origin/main`")
            self.assertAchou(d2, "checkout-atrasado", trecho=".claude/plan-profile.md")

            # --allow-behind ignora explicitamente
            code3, d3 = rodar(LIMPO, "--allow-behind", root=raiz)
            self.assertEqual(code3, 0, d3["achados"])
            self.assertSem(d3, "checkout-atrasado")

    # ---- 12. prototipo-no-plano ----
    def test_12_prototipo_no_plano_reprova_novo_tarefa_pv_e_grafo(self):
        # 1) Arquivo NOVO em pasta de protótipo na Ownership §3
        t_own = sub(
            LIMPO,
            "| NOVO `scripts/novo-cmd.mjs` (irmão: `scripts/run-check.mjs`) | T3 |",
            "| NOVO `scripts/novo-cmd.mjs` (irmão: `scripts/run-check.mjs`) | T3 |\n"
            "| NOVO `docs/prototipos/nova-tela/index.html` (irmão: `docs/evidencia.md`) | T3 |",
        )
        code1, d1 = rodar(t_own)
        self.assertEqual(code1, 1)
        self.assertAchou(d1, "prototipo-no-plano", trecho="docs/prototipos/nova-tela/index.html")

        # 2) Tarefa de §5 criando protótipo
        t_task = sub(LIMPO, "### T2 — gama · **Média** · depende de T1", "### T2 — Protótipo HTML interativo · **Média** · depende de T1")
        code2, d2 = rodar(t_task)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "prototipo-no-plano", trecho="Protótipo HTML interativo")

        # 3) Passo manual PV aprovando protótipo durante a execução
        t_pv = sub(
            LIMPO,
            "### PV — Conferência em homologação · passo manual\n\nA pessoa responsável confere o comportamento em homologação.",
            "### PV — Aprovação visual · passo manual\n\nA pessoa responsável aprova o protótipo.",
        )
        code3, d3 = rodar(t_pv)
        self.assertEqual(code3, 1)
        self.assertAchou(d3, "prototipo-no-plano", trecho="aprova protótipo")

        # 4) Grafo §2 com portão de aprovação de protótipo
        t_grafo = sub(
            LIMPO,
            "Ondas: W1 e W2 não rodam juntas, porque mexem no mesmo módulo.",
            "Ondas: W1 e W2.\n\n```text\nT1 --> [APROVAÇÃO DO DONO NO PROTÓTIPO] --> T2\n```",
        )
        code4, d4 = rodar(t_grafo)
        self.assertEqual(code4, 1)
        self.assertAchou(d4, "prototipo-no-plano", trecho="grafo §2")

    def test_12_consumir_ou_comparar_prototipo_aprovado_nao_dispara(self):
        t_ok = sub(
            LIMPO,
            "**O que fazer:** cria o alfa.",
            "**O que fazer:** implementa a tela seguindo o protótipo aprovado em §8.3 e compara lado a lado com os estados capturados do protótipo aprovado.",
        )
        t_ok = sub(
            t_ok,
            "### T2 — gama · **Média** · depende de T1",
            "### T2 — Comparar tela com protótipo aprovado · **Média** · depende de T1",
        )
        code, d = rodar(t_ok + "\nFidelidade visual: simples | tela isolada")
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "prototipo-no-plano")

    # ---- 13. frase-aprovacao-gate ----
    def test_13_frase_aprovacao_gate_reprova_e_permite_sequencia_correta(self):
        for ruim in (
            "C2 não acontece sem a aprovação do gate.",
            "Deploy bloqueado até aprovação do gate.",
            "Publicação só após aprovação do gate.",
            "C2 exige PASSA do gate antes de seguir.",
        ):
            with self.subTest(ruim=ruim):
                texto = sub(LIMPO, "Ondas: W1", f"Ondas: W1\n\n{ruim}")
                code, d = rodar(texto)
                self.assertEqual(code, 1)
                self.assertAchou(d, "frase-aprovacao-gate")

        for ok in (
            "C2 ocorre após o gate rodar uma vez e as correções passarem na suíte e em laboratório/homologação.",
            "C2 não exige aprovação do gate; quem aprova o deploy é a suíte e o laboratório.",
            'Jamais escreva "C2 não acontece sem a aprovação do gate".',
        ):
            with self.subTest(ok=ok):
                texto = sub(LIMPO, "Ondas: W1", f"Ondas: W1\n\n{ok}")
                code, d = rodar(texto)
                self.assertEqual(code, 0, d["achados"])
                self.assertSem(d, "frase-aprovacao-gate")


if __name__ == "__main__":
    unittest.main()
