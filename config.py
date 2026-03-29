#!/usr/bin/env python3
"""Configurações e flags para o JXL Analyzer"""

# =============================================================================
# FLAGS DE CONTROLE
# =============================================================================

# Manter arquivos JXL gerados para verificação visual a olho
KEEP_JXL_FILES = True

# Converter JXLs para TIFF e colocar em pasta separada para teste no Capture One
CONVERT_TO_TIFF = True
TIFF_OUTPUT_FOLDER = "./tiff_output"

# Gerar gráfico/tabela automaticamente após análise
GENERATE_VISUALIZATION = True
OUTPUT_TABLE_PNG = "JXL_ANALYSIS_TABLE.png"

# Modo paralelo (aproveita multi-core)
PARALLEL_WORKERS = 8  # Ajuste conforme seu CPU (5950X = 8-16)

# =============================================================================
# PARÂMETROS DE ANÁLISE
# =============================================================================

# Distâncias a serem testadas
DISTANCES = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0]

# Effort levels para comparar (pode ser [7], [9], ou [7, 9] para comparar)
EFFORT_LEVELS = [9]

# Arquivo fonte (TIFF original)
SOURCE_TIFF = "../ORIGINAL_DSC_0022_ProPhotoRGB_v1.tif"

# Prefixo para arquivos de saída
OUTPUT_PREFIX = "Z7"

# =============================================================================
# CONFIGURAÇÕES DE MÉTRICAS
# =============================================================================

# Casas decimais para cada métrica no output
DECIMALS = {
    'jxl_mb': 2,
    'ge_50': 8,
    'ge_40': 8,
    'ge_30': 8,
    'ge_20': 8,
    'range_40_50': 8,
    'range_30_40': 8,
    'range_20_30': 8,
    'under_20': 8,
    'snr_mean': 2,
}

# Colunas para exportação Excel/CSV
EXPORT_COLUMNS = [
    'distance',
    'effort',
    'jxl_mb',
    'snr_mean',
    'ge_50',
    'ge_40',
    'ge_30',
    'ge_20',
    'range_40_50',
    'range_30_40',
    'range_20_30',
    'under_20',
]
