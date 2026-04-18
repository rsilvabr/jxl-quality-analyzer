#!/usr/bin/env python3
"""
JXL vs JPEG Comprehensive Analyzer - PARALELIZADO
Compara JXL 16-bit, JXL 8-bit e JPEG 8-bit em múltiplas imagens
Usa ThreadPoolExecutor com N workers para paralelização máxima
"""
import subprocess
import os
import uuid
import json
import time
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Tuple
import numpy as np

from utils import load_tiff, calc_all_metrics, ensure_dir

# =============================================================================
# CONFIGURAÇÕES
# =============================================================================

# Pasta com TIFFs originais
TIFF_FOLDER = "E:/TIFF16"

# Número de imagens a usar (primeiros N arquivos)
NUM_IMAGES = 10

# Workers paralelos (Ryzen 5950X = 16 cores / 32 threads)
PARALLEL_WORKERS = 30

# Distâncias JXL (lossy)
JXL_DISTANCES = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0]

# Effort JXL
JXL_EFFORT = 7

# Qualidades JPEG
JPEG_QUALITIES = [100, 99, 95, 90, 85, 80, 70, 60, 50, 40, 30, 20, 10]

# Pasta de saída
OUTPUT_FOLDER = "./comparison_results"

# Manter arquivos intermediários?
KEEP_INTERMEDIATES = False


@dataclass
class ImageResult:
    """Resultados para uma única imagem"""
    image_name: str
    jxl_16bit: List[Dict] = field(default_factory=list)
    jxl_8bit: List[Dict] = field(default_factory=list)
    jpeg_8bit: List[Dict] = field(default_factory=list)


@dataclass
class Task:
    """Representa uma tarefa a ser executada"""
    tiff_path: str
    format_type: str  # 'jxl_16bit', 'jxl_8bit', 'jpeg'
    param: float      # distance ou quality
    image_name: str
    master_png: str   # path para PNG master (já criado)
    original_data: np.ndarray = None


@dataclass
class AggregatedResult:
    """Resultados agregados (média entre imagens)"""
    format_type: str
    param: float
    param_label: str
    avg_jxl_mb: float = 0.0
    avg_snr_mean: float = 0.0
    avg_ge_50: float = 0.0
    avg_ge_40: float = 0.0
    avg_ge_30: float = 0.0
    avg_ge_20: float = 0.0
    avg_range_40_50: float = 0.0
    avg_range_30_40: float = 0.0
    avg_range_20_30: float = 0.0
    avg_under_20: float = 0.0
    count: int = 0


def get_tiff_files():
    """Obter lista de arquivos TIFF"""
    tiff_path = Path(TIFF_FOLDER)
    files = sorted(tiff_path.glob("*.tif")) + sorted(tiff_path.glob("*.tiff"))
    return [str(f) for f in files[:NUM_IMAGES]]


def get_image_name(tiff_path):
    """Extrair nome da imagem do path"""
    return Path(tiff_path).stem


def ensure_png_master(tiff_path, bit_depth=16):
    """Garantir que existe PNG master do TIFF. ImageMagick pode gerar -0, -1 etc para multi-page."""
    name = get_image_name(tiff_path)
    png_single = f"{name}_master_{bit_depth}bit.png"
    png_multi = f"{name}_master_{bit_depth}bit-0.png"
    
    if Path(png_single).exists():
        return png_single
    if Path(png_multi).exists():
        return png_multi
    
    print(f"  Criando PNG master {bit_depth}-bit para {name}...")
    result = subprocess.run(
        ['magick', tiff_path, '-depth', str(bit_depth), png_single],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"Erro criando PNG master: {result.stderr}")
    
    # Retornar o que foi gerado
    if Path(png_single).exists():
        return png_single
    return png_multi


def compress_jxl(input_png, output_jxl, distance, effort):
    """Comprimir PNG para JXL"""
    result = subprocess.run([
        'cjxl', input_png, output_jxl,
        '-d', str(distance), '-e', str(effort)
    ], capture_output=True, text=True)
    
    if result.returncode != 0:
        return False, 0, result.stderr[:100]
    
    jxl_size = Path(output_jxl).stat().st_size / (1024*1024)
    return True, jxl_size, ""


def decompress_jxl(jxl_path, png_output):
    """Decomprimir JXL para PNG"""
    result = subprocess.run(
        ['djxl', jxl_path, png_output],
        capture_output=True, text=True
    )
    return result.returncode == 0


def compress_jpeg(input_png, output_jpg, quality):
    """Comprimir PNG para JPEG"""
    result = subprocess.run([
        'magick', input_png, '-quality', str(quality), output_jpg
    ], capture_output=True, text=True)
    
    if result.returncode != 0:
        return False, 0, result.stderr[:100]
    
    jpg_size = Path(output_jpg).stat().st_size / (1024*1024)
    return True, jpg_size, ""


def png_to_tiff(png_path, tiff_path, bit_depth=16):
    """Converter PNG para TIFF"""
    result = subprocess.run(
        ['magick', png_path, '-depth', str(bit_depth), tiff_path],
        capture_output=True, text=True
    )
    return result.returncode == 0


def jpeg_to_tiff(jpg_path, tiff_path, bit_depth=16):
    """Converter JPEG para TIFF"""
    result = subprocess.run(
        ['magick', jpg_path, '-depth', str(bit_depth), tiff_path],
        capture_output=True, text=True
    )
    return result.returncode == 0


def cleanup_files(files):
    """Remover arquivos temporários"""
    for f in files:
        if Path(f).exists():
            os.remove(f)


def process_jxl_16bit_task(task: Task) -> Dict:
    """Processar JXL 16-bit para uma distância"""
    name = task.image_name
    distance = task.param
    unique_id = uuid.uuid4().hex[:6]
    
    master_png = task.master_png
    jxl_name = f"{name}_d{distance}_e{JXL_EFFORT}_{unique_id}.jxl"
    temp_png = f"{name}_dec_{unique_id}.png"
    temp_tiff = f"{name}_dec_{unique_id}.tif"
    
    try:
        # Comprimir
        success, jxl_size, error = compress_jxl(master_png, jxl_name, distance, JXL_EFFORT)
        if not success:
            return {'error': f'cjxl: {error}', 'distance': distance, 'format': 'jxl_16bit'}
        
        # Decomprimir
        if not decompress_jxl(jxl_name, temp_png):
            cleanup_files([jxl_name])
            return {'error': 'djxl failed', 'distance': distance, 'format': 'jxl_16bit'}
        
        # Converter para TIFF
        if not png_to_tiff(temp_png, temp_tiff, 16):
            cleanup_files([jxl_name, temp_png])
            return {'error': 'magick failed', 'distance': distance, 'format': 'jxl_16bit'}
        
        # Calcular métricas
        recon = load_tiff(temp_tiff)
        if recon.ndim == 2:
            recon = recon[:, :, np.newaxis]
        
        metrics = calc_all_metrics(task.original_data, recon)
        
        # Cleanup
        cleanup_files([temp_png, temp_tiff])
        if not KEEP_INTERMEDIATES:
            cleanup_files([jxl_name])
        
        return {
            'format': 'jxl_16bit',
            'distance': distance,
            'jxl_mb': round(jxl_size, 2),
            **metrics
        }
        
    except Exception as e:
        cleanup_files([jxl_name, temp_png, temp_tiff])
        return {'error': str(e), 'distance': distance, 'format': 'jxl_16bit'}


def process_jxl_8bit_task(task: Task) -> Dict:
    """Processar JXL 8-bit para uma distância"""
    name = task.image_name
    distance = task.param
    unique_id = uuid.uuid4().hex[:6]
    
    master_png = task.master_png
    png_8bit = f"{name}_8bit_{unique_id}.png"
    jxl_name = f"{name}_8bit_d{distance}_e{JXL_EFFORT}_{unique_id}.jxl"
    temp_png = f"{name}_8bit_dec_{unique_id}.png"
    temp_tiff = f"{name}_8bit_dec_{unique_id}.tif"
    
    try:
        # Converter para PNG 8-bit
        result = subprocess.run(
            ['magick', master_png, '-depth', '8', png_8bit],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            return {'error': f'8bit conversion: {result.stderr}', 'distance': distance, 'format': 'jxl_8bit'}
        
        # Comprimir JXL 8-bit
        success, jxl_size, error = compress_jxl(png_8bit, jxl_name, distance, JXL_EFFORT)
        if not success:
            cleanup_files([png_8bit])
            return {'error': f'cjxl: {error}', 'distance': distance, 'format': 'jxl_8bit'}
        
        # Decomprimir
        if not decompress_jxl(jxl_name, temp_png):
            cleanup_files([png_8bit, jxl_name])
            return {'error': 'djxl failed', 'distance': distance, 'format': 'jxl_8bit'}
        
        # Converter para TIFF 16-bit para comparação justa
        if not png_to_tiff(temp_png, temp_tiff, 16):
            cleanup_files([png_8bit, jxl_name, temp_png])
            return {'error': 'magick failed', 'distance': distance, 'format': 'jxl_8bit'}
        
        # Calcular métricas
        recon = load_tiff(temp_tiff)
        if recon.ndim == 2:
            recon = recon[:, :, np.newaxis]
        
        metrics = calc_all_metrics(task.original_data, recon)
        
        # Cleanup
        cleanup_files([png_8bit, temp_png, temp_tiff])
        if not KEEP_INTERMEDIATES:
            cleanup_files([jxl_name])
        
        return {
            'format': 'jxl_8bit',
            'distance': distance,
            'jxl_mb': round(jxl_size, 2),
            **metrics
        }
        
    except Exception as e:
        cleanup_files([png_8bit, jxl_name, temp_png, temp_tiff])
        return {'error': str(e), 'distance': distance, 'format': 'jxl_8bit'}


def process_jpeg_task(task: Task) -> Dict:
    """Processar JPEG para uma qualidade"""
    name = task.image_name
    quality = int(task.param)
    unique_id = uuid.uuid4().hex[:6]
    
    master_png = task.master_png
    jpg_name = f"{name}_q{quality}_{unique_id}.jpg"
    temp_tiff = f"{name}_jpg_dec_{unique_id}.tif"
    
    try:
        # Comprimir JPEG
        success, jpg_size, error = compress_jpeg(master_png, jpg_name, quality)
        if not success:
            return {'error': f'jpeg: {error}', 'quality': quality, 'format': 'jpeg'}
        
        # Converter JPEG para TIFF 16-bit para comparação justa
        if not jpeg_to_tiff(jpg_name, temp_tiff, 16):
            cleanup_files([jpg_name])
            return {'error': 'jpeg to tiff failed', 'quality': quality, 'format': 'jpeg'}
        
        # Calcular métricas
        recon = load_tiff(temp_tiff)
        if recon.ndim == 2:
            recon = recon[:, :, np.newaxis]
        
        metrics = calc_all_metrics(task.original_data, recon)
        
        # Cleanup
        cleanup_files([temp_tiff])
        if not KEEP_INTERMEDIATES:
            cleanup_files([jpg_name])
        
        return {
            'format': 'jpeg',
            'quality': quality,
            'jxl_mb': round(jpg_size, 2),
            **metrics
        }
        
    except Exception as e:
        cleanup_files([jpg_name, temp_tiff])
        return {'error': str(e), 'quality': quality, 'format': 'jpeg'}


def create_tasks(tiff_files: List[str]) -> Tuple[List[Task], Dict[str, ImageResult]]:
    """Criar todas as tarefas e estrutura de resultados"""
    tasks = []
    results = {}
    
    for tiff_path in tiff_files:
        name = get_image_name(tiff_path)
        
        # Carregar dados originais uma vez
        print(f"  Carregando {name}...")
        original_data = load_tiff(tiff_path)
        
        # Criar PNG master sequencialmente (evita race condition)
        master_png = ensure_png_master(tiff_path, 16)
        
        results[name] = ImageResult(image_name=name)
        
        # Criar tarefas JXL 16-bit
        for d in JXL_DISTANCES:
            tasks.append(Task(
                tiff_path=tiff_path,
                format_type='jxl_16bit',
                param=d,
                image_name=name,
                master_png=master_png,
                original_data=original_data
            ))
        
        # Criar tarefas JXL 8-bit
        for d in JXL_DISTANCES:
            tasks.append(Task(
                tiff_path=tiff_path,
                format_type='jxl_8bit',
                param=d,
                image_name=name,
                master_png=master_png,
                original_data=original_data
            ))
        
        # Criar tarefas JPEG
        for q in JPEG_QUALITIES:
            tasks.append(Task(
                tiff_path=tiff_path,
                format_type='jpeg',
                param=q,
                image_name=name,
                master_png=master_png,
                original_data=original_data
            ))
    
    return tasks, results


def execute_tasks(tasks: List[Task], results: Dict[str, ImageResult]) -> Dict[str, ImageResult]:
    """Executar todas as tarefas em paralelo"""
    total = len(tasks)
    completed = 0
    errors = 0
    
    print(f"\n  Total de tarefas: {total}")
    print(f"  Workers: {PARALLEL_WORKERS}")
    print(f"  Executando...\n")
    
    with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
        # Submeter todas as tarefas
        future_to_task = {}
        for task in tasks:
            if task.format_type == 'jxl_16bit':
                future = executor.submit(process_jxl_16bit_task, task)
            elif task.format_type == 'jxl_8bit':
                future = executor.submit(process_jxl_8bit_task, task)
            else:
                future = executor.submit(process_jpeg_task, task)
            future_to_task[future] = task
        
        # Coletar resultados
        for future in as_completed(future_to_task):
            task = future_to_task[future]
            completed += 1
            
            try:
                result = future.result()
                
                if 'error' in result:
                    errors += 1
                    if completed % 10 == 0 or completed == total:
                        print(f"    [{completed}/{total}] ERRO {task.format_type} "
                              f"{task.image_name} {task.param} - ERRO: {result['error'][:50]}")
                else:
                    # Adicionar ao resultado da imagem
                    img_result = results[task.image_name]
                    if result['format'] == 'jxl_16bit':
                        img_result.jxl_16bit.append(result)
                    elif result['format'] == 'jxl_8bit':
                        img_result.jxl_8bit.append(result)
                    else:
                        img_result.jpeg_8bit.append(result)
                    
                    if completed % 50 == 0 or completed == total:
                        print(f"    [{completed}/{total}] OK {result['format']} "
                              f"{task.image_name} | SNR:{result['snr_mean']:.1f}dB | "
                              f"{result['jxl_mb']:.2f}MB")
                
            except Exception as e:
                errors += 1
                print(f"    [{completed}/{total}] ERRO {task.format_type} "
                      f"{task.image_name} {task.param} - Exception: {str(e)[:50]}")
    
    print(f"\n  Completado: {completed}, Erros: {errors}")
    return results


def aggregate_results(all_results: List[ImageResult]):
    """Agregar resultados calculando médias entre imagens"""
    
    def aggregate_list(results_list, format_type, param_key):
        """Agregar uma lista de resultados"""
        # Agrupar por parâmetro
        by_param = {}
        for r in results_list:
            for item in r:
                param = item[param_key]
                if param not in by_param:
                    by_param[param] = []
                by_param[param].append(item)
        
        aggregated = []
        for param in sorted(by_param.keys()):
            items = by_param[param]
            n = len(items)
            if n == 0:
                continue
            
            agg = AggregatedResult(
                format_type=format_type,
                param=param,
                param_label=f"{param_key}={param}"
            )
            
            agg.avg_jxl_mb = sum(i['jxl_mb'] for i in items) / n
            agg.avg_snr_mean = sum(i['snr_mean'] for i in items) / n
            agg.avg_ge_50 = sum(i['ge_50'] for i in items) / n
            agg.avg_ge_40 = sum(i['ge_40'] for i in items) / n
            agg.avg_ge_30 = sum(i['ge_30'] for i in items) / n
            agg.avg_ge_20 = sum(i['ge_20'] for i in items) / n
            agg.avg_range_40_50 = sum(i['range_40_50'] for i in items) / n
            agg.avg_range_30_40 = sum(i['range_30_40'] for i in items) / n
            agg.avg_range_20_30 = sum(i['range_20_30'] for i in items) / n
            agg.avg_under_20 = sum(i['under_20'] for i in items) / n
            agg.count = n
            
            aggregated.append(agg)
        
        return aggregated
    
    jxl16_agg = aggregate_list([r.jxl_16bit for r in all_results], 'jxl_16bit', 'distance')
    jxl8_agg = aggregate_list([r.jxl_8bit for r in all_results], 'jxl_8bit', 'distance')
    jpeg_agg = aggregate_list([r.jpeg_8bit for r in all_results], 'jpeg_8bit', 'quality')
    
    return jxl16_agg, jxl8_agg, jpeg_agg


def print_comparison_table(jxl16, jxl8, jpeg):
    """Printar tabela comparativa completa com todas as métricas"""
    
    def print_format_table(title, data, param_name):
        print(f"\n--- {title} ---")
        header = (f"{param_name:>6} | {'MB':>7} | {'SNR':>6} | "
                  f"{'>50dB':>7} | {'>40dB':>7} | {'>30dB':>7} | {'>20dB':>7} | "
                  f"{'40-50':>7} | {'30-40':>7} | {'20-30':>7} | {'<20dB':>10}")
        print(header)
        print("-" * len(header))
        
        for r in data:
            if param_name == 'Q':
                param_str = f"{int(r.param):>6}"
            else:
                param_str = f"{r.param:>6.2f}"
            
            print(f"{param_str} | {r.avg_jxl_mb:>7.2f} | {r.avg_snr_mean:>6.1f} | "
                  f"{r.avg_ge_50:>6.2f}% | {r.avg_ge_40:>6.2f}% | {r.avg_ge_30:>6.2f}% | {r.avg_ge_20:>6.2f}% | "
                  f"{r.avg_range_40_50:>6.2f}% | {r.avg_range_30_40:>6.2f}% | {r.avg_range_20_30:>6.2f}% | {r.avg_under_20:>9.6f}%")
    
    print("\n" + "="*120)
    print("RESULTADOS AGREGADOS (MÉDIA ENTRE IMAGENS)")
    print("="*120)
    
    print_format_table("JXL 16-bit", jxl16, "d")
    print_format_table("JXL 8-bit", jxl8, "d")
    print_format_table("JPEG 8-bit", jpeg, "Q")


def save_csv(jxl16, jxl8, jpeg, filename):
    """Salvar resultados em CSV"""
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['format', 'param', 'param_label', 'avg_mb', 'snr_mean', 
                        'ge_50', 'ge_40', 'ge_30', 'ge_20', 
                        'range_40_50', 'range_30_40', 'range_20_30', 'under_20', 'n_images'])
        
        for r in jxl16:
            writer.writerow(['JXL_16bit', r.param, r.param_label, r.avg_jxl_mb, 
                           r.avg_snr_mean, r.avg_ge_50, r.avg_ge_40, r.avg_ge_30, 
                           r.avg_ge_20, r.avg_range_40_50, r.avg_range_30_40, 
                           r.avg_range_20_30, r.avg_under_20, r.count])
        
        for r in jxl8:
            writer.writerow(['JXL_8bit', r.param, r.param_label, r.avg_jxl_mb, 
                           r.avg_snr_mean, r.avg_ge_50, r.avg_ge_40, r.avg_ge_30, 
                           r.avg_ge_20, r.avg_range_40_50, r.avg_range_30_40, 
                           r.avg_range_20_30, r.avg_under_20, r.count])
        
        for r in jpeg:
            writer.writerow(['JPEG_8bit', r.param, r.param_label, r.avg_jxl_mb, 
                           r.avg_snr_mean, r.avg_ge_50, r.avg_ge_40, r.avg_ge_30, 
                           r.avg_ge_20, r.avg_range_40_50, r.avg_range_30_40, 
                           r.avg_range_20_30, r.avg_under_20, r.count])
    
    print(f"\nCSV salvo: {filename}")


def save_json(all_results, filename):
    """Salvar todos os resultados em JSON"""
    data = []
    for r in all_results:
        data.append({
            'image': r.image_name,
            'jxl_16bit': r.jxl_16bit,
            'jxl_8bit': r.jxl_8bit,
            'jpeg_8bit': r.jpeg_8bit
        })
    
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"JSON salvo: {filename}")


def main():
    print("="*80)
    print("JXL vs JPEG COMPREHENSIVE ANALYZER - PARALELIZADO")
    print("="*80)
    print(f"Imagens: {NUM_IMAGES}")
    print(f"Workers: {PARALLEL_WORKERS}")
    print(f"Distâncias JXL: {len(JXL_DISTANCES)}")
    print(f"Qualidades JPEG: {len(JPEG_QUALITIES)}")
    print(f"Total de testes por imagem: {len(JXL_DISTANCES)*2 + len(JPEG_QUALITIES)}")
    print("="*80)
    
    # Criar pasta de saída
    ensure_dir(OUTPUT_FOLDER)
    
    # Obter lista de TIFFs
    tiff_files = get_tiff_files()
    if not tiff_files:
        print("ERRO: Nenhum arquivo TIFF encontrado!")
        return
    
    print(f"\nArquivos TIFF encontrados: {len(tiff_files)}")
    for i, f in enumerate(tiff_files, 1):
        print(f"  {i}. {Path(f).name}")
    
    # Criar todas as tarefas
    print(f"\n{'='*80}")
    print("CRIANDO TAREFAS...")
    print(f"{'='*80}")
    tasks, results = create_tasks(tiff_files)
    
    # Executar em paralelo
    print(f"\n{'='*80}")
    print("EXECUTANDO TESTES...")
    print(f"{'='*80}")
    total_start = time.time()
    
    results = execute_tasks(tasks, results)
    
    total_time = time.time() - total_start
    
    # Converter dict para lista
    all_results = list(results.values())
    
    # Agregar resultados
    print(f"\n{'='*80}")
    print("AGREGANDO RESULTADOS...")
    print(f"{'='*80}")
    
    jxl16_agg, jxl8_agg, jpeg_agg = aggregate_results(all_results)
    
    # Printar tabelas
    print_comparison_table(jxl16_agg, jxl8_agg, jpeg_agg)
    
    # Salvar resultados
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    csv_file = os.path.join(OUTPUT_FOLDER, f"comparison_results_{timestamp}.csv")
    json_file = os.path.join(OUTPUT_FOLDER, f"comparison_raw_{timestamp}.json")
    
    save_csv(jxl16_agg, jxl8_agg, jpeg_agg, csv_file)
    save_json(all_results, json_file)
    
    # Resumo final
    print(f"\n{'='*80}")
    print("RESUMO FINAL")
    print(f"{'='*80}")
    print(f"Tempo total: {total_time/60:.1f} minutos")
    print(f"Imagens processadas: {len(all_results)}")
    print(f"Resultados salvos em: {OUTPUT_FOLDER}")
    print("\nAnalise completa!")


if __name__ == '__main__':
    main()
