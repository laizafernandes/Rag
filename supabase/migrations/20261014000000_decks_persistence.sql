-- ==============================================================================
-- Migração: Persistência Durável e Versionamento de Decks Executivos (Katalisis)
-- Data: 14/10/2026
-- ==============================================================================

-- 1. Tabela de Decks Executivos (PowerPoint .pptx gerados e versionados)
create table if not exists decks (
  id uuid primary key default gen_random_uuid(),
  projeto_id uuid not null references projetos(id) on delete cascade,
  tipo text not null check (tipo in ('proposta_comercial', 'kickoff', 'followup_semanal', 'entrega_final')),
  versao int not null default 1 check (versao >= 1),
  semana int check (semana is null or semana >= 1),
  deck_anterior_id uuid references decks(id) on delete set null,
  titulo_projeto text not null,
  caminho_arquivo text not null,
  nome_arquivo_download text not null,
  template_usado text,
  is_template_oficial boolean default false,
  status text not null default 'concluido' check (status in ('concluido', 'processando', 'erro')),
  status_revisao text not null default 'rascunho' check (status_revisao in ('rascunho', 'em_revisao', 'aprovado', 'arquivado')),
  notas_revisao text,
  resumo_mudancas text,
  alertas text[] default array[]::text[],
  slides jsonb not null default '[]'::jsonb,
  metadados jsonb default '{}'::jsonb,
  criado_por uuid references perfis(id),
  revisado_por uuid references perfis(id),
  criado_em timestamptz default now(),
  atualizado_em timestamptz default now(),
  revisado_em timestamptz,
  constraint uq_decks_projeto_tipo_versao unique (projeto_id, tipo, versao)
);

-- Índices de consulta e linhagem
create index if not exists idx_decks_projeto on decks(projeto_id);
create index if not exists idx_decks_anterior on decks(deck_anterior_id);
create index if not exists idx_decks_status_revisao on decks(status_revisao);
create index if not exists idx_decks_criado_em on decks(criado_em desc);
create index if not exists idx_decks_versao on decks(projeto_id, tipo, versao desc);

-- Comentários descritivos para governança
comment on table decks is 'Armazena metadados, slides e referências a arquivos PPTX gerados para projetos Katalisis.';
comment on column decks.id is 'Chave primária do deck gerado.';
comment on column decks.projeto_id is 'Projeto ao qual a apresentação pertence (isolamento hermético).';
comment on column decks.tipo is 'Tipo de deck: proposta_comercial, kickoff, followup_semanal, entrega_final.';
comment on column decks.versao is 'Número sequencial da versão incremental.';
comment on column decks.deck_anterior_id is 'Ponteiro para a versão anterior na cadeia de evolução semanal.';
comment on column decks.caminho_arquivo is 'Caminho seguro do arquivo PPTX renderizado em storage durável.';
comment on column decks.slides is 'JSON estruturado contendo Action Titles, bullets, métricas, takeaways e fontes RAG/JEV.';

-- 2. Habilitação de Row Level Security (RLS)
alter table decks enable row level security;

-- Política de RLS: apenas membros da equipe ou sócios/administradores acessam os decks do projeto
create policy "Decks restritos aos membros do projeto" on decks
  for all using (is_member(projeto_id));

-- Trigger de atualização de timestamp
create trigger set_decks_updated_at
  before update on decks
  for each row execute function public.handle_updated_at();
