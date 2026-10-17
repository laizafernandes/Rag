-- ==============================================================================
-- Migração: Observabilidade, Auditoria Administrativa e Governança Operacional
-- Data: 17/10/2026
-- Objetivo: Evolução do contrato de auditoria, criação das tabelas de alertas
--           de segurança, rastreabilidade de entregas, integridade e imutabilidade.
-- ==============================================================================

-- 1. Evolução da tabela de Auditoria com novas colunas padronizadas
DO $$
BEGIN
    -- projeto_id (uuid sem FK restritiva para preservar a trilha mesmo após exclusão de projetos)
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = 'auditoria' AND column_name = 'projeto_id'
    ) THEN
        ALTER TABLE public.auditoria ADD COLUMN projeto_id uuid;
    END IF;

    -- tipo_recurso
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = 'auditoria' AND column_name = 'tipo_recurso'
    ) THEN
        ALTER TABLE public.auditoria ADD COLUMN tipo_recurso text;
    END IF;

    -- recurso_id
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = 'auditoria' AND column_name = 'recurso_id'
    ) THEN
        ALTER TABLE public.auditoria ADD COLUMN recurso_id text;
    END IF;

    -- resultado ('sucesso', 'negado', 'falha')
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = 'auditoria' AND column_name = 'resultado'
    ) THEN
        ALTER TABLE public.auditoria ADD COLUMN resultado text DEFAULT 'sucesso';
    END IF;

    -- request_id
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = 'auditoria' AND column_name = 'request_id'
    ) THEN
        ALTER TABLE public.auditoria ADD COLUMN request_id text;
    END IF;
END $$;

-- 2. Retrocompatibilidade: preencher colunas a partir de detalhes jsonb para registros legados
UPDATE public.auditoria
SET 
    projeto_id = CASE 
        WHEN projeto_id IS NULL AND detalhes->>'projeto_id' IS NOT NULL 
        THEN (detalhes->>'projeto_id')::uuid 
        ELSE projeto_id 
    END,
    tipo_recurso = CASE 
        WHEN tipo_recurso IS NULL AND detalhes->>'documento_id' IS NOT NULL THEN 'documento'
        WHEN tipo_recurso IS NULL AND detalhes->>'deck_id' IS NOT NULL THEN 'apresentacao'
        WHEN tipo_recurso IS NULL AND detalhes->>'projeto_id' IS NOT NULL THEN 'projeto'
        ELSE tipo_recurso 
    END,
    recurso_id = CASE 
        WHEN recurso_id IS NULL AND detalhes->>'documento_id' IS NOT NULL THEN detalhes->>'documento_id'
        WHEN recurso_id IS NULL AND detalhes->>'deck_id' IS NOT NULL THEN detalhes->>'deck_id'
        WHEN recurso_id IS NULL AND detalhes->>'projeto_id' IS NOT NULL THEN detalhes->>'projeto_id'
        ELSE recurso_id 
    END,
    resultado = COALESCE(resultado, 'sucesso')
WHERE projeto_id IS NULL OR tipo_recurso IS NULL OR resultado IS NULL;

-- 3. Índices otimizados para consultas, filtros e ordenação na trilha de auditoria
CREATE INDEX IF NOT EXISTS idx_auditoria_em ON public.auditoria(em DESC);
CREATE INDEX IF NOT EXISTS idx_auditoria_projeto_id ON public.auditoria(projeto_id);
CREATE INDEX IF NOT EXISTS idx_auditoria_resultado ON public.auditoria(resultado);
CREATE INDEX IF NOT EXISTS idx_auditoria_acao ON public.auditoria(acao);
CREATE INDEX IF NOT EXISTS idx_auditoria_request_id ON public.auditoria(request_id);
CREATE INDEX IF NOT EXISTS idx_auditoria_tipo_recurso ON public.auditoria(tipo_recurso);

-- 4. Tabela de Alertas de Segurança Operacional
CREATE TABLE IF NOT EXISTS public.alertas_seguranca (
    id bigserial PRIMARY KEY,
    regra text NOT NULL,                                    -- 'tentativas_acesso_negado', 'exclusao_apresentacao_aprovada', etc.
    severidade text NOT NULL,                               -- 'informativa', 'baixa', 'media', 'alta', 'critica'
    status text NOT NULL DEFAULT 'aberto',                  -- 'aberto', 'reconhecido', 'resolvido', 'descartado'
    titulo text NOT NULL,
    descricao text,
    primeira_ocorrencia timestamptz DEFAULT now(),
    ultima_ocorrencia timestamptz DEFAULT now(),
    total_eventos integer DEFAULT 1,
    chave_deduplicacao text NOT NULL,
    detalhes jsonb DEFAULT '{}'::jsonb,
    resolvido_por uuid REFERENCES public.perfis(id) ON DELETE SET NULL,
    resolvido_em timestamptz,
    criado_em timestamptz DEFAULT now(),
    atualizado_em timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_alertas_status ON public.alertas_seguranca(status);
CREATE INDEX IF NOT EXISTS idx_alertas_severidade ON public.alertas_seguranca(severidade);
CREATE INDEX IF NOT EXISTS idx_alertas_chave_dedup ON public.alertas_seguranca(chave_deduplicacao);
CREATE INDEX IF NOT EXISTS idx_alertas_ultima_ocorrencia ON public.alertas_seguranca(ultima_ocorrencia DESC);

-- 5. Tabela de Entregas e Notificações de Alertas (com retentativas e idempotência)
CREATE TABLE IF NOT EXISTS public.alertas_entregas (
    id bigserial PRIMARY KEY,
    alerta_id bigint NOT NULL REFERENCES public.alertas_seguranca(id) ON DELETE CASCADE,
    canal text NOT NULL,                                    -- 'email', 'slack', 'webhook'
    status text NOT NULL DEFAULT 'pendente',                -- 'pendente', 'entregue', 'falha'
    tentativas integer DEFAULT 0,
    destinatario text,
    erro text,
    enviado_em timestamptz,
    criado_em timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_alertas_entregas_alerta_id ON public.alertas_entregas(alerta_id);
CREATE INDEX IF NOT EXISTS idx_alertas_entregas_status ON public.alertas_entregas(status);

-- 6. Políticas de RLS para as novas tabelas
ALTER TABLE public.alertas_seguranca ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.alertas_entregas ENABLE ROW LEVEL SECURITY;

-- Apenas administradores e sócios autenticados podem consultar alertas
CREATE POLICY "Alertas acessíveis apenas por sócios e admins" ON public.alertas_seguranca
    FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.perfis 
            WHERE id = auth.uid() 
              AND papel IN ('socio', 'admin') 
              AND ativo = true
        )
    );

CREATE POLICY "Entregas acessíveis apenas por sócios e admins" ON public.alertas_entregas
    FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.perfis 
            WHERE id = auth.uid() 
              AND papel IN ('socio', 'admin') 
              AND ativo = true
        )
    );

-- 7. Função de salvaguarda de imutabilidade da trilha de auditoria
-- Previne UPDATE e DELETE acidentais na tabela auditoria via SQL regular
CREATE OR REPLACE FUNCTION public.proteger_imutabilidade_auditoria()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'A trilha de auditoria é estritamente imutável (append-only). Não é permitido alterar ou excluir eventos registrados.';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_proteger_auditoria ON public.auditoria;
CREATE TRIGGER trg_proteger_auditoria
BEFORE UPDATE OR DELETE ON public.auditoria
FOR EACH ROW EXECUTE FUNCTION public.proteger_imutabilidade_auditoria();
