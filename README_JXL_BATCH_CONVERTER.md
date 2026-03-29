# JXL Batch Converter

Python script to convert TIFFs to JXL (multiple distances) and back to TIFF - ideal for testing compression quality in Capture One or other editing software.

## Features

- **Multiple distances**: Configure as many distances as you want to test
- **Batch processing**: Automatically processes all TIFFs in the folder
- **JSON Report**: Generates report with sizes and statistics
- **TIFF Output**: Rebuilds TIFFs from JXLs for visual comparison
- **Parallelism ready**: Structure optimized to leverage multi-core

## Quick Installation

### Prerequisites

```bash
# Install libjxl (cjxl, djxl)
# Windows: https://github.com/libjxl/libjxl/releases
# macOS: brew install jpeg-xl
# Linux: sudo apt install jpeg-xl

# Install ImageMagick
# Windows: https://imagemagick.org/script/download.php#windows
# macOS: brew install imagemagick
# Linux: sudo apt install imagemagick

# Python 3.8+
# No external libraries required (uses only stdlib)
```

### Download

```bash
git clone https://github.com/your-username/jxl-batch-converter.git
cd jxl-batch-converter
```

Or simply download the `jxl_batch_converter.py` file.

## How to Use

### 1. Configure

Edit settings at the beginning of the script:

```python
# USER CONFIGURATION

# Distances to test (add or remove as needed)
DISTANCES = [0.05, 0.1, 0.5, 1.0]

# Compression effort (1-10)
EFFORT = 7

# Input/output folders
INPUT_FOLDER = "."        # Current folder
OUTPUT_FOLDER = "."       # Same folder (or separate path)

# Keep JXL files?
KEEP_JXL_FILES = True
```

### 2. Run

Place your TIFF files in the configured folder and run:

```bash
python jxl_batch_converter.py
```

### Example Output

```
======================================================================
JXL BATCH CONVERTER
======================================================================
[*] Checking dependencies...
[*]   JPEG XL: OK
[*]   ImageMagick: OK
----------------------------------------------------------------------
[*] Input folder: F:\photos\test
[*] Output folder: F:\photos\test
[*] Distances: [0.05, 0.1, 0.5, 1.0] (4 values)
[*] Effort: 7
----------------------------------------------------------------------

[*] Found 2 TIFF file(s)
    - _DSC2549_ProPhotoRGB_v1.tif
    - _DSC3706_ProPhotoRGB_v1.tif

[1/2] [*] Processing: _DSC2549_ProPhotoRGB_v1.tif
[*]   Distances: [0.05, 0.1, 0.5, 1.0] (total: 4)
[*]   Converting TIFF -> PNG 16-bit...
  d=0.05: JXL 33.4MB -> TIFF OK
  d=0.10: JXL 25.5MB -> TIFF OK
  d=0.50: JXL 9.0MB -> TIFF OK
  d=1.00: JXL 4.7MB -> TIFF OK
[+]   Completed: 4/4 conversions

...

[+] CONVERSION COMPLETED!
======================================================================
[*] Files processed: 2
[*] Total conversions: 8
[*] Total time: 45.2s (0.8 min)

Generated files:
  - *.jxl (compressed)
  - *_fromjxl.tif (for Capture One)
  - _conversion_report_20260329_163245.json (report)
```

## Output Structure

For each input TIFF file, the script generates:

```
input_folder/
├── original_photo.tif              # Original (kept)
├── original_photo_d0.05.jxl        # Compressed JXL
├── original_photo_d0.05_fromjxl.tif # Reconstructed TIFF
├── original_photo_d0.10.jxl
├── original_photo_d0.10_fromjxl.tif
├── ... (for each distance)
└── _conversion_report_*.json      # Report with statistics
```

## Advanced Settings

### Common Distances

```python
# Maximum quality archiving
DISTANCES = [0.01, 0.02, 0.05]

# General use (recommended)
DISTANCES = [0.1, 0.5, 1.0, 2.0]

# Complete test
DISTANCES = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0, 3.0]

# Web/delivery (aggressive compression)
DISTANCES = [2.0, 3.0, 5.0, 10.0]
```

### Effort Levels

| Effort | Speed | Compression | Use |
|--------|-------|-------------|-----|
| 1 | Very fast | Poor | Quick tests |
| 3 | Fast | Regular | Batch processing |
| 7 | Moderate | Good | **Default recommended** |
| 9 | Slow | Better | Maximum quality |
| 10 | Very slow | Maximum | Technical analysis |

### Separate Folders

```python
# TIFF input in one folder, output in another
INPUT_FOLDER = "F:\\photos\\originals"
OUTPUT_FOLDER = "F:\\photos\\jxl_test"
```

## JSON Report

The script generates a `_conversion_report_*.json` file with:

```json
{
  "timestamp": "2026-03-29T16:32:45",
  "config": {
    "distances": [0.05, 0.1, 0.5, 1.0],
    "effort": 7
  },
  "summary": {
    "total_files": 2,
    "total_conversions": 8
  },
  "files": [
    {
      "original": "photo.tif",
      "base_name": "photo",
      "conversions": [
        {
          "distance": 0.05,
          "jxl_file": "photo_d0.05.jxl",
          "jxl_mb": 33.37,
          "tiff_file": "photo_d0.05_fromjxl.tif"
        }
      ]
    }
  ]
}
```

## Capture One Workflow

1. **Configure**: Adjust `DISTANCES` in the script as needed
2. **Prepare**: Place TIFFs in the input folder
3. **Run**: Execute the script
4. **Import**: Import the `*_fromjxl.tif` files into Capture One
5. **Compare**: Compare side by side with originals

## Troubleshooting

### "cjxl not found"
```bash
# Check if cjxl is in PATH
cjxl --version

# If not, add to PATH or use full path
# On Windows: C:\Program Files\jpeg-xl\cjxl.exe
```

### "PNG conversion error"
Check if ImageMagick is installed correctly:
```bash
magick --version
```

### Large files (45MP+)
For very large images, you may need to increase available memory or process in smaller batches.

## Disclaimer

These tools were made for my personal workflow. Use at your own risk — I am not responsible for any issues you may encounter.

Always test with a small batch before processing important archives.

## License

MIT License — feel free to use, modify, and distribute.

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) - JPEG XL library
- [ImageMagick](https://imagemagick.org) - Image processing

---

### Development Assistance
- [Kimi](https://www.kimi.com) (Moonshot AI) for code assistance and technical discussion
