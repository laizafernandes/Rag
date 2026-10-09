-- Adicionar coluna 'prefixo' na tabela api_keys para identificação visual segura
ALTER TABLE public.api_keys ADD COLUMN IF NOT EXISTS prefixo TEXT;
