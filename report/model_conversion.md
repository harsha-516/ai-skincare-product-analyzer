# Model conversion: parity check

PyTorch float32 model vs the int8 ONNX file the website uses, on 500 images from the evaluation data (evenly sampled, test split of huynhnhu213/acne, apache-2.0).
Target: top-1 agreement of at least 95%. The int8 files keep the patch-embedding Conv in float32 because the browser runtime (onnxruntime-web) has no ConvInteger kernel; all MatMuls are int8, per-channel.

| Model | ONNX size (MB) | Images | Top-1 agreement | Agreement when PyTorch is >= 60% sure | Mean abs. probability difference |
|---|---|---|---|---|---|
| skin-type | 89.3 | 500 | 94.4% (472/500) | 0.0% (0/0) | 0.0060 |
| acne | 89.3 | 500 | 98.6% (493/500) | 100.0% (351/351) | 0.0045 |

Result: Below the 95% target: skin-type. These images are out of domain for the skin-type model (it is never 60% sure on them), so its flips are between near-tied classes.
