# Whisper Model Configuration Plan

This document outlines the plan to add configurable Whisper model selection and MLX support for improved STT accuracy.

## Current State

- Using Pipecat's default: `Systran/faster-distil-whisper-medium.en` (English-only)
- No way to configure model via `.env`
- Runs on CPU on macOS (slow, no GPU acceleration)

---

## Part 1: Add Whisper Model Selection

### Problem
Default model has limited accuracy for technical speech. Users cannot swap to larger/better models.

### Available Models

You can use either **short names** or **full HuggingFace paths**.

#### Multilingual Models

| Short Name | HuggingFace Path | Size | Speed | Notes |
|------------|------------------|------|-------|-------|
| `tiny` | `Systran/faster-whisper-tiny` | 39M | Fastest | Low accuracy |
| `base` | `Systran/faster-whisper-base` | 74M | Fast | Fair accuracy |
| `small` | `Systran/faster-whisper-small` | 244M | Medium | Good accuracy |
| `medium` | `Systran/faster-whisper-medium` | 769M | Slower | Better accuracy |
| `large-v3` | `Systran/faster-whisper-large-v3` | 1.5GB | Slowest | Best accuracy |
| `turbo` | `Systran/faster-whisper-large-v3-turbo` | ~800M | Fast | **Recommended** - near-best accuracy |

#### English-Only Models

| Short Name | HuggingFace Path | Size | Notes |
|------------|------------------|------|-------|
| `tiny.en` | `Systran/faster-whisper-tiny.en` | 39M | English optimized |
| `base.en` | `Systran/faster-whisper-base.en` | 74M | English optimized |
| `small.en` | `Systran/faster-whisper-small.en` | 244M | English optimized |
| `medium.en` | `Systran/faster-whisper-medium.en` | 769M | English optimized |
| `distil-large-v3` | `Systran/faster-distil-whisper-large-v3` | ~750M | Distilled, fast |
| *(default)* | `Systran/faster-distil-whisper-medium.en` | - | Pipecat's default |

#### Which to Choose?

- **English-only use**: `turbo` or `distil-large-v3` (both fast and accurate)
- **Multilingual**: `turbo` or `large-v3`
- **Low memory/CPU**: `small` or `small.en`
- **Maximum accuracy**: `large-v3`

#### Model Storage Location

Models are downloaded to the HuggingFace cache:
```
~/.cache/huggingface/hub/models--Systran--faster-whisper-<model-name>/
```

To list downloaded Whisper models:
```bash
ls -la ~/.cache/huggingface/hub/ | grep whisper
```

To clear a specific model, delete its folder from the cache.

### Implementation Steps

#### Step 1: Add Setting (`server/config/settings.py`)

Add after `whisper_enabled`:
```python
whisper_model: str | None = Field(
    None, 
    description="Whisper model ID (e.g., 'large-v3-turbo', 'medium')"
)
```

#### Step 2: Update Provider Registry (`server/services/provider_registry.py`)

Update Whisper config to pass model:
```python
STTProviderId.WHISPER: STTProviderConfig(
    provider_id=STTProviderId.WHISPER,
    display_name="Whisper",
    service_class=WhisperSTTService,
    credential_mapper=NoAuthMapper(
        availability_fields=("whisper_enabled",),
        field_mapping={"whisper_model": "model"},
    ),
),
```

#### Step 3: Update `.env.example`

```bash
# Local Whisper STT (no API key required, runs locally)
# WHISPER_ENABLED=true
# WHISPER_MODEL=large-v3-turbo  # Options: tiny, base, small, medium, large-v3, large-v3-turbo
```

### Usage

```bash
# In .env
WHISPER_ENABLED=true
WHISPER_MODEL=large-v3-turbo
```

First run downloads ~800MB model automatically. Expect ~2GB RAM usage.

---

## Part 2: Add MLX Whisper Support for Apple Silicon

### Problem
`faster-whisper` runs on CPU on macOS (no NVIDIA GPU), making it slow. MLX uses Apple's Neural Engine for 2-4x faster inference on M1/M2/M3/M4 Macs.

### Available MLX Models

| Model ID | Notes |
|----------|-------|
| `mlx-community/whisper-tiny` | Fastest, lowest accuracy |
| `mlx-community/whisper-medium-mlx` | Good balance |
| `mlx-community/whisper-large-v3-mlx` | Best accuracy, slowest |
| `mlx-community/whisper-large-v3-turbo` | **Recommended** - fast + accurate |
| `mlx-community/whisper-large-v3-turbo-q4` | Quantized, lower memory |

### Implementation Steps

#### Step 1: Add MLX Dependency (`server/pyproject.toml`)

Update pipecat extras:
```toml
dependencies = [
    "pipecat-ai[...,whisper,mlx-whisper]>=0.0.99",
]
```

#### Step 2: Add Setting (`server/config/settings.py`)

```python
whisper_mlx_enabled: bool = Field(
    False, 
    description="Use MLX Whisper for Apple Silicon (faster on Mac)"
)
```

#### Step 3: Add MLX Provider (`server/services/provider_registry.py`)

Import MLX service:
```python
from pipecat.services.whisper.stt import WhisperSTTService, WhisperSTTServiceMLX
```

Add provider ID:
```python
class STTProviderId(StrEnum):
    ...
    WHISPER = "whisper"
    WHISPER_MLX = "whisper_mlx"
```

Add MLX provider config:
```python
STTProviderId.WHISPER_MLX: STTProviderConfig(
    provider_id=STTProviderId.WHISPER_MLX,
    display_name="Whisper (MLX)",
    service_class=WhisperSTTServiceMLX,
    credential_mapper=NoAuthMapper(
        availability_fields=("whisper_mlx_enabled",),
        field_mapping={"whisper_model": "model"},
    ),
),
```

#### Step 4: Update `.env.example`

```bash
# Local Whisper STT (CPU/CUDA via faster-whisper)
# WHISPER_ENABLED=true
# WHISPER_MODEL=large-v3-turbo

# MLX Whisper STT (Apple Silicon only - 2-4x faster on Mac)
# Uses Apple Neural Engine for accelerated inference
# WHISPER_MLX_ENABLED=true
# WHISPER_MODEL=mlx-community/whisper-large-v3-turbo
```

### Usage

```bash
# In .env
WHISPER_MLX_ENABLED=true
WHISPER_MODEL=mlx-community/whisper-large-v3-turbo
```

### Comparison: Standard vs MLX on Mac

| Aspect | Standard (faster-whisper) | MLX |
|--------|---------------------------|-----|
| Backend | CPU only on Mac | Apple Neural Engine + GPU |
| Speed | Baseline | 2-4x faster |
| Memory | Higher | More efficient |
| Platforms | All | Apple Silicon only |

---

## Files to Modify

| File | Changes |
|------|---------|
| `server/config/settings.py` | Add `whisper_model`, `whisper_mlx_enabled` |
| `server/services/provider_registry.py` | Add field_mapping for model, import MLX, add MLX provider |
| `server/pyproject.toml` | Add `mlx-whisper` to pipecat extras |
| `server/.env.example` | Document new settings |
| `PRODUCTION_SETUP.md` | Add MLX setup instructions |

---

## Testing Checklist

### Whisper Model Selection
- [ ] Set `WHISPER_MODEL=large-v3-turbo`, verify model downloads
- [ ] Test transcription accuracy vs default
- [ ] Test with short utterances ("git status", "uv run")

### MLX Whisper
- [ ] Verify MLX dependencies install on Apple Silicon
- [ ] Set `WHISPER_MLX_ENABLED=true`, verify MLX service is used
- [ ] Compare speed vs standard Whisper
- [ ] Test transcription accuracy
