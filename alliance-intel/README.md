# Alliance Intel (temporario)

Site Streamlit com leitura restrita do Supabase para NWG, DS Intel e Tarefas Douradas, sem acesso ao computador de visitantes.

## Publicar / atualizar
- App: `alliance-intel/streamlit_app.py` neste repositorio.
- Streamlit Secrets obrigatorios: `ACCESS_PASSWORD` (12+ caracteres), `ADMIN_PASSWORD` (diferente) e `GROQ_API_KEY`.
- Opcional: `GROQ_MODEL = "openai/gpt-oss-20b"`. Modelos previstos: `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`.
- No site: informe ACCESS_PASSWORD, abra **CSV** (canto superior direito), digite ADMIN_PASSWORD e envie o CSV exportado do Alliance Intel.


## Alliance Intel sem CSV: sincronizacao automatica NWG

Uma unica instalacao e necessaria no Supabase que hospeda o LWHUD:

1. No Supabase SQL Editor do projeto usado pelo DS Intel, execute o arquivo
   `alliance-intel/alliance_reader_setup.sql` deste repositorio.
   O script valida que o role `lw_ds_streamlit_reader` ja existe e so concede
   EXECUTE em `lw_ds_private.nwg_alliance_snapshot()`, fixado em NWG/1512.
   Nao crie um novo usuario e nao use service_role.
2. Mantenha o `DS_DATABASE_URL` existente nos Streamlit Secrets. Se o DS Intel
   estava apenas na configuracao legada `DS_SUPABASE_URL`, configure
   `DS_DATABASE_URL` conforme a secao DS Intel. Nunca coloque a URL no GitHub.
3. Reinicie o Streamlit e acesse Alliance Intel. Sem CSV, o servidor le a funcao
   automaticamente quando houver visitas/interacoes apos vencer o cache de 30 min.
   Visitantes sem atividade nao geram novas consultas nem ha cron.
4. A tela informa a ultima captura. Se nao houve `al.rank` nas ultimas 24h,
   usa a projecao de perfis com alerta: nao e uma lista de membros confirmada
   e pode conter pessoas que deixaram a alianca. Capture `al.rank` no HUD
   para obter uma lista mais atual.
5. CSV e mantido somente como alternativa administrativa quando a leitura falhar.

Protecoes: consulta fixa sem parametros; resposta de no maximo 200 jogadores
e 128 KiB; sem UID na resposta; as credenciais ficam no Streamlit;
PostgreSQL usa verificacao TLS e timeout de 8 s; cache compartilhado no
processo por 1.800 s, incluindo erros; no maximo 48 tentativas de leitura
por dia UTC *por processo*. Reinicios ou multiplas instancias nao
constituem um limite global de cobranca do Supabase. Nao ha gravacoes
adicionais no banco.

Validacao somente do numero e da origem, no SQL Editor:
```sql
WITH snapshot AS (
  SELECT lw_ds_private.nwg_alliance_snapshot() AS value
)
SELECT jsonb_array_length(value->'players') AS jogadores,
       value->>'source' AS origem,
       value->>'snapshot_at' AS ultima_captura
FROM snapshot;
```

Testes locais offline: `cd alliance-intel && python -m unittest test_alliance_live -v`.
A conexao real e o SQL precisam ser validados no projeto de destino;
este repositorio nao executa migrations automaticamente.

## Tarefas Douradas (Streamlit)

O portal inclui um terceiro modulo, **Tarefas Douradas**, ao lado de Alliance
Intel e DS Intel. O modulo lista tarefas de outros servidores (exceto 1512),
niveis 5, 6 e 7, capturadas pelo coletor LWHUD.

- Reutiliza o MESMO DS_DATABASE_URL, a mesma funcao de snapshot NWG
  e o mesmo cache compartilhado de 30 minutos. A nova consulta de tarefas
  ocorre DENTRO da funcao SQL atual; nao adiciona conexoes/requests do site.
- SQL: reexecute `alliance-intel/alliance_reader_setup.sql` no Supabase
  ja usado pelo Streamlit. Mantem todas as permissoes e funcionalidades
  anteriores. A funcao passa a retornar `golden_tasks` (ate 100 registros)
  junto de `players` e `alliances`.
- A consulta faz apenas SELECT limitado da projecao ja existente
  `public.lw_hud_current_records`, sem acessar UIDs, sem cron e sem escrita.
- A lista e filtravel por servidor, nivel, status e coordenadas; exporta CSV
  sem UID. O status `unknown` nao vira `Com saque disponivel` apenas por
  haver saques restantes. A prontidao exige observacao explicita.
- O ciclo fecha diariamente as 23h (America/Sao_Paulo), inclusive se
  o navegador continuar exibindo o cache. Sem captura nova no LWHUD,
  as tarefas do ciclo novo nao aparecem.
- Se a atualizacao SQL ainda nao ocorreu, o modulo mostra um aviso,
  sem derrubar Alliance Intel ou DS Intel. Falhas usam o mesmo cache
  e limite de ate 48 consultas/dia UTC POR INSTANCIA (nao garantia global).

Validacao no SQL Editor (sem identificar jogadores):
```sql
WITH s AS (SELECT lw_ds_private.nwg_alliance_snapshot() AS dados)
SELECT
  dados ? 'golden_tasks' AS tarefas_ativadas,
  jsonb_array_length(dados->'golden_tasks') AS tarefas_encontradas,
  dados->>'golden_task_cycle' AS inicio_do_ciclo
FROM s;
```

Teste local sem banco, rede, Streamlit ou GitHub Actions:
`cd alliance-intel && python -m unittest test_golden_tasks_web -v`.
A consulta real do Supabase requer validacao apos o SQL ser executado no projeto.

## Painel Alliance Intel (Streamlit)

A partir do snapshot NWG/1512 ja usado pela tela de IA, o site oferece
cinco abas: Visao geral, Membros, Rankings, Comparacoes e IA.

- Visao geral: total de perfis observados, soma de poder e kills observados,
  cobertura dos campos e graficos por cargo/profissao.
- Membros: pesquisa, filtros de cargo/profissao, dados numericos ordenaveis,
  e download de CSV UTF-8 sem UID e com protecao contra formulas.
- Rankings: posicoes calculadas somente entre perfis observados, por poder,
  kills, poder de herois, tropas, nivel de profissao, HQ e score Arena.
  Nao confundir com rankings oficiais do jogo.
- Comparacoes entre aliancas do servidor 1512: selecione quaisquer duas
  aliancas que tenham registros capturados nos ultimos 7 dias (rank.get).
  Compare poder da alianca, abates, numero de membros informado e ranking
  por poder quando disponiveis. Campos ausentes ficam vazios; nada inventado.
  A comparacao interna entre cargos/profissoes NWG continua em uma secao
  expansivel. Sem acesso a perfis ou UIDs de membros de outras aliancas.
  Para ativar, REEXECUTE o arquivo alliance_reader_setup.sql no Supabase.
  A funcao existente nwg_alliance_snapshot() passa a retornar tambem
  uma lista limitada a 80 resumos de aliancas, sem criar nova credencial.
  A tela nao adiciona nova conexao ou novo ciclo de consultas, mas a funcao
  realiza leitura agregada adicional dentro da mesma chamada.
  Em caso de capturas ausentes, a interface pede nova abertura do ranking
  de aliancas no jogo.
- IA: funcionalidade antiga preservada, somente a pergunta vai ao Groq.

Todas as abas reutilizam o mesmo cache Supabase de 30 minutos,
sem novas chamadas de rede ou credenciais; o SQL instalado faz uma leitura
limitada dos agregados de outras aliancas. Suporte PT/EN/ZH/TR. Quando a origem e
'profiles/identities', os valores podem incluir ex-membros. Todas as somas
e medias estao claramente rotuladas como observadas, nunca oficiais.

Teste de regressao offline:
  cd alliance-intel
  python -m unittest test_alliance_dashboard -v

## Interface
- Tela principal: painel NWG com visao geral, membros, rankings, comparacoes e IA.
- Aba Membros: busca, filtros e exportacao sem UID.
- Seletor de idioma: PT / EN / ZH simplificado / TR.
- 6 equipes equilibradas por poder podem ser geradas mesmo sem Groq.
- O admin pode clicar em **Testar Groq** dentro de **CSV** para ver o codigo de erro.
- Respostas de calculo sao geradas localmente: Groq recebe somente a pergunta, nunca os jogadores.

## Profissão e nível (CSV novo do HUD)
- Faça upload do CSV exportado na aba Alliance Intel -> Members.
- As colunas `Profissão (código)` e `Nível profissão` são importadas e exibidas.
- Filtre por profissão na aba Jogadores ou pergunte no chat:
  - `Quantos jogadores da profissão tipo 2?`
  - `Quem tem o maior nível de profissão?`
  - `Qual a profissão de Alice?`
  - `Quantos por profissão?`
- A IA apenas interpreta perguntas; os cálculos são locais com o CSV.
- Mapeamento confirmado pelo administrador:
  - `Tipo 101` = Engenheiro (Engineer).
  - `Tipo 102` = War Leader.
- Os nomes são mostrados no idioma selecionado, preservando o código entre parênteses.
- Outros códigos permanecem numéricos, sem adivinhação.
- O CSV não é alterado nem publicado no GitHub.
- CSVs antigos sem essas colunas continuam aceitos e mostram valores vazios.
- UID é usado apenas para deduplicação na importação e é descartado antes
  de disponibilizar os dados no portal.
- Testes locais opcionais, sem GitHub Actions: `cd alliance-intel && python -m unittest test_career -v`.

## Erro Groq 403
403 significa acesso negado; pode ser bloqueio do modelo nas permissões da conta/projeto.
Use o botao **Testar Groq** para receber o codigo especifico.
Confira https://console.groq.com/settings/limits e os limites de gastos.
Uma troca de modelo so ajuda se o novo estiver permitido no seu projeto.
Nao ha como confirmar a autorizacao sem a chave configurada no proprio Streamlit.

## Privacidade e limites
- Nao adicione CSV, UID, senha, chave Groq ou Secrets ao GitHub. Este repositorio e publico.
- UID e excluido na ingestao; dados ficam em memoria na instancia Streamlit.
- O upload nao e persistente. Apos reiniciar o site, o administrador deve enviar outro CSV.
- Uma senha de acesso compartilhada pode ser repassada. E um sistema temporario, sem contas individuais.
- Entrada do CSV e perguntas nunca sao executadas como SQL ou Python.
- Nenhuma GitHub Action, novo banco ou infraestrutura adicional e necessaria.


## DS Intel (optional)

The portal now has a DS Intel section after login, even without an Alliance CSV upload. Existing CSV and Groq features are unchanged. DS uses a dedicated, read-only PostgreSQL login through the Supabase Session pooler. No Authentication user is required. First execute the existing LWHUD `ds_intel_cloud_setup.sql`, then `ds_reader_setup.sql` in this directory; it returns a randomly generated reader password. In Supabase Connect > Session pooler, copy the exact host and use the generated reader username/password in the single private Streamlit secret:

```toml
DS_DATABASE_URL = "postgresql://lw_ds_streamlit_reader.PROJECT_REF:GENERATED_PASSWORD@POOLER_HOST:5432/postgres"
```

The reader is restricted by RLS to NWG server 1512, current matches, and explicit column grants. The SQL script must be adapted deliberately for a different alliance. Existing installations may optionally keep the former Auth RPC reader configuration instead, without setting DS_DATABASE_URL:

```toml
DS_SUPABASE_URL = "https://PROJECT.supabase.co"
DS_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
DS_READ_EMAIL = "reader@example.com"
DS_READ_PASSWORD = "separate-reader-password"
```

Never commit actual credentials. DS Intel uses the existing ACCESS_PASSWORD portal login; visitors do not need Supabase accounts or a second access code. The dedicated reader credentials stay in server-side Streamlit Secrets. Do not use a service-role key. Execute the LWHUD database setup and authorize the actual desktop collector separately. Do not grant DS publication to an unverified installation. For the database login route, the new reader SQL replaces the reader portion of the former Auth grant script. DS rosters and rival hypotheses are captured by the HUD, cached for five minutes, and removed weekly in the database. Draft plans are session-local, not official/shared. PNG in EN/PT/TR/ZH and CSV are generated deterministically, without Groq. Web CSV player IDs are match-specific pseudonyms. The map is an original schematic based on the classic arrangement, not an exact game screenshot. The CJK fonts are installed via packages.txt; for local testing install fonts-noto-cjk, fonts-noto-core, fonts-dejavu-core on Linux or Microsoft YaHei on Windows.

Desktop/web planner source is identical; copy ds_intel.py and ds_intel_render.py from LWHUD when updating either. No live Supabase integration test is possible until the owner executes setup and configures the reader.

The PostgreSQL reader obtains Supabase's hosted root CA once per process using authenticated HTTPS from the official Supabase Studio certificate download URL. It uses a temporary CA file for psycopg with `sslmode=verify-full` (certificate and hostname verification). No additional secret is required. If the CA download or validation fails, the reader refuses the database connection; it does not fall back to unverified SSL.

### Free-plan budget
One shared in-process cache per reader configuration; a lock coalesces concurrent refreshes. No timer or auto-polling. The 300-second TTL also applies to failures, with at most 96 refresh attempts per UTC day per running app process. PostgreSQL returns at most eight matches and refuses JSON larger than 131072 bytes before transfer. The client additionally checks size and structure. When the limit is reached or refresh fails, the previous snapshot may be served with a stale warning, but it is discarded at the Saturday 06:00 UTC cutoff. Process restarts reset the local attempt counter; this is not a global Supabase quota counter. PNG and CSV are generated locally; no Storage or Groq calls. UI labels, diagnostics and validation errors support PT/EN/TR/ZH; CSV machine keys and player names remain unchanged. See the separate LWHUD DS publish budget SQL for independent write limits.

### PNG fonts
Streamlit Community Cloud installs Linux font dependencies from `packages.txt` at repository root. The required Debian packages are `fonts-noto-cjk`, `fonts-noto-core`, and `fonts-dejavu-core`. The resolver validates combined coverage across installed fonts, selects the Simplified Chinese face of the Noto CJK collection, and preserves multilingual player names using per-character font fallback. No font downloads are performed at render time, and no database calls or additional Secrets are required. If fonts are missing, inspect the hosting dependency installation logs; the app must have installed the root `packages.txt`. A full redeploy or reboot clears the prior in-process font state. Local regression tests exercise four-language PNG rendering with the required font packages installed.
