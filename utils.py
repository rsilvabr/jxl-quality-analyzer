#!/usr/bin/env python3
"""Funções utilitárias para cálculo de métricas SNR"""
import numpy as np
import tifffile
from pathlib import Path


def calc_all_metrics(original, recon):
    """
    Calcular todas as métricas de SNR entre imagem original e reconstruída.
    
    Args:
        original: numpy array uint16 da imagem original
        recon: numpy array uint16 da imagem reconstruída
    
    Returns:
        dict com métricas calculadas
    """
    diff = np.abs(original.astype(np.float64) - recon.astype(np.float64))
    error_percent = diff / 655.35
    
    # SNR por pixel
    snr_per_pixel = np.where(error_percent < 0.0001, 100, 
                             -20 * np.log10(error_percent / 100))
    snr_flat = snr_per_pixel.flatten()
    total = len(snr_flat)
    
    # Acumulados (>= threshold)
    snr_ge_50 = np.sum(snr_flat >= 50) / total * 100
    snr_ge_40 = np.sum(snr_flat >= 40) / total * 100
    snr_ge_30 = np.sum(snr_flat >= 30) / total * 100
    snr_ge_20 = np.sum(snr_flat >= 20) / total * 100
    
    # Ranges específicos
    snr_40_50 = np.sum((snr_flat >= 40) & (snr_flat < 50)) / total * 100
    snr_30_40 = np.sum((snr_flat >= 30) & (snr_flat < 40)) / total * 100
    snr_20_30 = np.sum((snr_flat >= 20) & (snr_flat < 30)) / total * 100
    snr_under_20 = np.sum(snr_flat < 20) / total * 100
    
    # SNR médio (baseado no erro médio)
    mean_err = error_percent.mean()
    snr_mean = -20 * np.log10(mean_err / 100) if mean_err > 0 else 99
    
    return {
        'ge_50': round(snr_ge_50, 8),
        'ge_40': round(snr_ge_40, 8),
        'ge_30': round(snr_ge_30, 8),
        'ge_20': round(snr_ge_20, 8),
        'range_40_50': round(snr_40_50, 8),
        'range_30_40': round(snr_30_40, 8),
        'range_20_30': round(snr_20_30, 8),
        'under_20': round(snr_under_20, 8),
        'snr_mean': round(snr_mean, 2),
    }


def load_tiff(filepath):
    """Carregar TIFF e retornar array numpy uint16"""
    with tifffile.TiffFile(filepath) as tif:
        img = tif.series[0].asarray().astype(np.uint16)
    return img


def ensure_dir(path):
    """Garantir que diretório existe"""
    Path(path).mkdir(parents=True, exist_ok=True)


def format_bytes(size_bytes):
    """Formatar bytes para unidade legível"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"


def print_progress_bar(iteration, total, prefix='', suffix='', length=50):
    """Printar barra de progresso no console"""
    percent = f"{100 * (iteration / float(total)):.1f}"
    filled_length = int(length * iteration // total)
    bar = '█' * filled_length + '-' * (length - filled_length)
    print(f'\r{prefix} |{bar}| {percent}% {suffix}', end='', flush=True)
    if iteration == total:
        print()
