# Agência e mesa de operações

Um chefe, 10 especialistas de agência e 11 de bolsa, para usar no Claude Code.

## Como usar

Abra este repositório no Claude Code, comece uma sessão nova e escreva:

```
/chefe quero conseguir clientes para o meu serviço
/chefe analise TSLA na mesa
/chefe revise minhas operações simuladas
```

O chefe escolhe quem trabalha. Para falar direto com alguém: "use o agente agencia-vendas para...".

## Onde fica cada coisa

| Caminho | O que é |
|---|---|
| `.claude/skills/chefe/` | instruções do chefe |
| `.claude/agents/agencia-*.md` | especialistas da agência |
| `.claude/agents/mesa-*.md` | especialistas da mesa, na ordem |
| `.claude/hooks/aprovacao.py` | pede confirmação antes de ações sensíveis |
| `mesa/ferramentas/` | cálculos da mesa, em Python, sem instalar nada |
| `mesa/trader/` | limites, ordens fictícias e diário (fora do Git) |
| `agencia/empresa.md` e `agencia/entregas/` | seus dados e entregas (fora do Git) |

Este repositório é público, por isso os dados ficam fora do Git. Em uma sessão na nuvem eles somem com a sessão: baixe o que quiser guardar ou use o Claude Code no seu computador.

## Dados da mesa

A mesa precisa acessar: `query1.finance.yahoo.com`, `query2.finance.yahoo.com`, `feeds.finance.yahoo.com`, `www.nasdaqtrader.com`, `www.sec.gov` e `data.sec.gov`. Os preços são gratuitos, não oficiais e podem atrasar.

Os números da SEC exigem a variável `SEC_USER_AGENT`, no formato "Nome email". Ela é enviada à SEC. Sem ela, essa parte aparece como "não verificada".

## Limites

- **Só simulação.** Não há corretora conectada. Simulação não é previsão nem recomendação de investimento. A maioria das pessoas que faz day trade perde dinheiro.
- **A confirmação automática é uma segunda barreira.** Ela reconhece ações pelo nome da ferramenta e pode não pegar todas. A regra principal é o chefe parar e perguntar.
- **A mesa não vigia o mercado sozinha.** Peça ao chefe para checar uma posição aberta.

## Créditos

Ferramentas da mesa: [day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill), licença MIT, com ajustes descritos em `mesa/ferramentas/ORIGEM.md`. A ideia de agência por especialistas veio de [agency-agents](https://github.com/msitarzewski/agency-agents); os textos daqui são originais.
