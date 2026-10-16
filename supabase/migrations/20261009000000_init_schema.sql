-- ==============================================================================
-- Migração Inicial: Tabelas do MVP RAG com Ontologia
-- Supabase PostgreSQL + pgvector + RLS + Storage Policies
-- ==============================================================================

-- 0. Schema para extensões isoladas
CREATE SCHEMA IF NOT EXISTS extensions;

-- 1. Extensões necessárias
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS "pgcrypto" WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS "vector" WITH SCHEMA extensions;

-- 2. Tabela de Projetos
CREATE TABLE IF NOT EXISTS public.projetos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nome TEXT NOT NULL,
    descricao TEXT,
    criado_por UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now())
);

-- Índices para projetos
CREATE INDEX IF NOT EXISTS idx_projetos_criado_por ON public.projetos(criado_por);
CREATE INDEX IF NOT EXISTS idx_projetos_criado_em ON public.projetos(criado_em DESC);

-- 3. Tabela de Documentos
-- Status: na_fila | processando | pronto | erro
CREATE TABLE IF NOT EXISTS public.documentos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    projeto_id UUID NOT NULL REFERENCES public.projetos(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    caminho_storage TEXT NOT NULL,
    tipo TEXT NOT NULL, -- pdf, docx, pptx, txt, md
    tamanho BIGINT NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'na_fila' CHECK (status IN ('na_fila', 'processando', 'pronto', 'erro')),
    erro TEXT,
    metadados JSONB DEFAULT '{}'::jsonb,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now()),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now())
);

-- Índices para documentos
CREATE INDEX IF NOT EXISTS idx_documentos_projeto_id ON public.documentos(projeto_id);
CREATE INDEX IF NOT EXISTS idx_documentos_status ON public.documentos(status);
CREATE INDEX IF NOT EXISTS idx_documentos_criado_em ON public.documentos(criado_em DESC);

-- 4. Tabela de Chaves de API (para MCP e integrações externas)
CREATE TABLE IF NOT EXISTS public.api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    projeto_id UUID NOT NULL REFERENCES public.projetos(id) ON DELETE CASCADE,
    hash_da_chave TEXT NOT NULL,
    nome TEXT DEFAULT 'Chave Padrão MCP',
    criado_por UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    criada_em TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now()),
    expira_em TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now() + interval '90 days'),
    revogada_em TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_api_keys_projeto_id ON public.api_keys(projeto_id);
CREATE INDEX IF NOT EXISTS idx_api_keys_hash ON public.api_keys(hash_da_chave);

-- Trigger para atualizar data de modificação em documentos
CREATE OR REPLACE FUNCTION public.handle_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.atualizado_em = timezone('utc'::text, now());
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_documentos_updated_at
    BEFORE UPDATE ON public.documentos
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_updated_at();

-- ==============================================================================
-- 5. Row Level Security (RLS)
-- ==============================================================================

ALTER TABLE public.projetos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_keys ENABLE ROW LEVEL SECURITY;

-- Políticas para Projetos (usuário só vê e gerencia os seus)
CREATE POLICY "Projetos: Usuário pode selecionar seus próprios projetos"
    ON public.projetos FOR SELECT
    USING (auth.uid() = criado_por);

CREATE POLICY "Projetos: Usuário pode inserir seus próprios projetos"
    ON public.projetos FOR INSERT
    WITH CHECK (auth.uid() = criado_por);

CREATE POLICY "Projetos: Usuário pode atualizar seus próprios projetos"
    ON public.projetos FOR UPDATE
    USING (auth.uid() = criado_por)
    WITH CHECK (auth.uid() = criado_por);

CREATE POLICY "Projetos: Usuário pode deletar seus próprios projetos"
    ON public.projetos FOR DELETE
    USING (auth.uid() = criado_por);

-- Políticas para Documentos (baseado na propriedade do projeto)
CREATE POLICY "Documentos: Usuário pode selecionar documentos de seus projetos"
    ON public.documentos FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id = public.documentos.projeto_id
            AND public.projetos.criado_por = auth.uid()
        )
    );

CREATE POLICY "Documentos: Usuário pode inserir documentos em seus projetos"
    ON public.documentos FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id = public.documentos.projeto_id
            AND public.projetos.criado_por = auth.uid()
        )
    );

CREATE POLICY "Documentos: Usuário pode atualizar documentos em seus projetos"
    ON public.documentos FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id = public.documentos.projeto_id
            AND public.projetos.criado_por = auth.uid()
        )
    );

CREATE POLICY "Documentos: Usuário pode deletar documentos de seus projetos"
    ON public.documentos FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id = public.documentos.projeto_id
            AND public.projetos.criado_por = auth.uid()
        )
    );

-- Políticas para API Keys
CREATE POLICY "API Keys: Usuário pode ver chaves de seus projetos"
    ON public.api_keys FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id = public.api_keys.projeto_id
            AND public.projetos.criado_por = auth.uid()
        )
    );

CREATE POLICY "API Keys: Usuário pode gerenciar chaves de seus projetos"
    ON public.api_keys FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id = public.api_keys.projeto_id
            AND public.projetos.criado_por = auth.uid()
        )
    );

-- ==============================================================================
-- 6. Storage Bucket e Políticas
-- ==============================================================================
-- Inserir bucket 'documentos' se não existir
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'documentos',
    'documentos',
    false,
    52428800, -- 50 MB
    ARRAY[
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'text/plain',
        'text/markdown'
    ]
)
ON CONFLICT (id) DO UPDATE SET
    public = false,
    file_size_limit = 52428800;

-- Política de Storage: Usuário pode fazer upload apenas para pastas de projetos que possui
-- Estrutura de caminho: "{projeto_id}/{documento_id}_{nome_do_arquivo}"
CREATE POLICY "Storage: Upload para projetos próprios"
    ON storage.objects FOR INSERT
    WITH CHECK (
        bucket_id = 'documentos'
        AND EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id::text = (storage.foldername(name))[1]
            AND public.projetos.criado_por = auth.uid()
        )
    );

CREATE POLICY "Storage: Leitura de arquivos de projetos próprios"
    ON storage.objects FOR SELECT
    USING (
        bucket_id = 'documentos'
        AND (
            auth.role() = 'service_role'
            OR EXISTS (
                SELECT 1 FROM public.projetos
                WHERE public.projetos.id::text = (storage.foldername(name))[1]
                AND public.projetos.criado_por = auth.uid()
            )
        )
    );

CREATE POLICY "Storage: Exclusão de arquivos de projetos próprios"
    ON storage.objects FOR DELETE
    USING (
        bucket_id = 'documentos'
        AND EXISTS (
            SELECT 1 FROM public.projetos
            WHERE public.projetos.id::text = (storage.foldername(name))[1]
            AND public.projetos.criado_por = auth.uid()
        )
    );
