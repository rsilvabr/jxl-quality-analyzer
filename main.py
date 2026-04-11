#!/usr/bin/env python3
"""
JXL Analyzer - Ferramenta completa de análise de compressão JXL

Uso:
    python main.py

Configurações em config.py
"""
import subprocess
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import sys

# Importar módulos locais
from config import (
    KEEP_JXL_FILES, CONVERT_TO_TIFF, TIFF_OUTPUT_FOLDER,
    GENERATE_VISUALIZATION, OUTPUT_TABLE_PNG, PARALLEL_WORKERS,
    DISTANCES, EFFORT_LEVELS, SOURCE_TIFF, OUTPUT_PREFIX
)

# Definir TIFF_FOLDER no topo para evitar NameError
TIFF_FOLDER = Path(TIFF_OUTPUT_FOLDER) if CONVERT_TO_TIFF else None
from utils import ensure_dir, print_progress_bar
from jxl_processor import JXLProcessor
from visualization import create_analysis_table, create_comparison_chart, export_to_csv


def check_dependencies():
    """Verificar se cjxl, djxl e magick estão instalados"""
    deps = {
        'cjxl': 'JPEG XL encoder',
        'djxl': 'JPEG XL decoder', 
        'magick': 'ImageMagick'
    }
    
    missing = []
    for cmd, name in deps.items():
        try:
            result = subprocess.run([cmd, '--version'], capture_output=True)
            if result.returncode != 0:
                missing.append(f"{name} ({cmd})")
        except FileNotFoundError:
            missing.append(f"{name} ({cmd})")
    
    if missing:
        print("❌ Dependências faltando:")
        for m in missing:
            print(f"   - {m}")
        print("\nInstale:")
        print("   - libjxl (cjxl, djxl): https://github.com/libjxl/libjxl")
        print("   - ImageMagick: https://imagemagick.org")
        sys.exit(1)
    
    print("✅ Todas as dependências encontradas")


def print_config():
    """Printar configuração atual"""
    print("\n" + "="*60)
    print("CONFIGURAÇÃO ATUAL")
    print("="*60)
    print(f"Source: {SOURCE_TIFF}")
    print(f"Distâncias: {DISTANCES}")
    print(f"Effort levels: {EFFORT_LEVELS}")
    print(f"Workers: {PARALLEL_WORKERS}")
    print(f"Manter JXL: {KEEP_JXL_FILES}")
    print(f"Converter TIFF: {CONVERT_TO_TIFF}")
    if CONVERT_TO_TIFF:
        print(f"Pasta TIFF: {TIFF_OUTPUT_FOLDER}")
    print(f"Gerar visualização: {GENERATE_VISUALIZATION}")
    print("="*60 + "\n")


def process_all_efforts():
    """Processar todos os effort levels configurados"""
    all_results = {}
    
    for effort in EFFORT_LEVELS:
        print(f"\n{'='*60}")
        print(f"PROCESSANDO EFFORT = {effort}")
        print(f"{'='*60}")
        
        # Inicializar processor
        processor = JXLProcessor(
            source_tiff=SOURCE_TIFF,
            keep_jxl=KEEP_JXL_FILES,
            convert_tiff=CONVERT_TO_TIFF,
            tiff_folder=TIFF_FOLDER
        )
        
        results = []
        errors = []
        total_start = time.time()
        
        # Processar em paralelo
        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(processor.process_distance, d, effort, OUTPUT_PREFIX): d 
                for d in DISTANCES
            }
            
            completed = 0
            for future in as_completed(futures):
                d = futures[future]
                completed += 1
                
                try:
                    result = future.result()
                    if 'error' in result:
                        print(f"\n❌ d={d}: {result['error']}")
                        errors.append(result)
                    else:
                        results.append(result)
                        # Imprimir resultado com nova linha ANTES da progress bar
                        print(f"\n✅ d={d:>5.2f}: {result['jxl_mb']:>6.2f}MB | "
                              f"SNR:{result['snr_mean']:>5.1f}dB | "
                              f">40dB:{result['ge_40']:>6.2f}%", end='')
                except Exception as e:
                    print(f"\n❌ d={d}: {str(e)[:50]}")
                    errors.append({'distance': d, 'effort': effort, 'error': str(e)})
                
                # Progress bar na mesma linha
                percent = int(100 * completed / len(DISTANCES))
                bar = '█' * (percent // 5) + '-' * (20 - percent // 5)
                print(f'\rProgress: |{bar}| {percent}%', end='', flush=True)
        
        print("\n")  # Nova linha após progress bar
        
        # Ordenar resultados
        results.sort(key=lambda x: x['distance'])
        all_results[effort] = {'results': results, 'errors': errors}
        
        # Tempo
        elapsed = time.time() - total_start
        print(f"\nEffort {effort} completo em {elapsed/60:.1f} minutos")
        print(f"Sucessos: {len(results)}, Erros: {len(errors)}")
        
        # Salvar JSON individual
        json_file = f'RESULTS_EFFORT_{effort}.json'
        with open(json_file, 'w') as f:
            json.dump({
                'effort': effort,
                'source': SOURCE_TIFF,
                'total_time_seconds': round(elapsed, 2),
                'results': results,
                'errors': errors
            }, f, indent=2)
        print(f"JSON salvo: {json_file}")
    
    return all_results


def generate_outputs(all_results):
    """Gerar visualizações e exports"""
    if not GENERATE_VISUALIZATION:
        return
    
    print("\n" + "="*60)
    print("GERANDO VISUALIZAÇÕES")
    print("="*60)
    
    for effort, data in all_results.items():
        results = data['results']
        if not results:
            continue
        
        # Tabela individual
        table_file = f'JXL_TABLE_EFFORT_{effort}.png'
        create_analysis_table(results, table_file, [effort])
        
        # CSV
        csv_file = f'RESULTS_EFFORT_{effort}.csv'
        export_to_csv(results, csv_file)
    
    # Comparativo se tiver 2 efforts
    if len(all_results) == 2:
        efforts = list(all_results.keys())
        e7_data = all_results[efforts[0]]['results']
        e9_data = all_results[efforts[1]]['results']
        if e7_data and e9_data:
            create_comparison_chart(e7_data, e9_data, "JXL_EFFORT_COMPARISON.png")


def print_summary(all_results):
    """Printar resumo final"""
    print("\n" + "="*80)
    print("RESUMO FINAL")
    print("="*80)
    
    for effort, data in all_results.items():
        print(f"\n--- Effort {effort} ---")
        print(f"{'d':>6} | {'MB':>7} | {'SNR':>6} | {'>40dB':>8} | {'<20dB':>10}")
        print("-"*50)
        for r in data['results']:
            print(f"{r['distance']:>6.2f} | {r['jxl_mb']:>7.2f} | {r['snr_mean']:>6.1f} | "
                  f"{r['ge_40']:>8.2f} | {r['under_20']:>10.6f}")
    
    print("\n" + "="*80)


def main():
    """Função principal"""
    print("\n" + "="*60)
    print("JXL ANALYZER - Análise de Compressão JPEG XL")
    print("="*60)
    
    # Verificações
    check_dependencies()
    print_config()
    
    # Criar pasta TIFF se necessário
    if CONVERT_TO_TIFF:
        global TIFF_FOLDER
        TIFF_FOLDER = Path(TIFF_OUTPUT_FOLDER)
        ensure_dir(TIFF_FOLDER)
        print(f"Pasta TIFF: {TIFF_FOLDER.absolute()}\n")
    
    # Processar
    all_results = process_all_efforts()
    
    # Gerar outputs
    generate_outputs(all_results)
    
    # Resumo
    print_summary(all_results)
    
    print("\n✅ Análise completa!")


if __name__ == '__main__':
    main()
