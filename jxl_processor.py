#!/usr/bin/env python3
"""Processamento JXL - compressão, decompressão e conversão"""
import subprocess
import os
import uuid
from pathlib import Path
import numpy as np
from utils import load_tiff, calc_all_metrics, ensure_dir


class JXLProcessor:
    """Classe para processar arquivos JXL"""
    
    def __init__(self, source_tiff, keep_jxl=True, convert_tiff=True, tiff_folder="./tiff_output"):
        self.source_tiff = source_tiff
        self.keep_jxl = keep_jxl
        self.convert_tiff = convert_tiff
        self.tiff_folder = tiff_folder
        
        if self.convert_tiff:
            ensure_dir(self.tiff_folder)
        
        # Criar PNG master se não existir
        self.master_png = self._ensure_master_png()
        
        # Carregar TIFF original uma vez (thread-safe, read-only)
        self.original_data = load_tiff(self.source_tiff)
        
    def _ensure_master_png(self):
        """Garantir que existe PNG master 16-bit do TIFF"""
        # ImageMagick gera _master_16bit.png para single-page, _master_16bit-0.png para multi-page
        # Verificar ambos
        master_single = '_master_16bit.png'
        master_multi = '_master_16bit-0.png'
        
        if Path(master_single).exists():
            return master_single
        if Path(master_multi).exists():
            return master_multi
            
        # Não existe, criar
        print("Criando PNG master 16-bit do TIFF...")
        result = subprocess.run(
            ['magick', self.source_tiff, '-depth', '16', '_master_16bit.png'],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"Erro criando PNG master: {result.stderr}")
        
        # Retornar o que foi gerado (single-page gera sem sufixo)
        if Path(master_single).exists():
            return master_single
        return master_multi
    
    def compress(self, distance, effort, output_name):
        """
        Comprimir PNG para JXL.
        
        Returns:
            tuple: (success: bool, jxl_size_mb: float, error_msg: str)
        """
        result = subprocess.run([
            'cjxl', self.master_png, output_name,
            '-d', str(distance), '-e', str(effort)
        ], capture_output=True, text=True)
        
        if result.returncode != 0:
            return False, 0, result.stderr[:100]
        
        jxl_size = Path(output_name).stat().st_size / (1024*1024)
        return True, jxl_size, ""
    
    def decompress(self, jxl_path, png_output):
        """
        Decomprimir JXL para PNG.
        
        Returns:
            bool: sucesso
        """
        result = subprocess.run(
            ['djxl', jxl_path, png_output],
            capture_output=True, text=True
        )
        return result.returncode == 0
    
    def png_to_tiff(self, png_path, tiff_path):
        """
        Converter PNG para TIFF 16-bit.
        
        Returns:
            bool: sucesso
        """
        result = subprocess.run(
            ['magick', png_path, '-depth', '16', tiff_path],
            capture_output=True, text=True
        )
        return result.returncode == 0
    
    def process_distance(self, distance, effort, prefix="Z7"):
        """
        Processar uma distância completa: compressão → decompressão → métricas.
        
        Returns:
            dict: resultado com métricas ou erro
        """
        jxl_name = f'{prefix}_d{distance}_e{effort}.jxl'
        # Usar UUID para evitar race condition com workers paralelos
        unique_id = uuid.uuid4().hex[:8]
        temp_png = f'_temp_{distance}_e{effort}_{unique_id}.png'
        temp_tiff = f'_temp_{distance}_e{effort}_{unique_id}.tif'
        
        try:
            # 1. Comprimir
            success, jxl_size, error = self.compress(distance, effort, jxl_name)
            if not success:
                return {'distance': distance, 'effort': effort, 'error': f'cjxl: {error}'}
            
            # 2. Decomprimir
            if not self.decompress(jxl_name, temp_png):
                if not self.keep_jxl:
                    os.remove(jxl_name)
                return {'distance': distance, 'effort': effort, 'error': 'djxl failed'}
            
            # 3. Converter para TIFF (para análise)
            if not self.png_to_tiff(temp_png, temp_tiff):
                os.remove(temp_png)
                if not self.keep_jxl:
                    os.remove(jxl_name)
                return {'distance': distance, 'effort': effort, 'error': 'magick failed'}
            
            # 4. Calcular métricas (usa original pré-carregado)
            recon = load_tiff(temp_tiff)
            if recon.ndim == 2:
                recon = recon[:, :, np.newaxis]
            
            metrics = calc_all_metrics(self.original_data, recon)
            
            # 5. Converter para TIFF final se solicitado
            if self.convert_tiff:
                final_tiff = Path(self.tiff_folder) / f'{prefix}_d{distance}_e{effort}.tif'
                self.png_to_tiff(temp_png, str(final_tiff))
            
            # 6. Cleanup
            os.remove(temp_png)
            os.remove(temp_tiff)
            
            if not self.keep_jxl:
                os.remove(jxl_name)
            
            return {
                'distance': distance,
                'effort': effort,
                'file': jxl_name,
                'jxl_mb': round(jxl_size, 2),
                **metrics
            }
            
        except Exception as e:
            # Cleanup em caso de erro
            for f in [temp_png, temp_tiff]:
                if Path(f).exists():
                    os.remove(f)
            if not self.keep_jxl and Path(jxl_name).exists():
                os.remove(jxl_name)
            return {'distance': distance, 'effort': effort, 'error': str(e)}
