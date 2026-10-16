-- ==============================================================================
-- Migração: Modelo de Dados Plataforma Katalisis (Consultoria Estratégica)
-- Data: 10/10/2026
-- ==============================================================================

-- Habilitar extensão pgvector se não estiver ativa
create extension if not exists vector with schema extensions;

-- 1. Papéis e Perfis de Usuários na Firma
create table if not exists perfis (
  id uuid primary key references auth.users on delete cascade,
  nome text not null,
  cargo text,
  papel text not null check (papel in ('admin', 'socio', 'gerente', 'consultor')),
  ativo boolean default true,
  criado_em timestamptz default now()
);

-- Trigger de Proteção contra Escalonamento de Privilégio em Perfis
CREATE OR REPLACE FUNCTION public.trg_bloqueia_escalonamento_papel()
RETURNS TRIGGER AS $$
DECLARE
    v_is_admin boolean := false;
BEGIN
    -- 1. Permite operações administrativas legítimas (service_role ou postgres)
    IF current_user IN ('service_role', 'postgres') THEN
        RETURN NEW;
    END IF;

    -- 2. Checa se o usuário atual autenticado possui papel de admin confirmado
    SELECT EXISTS (
        SELECT 1 FROM public.perfis
        WHERE id = auth.uid() AND papel = 'admin'
    ) INTO v_is_admin;

    -- 3. No INSERT: se usuário comum tentar inserir papel elevado, força 'consultor'
    IF TG_OP = 'INSERT' THEN
        IF NOT v_is_admin THEN
            NEW.papel := 'consultor';
        END IF;

    -- 4. No UPDATE: se tentar alterar papel sem ser admin, bloqueia imediatamente
    ELSIF TG_OP = 'UPDATE' THEN
        IF NEW.papel IS DISTINCT FROM OLD.papel AND NOT v_is_admin THEN
            RAISE EXCEPTION 'Apenas administradores podem alterar o papel de um usuário.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY INVOKER SET search_path = '';

DROP TRIGGER IF EXISTS trg_perfis_papel_protect ON public.perfis;
CREATE TRIGGER trg_perfis_papel_protect
    BEFORE INSERT OR UPDATE OF papel ON public.perfis
    FOR EACH ROW
    EXECUTE FUNCTION public.trg_bloqueia_escalonamento_papel();

-- 2. Projetos em Andamento (Área de Trabalho Restrita)
create table if not exists projetos (
  id uuid primary key default gen_random_uuid(),
  codinome text not null,                -- "Projeto Alpha", "Projeto Beta"
  titulo text not null,                  -- "Entrada no mercado de biometano"
  cliente text not null,                 -- Nome real do cliente (visível só aos membros)
  setor text not null,                   -- "Energia", "Varejo", "Agronegócio", etc.
  tipo text not null check (tipo in ('Crescimento', 'Competitividade', 'Produtividade', 'Desenvolvimento')),
  natureza text not null,                -- "Tamanho de mercado", "Diagnóstico operacional", etc.
  escopo text,
  hipotese text,
  perguntas text[],
  inicio date,
  fim date,
  status text not null default 'andamento' check (status in ('andamento', 'encerramento', 'encerrado')),
  oportunidade_id uuid,                  -- Referência ao funil comercial
  criado_por uuid not null references perfis(id),
  criado_em timestamptz default now(),
  atualizado_em timestamptz default now()
);

-- 3. Membros do Projeto (Controle de Acesso por Equipe)
create table if not exists projeto_membros (
  projeto_id uuid references projetos(id) on delete cascade,
  usuario_id uuid references perfis(id) on delete cascade,
  papel text not null check (papel in ('lider', 'socio', 'membro')),
  funcao text,                           -- "Gerente de Projeto", "Consultor", "Analista"
  adicionado_em timestamptz default now(),
  primary key (projeto_id, usuario_id)
);

-- Trigger para vincular atomicamente o criador do projeto como 'lider' em projeto_membros
CREATE OR REPLACE FUNCTION public.trg_projetos_criador_membro_sync()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.criado_por IS NOT NULL THEN
        INSERT INTO public.projeto_membros (projeto_id, usuario_id, papel, funcao)
        VALUES (NEW.id, NEW.criado_por, 'lider', 'Líder / Criador do Projeto')
        ON CONFLICT (projeto_id, usuario_id) DO NOTHING;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = '';

DROP TRIGGER IF EXISTS trg_projetos_criador_membro ON public.projetos;
CREATE TRIGGER trg_projetos_criador_membro
    AFTER INSERT ON public.projetos
    FOR EACH ROW
    EXECUTE FUNCTION public.trg_projetos_criador_membro_sync();

-- 4. Marcos e Entregáveis do Projeto
create table if not exists marcos (
  id uuid primary key default gen_random_uuid(),
  projeto_id uuid references projetos(id) on delete cascade,
  nome text not null,
  data date,
  status text not null default 'pendente' check (status in ('pendente', 'em_andamento', 'concluido')),
  criado_em timestamptz default now()
);

create table if not exists entregaveis (
  id uuid primary key default gen_random_uuid(),
  projeto_id uuid references projetos(id) on delete cascade,
  nome text not null,
  status text not null default 'a_fazer' check (status in ('a_fazer', 'em_revisao', 'aprovado')),
  criado_em timestamptz default now()
);

-- 5. Documentos da Área de Trabalho
create table if not exists documentos (
  id uuid primary key default gen_random_uuid(),
  projeto_id uuid references projetos(id) on delete cascade,
  nome text not null,
  caminho_storage text not null,
  mime text,
  tamanho bigint,
  hash text,
  origem text check (origem in ('proposta', 'equipe', 'cliente', 'estudio', 'pesquisa')),
  status text not null default 'na_fila' check (status in ('na_fila', 'processando', 'pronto', 'erro')),
  erro text,
  tentativas int default 0,
  enviado_por uuid references perfis(id),
  criado_em timestamptz default now()
);

-- 6. Trechos Indexados (Projeto e Acervo com Localização Precisa)
create table if not exists trechos (
  id uuid primary key default gen_random_uuid(),
  zona text not null check (zona in ('projeto', 'acervo')),
  projeto_id uuid references projetos(id) on delete cascade,
  acervo_id uuid,
  documento_id uuid not null,
  local text,                            -- "slide 14", "p. 3", "aba Preços"
  conteudo text not null,
  embedding extensions.vector(1536),
  busca tsvector,
  criado_em timestamptz default now()
);

create index if not exists idx_trechos_projeto on trechos(projeto_id);
create index if not exists idx_trechos_zona on trechos(zona);
create index if not exists idx_trechos_busca on trechos using gin(busca);

-- 7. Funil de Oportunidades & Propostas Comerciais
create table if not exists oportunidades (
  id uuid primary key default gen_random_uuid(),
  cliente text not null,
  titulo text not null,
  setor text not null,
  tipo text not null check (tipo in ('Crescimento', 'Competitividade', 'Produtividade', 'Desenvolvimento')),
  natureza text,
  descricao text,
  valor_estimado numeric,
  enviar_ate date,
  etapa text not null default 'oportunidade' check (etapa in ('oportunidade', 'elaboracao', 'enviada', 'negociacao', 'ganha', 'perdida')),
  responsavel uuid references perfis(id),
  referencias uuid[],                    -- IDs do acervo de projetos passados
  documento_proposta text,
  projeto_id uuid references projetos(id) on delete set null,
  etapa_desde timestamptz default now(),
  criado_em timestamptz default now()
);

-- 8. Encerramento & Curadoria (Aprovação Arquivo por Arquivo)
create table if not exists encerramento_decisoes (
  projeto_id uuid references projetos(id) on delete cascade,
  documento_id uuid references documentos(id) on delete cascade,
  decisao text not null default 'nao' check (decisao in ('vai', 'anon', 'nao')),
  alertas jsonb,                         -- Dados sensíveis detectados (nomes, CNPJs, etc.)
  atualizado_em timestamptz default now(),
  primary key (projeto_id, documento_id)
);

-- 9. Acervo da Firma (Conhecimento Compartilhado e Anonimizado)
create table if not exists acervo_projetos (
  id uuid primary key default gen_random_uuid(),
  projeto_origem uuid references projetos(id) on delete set null,
  titulo text not null,
  cliente_anonimizado text not null,     -- Ex: "Grande distribuidora de combustíveis (Sudeste)"
  setor text not null,
  tipo text not null,
  natureza text,
  ano int not null,
  pergunta text,
  resultado text,
  metodos text[],
  embedding_ficha extensions.vector(1536),
  publicado_por uuid references perfis(id),
  publicado_em timestamptz default now(),
  aprovado_por_socio uuid references perfis(id)
);

create table if not exists acervo_documentos (
  id uuid primary key default gen_random_uuid(),
  acervo_id uuid references acervo_projetos(id) on delete cascade,
  nome text not null,
  caminho_storage text not null,
  anonimizado boolean default false,
  criado_em timestamptz default now()
);

-- 10. Trilha de Auditoria (Governança e LGPD)
create table if not exists auditoria (
  id bigserial primary key,
  usuario_id uuid references perfis(id) on delete set null,
  acao text not null,                    -- "publicacao_acervo", "exclusao_projeto", "exportacao"
  alvo text not null,
  detalhes jsonb,
  em timestamptz default now()
);

-- ==============================================================================
-- Políticas de Segurança (Row Level Security - RLS)
-- ==============================================================================

alter table perfis enable row level security;
alter table projetos enable row level security;
alter table projeto_membros enable row level security;
alter table documentos enable row level security;
alter table trechos enable row level security;
alter table oportunidades enable row level security;
alter table encerramento_decisoes enable row level security;
alter table acervo_projetos enable row level security;
alter table acervo_documentos enable row level security;
alter table auditoria enable row level security;

-- Função auxiliar: checa se usuário é membro ativo do projeto ou sócio/admin ativo
create or replace function is_member(p_id uuid) returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.projeto_membros pm
    join public.perfis p on p.id = pm.usuario_id
    where pm.projeto_id = p_id and pm.usuario_id = auth.uid() and p.ativo = true
  ) or exists (
    select 1 from public.perfis where id = auth.uid() and papel in ('socio', 'admin') and ativo = true
  );
$$;

-- Políticas de perfis: todos os autenticados veem quem trabalha na firma
create policy "Perfis visíveis para autenticados" on perfis
  for select using (auth.role() = 'authenticated');

-- Políticas de projetos: só membros veem detalhes e cliente real
create policy "Projetos acessíveis por membros" on projetos
  for select using (is_member(id));

create policy "Gerentes e sócios criam projetos" on projetos
  for insert with check (
    criado_por = auth.uid()
    and exists (select 1 from perfis where id = auth.uid() and papel in ('admin', 'socio', 'gerente') and ativo = true)
  );

create policy "Membros editam projetos" on projetos
  for update using (is_member(id));

-- Políticas de documentos: restritos aos membros da equipe
create policy "Documentos restritos aos membros" on documentos
  for all using (is_member(projeto_id));

-- Políticas de trechos: acervo é público para a firma; projeto é restrito aos membros
create policy "Trechos de acervo para todos, projeto para membros" on trechos
  for select
  to authenticated
  using (
    (zona = 'acervo')
    or (zona = 'projeto' and is_member(projeto_id))
  );

-- Políticas de acervo: visível para todos os funcionários ativos da firma
create policy "Acervo visível para toda a firma" on acervo_projetos
  for select using (auth.role() = 'authenticated');

create policy "Acervo documentos visíveis para a firma" on acervo_documentos
  for select using (auth.role() = 'authenticated');

-- Políticas do funil de oportunidades: visível para todos da firma
create policy "Oportunidades visíveis para a firma" on oportunidades
  for all using (auth.role() = 'authenticated');
