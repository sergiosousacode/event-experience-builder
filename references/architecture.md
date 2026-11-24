# Arquitetura sugerida

Stack padrão: Next.js App Router, TypeScript, Tailwind CSS. Motion e shadcn/ui opcionais conforme necessidade e custo de bundle.

```text
src/
  app/
    page.tsx
    layout.tsx
  components/
    event/
    ui/
  config/
    event.ts
    theme.ts
  lib/
    dates.ts
    validation.ts
  styles/
    globals.css
```

- Conteúdo e configuração fora do JSX quando possível.
- Imagens otimizadas, lazy loading abaixo da dobra e fontes eficientes.
- Segredos somente no servidor e em variáveis de ambiente.
- Formulários com validação no cliente e servidor, proteção antispam e tratamento de erros.
- Integrações externas isoladas em adaptadores; não adicionar banco de dados sem necessidade.
- Deploy escolhido pelo cliente; fornecer variáveis, comandos e rollback.
