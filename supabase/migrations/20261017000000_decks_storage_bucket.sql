-- ==============================================================================
-- Migração: Bucket Privado 'apresentacoes' e Persistência Cloud de Decks Executivos
-- Data: 17/10/2026
-- ==============================================================================

-- 1. Provisionamento Idempotente do Bucket Privado 'apresentacoes' no Supabase Storage
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'apresentacoes',
    'apresentacoes',
    false,
    52428800, -- 50 MB
    ARRAY[
        'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'application/octet-stream'
    ]
)
ON CONFLICT (id) DO UPDATE SET
    public = false,
    file_size_limit = 52428800,
    allowed_mime_types = ARRAY[
        'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'application/octet-stream'
    ];

-- 2. Políticas de Segurança e Acesso no Storage (RLS para storage.objects)
-- Isolamento hermético: apenas membros com permissão no projeto acessam os arquivos da pasta {projeto_id}/

DROP POLICY IF EXISTS "Storage: Upload de apresentacoes para membros do projeto" ON storage.objects;
CREATE POLICY "Storage: Upload de apresentacoes para membros do projeto"
    ON storage.objects FOR INSERT
    WITH CHECK (
        bucket_id = 'apresentacoes'
        AND (
            auth.role() = 'service_role'
            OR EXISTS (
                SELECT 1 FROM public.projetos p
                WHERE p.id::text = (storage.foldername(name))[1]
                AND public.is_member(p.id)
            )
        )
    );

DROP POLICY IF EXISTS "Storage: Leitura de apresentacoes para membros do projeto" ON storage.objects;
CREATE POLICY "Storage: Leitura de apresentacoes para membros do projeto"
    ON storage.objects FOR SELECT
    USING (
        bucket_id = 'apresentacoes'
        AND (
            auth.role() = 'service_role'
            OR EXISTS (
                SELECT 1 FROM public.projetos p
                WHERE p.id::text = (storage.foldername(name))[1]
                AND public.is_member(p.id)
            )
        )
    );

DROP POLICY IF EXISTS "Storage: Exclusao de apresentacoes para membros do projeto" ON storage.objects;
CREATE POLICY "Storage: Exclusao de apresentacoes para membros do projeto"
    ON storage.objects FOR DELETE
    USING (
        bucket_id = 'apresentacoes'
        AND (
            auth.role() = 'service_role'
            OR EXISTS (
                SELECT 1 FROM public.projetos p
                WHERE p.id::text = (storage.foldername(name))[1]
                AND public.is_member(p.id)
            )
        )
    );

-- 3. Extensão da Tabela 'decks' para Rastreabilidade de Storage e Integridade Criptográfica
ALTER TABLE public.decks
    ADD COLUMN IF NOT EXISTS caminho_storage text,
    ADD COLUMN IF NOT EXISTS tamanho_bytes bigint,
    ADD COLUMN IF NOT EXISTS hash_sha256 text;

CREATE INDEX IF NOT EXISTS idx_decks_caminho_storage ON public.decks(caminho_storage);

COMMENT ON COLUMN public.decks.caminho_storage IS 'Caminho determinístico do objeto no Supabase Storage ({projeto_id}/{deck_id}.pptx).';
COMMENT ON COLUMN public.decks.tamanho_bytes IS 'Tamanho exato do arquivo PPTX persistido no Storage em bytes.';
COMMENT ON COLUMN public.decks.hash_sha256 IS 'Digest criptográfico SHA-256 do arquivo para validação estrita de integridade.';
