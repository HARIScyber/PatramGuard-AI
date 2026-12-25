# Patram 1.5-7B | 25 December 2026

**BLOCKED — REAL PATRAM INFERENCE NOT VALIDATED**

The [official model metadata](https://huggingface.co/api/models/bharatgenai/Patram1.5-7B) identified revision `02bef1fe7f87ee19288aacca852a7314567e3d96`, gated auto access, Patram15ForConditionalGeneration and 7,760,786,896 BF16 parameters. Three shards total roughly 14.46 GiB before activations, image tokens, attention cache and runtime overhead.

The [model card](https://huggingface.co/bharatgenai/Patram1.5-7B) describes a SigLIP2 encoder and Olmo 3 decoder. The documented stack uses PyTorch 2.10.0, Transformers 4.57.6, AutoProcessor and AutoModelForImageTextToText with custom code. The [Transformers distribution](https://pypi.org/pypi/transformers/4.57.6/json) requires huggingface-hub >=0.34.0 and <1.0. Replaced the incompatible 1.2.3 pin in the Colab requirements. No GPU packages were installed or upgraded here.

The local preflight found 7.83 GiB RAM with 1.15 GiB available at sampling, 271.53 GiB free project disk, no detectable CUDA or nvidia-smi, no measurable VRAM and no torch, transformers or configured HF_TOKEN. Hardware checks now consider free memory and BF16. The adapter forwards the page image list. Processor compatibility, multi-page behavior and generation remain untested. Serving readiness is separate from actual generation.

Log in to Hugging Face, open the official model page, review and accept its gated access form. Supply a scoped read token as HF_TOKEN via an approved secret store on an authorized compatible host. Review custom code and set PATRAM_MODEL_REVISION to the SHA above. Check free RAM, GPU and disk first. The project uses a conservative 24 GiB total and 20 GiB free VRAM test threshold. This is not a vendor guarantee.

No Colab session, remote inference, weights, responses or GPU measurements were obtained. Zero genuine examples ran. The eight requested document conditions and authenticated model-to-review path are outstanding. A model card or passing tests cannot substitute for these results.
