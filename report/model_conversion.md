# Model conversion: parity check

PyTorch float32 model vs the int8 ONNX file the website uses, on 200 images from the evaluation data (evenly sampled, test split of huynhnhu213/acne, apache-2.0).
Top-1 agreement must be at least 95%.

| Model | ONNX size (MB) | Images | Top-1 agreement | Mean abs. probability difference |
|---|---|---|---|---|
| skin-type | 87.5 | 200 | 95.5% (191/200) | 0.0060 |
| acne | 87.5 | 200 | 98.0% (196/200) | 0.0054 |

Result: passed (>= 95% on both models)
