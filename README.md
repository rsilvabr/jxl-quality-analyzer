# JXL Analyzer

Complete tool for quantitative analysis of JPEG XL (JXL) compression quality.

[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## Description

This project performs detailed analysis of JXL compression by calculating SNR (Signal-to-Noise Ratio) metrics pixel by pixel between the original image (16-bit TIFF) and the compressed/reconstructed version.

**Calculated Metrics:**
- JXL file size (MB)
- Average SNR (dB)
- % pixels >50dB, >40dB, >30dB, >20dB
- Distribution by ranges: 40-50dB, 30-40dB, 20-30dB, <20dB

## Installation

### System Requirements

- Python 3.8+
- [libjxl](https://github.com/libjxl/libjxl) (cjxl, djxl)
- [ImageMagick](https://imagemagick.org)

### Installing Dependencies

```bash
# Clone repository
git clone https://github.com/your-username/jxl-analyzer.git
cd jxl-analyzer

# Install Python dependencies
pip install -r requirements.txt

# Verify installation
python main.py
```

## Usage

### Configuration

Edit `config.py` to adjust options:

```python
# Control flags
KEEP_JXL_FILES = True          # Keep generated JXLs
CONVERT_TO_TIFF = True         # Convert to TIFF
TIFF_OUTPUT_FOLDER = "./tiff_output"  # Folder for TIFFs

# Analysis parameters
DISTANCES = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0]
EFFORT_LEVELS = [7, 9]         # Can test multiple efforts
SOURCE_TIFF = "original_image.tif"
```

### Run Analysis

```bash
python main.py
```

**Generated outputs:**
- `RESULTS_EFFORT_X.json` - Complete data in JSON
- `RESULTS_EFFORT_X.csv` - Data for Excel
- `JXL_TABLE_EFFORT_X.png` - Visual table
- `JXL_EFFORT_COMPARISON.png` - Comparison chart (if 2 efforts)
- `tiff_output/*.tif` - TIFF files for verification in Capture One

## Interpreting Results

### Quality Thresholds

| SNR | Quality | Recommended Use |
|-----|-----------|-----------------|
| >50dB | Perceptually lossless | Master archiving |
| 40-50dB | Excellent | Professional use |
| 30-40dB | Very good | General use |
| 20-30dB | Acceptable | Web/delivery |
| <20dB | Visible artifacts | Avoid for photos |


## Project Structure

```
jxl-analyzer/
├── config.py              # Configuration and flags
├── main.py                # Entry point
├── jxl_processor.py       # JXL compression/decompression
├── utils.py               # Utility functions (SNR)
├── visualization.py       # Chart/table generation
├── requirements.txt       # Python dependencies
└── README.md             # This file
```

## Performance

With **AMD Ryzen 9 5950X** (32 threads):
- Effort 7: ~15-20 minutes for 13 distances
- Effort 9: ~4-5 minutes for 13 distances (parallel)

Adjust `PARALLEL_WORKERS` in `config.py` according to your CPU.




## Disclaimer

These tools were made for my personal workflow. Use at your own risk — I am not responsible for any issues you may encounter.

Always test with a small batch before processing important archives.

## License

MIT License — feel free to use, modify, and distribute.

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) - JPEG XL library
- [ImageMagick](https://imagemagick.org) - Image processing
- [tifffile](https://github.com/cgohlke/tifffile) - TIFF reading

---

### Development Assistance
- [Kimi](https://www.kimi.com) (Moonshot AI) for code assistance and technical discussion

---
