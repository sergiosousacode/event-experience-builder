# Critérios de qualidade e aceite

Marcar cada item PASSOU / FALHOU / NÃO TESTADO e anexar evidência.

## Funcional
- CTA aponta ao destino correto; formulário e mensagens de erro/sucesso testados.
- Data e fuso horário corretos; links, menus e programação coerentes.
- Estados pré/durante/pós-evento definidos e disponibilidade alinhada ao plano de manutenção, arquivo ou desativação.

## Responsividade e acessibilidade
- Verificar 320, 375, 768, 1024 e 1440 px, sem overflow horizontal indevido.
- Navegação por teclado, foco visível, rótulos, texto alternativo e contraste WCAG AA aplicável.
- Respeitar prefers-reduced-motion; sem conteúdo essencial dependente de animação.

## Performance e SEO
- Medir Lighthouse em mobile e desktop; meta orientativa >= 90 em Performance, Acessibilidade, Boas Práticas e SEO, registrando contexto e exceções.
- Validar LCP <= 2,5s, INP <= 200ms e CLS <= 0,1 em dados reais quando disponíveis; não prometer resultados antes da medição.
- title, description, canonical, Open Graph, sitemap e robots coerentes.

## Segurança e privacidade
- HTTPS, sem segredos expostos; validação server-side e proteção antispam.
- Aviso de privacidade e tratamento de dados pessoais adequado à LGPD quando houver coleta.
- Não inserir scripts de rastreamento sem base legal/configuração apropriada.

## Engenharia
- Executar lint, typecheck, build e testes existentes. No Starter, gerar e conferir a prévia de `out/` com `NEXT_STATIC_EXPORT=1 npm run build`.
- Ao alterar tokens ou componentes compartilhados entre modalidades, verificar o perfil ativo nos modos Express e Premium.
- Documentar configuração, deploy, rollback e plano de manutenção, arquivo ou desativação conforme o projeto.
