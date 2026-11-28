# Limitações conhecidas e pendências de validação

| Área | Limite ou situação atual |
| --- | --- |
| Implantação do Starter v1.0.0 | O site é destinado à raiz do domínio ou subdomínio. Um prefixo como `/evento/` exige adaptação e teste de roteamento, caminhos estáticos e SEO. Na exportação, fases e estados calculados no build precisam de nova exportação quando mudarem. |
| EventConfig v1 | Contrato serializável para hero, sobre, palestrantes, programação, localização, inscrição e rodapé. Integrações, rotas dedicadas e seções fora do contrato exigem adaptação. Consulte a [matriz técnica e comercial](briefing-contract.md#compatibilidade-técnica-e-comercial). |
| Imagens Premium | O gerador instala retratos e imagem social quando elegíveis. Imagens de hero, logotipo do evento, logotipos individuais e galeria exigem extensão ou trabalho em Theme e Content. |
| Variantes e metadados | As variantes de retrato são preparadas manualmente. O Builder copia os bytes escolhidos, incluindo metadados e transparência. Conversão, remoção de EXIF e revisão visual pertencem à preparação do derivado. |
| Institucional sem data | O briefing pode ser validado estruturalmente sem data. O gerador v1 exige data e fuso. Projete estrutura institucional, navegação e SEO em uma adaptação aprovada. |
| Configuração personalizada | Alterações manuais de `event.ts`, comentários, imports ou código fora do literal esperado requerem revisão humana. O gerador não faz mesclagem automática de TypeScript. |
| Histórico e rollback | O histórico é associado ao caminho do site. A restauração abrange os bytes de `event.ts` e exige que o arquivo atual corresponda à versão esperada. Theme, componentes, imagens, dependências e conteúdo implantado têm recuperação própria. Avalie novamente autorizações antes de restaurar uma versão antiga em produção. |
| Atomicidade | A troca de `event.ts` é atômica no sistema de arquivos. A operação com histórico, imagens e configuração abrange vários arquivos. Uma queda pode deixar imagens ou diretórios para inspeção. Siga a [recuperação após interrupção](troubleshooting.md#recuperar-após-uma-interrupção). |
| Starter local | O `src/content/event.ts` local tem `experience.hero` com `mode: "premium"`. Esse ramo admite apenas `mode` e produz TS2353. A demonstração da tag v1.0.0 usa Express. Confirme a origem da cópia antes de atribuir o erro ao gerador. |
| Microsoft Excel desktop | **Aprovado conforme relato do operador.** Consulte o [registro da homologação](#homologação-manual-no-microsoft-excel). |
| Hospedagem AWS | **Pendente para a etapa 10.** Validar caminhos estáticos, HTTPS, cache, controle de acesso quando previsto, retirada de ativos e rollback em ambiente de homologação. |

## Homologação manual no Microsoft Excel

Resultados informados pelo operador na etapa 09.8.8.2.

| Verificação | Resultado informado |
| --- | --- |
| Abertura sem mensagens de erro ou reparação | Aprovado |
| Proteção dos cabeçalhos | Aprovado |
| Edição dos campos obrigatórios | Aprovado |
| Edição dos campos opcionais | Aprovado |
| Listas suspensas | Aprovado |
| Validação de datas e horários | Aprovado |
| Validação de valores monetários | Aprovado |
| Referências de IDs entre abas | Aprovado |
| Expansão de linhas além dos intervalos previstos | Aprovado |
| Abas opcionais vazias | Aprovado |
| Salvamento e reabertura com as configurações preservadas | Aprovado |

O registro cobre a operação no Excel. A suíte do conversor continua sendo uma verificação independente. Nenhum arquivo salvo pelo operador foi fornecido para reconversão nesta etapa.

## Auditoria online de dependências para a v1.2.0

Auditoria inicial da etapa 09.8.8.2 em 28/11/2026. A consulta por versão ao PyPI cobriu 21 pacotes instalados no ambiente do Builder, incluindo dependências diretas, transitivas e o pip. Os avisos foram deduplicados por identificador GHSA e classificados pela GitHub Advisory Database.

| Componente | Achados e aplicabilidade |
| --- | --- |
| Pillow 12.3.0, dependência direta | 42 avisos distintos. São 5 críticos, 24 altos e 13 moderados. O Builder chama `Image.open()` antes de conferir a extensão, o que torna aplicáveis avisos de indisponibilidade na abertura de GIF e XBM. Outros avisos exigem APIs de gravação, transformação, redimensionamento ou decodificação que precisam ser avaliadas separadamente. A gravidade publicada para o pacote e a exposição do Builder são verificações distintas. [PyPI por versão](https://pypi.org/pypi/pillow/12.3.0/json) · [GIF](https://github.com/advisories/GHSA-74r2-7ff9-mjj2) · [XBM](https://github.com/advisories/GHSA-xgh8-jp6q-p5x8) |
| pip 25.1.1, ferramenta do ambiente | 6 avisos distintos, com 5 moderados e 1 baixo. A exposição é na instalação de pacotes. A conversão e a geração executam sem invocar pip. [PyPI por versão](https://pypi.org/pypi/pip/25.1.1/json) |
| Demais pacotes Python | O PyPI retornou zero avisos para as outras 19 versões instaladas, incluindo as transitivas. |
| Starter v1.0.0 | O registro oficial npm retornou zero avisos na auditoria online do lockfile integral da tag. A leitura incluiu dependências diretas, transitivas, de desenvolvimento e opcionais. O hash SHA-256 do lockfile foi preservado. |

### Revalidação do Pillow na etapa 09.8.8.3

A faixa mudou de `Pillow>=11,<13` para `Pillow>=13.0.0,<14`. O ambiente virtual carregou a versão 13.0.0 e a nova consulta ao PyPI retornou zero avisos para essa versão e para as demais dependências do Builder. Naquele momento, seis avisos continuavam associados ao pip 25.1.1. O Pillow 13 declara Python 3.11 ou superior, o mesmo mínimo do Builder. A execução local usou Python 3.13.5. [Metadados e segurança do Pillow 13.0.0](https://pypi.org/project/pillow/13.0.0/)

O validador de materiais e o gerador selecionam os decodificadores antes de abrir a imagem. JPEG, PNG, WebP, GIF, AVIF e ICO continuam no fluxo nativo com a extensão correspondente. BMP e TIFF também podem ser verificados como materiais. XBM e SVG ficam fora da inspeção raster. Para nomes sem extensão reconhecida usados como material de imagem, a identificação fica restrita à lista raster suportada. A verificação mantém os limites de dimensão do Pillow e a cópia dos bytes autorizados. [API de abertura do Pillow](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.open)

### Segurança do instalador na etapa 09.8.8.4

Os seis avisos do pip 25.1.1 se aplicavam a operações de instalação. As versões de correção abaixo são as indicadas nos respectivos avisos.

| Aviso | Gravidade | Primeira versão corrigida |
| --- | --- | --- |
| [CVE-2025-8869](https://github.com/advisories/GHSA-4xh5-x5gv-qwph) | Moderada | 25.3 |
| [CVE-2026-1703](https://github.com/advisories/GHSA-6vgw-5pg2-w6jp) | Baixa | 26.0 |
| [CVE-2026-3219](https://github.com/advisories/GHSA-58qw-9mgm-455v) | Moderada | 26.1 |
| [CVE-2026-6357](https://github.com/advisories/GHSA-jp4c-xjxw-mgf9) | Moderada | 26.1 |
| [CVE-2026-8643](https://github.com/advisories/GHSA-wf93-45jw-7689) | Moderada | 26.1.2 |
| [CVE-2026-13346](https://github.com/advisories/GHSA-qwm4-qh6w-59xr) | Moderada | 26.2 |

O ambiente virtual com Python 3.13.5 recebeu somente o pip 26.3, com o SHA-256 do wheel verificado. A nova auditoria online retornou zero avisos para as 21 versões instaladas, incluindo pip, Pillow e as dependências transitivas. A comparação do inventário confirmou que apenas o pip mudou. O [procedimento de instalação](../README.md#instalação) atualiza o instalador no ambiente virtual antes de instalar as bibliotecas. [pip 26.3 no PyPI](https://pypi.org/project/pip/26.3/)

**Parecer de versionamento da v1.2.0: aprovado com ressalvas.** A auditoria integrada da 09.8.8 verificou os cenários do Builder e os exports compatíveis. A 09.8.8.1 resolveu a gravação de arquivos privados em saídas públicas identificáveis. A 09.8.8.2 registrou os 11 critérios do Excel aprovados pelo operador e o resultado do npm da tag v1.0.0, com zero avisos. As etapas 09.8.8.3 e 09.8.8.4 resolveram os avisos do Pillow e do pip. As ressalvas são a homologação AWS na etapa 10, o TS2353 local do Starter em tratamento separado e a ausência de reconversão de uma planilha salva pelo operador, que não foi disponibilizada.
