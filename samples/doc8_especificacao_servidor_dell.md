# Especificação Técnica de Infraestrutura: Servidor Dell PowerEdge R740

**Equipamento:** Servidor Dell PowerEdge R740  
**Área Proprietária:** Área de Infraestrutura e TI  
**Responsável Operacional:** Lucas Mendes  
**Finalidade:** Hospedagem dos nós de processamento vetorial e banco PostgreSQL  

## 1. Configurações de Hardware
- Processadores: 2x Intel Xeon Silver 4214R (24 cores / 48 threads)
- Memória RAM: 128 GB DDR4 ECC
- Armazenamento: 4x SSD NVMe 1.92 TB em RAID 10
- Interfaces de Rede: 4x 10GbE SFP+ redundantes

## 2. Processo de Manutenção e Backup
O Processo de Backup Diário executa snapshots criptografados para o Supabase Storage.
A temperatura operacional deve ser mantida entre 18°C e 24°C, monitorada pela Norma ASHRAE TC 9.9.
