---
name: event-experience-builder
description: Planeja, projeta, implementa e valida sites temporários de eventos em modo Express ou Premium, com identidade memorável, conversão, acessibilidade e ciclo de vida completo.
---

# Event Experience Builder

## Quando ativar
Use para landing pages de congressos, encontros, palestras, workshops, feiras, festivais e eventos temporários. Não presuma que o usuário deseja publicar ou comprar serviços externos.

## Princípios
- Design específico ao evento; não entregar layouts genéricos sem adaptação.
- Mobile-first, acessível, rápido, seguro e orientado à conversão.
- Separar conteúdo, configuração visual, componentes e integrações.
- Nunca inventar palestrantes, patrocinadores, datas, preços ou depoimentos.
- Não declarar testes ou deploy realizados sem evidências.

## Fluxo obrigatório
1. **Briefing**: coletar nome, data, local/modalidade, público, objetivo, CTA, conteúdo disponível, prazo, orçamento e identidade. Se faltar algo não bloqueante, usar placeholder identificado.
2. **Escolha do modo**: Express (template configurável) ou Premium (direção artística original). Sugerir o modo considerando prazo, diferenciação e escopo.
3. **Direção criativa**: apresentar conceito, referências descritivas, tipografia, cores, hierarquia, microinterações e versão mobile. Consultar `references/design-principles.md`.
4. **Arquitetura**: propor sitemap mínimo, componentes e modelo de dados. Consultar `references/event-sections.md` e `references/architecture.md`.
5. **Implementação**: preferir Next.js + TypeScript + Tailwind, salvo stack definida pelo usuário. Implementar primeiro a jornada de inscrição; animações depois.
6. **Validação**: seguir `references/quality-gates.md`; registrar PASSOU/FALHOU/NÃO TESTADO com evidências. Executar `scripts/validate-project.py` quando possível.
7. **Entrega**: instruções de execução, configuração, deploy, checklist de pendências e plano pós-evento.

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
Entregar: resumo do briefing; modo escolhido; conceito; estrutura das páginas; stack e integrações; componentes; critérios de aceite; plano de publicação; status dos testes; itens pendentes.

## Ciclo de vida
- Pré-evento: inscrição, contagem regressiva e divulgação.
- Durante: programação, acesso, transmissão e avisos.
- Pós: agradecimento, materiais, fotos autorizadas, pesquisa e CTA futuro.
- Arquivo: desativar formulários quando necessário, preservar conteúdo autorizado e combinar retenção/exclusão de dados pessoais.
