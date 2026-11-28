---
name: event-experience-builder
description: Planeja, implementa, valida e mantém sites de eventos Express ou Premium. Use para transformar briefing conversacional, Excel ou JSON em um site de evento, revisar seu escopo técnico e comercial ou regenerar o EventConfig com segurança.
metadata:
  version: "1.2.0"
---

# Event Experience Builder

Crie uma experiência específica para o evento, com jornada de inscrição clara, acessibilidade, navegação móvel e desempenho. Use conteúdo verificado e identifique dados provisórios. Publique somente com autorização humana.

## Fluxo

1. **Descoberta e escopo.** Colete os dados do evento, público, objetivo, CTA, identidade, prazo, orçamento, responsáveis e disponibilidade. Use o [roteiro de atendimento](references/workflow.md) para detalhar entregáveis e aprovações. Defina modo, direção visual e disponibilidade como decisões independentes.
2. **Briefing estruturado.** Siga o [guia operacional](references/client-operations.md) para criar a área privada, converter Excel ou validar JSON e revisar a compatibilidade técnica e comercial. Consulte o [contrato](references/briefing-contract.md) e o [Schema v1](references/briefing-schema.json) ao produzir ou revisar dados estruturados. Mantenha originais, evidências e relatórios fora do site.
3. **Direção visual.** Consulte os [princípios comuns](references/design-principles.md) e a referência aplicável. [Youthful](references/design-styles/youthful.md) favorece participação e descoberta. [Classic](references/design-styles/classic.md) favorece composição editorial e tradição. [Corporate](references/design-styles/corporate.md) favorece decisão profissional. [Futuristic](references/design-styles/futuristic.md) favorece experimentação técnica. Leia outra direção quando houver pedido de comparação ou combinação. Registre hipóteses visuais para validar no conceito.
4. **Implementação.** Use o Starter v1.0.0 com Next.js App Router, TypeScript e Tailwind CSS, salvo stack definida pelo usuário. Preserve a separação Core, Theme e Content. Use as [seções reutilizáveis](references/event-sections.md) e a [arquitetura](references/architecture.md) quando precisar compor ou adaptar páginas. Em Express, use os componentes, as variantes e os tokens do template. Em Premium, prototipe hero e navegação, defina estados e movimento reduzido e confirme extensões no escopo. Implemente a jornada de inscrição antes do movimento.
5. **Manutenção.** Para sites existentes, siga a [regeneração segura](references/client-operations.md#regenerar-a-configuração-de-um-site-existente). Revise a candidata antes de aplicar e encaminhe configurações personalizadas para revisão humana.
6. **Validação e entrega.** Siga os [critérios de qualidade](references/quality-gates.md) e registre PASSOU, FALHOU ou NÃO TESTADO com evidências. Entregue o resumo do briefing, modo, conceito visual, estrutura, componentes, integrações, aceite, notas de execução e plano de publicação, manutenção e encerramento.

Consulte o [README](README.md) para instalar, o [manual de diagnóstico](references/troubleshooting.md) para erros ou interrupções e as [limitações conhecidas](references/known-limitations.md) para verificar o suporte do Starter e as pendências de validação.
