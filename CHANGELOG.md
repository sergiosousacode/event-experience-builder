# Changelog

## v1.2.0 (2026-11-28)

- Conversão de briefing Excel em JSON privado com diagnósticos por aba e célula, validação de vínculos e preservação da saída em caso de erro.
- Criação da estrutura privada do cliente e projeção dos campos públicos para o EventConfig v1.
- Resolução de originais e derivados, validação de autorização, dimensões e destinos e instalação local de imagens selecionadas.
- Matriz Express e Premium com diagnósticos de extensões, infraestrutura, seções e disponibilidade comercial.
- Regeneração com simulação, candidata revisável, autorização por token, histórico privado e rollback de `event.ts`.
- Proteção compartilhada de destinos privados na conversão, na criação de clientes e no histórico. Bloqueia gravações em saídas públicas conhecidas, dentro de sites identificáveis ou através de links simbólicos.
- Documentação de instalação, entrega, manutenção, privacidade e diagnóstico. As verificações pendentes constam nas [limitações conhecidas](references/known-limitations.md).
- Registro da [homologação no Microsoft Excel desktop](references/known-limitations.md#homologação-manual-no-microsoft-excel) com os 11 resultados aprovados informados pelo operador.
- Registro da [auditoria online de dependências](references/known-limitations.md#auditoria-online-de-dependências-para-a-v120) e da revalidação com Pillow 13.0.0.
- Correção dos avisos que bloqueavam a liberação, com Pillow `>=13.0.0,<14` e seleção explícita dos decodificadores na abertura de originais, derivados e variantes.
- Atualização do instalador do ambiente virtual para pip 26.3, com verificação do SHA-256 na instalação documentada. A reauditoria online retornou zero avisos para as 21 versões Python instaladas.
