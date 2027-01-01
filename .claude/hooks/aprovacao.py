#!/usr/bin/env python3
"""Pede aprovação humana antes de gastar, publicar, falar com alguém ou aprovar ordem.

Hook PreToolUse. Sem saída = segue a permissão normal. Limite conhecido: reconhece
a ação pelo nome da ferramenta, então é uma segunda barreira, não a única.
"""
import json
import re
import sys

BLOQUEADAS = re.compile(r"(place|submit|create)_(option|crypto)\w*_?order|close_all_positions|"
                        r"cancel_all_orders|exercise_options", re.I)
LEITURA = re.compile(r"^(get|list|search|read|query|fetch|find|describe|view|check)([_-]|$)", re.I)
ACAO = re.compile(r"(^|[_-])(send|reply|forward|publish|post|schedule|share|invite|respond|comment|"
                  r"order|position|trade|buy|sell|pay|payment|charge|refund|transfer|purchase|invoice|"
                  r"campaign|ad|ads|adset|budget|launch|activate|enable|deploy|event|message|email|call)"
                  r"s?([_-]|$)", re.I)
# Ferramentas do próprio Claude: privadas ou com confirmação própria.
INTERNAS = ("claude-code-remote", "claude-artifacts", "Claude_Docs")
COMANDOS = re.compile(r"ticket\.py\b.*\bapprove\b|\bvercel\b.*(--prod|\bdeploy\b|\bpromote\b)|"
                      r"\bnetlify\s+deploy\b|\bwrangler\s+(pages\s+)?deploy\b|\b(npm|pnpm|yarn)\s+publish\b|"
                      r"\bgh\s+release\s+create\b", re.S)


def decidir(ferramenta, entrada):
    if ferramenta == "Bash":
        if COMANDOS.search(str(entrada.get("command", ""))):
            return "ask", "Esta ação aprova uma ordem simulada ou publica algo. Confirma?"
        return None
    partes = ferramenta.split("__", 2)
    if len(partes) < 3 or partes[0] != "mcp" or partes[1] in INTERNAS:
        return None
    nome = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", partes[2])
    if BLOQUEADAS.search(nome):
        return "deny", "Opções, cripto e ordens em massa estão bloqueadas neste sistema."
    if not LEITURA.search(nome) and ACAO.search(nome):
        return "ask", "Esta ação pode gastar dinheiro, publicar ou falar com alguém. Confirma?"
    return None


def main():
    dado = json.load(sys.stdin)
    d = decidir(dado.get("tool_name", ""), dado.get("tool_input") or {})
    if d:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": d[0],
            "permissionDecisionReason": d[1]}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
