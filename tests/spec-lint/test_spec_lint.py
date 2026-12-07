"""Testes do spec-lint.

A spec limpa (fixtures/spec-limpa.md, sobre ../plan-lint/fixtures/repo) passa sem achado.
Cada teste injeta UM defeito e exige que a checagem certa dispare (com prova de neutralização).
Rodar: python3 -m unittest discover -s tests/spec-lint
   ou: python3 -m unittest discover -s tests -v
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

AQUI = Path(__file__).resolve().parent
LINT = Path(os.environ.get("SPEC_LINT") or AQUI.parents[1] / "skills/spec-interview/scripts/spec-lint.py")
REPO = AQUI.parent / "plan-lint" / "fixtures" / "repo"
LIMPA = (AQUI / "fixtures" / "spec-limpa.md").read_text(encoding="utf-8")


def _carrega_script():
    spec = importlib.util.spec_from_file_location("spec_lint", LINT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SL = _carrega_script()


def sub(texto, antigo, novo):
    assert antigo in texto, f"trecho não achado na spec limpa: {antigo!r}"
    return texto.replace(antigo, novo)


def rodar(texto, *extra, root=None):
    raiz = Path(root) if root is not None else REPO
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "spec.md"
        sp.write_text(texto, encoding="utf-8")
        r = subprocess.run([sys.executable, str(LINT), str(sp), "--root", str(raiz), "--json", *extra],
                           capture_output=True, text=True)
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


class SpecLimpa(Asserts):
    def test_spec_limpa_passa_sem_achado(self):
        code, d = rodar(LIMPA)
        self.assertEqual(code, 0, d["achados"])
        self.assertEqual(d["achados"], [])

    def test_spec_inexistente_sai_com_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(LINT), str(Path(tmp) / "nao-existe.md")],
                               capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class ChecagensSpecLint(Asserts):
    # ---- 1. placeholder ----
    def test_1_placeholders_disparam_erro(self):
        for termo in ("TBD", "a definir", "TODO", "FIXME", "etc.", "e afins", "provavelmente", "algo como"):
            texto = sub(LIMPA, "Agendamento recorrente por e-mail:", f"Agendamento ({termo}):")
            code, d = rodar(texto)
            self.assertEqual(code, 1, f"termo {termo!r} não falhou")
            self.assertAchou(d, "placeholder", sev="erro")

    def test_1_placeholder_em_bloco_de_codigo_ou_crase_nao_dispara(self):
        texto = sub(LIMPA, "Lista vazia | Gera CSV só com cabeçalho | FR-1 |",
                    "Lista vazia | Gera CSV sem marcador `TODO` ou `TBD` | FR-1 |\n\n```txt\nTODO FIXME etc.\n```")
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "placeholder")

    # ---- 2. fr-sem-cenario ----
    def test_2_fr_sem_cenario_e_erro(self):
        texto = sub(
            LIMPA,
            "- **Dado** um lote de 1200 pedidos, **quando** o usuário aciona a exportação, **então** o sistema gera um CSV válido com 1200 linhas.",
            "Apenas uma descrição geral sem cenário executável.",
        )
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "fr-sem-cenario", trecho="FR-1")

    def test_2_fr_com_given_when_then_ou_tabela_de_casos_passa(self):
        en = sub(
            LIMPA,
            "- **Dado** um lote de 1200 pedidos, **quando** o usuário aciona a exportação, **então** o sistema gera um CSV válido com 1200 linhas.",
            "- **Given** 1200 orders, **when** export runs, **then** a 1200-row CSV is written.",
        )
        code, d = rodar(en)
        self.assertEqual(code, 0, d["achados"])

        tab = sub(
            LIMPA,
            "- **Dado** um lote de 1200 pedidos, **quando** o usuário aciona a exportação, **então** o sistema gera um CSV válido com 1200 linhas.",
            "| Entrada | Resultado esperado |\n| --- | --- |\n| 1200 pedidos | CSV com 1200 linhas |",
        )
        code2, d2 = rodar(tab)
        self.assertEqual(code2, 0, d2["achados"])

    # ---- 3. sc-sem-numero ----
    def test_3_sc_sem_numero_e_erro_e_nao_conta_id_nem_secao(self):
        texto = sub(
            LIMPA,
            "| SC-2 | Taxa de erro nas exportações cai para 0% | 4% | Contagem de jobs com falha em 14 dias |",
            "| SC-2 | Experiência mais rápida e estável conforme §4.1 | 4% | Revisão qualitativa |",
        )
        code, d = rodar(texto)
        self.assertEqual(code, 1)
        self.assertAchou(d, "sc-sem-numero", trecho="SC-2")
        self.assertSem(d, "sc-sem-numero", trecho="SC-1")

    def test_3_sc_com_numero_na_coluna_como_se_mede_passa(self):
        texto = sub(
            LIMPA,
            "| SC-2 | Taxa de erro nas exportações cai para 0% | 4% | Contagem de jobs com falha em 14 dias |",
            "| SC-2 | Falhas de exportação eliminadas | 4% | Contagem de falhas em 14 dias: 0 |",
        )
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertSem(d, "sc-sem-numero")

    # ---- 4. caminho-inexistente e linha-fora-do-arquivo ----
    def test_4_lido_inexistente_linha_fora_e_diretorio_errado(self):
        inex = sub(LIMPA, "[LIDO: src/modulo.ts:4]", "[LIDO: src/fantasma.ts:4]")
        code, d = rodar(inex)
        self.assertEqual(code, 1)
        self.assertAchou(d, "caminho-inexistente", trecho="src/fantasma.ts")

        fora = sub(LIMPA, "[LIDO: src/modulo.ts:4]", "[LIDO: src/modulo.ts:99]")
        code2, d2 = rodar(fora)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "linha-fora-do-arquivo", trecho="linha 99")

        dir_errado = sub(LIMPA, "[LIDO: app/functions/motor/_lib/alpha.ts:3-5]", "[LIDO: outro/dir/alpha.ts:3]")
        code3, d3 = rodar(dir_errado)
        self.assertEqual(code3, 1)
        self.assertAchou(d3, "caminho-inexistente", trecho="outro/dir/alpha.ts")

    # ---- 5. tela-sem-referencia-8-3 ----
    def test_5_tela_sem_secao_8_3_ou_sem_condicao_e_erro(self):
        i, j = LIMPA.index("### 8.3 Referência"), LIMPA.index("## 9. Decisões")
        sem_83 = LIMPA[:i] + LIMPA[j:]
        code, d = rodar(sem_83)
        self.assertEqual(code, 1)
        self.assertAchou(d, "tela-sem-referencia-8-3")

        sem_cond = sub(
            LIMPA,
            "Condição que vale: **referência aprovada e exercitada pelo usuário em 2026-11-10** (`docs/prototipos/exportacao.html`).",
            "O layout será ajustado na implementação.",
        )
        code2, d2 = rodar(sem_cond)
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "tela-sem-referencia-8-3")

    def test_5_condicoes_validas_em_8_3_e_spec_sem_ui_passam(self):
        for cond in (
            "Condição que vale: decisões visuais fechadas na entrevista, listadas abaixo.",
            "Condição que vale: referência visual dispensada pelo usuário porque usa o botão existente.",
        ):
            texto = sub(
                LIMPA,
                "Condição que vale: **referência aprovada e exercitada pelo usuário em 2026-11-10** (`docs/prototipos/exportacao.html`).",
                cond,
            )
            code, d = rodar(texto)
            self.assertEqual(code, 0, f"condição falhou: {cond}: {d['achados']}")

        # Spec puramente backend (sem tela/botão em §4/§8, só menção negativa em Fora de escopo) passa sem §8.3!
        i_fr2, j_fr2 = LIMPA.index("### FR-2 —"), LIMPA.index("### FR-3 —")
        i_83, j_83 = LIMPA.index("### 8.3 Referência"), LIMPA.index("## 9. Decisões")
        backend_only = LIMPA[:i_fr2] + LIMPA[j_fr2:i_83] + LIMPA[j_83:]
        backend_only = sub(backend_only, "| FR-2 | integração | Botão dispara download | Sem rede real |\n", "")
        code3, d3 = rodar(backend_only)
        self.assertEqual(code3, 0, d3["achados"])
        self.assertSem(d3, "tela-sem-referencia-8-3")

    # ---- 5b. prototipo-adiado ----
    def test_5b_prototipo_adiado_para_plano_ou_execucao_e_erro(self):
        casos = (
            "Condição que vale: decisões visuais fechadas; o protótipo será criado na tarefa T7 e aprovado antes de T8.",
            "Condição que vale: decisões visuais fechadas; protótipo pendente de aprovação na execução.",
            "Condição que vale: decisões visuais fechadas; aprovar o protótipo no plano antes da tarefa de tela.",
            "Condição que vale: decisões visuais fechadas na entrevista, condicionadas à aprovação de protótipo interativo antes de qualquer edição na tela.",
        )
        for cond in casos:
            texto = sub(
                LIMPA,
                "Condição que vale: **referência aprovada e exercitada pelo usuário em 2026-11-10** (`docs/prototipos/exportacao.html`).",
                cond,
            )
            code, d = rodar(texto)
            self.assertEqual(code, 1, f"deveria falhar: {cond}")
            self.assertAchou(d, "prototipo-adiado", sev="erro")

        # Meta-regra proibindo adiar protótipo não dá falso positivo.
        meta = sub(
            LIMPA,
            "Condição que vale: **referência aprovada e exercitada pelo usuário em 2026-11-10** (`docs/prototipos/exportacao.html`).",
            "Condição que vale: **referência aprovada e exercitada pelo usuário em 2026-11-10** (`docs/prototipos/exportacao.html`). Nenhum protótipo fica pendente para a execução.",
        )
        code_ok, d_ok = rodar(meta)
        self.assertEqual(code_ok, 0, d_ok["achados"])
        self.assertSem(d_ok, "prototipo-adiado")

    # ---- 6. decisao-produto-assumida ----
    def test_6_decisao_assumida_com_impacto_de_produto_gera_aviso(self):
        texto = sub(
            LIMPA,
            "| D2 | Nomear o helper interno como `csvStreamWriter` | assumida por mim | detalhe puramente interno de nomenclatura |",
            "| D2 | Exibir alerta na tela e apagar histórico após 30 dias | assumida por mim | padrão sugerido |",
        )
        code, d = rodar(texto)
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "decisao-produto-assumida", sev="aviso", trecho="D2")

    # ---- 7. matriz-convivencia-ausente ----
    def test_7_convivencia_ausente_aviso_e_strict_erro(self):
        i, j = LIMPA.index("## 6. Estado anterior"), LIMPA.index("## 7. Quem mais")
        sem_conv = LIMPA[:i] + LIMPA[j:]
        code, d = rodar(sem_conv)
        self.assertEqual(code, 0, d["achados"])
        self.assertAchou(d, "matriz-convivencia-ausente", sev="aviso")

        code2, d2 = rodar(sem_conv, "--strict-convivencia")
        self.assertEqual(code2, 1)
        self.assertAchou(d2, "matriz-convivencia-ausente", sev="erro")

        # "não se aplica" explícito para estado anterior passa
        com_nsa = sem_conv + "\n\nEstado anterior: não se aplica (tabela nova).\n"
        code3, d3 = rodar(com_nsa, "--strict-convivencia")
        self.assertEqual(code3, 0, d3["achados"])
        self.assertSem(d3, "matriz-convivencia-ausente")

    # ---- 8. .claude/plan-profile.md frontmatter + spec_lint hook ----
    def test_8_perfil_ignore_paths_retired_e_spec_lint_hook(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            hook = raiz / "scripts" / "check-spec.py"
            hook.write_text(
                "import sys\n"
                "assert '--spec' in sys.argv and '--root' in sys.argv\n"
                "print('regra-spec: faltou campo Z')\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )
            (raiz / ".claude").mkdir(parents=True)
            (raiz / ".claude" / "plan-profile.md").write_text(
                "---\n"
                "retired_terms:\n"
                "  - termo_antigo\n"
                "ignore_paths:\n"
                "  - externo/\n"
                f"spec_lint: \"{sys.executable} scripts/check-spec.py\"\n"
                "---\n",
                encoding="utf-8",
            )
            texto = sub(LIMPA, "[LIDO: src/modulo.ts:4]", "[LIDO: externo/nota.md:1]")
            texto = sub(texto, "Lista vazia", "Lista vazia termo_antigo")
            code, d = rodar(texto, root=raiz)
            self.assertEqual(code, 1)
            self.assertSem(d, "caminho-inexistente", trecho="externo/nota.md")
            self.assertAchou(d, "termo-aposentado", trecho="termo_antigo")
            self.assertAchou(d, "project-lint", trecho="regra-spec: faltou campo Z")

            # --no-project-lint pula o hook
            limpo_termo = sub(texto, " termo_antigo", "")
            code2, d2 = rodar(limpo_termo, "--no-project-lint", root=raiz)
            self.assertEqual(code2, 0, d2["achados"])
            self.assertSem(d2, "project-lint")

    def test_8_spec_lint_timeout_e_inexistente(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp) / "repo"
            shutil.copytree(REPO, raiz)
            lento = raiz / "scripts" / "lento.py"
            lento.write_text("import time; time.sleep(5)\n", encoding="utf-8")
            rel = SL.Relatorio()
            antigo = SL.PROJECT_LINT_TIMEOUT
            try:
                SL.PROJECT_LINT_TIMEOUT = 0.2
                SL.check_spec_lint_hook(f"{sys.executable} scripts/lento.py", raiz / "spec.md", raiz, rel)
            finally:
                SL.PROJECT_LINT_TIMEOUT = antigo
            self.assertTrue(any(a["checagem"] == "project-lint" and "timeout" in a["mensagem"] for a in rel.achados))

            rel2 = SL.Relatorio()
            SL.check_spec_lint_hook("comando-inexistente-xyz", raiz / "spec.md", raiz, rel2)
            self.assertTrue(any(a["checagem"] == "project-lint" and "não encontrado" in a["mensagem"] for a in rel2.achados))

    # ---- 9. checkout-atrasado ----
    def test_9_checkout_atrasado_detecta_base_velha_e_allow_behind(self):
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

            code, d = rodar(LIMPA, root=raiz)
            self.assertEqual(code, 0, d["achados"])
            self.assertSem(d, "checkout-atrasado")

            subprocess.run(["git", "clone", "-q", str(remoto), str(outro)], check=True)
            subprocess.run(["git", "-C", str(outro), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(outro), "config", "user.name", "Test"], check=True)
            (outro / ".claude").mkdir(parents=True, exist_ok=True)
            (outro / ".claude" / "plan-profile.md").write_text("---\n---\n# perfil\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(outro), "add", ".claude/plan-profile.md"], check=True)
            subprocess.run(["git", "-C", str(outro), "commit", "-qm", "add profile"], check=True)
            subprocess.run(["git", "-C", str(outro), "push", "-q", "origin", "main"], check=True)

            subprocess.run(["git", "-C", str(raiz), "fetch", "-q", "origin"], check=True)
            code2, d2 = rodar(LIMPA, root=raiz)
            self.assertEqual(code2, 1)
            self.assertAchou(d2, "checkout-atrasado", trecho="1 commit(s) atrás de `origin/main`")
            self.assertAchou(d2, "checkout-atrasado", trecho=".claude/plan-profile.md")

            code3, d3 = rodar(LIMPA, "--allow-behind", root=raiz)
            self.assertEqual(code3, 0, d3["achados"])
            self.assertSem(d3, "checkout-atrasado")


if __name__ == "__main__":
    unittest.main()
