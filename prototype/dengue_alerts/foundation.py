import numpy as np

DEFAULT_MODEL = "amazon/chronos-bolt-small"
_PIPELINES = {}


def available():
    try:
        import chronos
        import torch
        return True
    except ImportError:
        return False


def _pipeline(model_id):
    if model_id not in _PIPELINES:
        import torch
        from chronos import BaseChronosPipeline
        _PIPELINES[model_id] = BaseChronosPipeline.from_pretrained(model_id, device_map="cpu",
                                                                   torch_dtype=torch.float32)
    return _PIPELINES[model_id]


def chronos_quantiles(context, horizon, quantiles, model_id=DEFAULT_MODEL, log_transform=True):
    import torch

    x = np.asarray(context, dtype=float)
    x = np.log1p(np.clip(x, 0, None)) if log_transform else x
    pipe = _pipeline(model_id)
    q, _ = pipe.predict_quantiles(torch.tensor(x, dtype=torch.float32), prediction_length=int(horizon),
                                  quantile_levels=list(quantiles))
    q = q[0].numpy()
    q = np.expm1(q) if log_transform else q
    return np.sort(np.clip(q, 0, None), axis=1)
