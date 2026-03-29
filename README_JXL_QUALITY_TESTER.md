# JXL Quality Tester

Automated script to test JXL compression quality with multiple distances.

## Installation

```bash
# Requirements
pip install tifffile numpy

# External tools required (add to PATH)
# - cjxl / djxl (libjxl)
# - magick (ImageMagick)
# - exiftool (optional, for verification)
```

## Basic Usage

```bash
# Complete test with full image (default)
python jxl_quality_tester.py photo.tif

# Test with center crop of 2000x2000 pixels
python jxl_quality_tester.py photo.tif --crop 2000

# Test with 50% crop
python jxl_quality_tester.py photo.tif --crop 0.5

# Custom distances
python jxl_quality_tester.py photo.tif --distances 0.01,0.05,0.1,0.5

# Fast mode (effort=4)
python jxl_quality_tester.py photo.tif --fast

# Save with specific name
python jxl_quality_tester.py photo.tif --output my_test.json
```

## Options

| Option | Description | Default |
|--------|-------------|---------|
| `input` | Input TIFF file | (required) |
| `-c, --crop` | Crop size: `full`, number (px), or fraction (0-1) | `full` |
| `-d, --distances` | Comma-separated list of distances | `0.01,0.02,0.05,0.1,0.15,0.2,0.3,0.5,1.0` |
| `-o, --output` | Output JSON file | `jxl_quality_<file>_<timestamp>.json` |
| `--fast` | Uses effort=4 (faster) | `False` |
| `--keep-temp` | Keeps temporary files | `False` |
| `-q, --quiet` | Silent mode | `False` |

## Examples

### Quick test with crop

```bash
python jxl_quality_tester.py photo_45mp.tif --crop 1000 --fast
```

### Complete test with specific distances

```bash
python jxl_quality_tester.py photo.tif \
    --distances 0.01,0.02,0.03,0.04,0.05,0.1,0.2 \
    --output detailed_test.json
```

### Test to compare quality

```bash
# Same photo, different crops to compare
python jxl_quality_tester.py photo.tif --crop full -o full.json
python jxl_quality_tester.py photo.tif --crop 2000 -o crop_2000.json
python jxl_quality_tester.py photo.tif --crop 0.5 -o crop_50pct.json
```

## Output

The script generates:
1. **Terminal table** with all results
2. **Markdown table** to copy/paste into documentation
3. **JSON file** with complete data for later analysis

### JSON Format

```json
{
  "test_date": "2026-03-29T10:30:00",
  "input_file": "photo.tif",
  "original_dimensions": [5504, 8256, 3],
  "crop_used": "full image",
  "results": [
    {
      "distance": 0.01,
      "jxl_mb": 80.11,
      "ratio": 3.2,
      "mean": 0.0416,
      "shadow": 0.0517,
      "highlight": 0.0308,
      "max": 3.375
    },
    ...
  ]
}
```

## Calculated Metrics

| Metric | Description |
|--------|-------------|
| **Error % (mean)** | Global mean error in % of 16-bit range |
| **Shadow %** | Mean error in darkest 5% of pixels |
| **Highlight %** | Mean error in brightest 5% of pixels |
| **Max %** | Largest error found in any pixel |
| **Ratio** | Compression ratio (original bytes / JXL bytes) |

## Tips

### For high resolution photos (45MP+)

Use `--crop` to test quickly before running on the full image:

```bash
# Quick test on crop
python jxl_quality_tester.py photo_45mp.tif --crop 2000 --fast

# If good, run on full image
python jxl_quality_tester.py photo_45mp.tif
```

### To compare different cameras

Use the same crop size for fair comparison:

```bash
python jxl_quality_tester.py Z7_photo.tif --crop 2000 -o Z7.json
python jxl_quality_tester.py D810_photo.tif --crop 2000 -o D810.json
python jxl_quality_tester.py S5_photo.tif --crop 2000 -o S5.json
```

### To find the best distance

Run with many distances and analyze the "cutoff point":

```bash
python jxl_quality_tester.py photo.tif \
    --distances 0.01,0.02,0.03,0.04,0.05,0.06,0.07,0.08,0.09,0.1
```

## Recommendations by Use

| Distance | Size (45MP) | Recommended Use |
|----------|-------------|-----------------|
| 0.01 | ~80 MB | Master archive (maximum quality) |
| 0.05 | ~44 MB | Archiving (excellent quality) |
| 0.10 | ~31 MB | Backup (very good quality) |
| 0.20 | ~22 MB | Sharing (good quality) |
| 0.50 | ~12 MB | Web (moderate quality) |
| 1.00 | ~7 MB | Preview (visible compression) |

## Troubleshooting

### "magick not found"

Install ImageMagick and add to system PATH.

### "cjxl not found"

Download libjxl from https://github.com/libjxl/libjxl/releases and add to PATH.

### Error "TIFF is not valid"

The script was tested with 16-bit TIFFs from Capture One. Other TIFFs may need adjustments.

### Insufficient memory

For very large images, use `--crop` to reduce test size.

## Disclaimer

These tools were made for my personal workflow. Use at your own risk — I am not responsible for any issues you may encounter.

Always test with a small batch before processing important archives.

## License

Free to use for your own tests!

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) - JPEG XL library
- [ImageMagick](https://imagemagick.org) - Image processing

---

### Development Assistance
- [Kimi](https://www.kimi.com) (Moonshot AI) for code assistance and technical discussion
