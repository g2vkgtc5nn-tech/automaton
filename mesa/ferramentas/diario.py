#!/usr/bin/env python3
"""Diário da mesa (simulação): abre, fecha e revisa operações fictícias.

Rode dentro da pasta mesa/. Todo preço vem dos preenchimentos registrados por
ticket.py em trader/state/broker.json; nada é digitado de memória.

  diario.py iniciar                       cria trader/config.json a partir do exemplo
  diario.py abrir --indice 1              registra a ordem 1 de trader/orders.json já preenchida
  diario.py fechar --id 1 --motivo stop --licao "..."
  diario.py listar
  diario.py revisar
"""
import argparse
import json
import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
AMOSTRA_MINIMA = 20
AVISO = ("Simulação com dinheiro fictício. Não é previsão, não é recomendação de investimento "
         "e resultado passado não garante resultado futuro.")


class ErroDiario(Exception):
    pass


def ler(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        if padrao is None:
            raise ErroDiario("não encontrei %s" % caminho)
        return padrao
    except ValueError:
        raise ErroDiario("%s não é um JSON válido" % caminho)


def gravar(caminho, dado):
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dado, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def p(a, nome):
    return os.path.join(a.pasta, nome)


def exigir_simulacao(a):
    if ler(p(a, "config.json")).get("paper") is not True:
        raise ErroDiario('a mesa só opera em simulação: "paper" precisa ser true em config.json')


def preenchimentos(a, simbolo, lado, usados):
    """(posição no log, registro) dos preenchimentos ainda não usados no diário."""
    log = ler(p(a, "state/broker.json"), {"orders": []}).get("orders", [])
    return [(i, r) for i, r in enumerate(log)
            if r.get("status") == "filled" and r.get("symbol") == simbolo
            and r.get("side") == lado and i not in usados]


def usados_no(diario):
    return {op[k] for op in diario["operacoes"] for k in ("log_entrada", "log_saida")
            if op.get(k) is not None}


def cmd_iniciar(a):
    destino = p(a, "config.json")
    if os.path.exists(destino):
        exigir_simulacao(a)
        print("Já existe: %s" % destino)
        return
    os.makedirs(a.pasta, exist_ok=True)
    shutil.copyfile(os.path.join(AQUI, "..", "config.exemplo.json"), destino)
    print("Criado %s, em modo simulação, com dinheiro fictício." % destino)


def cmd_abrir(a):
    exigir_simulacao(a)
    doc = ler(p(a, "orders.json"))
    ordens = doc.get("orders", doc) if isinstance(doc, dict) else doc
    if not 1 <= a.indice <= len(ordens):
        raise ErroDiario("não existe a ordem %d" % a.indice)
    o = ordens[a.indice - 1]
    if o.get("side") != "buy":
        raise ErroDiario("só compras abrem operação; para a venda use fechar")
    plano = o.get("plan") or {}
    stop = plano.get("stop") or o.get("stop_loss_stop_price")
    alvo = plano.get("target") or o.get("take_profit_limit_price")
    if stop is None or alvo is None:
        raise ErroDiario("a ordem não tem stop e alvo")
    diario = ler(p(a, "diario.json"), {"operacoes": []})
    livres = preenchimentos(a, o["symbol"], "buy", usados_no(diario))
    if not livres:
        raise ErroDiario("não há compra preenchida de %s para registrar" % o["symbol"])
    pos, compra = livres[-1]
    if float(compra["qty"]) != float(o["qty"]):
        raise ErroDiario("a quantidade preenchida (%s) difere da ordem (%s)" % (compra["qty"], o["qty"]))
    if float(stop) >= float(compra["price"]):
        raise ErroDiario("o stop não está abaixo do preço preenchido")
    cen = ler(p(a, "timemachine.json"), {})
    cp = cen.get("plan") or {}
    mesmo = (cp.get("symbol") == o["symbol"] and cp.get("date") == compra["date"]
             and cp.get("stop") is not None and float(cp["stop"]) == float(stop)
             and cp.get("target") is not None and float(cp["target"]) == float(alvo))
    op = {"id": len(diario["operacoes"]) + 1, "modo": "simulacao", "simbolo": o["symbol"],
          "data": compra["date"], "setup": plano.get("setup") or "não informado",
          "qtd": float(compra["qty"]), "entrada_planejada": plano.get("entry"),
          "entrada": float(compra["price"]), "stop": float(stop), "alvo": float(alvo),
          "cenarios": cen.get("verdict") if mesmo else None, "log_entrada": pos, "situacao": "aberta"}
    diario["operacoes"].append(op)
    gravar(p(a, "diario.json"), diario)
    print("Operação %d aberta no diário: %s, %g ações a %.2f, stop %.2f, alvo %.2f (fictícia)."
          % (op["id"], op["simbolo"], op["qtd"], op["entrada"], op["stop"], op["alvo"]))


def cmd_fechar(a):
    exigir_simulacao(a)
    diario = ler(p(a, "diario.json"))
    op = next((x for x in diario["operacoes"] if x["id"] == a.id), None)
    if op is None or op["situacao"] != "aberta":
        raise ErroDiario("não há operação aberta com o número %d" % a.id)
    livres = [(i, r) for i, r in preenchimentos(a, op["simbolo"], "sell", usados_no(diario))
              if i > op["log_entrada"] and float(r["qty"]) == op["qtd"]]
    if not livres:
        raise ErroDiario("não há venda preenchida de %g %s depois da entrada" % (op["qtd"], op["simbolo"]))
    pos, venda = livres[0]
    saida = float(venda["price"])
    op.update(situacao="fechada", saida=saida, data_saida=venda["date"], motivo=a.motivo,
              licao=a.licao, log_saida=pos,
              resultado_ficticio=round((saida - op["entrada"]) * op["qtd"], 2),
              r=round((saida - op["entrada"]) / (op["entrada"] - op["stop"]), 2))
    gravar(p(a, "diario.json"), diario)
    print("Operação %d fechada a %.2f: %+.2f dólares fictícios, %+.2fR."
          % (op["id"], saida, op["resultado_ficticio"], op["r"]))


def cmd_listar(a):
    ops = ler(p(a, "diario.json"), {"operacoes": []})["operacoes"]
    if not ops:
        print("O diário está vazio.")
    for x in ops:
        fim = "aberta" if x["situacao"] == "aberta" else "%+.2fR (%s)" % (x["r"], x["motivo"])
        print("%d  %s  %s  %s  %s" % (x["id"], x["data"], x["simbolo"], x["setup"], fim))


def linha(nome, ops):
    rs = [x["r"] for x in ops]
    ganhos = sum(1 for r in rs if r > 0)
    return "%s: %d operações, %d positivas, média %+.2fR, soma %+.2f dólares fictícios" % (
        nome, len(ops), ganhos, sum(rs) / len(rs), sum(x["resultado_ficticio"] for x in ops))


def cmd_revisar(a):
    ops = ler(p(a, "diario.json"), {"operacoes": []})["operacoes"]
    fechadas = [x for x in ops if x["situacao"] == "fechada"]
    if not fechadas:
        print("Ainda não há operação fechada para revisar.")
    else:
        print(linha("Total", fechadas))
        for campo, titulo in (("setup", "Por setup"), ("motivo", "Por motivo de saída")):
            print("\n%s" % titulo)
            for v in sorted({x[campo] for x in fechadas}):
                print("  " + linha(v, [x for x in fechadas if x[campo] == v]))
        if len(fechadas) < AMOSTRA_MINIMA:
            print("\nAmostra pequena: %d de %d operações. Ainda não dá para concluir que algo funciona."
                  % (len(fechadas), AMOSTRA_MINIMA))
    print("\n" + AVISO)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Diário da mesa em simulação.")
    ap.add_argument("--pasta", default="trader")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("iniciar")
    s = sub.add_parser("abrir")
    s.add_argument("--indice", type=int, default=1)
    s = sub.add_parser("fechar")
    s.add_argument("--id", type=int, required=True)
    s.add_argument("--motivo", required=True, choices=["stop", "alvo", "horario", "manual"])
    s.add_argument("--licao", default="")
    sub.add_parser("listar")
    sub.add_parser("revisar")
    a = ap.parse_args(argv)
    try:
        globals()["cmd_" + a.cmd](a)
    except ErroDiario as e:
        print("diario.py: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
