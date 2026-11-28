---
name: event-experience-builder
description: Planeja, projeta, implementa e valida sites temporários ou permanentes de eventos em modo Express ou Premium, com identidade memorável, conversão, acessibilidade e ciclo de vida completo.
metadata:
  version: "1.1.0"
---

# Event Experience Builder

## Quando ativar
Use para landing pages de congressos, encontros, palestras, workshops, feiras, festivais e outros eventos com presença web temporária ou permanente. Não presuma que o usuário deseja publicar ou comprar serviços externos.

## Princípios
- Design específico ao evento; não entregar layouts genéricos sem adaptação.
- Mobile-first, acessível, rápido, seguro e orientado à conversão.
- Separar conteúdo, configuração visual, componentes e integrações.
- Use somente dados fornecidos ou verificados para palestrantes, patrocinadores, datas, valores de ingresso e depoimentos.
- Não declarar testes ou deploy realizados sem evidências.

## Fluxo obrigatório
1. **Briefing.** Colete nome, data, local ou modalidade, público, objetivo, CTA, conteúdo disponível, prazo de entrega, orçamento, identidade e disponibilidade esperada do site. Use placeholders identificados para lacunas que permitam avançar. Consulte [workflow](references/workflow.md) quando precisar detalhar descoberta, aprovação ou entregáveis. Ao receber ou produzir um briefing em JSON, consulte o [contrato do briefing](references/briefing-contract.md) e valide com o [Schema v1](references/briefing-schema.json).
2. **Modo de entrega.** Considere escopo, prazo e grau de customização para sugerir Express (template configurável) ou Premium (conceito e composição autorais).
3. **Direção visual.** Escolha pelo briefing conforme a seção abaixo. Apresente conceito, referências descritivas, tipografia, cores, hierarquia, microinterações e versão mobile.
4. **Arquitetura.** Defina sitemap mínimo, componentes e modelo de dados. Consulte [seções reutilizáveis](references/event-sections.md) ao compor páginas e [arquitetura](references/architecture.md) ao estruturar ou adaptar a implementação.
5. **Implementação.** Use Next.js App Router, TypeScript e Tailwind CSS com o Event Experience Starter v1.0.0, salvo stack definida pelo usuário. Preserve Core, Theme e Content, a exportação estática, SEO, acessibilidade, mobile-first, performance e dependências mínimas. Implemente primeiro a jornada de inscrição e depois o movimento.
6. **Validação.** Siga os [critérios de qualidade](references/quality-gates.md), registre PASSOU/FALHOU/NÃO TESTADO com evidências e execute `scripts/validate-project.py` quando possível.
7. **Entrega.** Inclua instruções de execução, configuração e deploy, pendências e plano pós-evento.

## Fluxos de desenvolvimento

**Briefing conversacional.** Colete e valide informações na conversa e siga o fluxo obrigatório. A planilha é opcional para trabalhar com conteúdo e planejar um site.

**Briefing estruturado.** Siga o [guia operacional](references/client-operations.md) e mantenha planilhas, JSON, materiais e documentos fora do repositório do cliente.

1. Identifique o projeto e a área privada. Use `scripts/create-client.py` quando precisar preparar a estrutura.
2. Converta o Excel para JSON. Quando a origem for JSON, comece pela validação.
3. Execute `scripts/validate-briefing.py` e apresente erros, avisos e pendências.
4. Identifique tipo de projeto, modalidade e direção visual. Consulte a referência da direção e classifique recursos nativos, adaptações e integrações.
5. Gere o EventConfig compatível em modo de desenvolvimento. Registre um plano para recursos adicionais ou projetos fora do contrato nativo.
6. Apresente o plano de desenvolvimento e valide uma cópia do Starter com lint, typecheck, testes, build e exportação estática.
7. Para a configuração final, valide no nível `publicacao`. Solicite aprovação humana antes de publicar.

## Conversão de briefing Excel

A partir da raiz, instale as dependências Python em um ambiente virtual e converta uma cópia preenchida da [planilha de briefing](assets/briefing-template.xlsx).

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-briefing.txt
python3 scripts/convert-briefing.py --input /caminho/interno/briefing.xlsx --output /caminho/interno/briefing.json
python3 -m unittest discover -s tests -v
```

Use um diretório de saída existente e privado, fora do frontend, de `public/` e dos repositórios dos clientes. Use `--overwrite` somente quando quiser substituir um JSON existente. O conversor só grava após validar o conteúdo, os vínculos e os formatos do Schema. Avisos identificam conteúdo omitido pelos seletores, rótulos isolados e escolhas Express sem bloco utilizável.

Preencha instantes como texto ISO com offset ou `Z`. Informe o orçamento na unidade da moeda, por exemplo `4500,00`, e o valor do ingresso pago em centésimos, por exemplo `8900`. Mantenha abas e cabeçalhos conforme o modelo. Após converter ou receber um briefing JSON, execute `python3 scripts/validate-briefing.py --input /caminho/privado/briefing.json`. Antes da publicação, use `--level publicacao` e informe `--materials-dir` para conferir os ativos locais. O [contrato do briefing](references/briefing-contract.md#validação-automatizada-do-briefing) detalha dependências, requisitos por nível, elegibilidade para o EventConfig e aprovações humanas.

## Seleção da direção visual

Use a identidade fornecida como ponto de partida. Considere o público, a expectativa de tom, o objetivo da página e os ativos disponíveis para escolher a referência mais próxima.

| Direção | Quando se encaixa |
| --- | --- |
| [Youthful](references/design-styles/youthful.md) | Participação e descoberta, com energia gráfica, linguagem direta e imagens espontâneas. |
| [Classic](references/design-styles/classic.md) | Prestígio, tradição ou repertório cultural, com composição editorial e ritmo contido. |
| [Corporate](references/design-styles/corporate.md) | Decisão profissional ou institucional, com alta legibilidade para agenda, credenciais e informações práticas. |
| [Futuristic](references/design-styles/futuristic.md) | Pesquisa ou inovação quando o briefing pede experimentação visual e sinais de precisão técnica. |

Quando houver sobreposição, priorize a intenção do cliente e o tom que melhor apoia o CTA. Se o briefing permitir avançar, registre a escolha como hipótese e valide no conceito. Ao definir ou revisar o visual, leia os [princípios comuns](references/design-principles.md) e só a referência da direção escolhida. Leia uma referência adicional apenas se o briefing pedir comparação ou combinar direções. Nesse caso, eleja uma base e use traços pontuais da segunda dentro do mesmo sistema de tokens. Em tarefas pontuais, consulte somente as referências exigidas pela alteração.

Registre direção visual, modo de entrega e disponibilidade como decisões independentes. As quatro direções funcionam em Express e Premium e servem tanto a sites temporários quanto a permanentes.

## Regras do modo Express
- Reutilizar seções e tokens; permitir personalização real de layout, conteúdo, imagens e CTA.
- Priorizar entrega funcional e integração simples.
- Evitar dependências pesadas e efeitos caros.

## Regras do modo Premium
- Criar conceito visual singular, composição diferenciada e narrativa do evento.
- Especificar estados, transições e redução de movimento.
- Prototipar hero e navegação antes de expandir todas as páginas.
- Não sacrificar performance ou acessibilidade por impacto visual.

## Contrato de saída
Entregue resumo do briefing, modo, direção visual e conceito, estrutura das páginas, stack e integrações, componentes, critérios de aceite, plano de publicação e disponibilidade, status dos testes e pendências.

## Ciclo de vida
Defina com o cliente se a página será desativada, arquivada ou mantida, quem responde por atualizações e quando revisar conteúdo, CTAs e indexação.

- Pré-evento: inscrição, contagem regressiva e divulgação.
- Durante: programação, acesso, transmissão e avisos.
- Pós: agradecimento, materiais, fotos autorizadas, pesquisa e CTA futuro.
- Arquivo: desativar formulários quando necessário, preservar conteúdo autorizado e combinar retenção/exclusão de dados pessoais.
