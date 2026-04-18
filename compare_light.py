#!/usr/bin/env python3
"""
JXL vs JPEG Analyzer - Light Version (RAM optimized)
Processes 1 image at a time sequentially, 4-8 workers per image
"""
import subprocess
import os
import uuid
import json
import time
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Dict
import numpy as np

from utils import load_tiff, calc_all_metrics, ensure_dir

# =============================================================================
# CONFIGURATION
# =============================================================================

TIFF_FOLDER = "E:/TIFF16"
NUM_IMAGES = 10
PARALLEL_WORKERS = 8  # Optimized for 64GB RAM (uses ~20GB)
JXL_DISTANCES = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0]
JXL_EFFORT = 7
JPEG_QUALITIES = [100, 99, 95, 90, 85, 80, 70, 60, 50, 40, 30, 20, 10]
OUTPUT_FOLDER = "./JXL_JPG_TESTS"
KEEP_INTERMEDIATES = False


def get_tiff_files():
    tiff_path = Path(TIFF_FOLDER)
    files = sorted(tiff_path.glob("*.tif")) + sorted(tiff_path.glob("*.tiff"))
    return [str(f) for f in files[:NUM_IMAGES]]


def get_image_name(tiff_path):
    return Path(tiff_path).stem


def ensure_png_master(tiff_path, bit_depth=16):
    name = get_image_name(tiff_path)
    png_single = f"{name}_master_{bit_depth}bit.png"
    png_multi = f"{name}_master_{bit_depth}bit-0.png"
    
    if Path(png_single).exists():
        return png_single
    if Path(png_multi).exists():
        return png_multi
    
    print(f"    Creating PNG master {bit_depth}-bit...")
    result = subprocess.run(
        ['magick', tiff_path, '-depth', str(bit_depth), png_single],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"Error creating PNG master: {result.stderr}")
    
    if Path(png_single).exists():
        return png_single
    return png_multi


def cleanup_files(files):
    for f in files:
        if isinstance(f, str) and Path(f).exists():
            os.remove(f)


def process_jxl_16bit(tiff_path, distance, effort, original_data):
    """Process JXL 16-bit"""
    name = get_image_name(tiff_path)
    unique_id = uuid.uuid4().hex[:6]
    
    master_png = ensure_png_master(tiff_path, 16)
    jxl_name = f"{name}_d{distance}_e{effort}_{unique_id}.jxl"
    temp_png = f"{name}_dec_{unique_id}.png"
    temp_tiff = f"{name}_dec_{unique_id}.tif"
    
    try:
        # Compress
        result = subprocess.run([
            'cjxl', master_png, jxl_name,
            '-d', str(distance), '-e', str(effort)
        ], capture_output=True, text=True)
        
        if result.returncode != 0:
            return {'error': f'cjxl: {result.stderr[:100]}'}
        
        jxl_size = Path(jxl_name).stat().st_size / (1024*1024)
        
        # Decompress
        result = subprocess.run(['djxl', jxl_name, temp_png], capture_output=True)
        if result.returncode != 0:
            cleanup_files([jxl_name])
            return {'error': 'djxl failed'}
        
        # Convert to TIFF
        result = subprocess.run(['magick', temp_png, '-depth', '16', temp_tiff], capture_output=True)
        if result.returncode != 0:
            cleanup_files([jxl_name, temp_png])
            return {'error': 'magick failed'}
        
        # Calculate metrics
        recon = load_tiff(temp_tiff)
        if recon.ndim == 2:
            recon = recon[:, :, np.newaxis]
        
        metrics = calc_all_metrics(original_data, recon)
        
        # Immediate cleanup
        cleanup_files([temp_png, temp_tiff])
        if not KEEP_INTERMEDIATES:
            cleanup_files([jxl_name])
        
        return {
            'distance': distance,
            'jxl_mb': round(jxl_size, 2),
            **metrics
        }
        
    except Exception as e:
        cleanup_files([jxl_name, temp_png, temp_tiff])
        return {'error': str(e)}


def process_jxl_8bit(tiff_path, distance, effort, original_data):
    """Process JXL 8-bit"""
    name = get_image_name(tiff_path)
    unique_id = uuid.uuid4().hex[:6]
    
    master_png = ensure_png_master(tiff_path, 16)
    png_8bit = f"{name}_8bit_{unique_id}.png"
    jxl_name = f"{name}_8bit_d{distance}_e{effort}_{unique_id}.jxl"
    temp_png = f"{name}_8bit_dec_{unique_id}.png"
    temp_tiff = f"{name}_8bit_dec_{unique_id}.tif"
    
    try:
        # Convert to PNG 8-bit
        result = subprocess.run(['magick', master_png, '-depth', '8', png_8bit], capture_output=True, text=True)
        if result.returncode != 0:
            return {'error': f'8bit: {result.stderr[:100]}'}
        
        # Compress JXL
        result = subprocess.run([
            'cjxl', png_8bit, jxl_name,
            '-d', str(distance), '-e', str(effort)
        ], capture_output=True, text=True)
        
        if result.returncode != 0:
            cleanup_files([png_8bit])
            return {'error': f'cjxl: {result.stderr[:100]}'}
        
        jxl_size = Path(jxl_name).stat().st_size / (1024*1024)
        
        # Decompress
        result = subprocess.run(['djxl', jxl_name, temp_png], capture_output=True)
        if result.returncode != 0:
            cleanup_files([png_8bit, jxl_name])
            return {'error': 'djxl failed'}
        
        # Convert to TIFF 16-bit
        result = subprocess.run(['magick', temp_png, '-depth', '16', temp_tiff], capture_output=True)
        if result.returncode != 0:
            cleanup_files([png_8bit, jxl_name, temp_png])
            return {'error': 'magick failed'}
        
        # Calculate metrics
        recon = load_tiff(temp_tiff)
        if recon.ndim == 2:
            recon = recon[:, :, np.newaxis]
        
        metrics = calc_all_metrics(original_data, recon)
        
        # Cleanup
        cleanup_files([png_8bit, temp_png, temp_tiff])
        if not KEEP_INTERMEDIATES:
            cleanup_files([jxl_name])
        
        return {
            'distance': distance,
            'jxl_mb': round(jxl_size, 2),
            **metrics
        }
        
    except Exception as e:
        cleanup_files([png_8bit, jxl_name, temp_png, temp_tiff])
        return {'error': str(e)}


def process_jpeg(tiff_path, quality, original_data):
    """Process JPEG"""
    name = get_image_name(tiff_path)
    unique_id = uuid.uuid4().hex[:6]
    
    master_png = ensure_png_master(tiff_path, 16)
    jpg_name = f"{name}_q{quality}_{unique_id}.jpg"
    temp_tiff = f"{name}_jpg_dec_{unique_id}.tif"
    
    try:
        # Compress JPEG
        result = subprocess.run([
            'magick', master_png, '-quality', str(quality), jpg_name
        ], capture_output=True, text=True)
        
        if result.returncode != 0:
            return {'error': f'jpeg: {result.stderr[:100]}'}
        
        jpg_size = Path(jpg_name).stat().st_size / (1024*1024)
        
        # Convert to TIFF
        result = subprocess.run(['magick', jpg_name, '-depth', '16', temp_tiff], capture_output=True)
        if result.returncode != 0:
            cleanup_files([jpg_name])
            return {'error': 'jpeg->tiff failed'}
        
        # Calculate metrics
        recon = load_tiff(temp_tiff)
        if recon.ndim == 2:
            recon = recon[:, :, np.newaxis]
        
        metrics = calc_all_metrics(original_data, recon)
        
        # Cleanup
        cleanup_files([temp_tiff])
        if not KEEP_INTERMEDIATES:
            cleanup_files([jpg_name])
        
        return {
            'quality': quality,
            'jxl_mb': round(jpg_size, 2),
            **metrics
        }
        
    except Exception as e:
        cleanup_files([jpg_name, temp_tiff])
        return {'error': str(e)}


def process_single_image(tiff_path, image_idx, total_images):
    """Process one image with limited parallelism"""
    name = get_image_name(tiff_path)
    print(f"\n{'='*100}")
    print(f"IMAGE {image_idx+1}/{total_images}: {name}")
    print(f"{'='*100}")
    
    # Load original TIFF
    print(f"  Loading TIFF...")
    original_data = load_tiff(tiff_path)
    print(f"  TIFF loaded: {original_data.shape}, dtype={original_data.dtype}")
    
    # Create PNG master
    ensure_png_master(tiff_path, 16)
    
    results = {
        'image': name,
        'jxl_16bit': [],
        'jxl_8bit': [],
        'jpeg': []
    }
    
    # --- JXL 16-bit ---
    print(f"\n  JXL 16-bit (effort={JXL_EFFORT})...")
    with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
        futures = {
            executor.submit(process_jxl_16bit, tiff_path, d, JXL_EFFORT, original_data): d
            for d in JXL_DISTANCES
        }
        
        for future in as_completed(futures):
            d = futures[future]
            try:
                res = future.result()
                if 'error' not in res:
                    results['jxl_16bit'].append(res)
                    print(f"    d={d:>5.2f}: {res['jxl_mb']:>6.2f}MB | SNR:{res['snr_mean']:>5.1f}dB | >40dB:{res['ge_40']:>6.2f}%")
                else:
                    print(f"    d={d:>5.2f}: ERROR - {res['error'][:60]}")
            except Exception as e:
                print(f"    d={d:>5.2f}: EXCEPTION - {str(e)[:60]}")
    
    # --- JXL 8-bit ---
    print(f"\n  JXL 8-bit (effort={JXL_EFFORT})...")
    with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
        futures = {
            executor.submit(process_jxl_8bit, tiff_path, d, JXL_EFFORT, original_data): d
            for d in JXL_DISTANCES
        }
        
        for future in as_completed(futures):
            d = futures[future]
            try:
                res = future.result()
                if 'error' not in res:
                    results['jxl_8bit'].append(res)
                    print(f"    d={d:>5.2f}: {res['jxl_mb']:>6.2f}MB | SNR:{res['snr_mean']:>5.1f}dB | >40dB:{res['ge_40']:>6.2f}%")
                else:
                    print(f"    d={d:>5.2f}: ERROR - {res['error'][:60]}")
            except Exception as e:
                print(f"    d={d:>5.2f}: EXCEPTION - {str(e)[:60]}")
    
    # --- JPEG ---
    print(f"\n  JPEG 8-bit...")
    with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
        futures = {
            executor.submit(process_jpeg, tiff_path, q, original_data): q
            for q in JPEG_QUALITIES
        }
        
        for future in as_completed(futures):
            q = futures[future]
            try:
                res = future.result()
                if 'error' not in res:
                    results['jpeg'].append(res)
                    print(f"    q={q:>3}: {res['jxl_mb']:>6.2f}MB | SNR:{res['snr_mean']:>5.1f}dB | >40dB:{res['ge_40']:>6.2f}%")
                else:
                    print(f"    q={q:>3}: ERROR - {res['error'][:60]}")
            except Exception as e:
                print(f"    q={q:>3}: EXCEPTION - {str(e)[:60]}")
    
    # Free memory
    del original_data
    
    return results


def aggregate_results(all_results):
    """Aggregate results"""
    
    def agg_format(data_list, param_key, format_name):
        by_param = {}
        for img_data in data_list:
            for item in img_data:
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
            
            aggregated.append({
                'format': format_name,
                'param': param,
                'avg_mb': round(sum(i['jxl_mb'] for i in items) / n, 2),
                'avg_snr_mean': round(sum(i['snr_mean'] for i in items) / n, 1),
                'avg_ge_50': round(sum(i['ge_50'] for i in items) / n, 2),
                'avg_ge_40': round(sum(i['ge_40'] for i in items) / n, 2),
                'avg_ge_30': round(sum(i['ge_30'] for i in items) / n, 2),
                'avg_ge_20': round(sum(i['ge_20'] for i in items) / n, 2),
                'avg_range_40_50': round(sum(i['range_40_50'] for i in items) / n, 2),
                'avg_range_30_40': round(sum(i['range_30_40'] for i in items) / n, 2),
                'avg_range_20_30': round(sum(i['range_20_30'] for i in items) / n, 2),
                'avg_under_20': round(sum(i['under_20'] for i in items) / n, 6),
                'count': n
            })
        
        return aggregated
    
    jxl16 = agg_format([r['jxl_16bit'] for r in all_results], 'distance', 'JXL_16bit')
    jxl8 = agg_format([r['jxl_8bit'] for r in all_results], 'distance', 'JXL_8bit')
    jpeg = agg_format([r['jpeg'] for r in all_results], 'quality', 'JPEG_8bit')
    
    return jxl16, jxl8, jpeg


def print_full_table(data, param_name):
    """Print full table with all metrics"""
    header = (f"{param_name:>6} | {'MB':>7} | {'SNR':>6} | "
              f"{'<20dB':>10} | {'20-30':>7} | {'30-40':>7} | {'40-50':>7} | "
              f"{'>50dB':>7} | {'>40dB':>7} | {'>30dB':>7} | {'>20dB':>7}")
    print(header)
    print("-" * len(header))
    
    for r in data:
        if param_name == 'Q':
            param_str = f"{int(r['param']):>6}"
        else:
            param_str = f"{r['param']:>6.2f}"
        
        print(f"{param_str} | {r['avg_mb']:>7.2f} | {r['avg_snr_mean']:>6.1f} | "
              f"{r['avg_under_20']:>9.6f}% | {r['avg_range_20_30']:>6.2f}% | "
              f"{r['avg_range_30_40']:>6.2f}% | {r['avg_range_40_50']:>6.2f}% | "
              f"{r['avg_ge_50']:>6.2f}% | {r['avg_ge_40']:>6.2f}% | "
              f"{r['avg_ge_30']:>6.2f}% | {r['avg_ge_20']:>6.2f}%")


def save_csv(jxl16, jxl8, jpeg, filename):
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['format', 'param', 'avg_mb', 'snr_mean', 
                        'ge_50', 'ge_40', 'ge_30', 'ge_20', 
                        'range_40_50', 'range_30_40', 'range_20_30', 'under_20', 'n_images'])
        
        for data, name in [(jxl16, 'JXL_16bit'), (jxl8, 'JXL_8bit'), (jpeg, 'JPEG_8bit')]:
            for r in data:
                writer.writerow([name, r['param'], r['avg_mb'], r['avg_snr_mean'], 
                               r['avg_ge_50'], r['avg_ge_40'], r['avg_ge_30'], r['avg_ge_20'],
                               r['avg_range_40_50'], r['avg_range_30_40'], r['avg_range_20_30'], 
                               r['avg_under_20'], r['count']])
    
    print(f"\nCSV saved: {filename}")


def check_dependencies():
    """Check if all dependencies are installed"""
    print("\nChecking dependencies...")
    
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
                missing.append(name)
            else:
                print(f"  OK: {name}")
        except FileNotFoundError:
            missing.append(name)
            print(f"  MISSING: {name}")
    
    # Check Python modules
    try:
        import numpy
        print(f"  OK: numpy ({numpy.__version__})")
    except ImportError:
        missing.append("numpy (pip install numpy)")
        print(f"  MISSING: numpy")
    
    try:
        import tifffile
        print(f"  OK: tifffile")
    except ImportError:
        missing.append("tifffile (pip install tifffile)")
        print(f"  MISSING: tifffile")
    
    if missing:
        print("\n[X] Missing dependencies:")
        for m in missing:
            print(f"   - {m}")
        print("\nInstall:")
        print("   - libjxl: https://github.com/libjxl/libjxl")
        print("   - ImageMagick: https://imagemagick.org")
        print("   - Python: pip install -r requirements.txt")
        return False
    
    print("\n[OK] All dependencies OK\n")
    return True


def check_tiff_folder():
    """Check if TIFF folder exists"""
    if not Path(TIFF_FOLDER).exists():
        print(f"\n[X] ERROR: Folder not found: {TIFF_FOLDER}")
        print(f"\nEdit compare_light.py and change TIFF_FOLDER:")
        print(f"   TIFF_FOLDER = \"C:/path/to/your/photos\"")
        return False
    return True


def main():
    print("="*100)
    print("JXL vs JPEG Analyzer")
    print("="*100)
    print(f"Current configuration:")
    print(f"  TIFF Folder: {TIFF_FOLDER}")
    print(f"  Images: {NUM_IMAGES}")
    print(f"  Workers: {PARALLEL_WORKERS}")
    print(f"  JXL distances: {len(JXL_DISTANCES)}")
    print(f"  JPEG qualities: {len(JPEG_QUALITIES)}")
    print(f"\n[!] WARNING: This script uses a lot of RAM/CPU")
    print(f"   With {PARALLEL_WORKERS} workers, expected: ~{PARALLEL_WORKERS * 2}GB RAM")
    print("="*100)
    
    # Check dependencies
    if not check_dependencies():
        return
    
    # Check folder
    if not check_tiff_folder():
        return
    
    ensure_dir(OUTPUT_FOLDER)
    
    tiff_files = get_tiff_files()
    if not tiff_files:
        print(f"\n[X] ERROR: No TIFF files found in {TIFF_FOLDER}")
        print("Place your .tif or .tiff files in the configured folder.")
        return
    
    print(f"\nTIFF files found: {len(tiff_files)}")
    for i, f in enumerate(tiff_files, 1):
        size_mb = Path(f).stat().st_size / (1024*1024)
        print(f"  {i}. {Path(f).name} ({size_mb:.0f}MB)")
    
    print(f"\n[!] Starting processing...")
    print(f"   This may take {len(tiff_files) * 5}-{len(tiff_files) * 10} minutes")
    print(f"   Your PC will be slow during execution\n")
    
    # Process images sequentially
    all_results = []
    total_start = time.time()
    
    for idx, tiff_path in enumerate(tiff_files):
        result = process_single_image(tiff_path, idx, len(tiff_files))
        all_results.append(result)
    
    total_time = time.time() - total_start
    
    # Aggregate and show results
    print("\n\n" + "="*120)
    print("AGGREGATED RESULTS (AVERAGE ACROSS IMAGES)")
    print("="*120)
    
    jxl16, jxl8, jpeg = aggregate_results(all_results)
    
    print("\n--- JXL 16-bit ---")
    print_full_table(jxl16, "d")
    
    print("\n--- JXL 8-bit ---")
    print_full_table(jxl8, "d")
    
    print("\n--- JPEG 8-bit ---")
    print_full_table(jpeg, "Q")
    
    # Save
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    csv_file = os.path.join(OUTPUT_FOLDER, f"comparison_results_{timestamp}.csv")
    json_file = os.path.join(OUTPUT_FOLDER, f"comparison_raw_{timestamp}.json")
    
    save_csv(jxl16, jxl8, jpeg, csv_file)
    
    with open(json_file, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"JSON saved: {json_file}")
    
    print(f"\n{'='*100}")
    print("FINAL SUMMARY")
    print(f"{'='*100}")
    print(f"Total time: {total_time/60:.1f} minutes")
    print(f"Images processed: {len(all_results)}")
    print("Analysis complete!")


if __name__ == '__main__':
    main()
