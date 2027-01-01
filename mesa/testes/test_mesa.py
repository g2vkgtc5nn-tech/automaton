"""python3 -m unittest discover -s mesa/testes"""
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FER = os.path.join(RAIZ, "mesa", "ferramentas")
AGORA = ["--now", "2026-10-19 10:15"]


def carregar(caminho):
    spec = importlib.util.spec_from_file_location(os.path.basename(caminho)[:-3], caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Mesa(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ok("diario.py", "iniciar")

    def rodar(self, nome, *args):
        return subprocess.run([sys.executable, os.path.join(FER, nome), *args],
                              cwd=self.tmp.name, capture_output=True, text=True)

    def ok(self, nome, *args):
        r = self.rodar(nome, *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def ler(self, nome):
        with open(os.path.join(self.tmp.name, "trader", nome), encoding="utf-8") as f:
            return json.load(f)

    def gravar(self, nome, dado):
        with open(os.path.join(self.tmp.name, "trader", nome), "w", encoding="utf-8") as f:
            json.dump(dado, f)

    def planejar(self):
        self.ok("exit.py", "plan", "--symbol", "TSLA", "--entry", "364.18", "--or-high", "362.18",
                "--or-low", "354.47", "--write", *AGORA)
        self.ok("size.py", "--write", *AGORA)
        self.ok("check.py", *AGORA)

    def comprar(self):
        self.planejar()
        self.ok("ticket.py", "approve", "--index", "1", "--reply", "sim", *AGORA)
        self.ok("ticket.py", "result", "--index", "1", "--status", "placed", "--filled-qty", "8",
                "--filled-price", "364.18", *AGORA)

    def test_operacao_completa(self):
        self.comprar()
        self.ok("diario.py", "abrir")
        self.ok("ticket.py", "fill", "--symbol", "TSLA", "--side", "sell", "--qty", "8",
                "--price", "358.32", "--now", "2026-10-19 11:00")
        self.ok("diario.py", "fechar", "--id", "1", "--motivo", "stop")
        op = self.ler("diario.json")["operacoes"][0]
        self.assertEqual((op["r"], op["resultado_ficticio"], op["modo"]), (-1.0, -46.88, "simulacao"))
        fim = self.ok("diario.py", "revisar")
        self.assertIn("Amostra pequena: 1 de 20", fim)
        self.assertIn("Não é previsão", fim)

    def test_sem_sim_claro_nada_e_registrado(self):
        self.planejar()
        for resposta in ("ok", "pode", "não", "sim, mas espera", "sim?", "sim para todas", "sim, não"):
            r = self.rodar("ticket.py", "approve", "--index", "1", "--reply", resposta, *AGORA)
            self.assertEqual(r.returncode, 1, resposta)
        self.assertNotEqual(self.rodar("diario.py", "abrir").returncode, 0)

    def test_sem_simulacao_recusa(self):
        self.planejar()
        for valor in (False, None, "true"):
            self.gravar("config.json", dict(self.ler("config.json"), paper=valor))
            r = self.rodar("ticket.py", "approve", "--index", "1", "--reply", "sim", *AGORA)
            self.assertEqual(r.returncode, 1)
            self.assertIn("simulacao", r.stderr)

    def test_nao_repete_nem_inventa_preenchimento(self):
        self.comprar()
        self.ok("diario.py", "abrir")
        self.assertEqual(self.rodar("diario.py", "abrir").returncode, 1)
        self.assertEqual(self.rodar("diario.py", "fechar", "--id", "1", "--motivo", "alvo").returncode, 1)

    def test_risco_barra_ordem_grande(self):
        self.planejar()
        doc = self.ler("orders.json")
        (doc["orders"] if isinstance(doc, dict) else doc)[0]["qty"] = "9"
        self.gravar("orders.json", doc)
        self.assertEqual(self.rodar("check.py", *AGORA).returncode, 1)
        r = self.rodar("ticket.py", "approve", "--index", "1", "--reply", "sim", *AGORA)
        self.assertEqual(r.returncode, 1)


class Aprovacao(unittest.TestCase):
    def test_decisoes(self):
        decidir = carregar(os.path.join(RAIZ, ".claude", "hooks", "aprovacao.py")).decidir
        casos = {
            "mcp__gmail__send_message": "ask", "mcp__gmail__reply": "ask", "mcp__x__sendMessage": "ask",
            "mcp__alpaca__place_stock_order": "ask", "mcp__meta__create_campaign": "ask",
            "mcp__alpaca__place_crypto_order": "deny", "mcp__alpaca__close_all_positions": "deny",
            "mcp__gmail__get_message": None, "mcp__alpaca__get_orders": None,
            "mcp__gmail__create_draft": None, "Read": None,
        }
        for nome, esperado in casos.items():
            d = decidir(nome, {})
            self.assertEqual(d and d[0], esperado, nome)
        self.assertEqual(decidir("Bash", {"command": "python3 ferramentas/ticket.py approve --index 1"})[0], "ask")
        self.assertIsNone(decidir("Bash", {"command": "npm test"}))


class Agentes(unittest.TestCase):
    def test_chefe_e_arquivos_batem(self):
        nomes = set()
        for f in glob.glob(os.path.join(RAIZ, ".claude", "agents", "*.md")):
            with open(f, encoding="utf-8") as h:
                nome = re.search(r"^name: (.+)$", h.read(), re.M).group(1)
            self.assertEqual(nome, os.path.basename(f)[:-3])
            nomes.add(nome)
        with open(os.path.join(RAIZ, ".claude", "skills", "chefe", "SKILL.md"), encoding="utf-8") as h:
            citados = set(re.findall(r"\b(?:agencia|mesa)-[a-z0-9-]+", h.read()))
        self.assertEqual(citados, nomes)
        self.assertEqual(len([n for n in nomes if n.startswith("mesa-")]), 11)


if __name__ == "__main__":
    unittest.main()
