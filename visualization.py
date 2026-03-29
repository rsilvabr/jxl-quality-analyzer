#!/usr/bin/env python3
"""Geração de visualizações (tabelas e gráficos)"""
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path


def create_analysis_table(results, output_file="JXL_ANALYSIS_TABLE.png", effort_levels=[9]):
    """
    Criar tabela de análise no estilo JXL_TABLE_COMPACT.
    
    Args:
        results: lista de dicts com resultados
        output_file: caminho para salvar PNG
        effort_levels: lista de efforts incluídos
    """
    # Configurar fonte
    plt.rcParams['font.family'] = 'Consolas'
    plt.rcParams['font.size'] = 9
    
    # Preparar dados
    data = []
    headers = ['d', 'MB', 'SNR', '>50dB', '>40dB', '>30dB', '>20dB', '40-50', '30-40', '20-30', '<20dB']
    
    for r in results:
        if 'error' in r:
            continue
        row = [
            f"{r['distance']:.2f}",
            f"{r['jxl_mb']:.2f}",
            f"{r['snr_mean']:.1f}",
            f"{r['ge_50']:.2f}",
            f"{r['ge_40']:.2f}",
            f"{r['ge_30']:.2f}",
            f"{r['ge_20']:.2f}",
            f"{r['range_40_50']:.2f}",
            f"{r['range_30_40']:.2f}",
            f"{r['range_20_30']:.2f}",
            f"{r['under_20']:.4f}",
        ]
        data.append(row)
    
    # Criar figura
    fig, ax = plt.subplots(figsize=(14, len(data) * 0.4 + 1))
    ax.axis('tight')
    ax.axis('off')
    
    # Criar tabela
    table = ax.table(
        cellText=data,
        colLabels=headers,
        loc='center',
        cellLoc='center',
        colColours=['#2C3E50'] * len(headers),
    )
    
    # Estilizar
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.8)
    
    # Cor do header
    for i in range(len(headers)):
        table[(0, i)].set_text_props(color='white', fontweight='bold')
    
    # Cores alternadas nas linhas
    for i in range(1, len(data) + 1):
        for j in range(len(headers)):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#F8F9FA')
            else:
                table[(i, j)].set_facecolor('white')
    
    # Destacar colunas críticas (>40dB e <20dB)
    for i in range(1, len(data) + 1):
        table[(i, 4)].set_facecolor('#D4EDDA')  # >40dB - verde claro
        table[(i, 10)].set_facecolor('#F8D7DA')  # <20dB - vermelho claro
    
    # Título
    effort_str = ','.join(map(str, effort_levels))
    plt.title(f'JXL Quality Analysis - Effort {effort_str}', fontsize=14, fontweight='bold', pad=20)
    
    # Salvar
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"Tabela salva: {output_file}")
    return output_file


def create_comparison_chart(results_e7, results_e9, output_file="JXL_E7_vs_E9.png"):
    """
    Criar gráfico comparativo effort 7 vs effort 9.
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('JXL Effort 7 vs Effort 9 Comparison', fontsize=16, fontweight='bold')
    
    # Extrair dados
    d7 = [r['distance'] for r in results_e7 if 'error' not in r]
    size7 = [r['jxl_mb'] for r in results_e7 if 'error' not in r]
    snr7 = [r['ge_40'] for r in results_e7 if 'error' not in r]
    
    d9 = [r['distance'] for r in results_e9 if 'error' not in r]
    size9 = [r['jxl_mb'] for r in results_e9 if 'error' not in r]
    snr9 = [r['ge_40'] for r in results_e9 if 'error' not in r]
    
    # 1. Tamanho vs Distância
    ax = axes[0, 0]
    ax.semilogy(d7, size7, 'o-', label='Effort 7', linewidth=2, markersize=6)
    ax.semilogy(d9, size9, 's-', label='Effort 9', linewidth=2, markersize=6)
    ax.set_xlabel('Distance (d)')
    ax.set_ylabel('File Size (MB)')
    ax.set_title('File Size Comparison')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 2. Qualidade (>40dB) vs Distância
    ax = axes[0, 1]
    ax.plot(d7, snr7, 'o-', label='Effort 7', linewidth=2, markersize=6)
    ax.plot(d9, snr9, 's-', label='Effort 9', linewidth=2, markersize=6)
    ax.set_xlabel('Distance (d)')
    ax.set_ylabel('% Pixels >40dB')
    ax.set_title('Quality Comparison (>40dB)')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 3. Economia de espaço
    ax = axes[1, 0]
    savings = [(s7 - s9) / s7 * 100 for s7, s9 in zip(size7, size9)]
    ax.bar(range(len(d9)), savings, color='green', alpha=0.6)
    ax.set_xticks(range(len(d9)))
    ax.set_xticklabels([f"{d:.2f}" for d in d9], rotation=45)
    ax.set_xlabel('Distance (d)')
    ax.set_ylabel('Space Saved (%)')
    ax.set_title('Effort 9 vs Effort 7 - Space Savings')
    ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    ax.grid(True, alpha=0.3, axis='y')
    
    # 4. Tabela resumo
    ax = axes[1, 1]
    ax.axis('off')
    
    table_data = []
    for i, d in enumerate(d9):
        if i < len(size7) and i < len(size9):
            diff = (size7[i] - size9[i]) / size7[i] * 100
            table_data.append([f"{d:.2f}", f"{size7[i]:.2f}", f"{size9[i]:.2f}", f"{diff:.1f}%"])
    
    table = ax.table(
        cellText=table_data,
        colLabels=['d', 'E7 (MB)', 'E9 (MB)', 'Save'],
        loc='center',
        cellLoc='center',
        colColours=['#2C3E50'] * 4,
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 2)
    for i in range(4):
        table[(0, i)].set_text_props(color='white', fontweight='bold')
    ax.set_title('Summary Table', pad=20)
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"Gráfico comparativo salvo: {output_file}")
    return output_file


def export_to_csv(results, output_file="JXL_ANALYSIS.csv"):
    """Exportar resultados para CSV (Excel-friendly)"""
    import csv
    
    if not results:
        print("Nenhum resultado para exportar")
        return
    
    # Pegar headers do primeiro resultado válido
    sample = next((r for r in results if 'error' not in r), None)
    if not sample:
        print("Nenhum resultado válido para exportar")
        return
    
    headers = list(sample.keys())
    
    with open(output_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for r in results:
            if 'error' not in r:
                writer.writerow(r)
    
    print(f"CSV exportado: {output_file}")
    return output_file
