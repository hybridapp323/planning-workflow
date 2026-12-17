"""Cenários do coordenador, com pareceres de leitores diferentes e cópias de trabalho."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / "skills/orchestrating-execute/scripts/triagem.py"
TABELA = """## Rodada
| Achado | Prova | Veredito | Dono |
|---|---|---|---|
| A B1 | reabrir após troca | bloqueio real | T1 |
| B B1 | mesma prova de A B1 | real, não bloqueia | T2 |
| B R1 | confirmação observada | refutado | T2 |
"""


class Triagem(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        # O hook de commit aponta o índice para a árvore do plugin. Isole o repositório do teste.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        (self.dir / "a").write_text("BLOQUEIA\n B1 | comportamento ausente\n")
        (self.dir / "b").write_text("B1 · outro caso\nR1 | conferir\n")

    def run_cli(self, *args):
        p = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.dir, env=self.env, capture_output=True, text=True)
        self.assertNotIn("Traceback", p.stderr)
        return p.returncode, p.stdout + p.stderr

    def check_table(self, tabela, expected, trecho):
        (self.dir / "ciclo.md").write_text(tabela)
        rc, msg = self.run_cli("conferir", "ciclo.md", "--parecer", "A", "1", "a", "--parecer", "B", "2", "b")
        self.assertEqual(rc, expected, msg)
        self.assertIn(trecho, msg)

    def test_mesmo_id_por_leitor_e_ressalva(self):
        self.check_table("| Outra | Lista |\n|---|---|\n| 1 | 2 |\n" + TABELA, 0, "3/3")
        self.check_table(TABELA.replace("real, não bloqueia", "escalar ao usuário"), 0, "3/3")

    def test_total_igual_com_troca_de_id_nao_fecha(self):
        self.check_table(TABELA.replace("B R1", "A B1"), 1, "B R1")
        self.check_table(TABELA.replace("B R1", "A B2"), 1, "A B2")

    def test_falta_dono_prova_ou_decisao(self):
        for old, new in (("T1", "—"), ("reabrir após troca", ""), ("refutado", "pendente")):
            with self.subTest(old=old):
                self.check_table(TABELA.replace(old, new), 1, "linha")

    def test_relato_truncado_duplicado_ou_ressalva_nao_numerada(self):
        for report in ("B1 | um", "B1 | um\nB1 | dois", "B1 | um\nB2 | dois\nR1 | mais"):
            (self.dir / "b").write_text(report)
            self.check_table(TABELA, 1, "parecer B")

    def test_ausencia_de_tabela_nao_aprova(self):
        self.check_table("sem tabela", 1, "A B1")
        self.check_table("```md\n" + TABELA + "```", 1, "A B1")
        self.check_table(TABELA.replace("T1 |", " |"), 1, "linha")
        self.check_table(TABELA.replace("troca", "troca \\| conferida"), 0, "3/3")

    def test_base_efetiva_inclusive_partida_atrasada(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.dir, env=self.env, text=True).strip()
        git("init", "-q")
        git("config", "user.name", "test")
        git("config", "user.email", "test")
        git("config", "commit.gpgsign", "false")
        git("commit", "--allow-empty", "-qm", "base")
        base = git("rev-parse", "HEAD")
        self.assertEqual(self.run_cli("base", base)[0], 0)
        self.assertNotEqual(self.run_cli("base", "HEAD")[0], 0)
        git("commit", "--allow-empty", "-qm", "nova")
        self.assertEqual(self.run_cli("base", base)[0], 1)
        self.assertEqual(self.run_cli("base", git("rev-parse", "HEAD"))[0], 0)
