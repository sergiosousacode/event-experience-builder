# Diagnóstico do Builder

Trabalhe a partir da raiz do Builder com o ambiente virtual ativo. Guarde relatórios e arquivos de entrada em área privada. Identifique qual comando emitiu o problema e corrija a fonte antes de repetir a etapa.

| Sintoma | Resolução |
| --- | --- |
| Aba, rótulo ou cabeçalho ausente, alterado ou duplicado | Use a aba e a célula indicadas pelo conversor. Restaure o nome literal da [planilha oficial](../assets/briefing-template.xlsx) e confira se a duplicação deslocou outro cabeçalho. |
| Campo obrigatório ausente, seção ativa vazia ou bloco em seção desativada | Preencha o campo apontado ou revise o seletor. Confira a lista de seções Express. Para JSON, observe o caminho no relatório e o [contrato](briefing-contract.md#normalização-e-ativação). |
| ID inexistente, duplicado ou ambíguo | Confira a aba de origem, espaços e maiúsculas. O conversor normaliza IDs. Dê um identificador único a cada registro no mesmo grupo e corrija os vínculos de dias, atividades, palestrantes e ativos. |
| URL inválida | Use HTTPS com domínio, sem espaços, credenciais ou parâmetros sigilosos. Para `officialOrigin`, remova caminho, consulta e fragmento. Confira também o destino de inscrição ou redirecionamento. |
| Data, hora, offset ou fuso incompatível | Use data local válida, horário `HH:mm` e fuso IANA. Na planilha, informe instantes como texto ISO com `Z` ou offset explícito. Confira a janela do evento, o fuso e a agenda. |
| `ARQUIVO_AUSENTE`, `ARQUIVO_CAMINHO` ou aviso de material | Confira `--materials-dir`, o caminho relativo da origem e o derivado espelhado. Para referência HTTPS, forneça um derivado local. Confira links simbólicos, formato, dimensões e autorização. |
| `DESTINO_DUPLICADO`, `DESTINO_CONFLITO` ou imagem pública de conteúdo diferente | Normalize a grafia de pastas e nomes. Reserve outro destino público quando os bytes forem diferentes e atualize o briefing e as referências da extensão. Revise a nova candidata. |
| `revisao-humana` ou comparação semântica indisponível | Use `--prepare`, compare o arquivo atual com a candidata e integre as mudanças manualmente. Use `--adopt` apenas com a geração anterior reproduzida byte a byte. |
| Token recusado | Confira o site, histórico, modo, briefing e materiais usados. Gere uma nova prévia, revise as diferenças e autorize o novo token. |
| Destino privado recusado | Use um diretório existente fora do site, como `documentos/`, com caminho direto e sem links simbólicos. Selecione a pasta com `--output` no conversor ou `--state-dir` no gerador. Se já houver arquivos em uma raiz servida, revise sua retirada antes de publicar. [Política de destinos](client-operations.md#destinos-aceitos-para-gravações-privadas) |
| TS2353 em `experience.hero` | Verifique se a cópia local declara a opção de hero no ramo Premium. Consulte a [pendência do Starter local](known-limitations.md). |

O conversor emite erro, aviso e resumo, com aba e célula quando determináveis. Corrija primeiro o erro de origem. O validador JSON retorna `0` sem erros impeditivos, `1` para falhas de validação e `2` para erros de entrada ou argumentos. `--overwrite` no conversor autoriza a troca do **JSON privado**. No gerador, o argumento legado tem [regras próprias](client-operations.md#regenerar-a-configuração-de-um-site-existente).

## Recuperar após uma interrupção

1. Confirme que a execução anterior terminou antes de editar ou repetir a operação. Preserve o `event.ts` atual, o histórico e a saída da tentativa para inspeção.
2. Refaça `--dry-run` com o mesmo caminho de site, pasta de estado, modo, briefing e materiais. Compare a configuração atual e a candidata. Use os hashes de `comparacao.json` e dos backups para confirmar qual versão está ativa.
3. Se a versão anterior continuar ativa, confira os destinos de imagens antes de autorizar uma nova candidata. Imagens idênticas são reutilizadas. Se a versão nova estiver ativa, faça a validação funcional ou execute o [rollback](client-operations.md#restaurar-uma-configuração) com o ID correto.
4. Se houver alteração manual, backup corrompido ou estado inconclusivo, preserve as cópias e resolva a recuperação manualmente. Revise os arquivos e diretórios residuais e confirme referências de componentes e extensões antes de qualquer remoção.
5. Valide a configuração recuperada e gere uma nova prévia. Trate qualquer recuperação em hospedagem como operação própria.
